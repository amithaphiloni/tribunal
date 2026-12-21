"""Running one case (SPEC Parts 2-3, Appendices A, C, D, E, F; N.2).

Each agent gets its own fresh message list. The four advocates run in parallel; the
three judges run in parallel only after all four arguments are valid. Plain code
checks, stores and adds up; the model only argues and judges. A failure is recorded
as a failure: no default verdict and no invented number.
"""

from __future__ import annotations

import asyncio
import json
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import httpx

from tribunal import db as dbm
from tribunal.casefile import case_file_sha256, render_case_file
from tribunal.config import Config, load_config
from tribunal.errors import SetupError
from tribunal.openrouter import ChatOutcome, OpenRouter
from tribunal.report import write_budget, write_protocols, write_run_json
from tribunal.specs import (
    ADVOCATES,
    ARGUMENT_ORDER,
    JUDGES,
    ROLES,
    Prompt,
    kind_of,
    load_prompt,
    output_formats,
)
from tribunal.validate import split_sections, validate_answer

Status = Literal["complete", "incomplete", "aborted"]

MAX_ATTEMPTS = 3  # Appendix E: answers per role
MAX_HTTP_RETRIES = 2  # Appendix E: retries of the same request
RETRY_DELAYS = (5.0, 20.0)
MAX_WAIT_S = 60.0
MAX_REQUESTS = 21  # Appendix E: chat requests per run, HTTP retries included
MAX_PARALLEL = 4  # Appendix F
PER_MINUTE = 15  # Appendix F
MIN_FREE_REQUESTS = 7  # Appendix F
TRANSIENT = {408, 429, 500, 502, 503, 504}

QUOTA_STOP = "stopped: free quota used up"
CAP_STOP = "stopped: cost cap reached"
LIMIT_STOP = "stopped: request limit reached"
COST_STOP = "cost not reported"
REPAIR_START = "Your answer is invalid:"
REPAIR_END = "Write the full answer again, in exactly the required form."
TASK_WORDS = "Answer in exactly this form"


@dataclass(frozen=True)
class RunResult:
    status: Status
    exit_code: int
    run_dir: Path | None
    stop_reason: str | None


class RunStopped(Exception):
    """The run must stop: no new chat request starts (Appendix E)."""

    def __init__(self, reason: str, exit_code: int) -> None:
        super().__init__(reason)
        self.reason = reason
        self.exit_code = exit_code


@dataclass
class Attempt:
    """One answer from the model (Appendix C): one entry of budget.json."""

    attempt: int
    generation_id: str | None
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int | None
    cached_tokens: int | None
    cost_usd: Decimal
    latency_ms: int
    valid: bool


@dataclass
class RoleRecord:
    role: str
    prompt: Prompt
    model: str
    temperature: float
    max_tokens: int
    attempts: list[Attempt] = field(default_factory=list)
    output: str | None = None  # the accepted answer
    verdict: str | None = None

    @property
    def kind(self) -> str:
        return kind_of(self.role)

    @property
    def valid(self) -> bool:
        return self.output is not None


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def run_id_from(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H-%M-%SZ", time.gmtime(t))


def task_message(kind: str) -> str:
    """Message 4 (Appendix A): the required sections, in order."""
    lines = [f"{TASK_WORDS}, with exactly these five sections in this order and nothing "
             "before the first heading (no code block around your answer):", ""]
    for s in output_formats()[kind]:
        lines += [f"## {s.heading}", f"<{s.instruction}>"]
    return "\n".join(lines) + "\n"


def arguments_message(records: Mapping[str, RoleRecord]) -> str:
    """Message 2 for the judges: the four accepted arguments in fixed order (A, A.1)."""
    parts = ["The arguments of the four advocates, in a fixed order:"]
    for role in ARGUMENT_ORDER:
        r = records[role]
        if r.output is None:
            raise ValueError(f"no valid argument from {role}: the judges cannot sit")
        parts.append(f"### Argument of {r.prompt.name} ({r.prompt.side})\n\n{r.output.strip()}")
    return "\n\n".join(parts) + "\n"


def repair_message(violations: list[str]) -> str:
    lines = [REPAIR_START] + [f"- {v}" for v in violations] + [REPAIR_END]
    return "\n".join(lines)


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _wait_from_headers(headers: Mapping[str, str], now: float) -> float | None:
    """Retry-After (seconds), else X-RateLimit-Reset (ms since the epoch)."""
    retry_after = headers.get("retry-after")
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            pass
    reset = headers.get("x-ratelimit-reset")
    if reset:
        try:
            return max(0.0, float(reset) / 1000.0 - now)
        except ValueError:
            pass
    return None


class Run:
    def __init__(
        self,
        *,
        run_id: str,
        run_dir: Path,
        db_path: Path | None,
        client: OpenRouter,
        config: Config,
        records: dict[str, RoleRecord],
        case_file: str,
        sleep: Callable[[float], Awaitable[None]],
        clock: Callable[[], float],
    ) -> None:
        self.run_id = run_id
        self.run_dir = run_dir
        self.db_path = db_path
        self.client = client
        self.config = config
        self.records = records
        self.case_file = case_file
        self.sleep = sleep
        self.clock = clock
        self.stop: RunStopped | None = None
        self.requests_sent = 0
        self.cost_so_far = Decimal(0)
        self.starts: deque[float] = deque()
        self.gate = asyncio.Lock()  # counting, pacing and the cost check are atomic
        self.parallel = asyncio.Semaphore(MAX_PARALLEL)
        (run_dir / "raw").mkdir(parents=True, exist_ok=False)

    # ---------------------------------------------------------------- evidence

    def _write(self, name: str, text: str) -> None:
        (self.run_dir / "raw" / name).write_text(text, encoding="utf-8", newline="\n")

    def _call_row(self, rec: RoleRecord, attempt: int, **values: Any) -> None:
        if self.db_path is None:
            return
        row = dbm.CallRow(
            run_id=self.run_id, role=rec.role, kind=rec.kind, attempt=attempt,
            model=rec.model, prompt_version=rec.prompt.version,
            generation_id=values.get("generation_id"),
            prompt_tokens=values.get("prompt_tokens"),
            completion_tokens=values.get("completion_tokens"),
            reasoning_tokens=values.get("reasoning_tokens"),
            cached_tokens=values.get("cached_tokens"),
            cost_usd=values.get("cost_usd"),
            latency_ms=values.get("latency_ms"),
            valid=bool(values.get("valid", False)),
            verdict=values.get("verdict"),
            error=values.get("error"),
            created_at=iso(self.clock()),
        )
        dbm.add_call(self.db_path, row)

    # ---------------------------------------------------------------- sending

    async def _before_request(self) -> None:
        """Stop check, request limit, cost cap and pacing (Appendices E and F)."""
        async with self.gate:
            if self.stop is not None:
                raise self.stop
            if self.cost_so_far > self.config.cost_cap_usd:
                self.stop = RunStopped(CAP_STOP, 2)
                raise self.stop
            if self.requests_sent >= MAX_REQUESTS:
                self.stop = RunStopped(LIMIT_STOP, 2)
                raise self.stop
            while True:
                now = self.clock()
                while self.starts and now - self.starts[0] >= 60.0:
                    self.starts.popleft()
                if len(self.starts) < PER_MINUTE:
                    break
                await self.sleep(min(MAX_WAIT_S, self.starts[0] + 60.0 - now))
            self.starts.append(self.clock())
            self.requests_sent += 1

    async def _fail(self, reason: str, exit_code: int) -> None:
        async with self.gate:
            if self.stop is None:
                self.stop = RunStopped(reason, exit_code)
            raise self.stop

    async def _send(self, rec: RoleRecord, attempt: int, body: dict[str, Any]) -> ChatOutcome:
        """One attempt's request, with at most 2 HTTP retries (Appendix E)."""
        self._write(f"{rec.role}.{attempt}.request.json",
                    json.dumps(body, ensure_ascii=False, indent=2))
        retries = 0
        while True:
            await self._before_request()
            async with self.parallel:
                outcome = await self.client.chat(body)
            self._write(f"{rec.role}.{attempt}.response.json", outcome.text)
            if outcome.ok:
                return outcome
            self._call_row(rec, attempt, error=outcome.error, latency_ms=outcome.latency_ms)
            status = outcome.status
            if status in (401, 402):
                await self._fail(
                    f"stopped: OpenRouter refused the key (HTTP {status}); check the key in "
                    ".env and the account", 3)
            if status == 404:
                await self._fail(
                    "stopped: the model was not found, or no endpoint matches the account's "
                    "data policy. Check the model ID in config/tribunal.yaml and the OpenRouter "
                    "privacy settings (free endpoints).", 2)
            if status == 429:
                key = await self.client.key_status()
                if key.status in (401, 402):
                    await self._fail(f"stopped: OpenRouter refused the key (HTTP {key.status})", 3)
                if key.remaining is None or key.remaining <= 0:
                    await self._fail(QUOTA_STOP, 2)
            if status is not None and status not in TRANSIENT:
                await self._fail(f"stopped: OpenRouter answered {outcome.error}", 2)
            if retries >= MAX_HTTP_RETRIES:
                await self._fail(
                    f"stopped: OpenRouter failed 3 times in a row ({outcome.error})", 2)
            wait = _wait_from_headers(outcome.headers, self.clock())
            if wait is None:
                wait = RETRY_DELAYS[retries]
            await self.sleep(min(MAX_WAIT_S, wait))
            retries += 1

    async def _cost(self, outcome: ChatOutcome) -> Decimal:
        usage = outcome.body.get("usage") or {}
        cost = usage.get("cost")
        if cost is not None and not isinstance(cost, bool):
            return Decimal(str(cost))
        generation_id = outcome.body.get("id")
        found = await self.client.generation_cost(str(generation_id)) if generation_id else None
        if found is None:
            await self._fail(COST_STOP, 2)
            raise AssertionError("unreachable")
        return found

    # ---------------------------------------------------------------- one role

    async def run_role(self, role: str, messages: list[dict[str, str]]) -> None:
        rec = self.records[role]
        base = list(messages)
        current = list(base)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            body = {"model": rec.model, "messages": current,
                    "temperature": rec.temperature, "max_tokens": rec.max_tokens}
            outcome = await self._send(rec, attempt, body)
            data = outcome.body
            choices = data.get("choices") or [{}]
            message = (choices[0] or {}).get("message") or {}
            content = message.get("content")
            text = content if isinstance(content, str) else ""
            usage = data.get("usage") or {}
            cost = await self._cost(outcome)
            async with self.gate:
                self.cost_so_far += cost
            violations = validate_answer(rec.kind, text)  # type: ignore[arg-type]
            valid = not violations
            verdict = None
            if valid and rec.kind == "judge":
                verdict = dict(split_sections(text.strip()))["Verdict"].strip()
            prompt_tokens = _int_or_none(usage.get("prompt_tokens")) or 0
            completion_tokens = _int_or_none(usage.get("completion_tokens")) or 0
            reasoning = _int_or_none((usage.get("completion_tokens_details") or {})
                                     .get("reasoning_tokens"))
            cached = _int_or_none((usage.get("prompt_tokens_details") or {})
                                  .get("cached_tokens"))
            generation_id = str(data.get("id")) if data.get("id") else None
            rec.attempts.append(Attempt(
                attempt, generation_id, prompt_tokens, completion_tokens, reasoning, cached,
                cost, outcome.latency_ms, valid))
            self._call_row(
                rec, attempt, generation_id=generation_id, prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens, reasoning_tokens=reasoning,
                cached_tokens=cached, cost_usd=cost, latency_ms=outcome.latency_ms,
                valid=valid, verdict=verdict,
                error="; ".join(violations) if violations else None,
            )
            if valid:
                rec.output = text.strip() + "\n"
                rec.verdict = verdict
                self._write(f"{role}.md", rec.output)
                return
            current = [*base, {"role": "assistant", "content": text},
                       {"role": "user", "content": repair_message(violations)}]

    async def run_stage(self, roles: tuple[str, ...], messages_for: Callable[[str], Any]) -> None:
        results = await asyncio.gather(
            *(self.run_role(r, messages_for(r)) for r in roles), return_exceptions=True
        )
        for r in results:
            if isinstance(r, BaseException) and not isinstance(r, RunStopped):
                raise r

    async def run(self) -> None:
        def advocate_messages(role: str) -> list[dict[str, str]]:
            return [
                {"role": "system", "content": self.case_file},
                {"role": "system", "content": self.records[role].prompt.body},
                {"role": "user", "content": task_message("advocate")},
            ]

        await self.run_stage(ADVOCATES, advocate_messages)
        if self.stop is not None or not all(self.records[a].valid for a in ADVOCATES):
            return
        arguments = arguments_message(self.records)

        def judge_messages(role: str) -> list[dict[str, str]]:
            return [
                {"role": "system", "content": self.case_file},
                {"role": "user", "content": arguments},
                {"role": "system", "content": self.records[role].prompt.body},
                {"role": "user", "content": task_message("judge")},
            ]

        await self.run_stage(JUDGES, judge_messages)


def _check_charge_sheet(charge_sheet: Mapping[str, Any]) -> None:
    """Pitfall 10: a charge sheet without its defendant, act or question is refused."""
    case = charge_sheet.get("case")
    if not isinstance(case, Mapping):
        raise SetupError("charge sheet: the 'case' section is missing")
    for key, label in (("defendant", "defendant"), ("what_happened", "act"),
                       ("question", "question")):
        value = case.get(key)
        if not isinstance(value, str) or not value.strip():
            raise SetupError(f"charge sheet: the {label} is missing")


def _worst_case(config: Config, prices: Mapping[str, tuple[Decimal, Decimal]],
                prompts: Mapping[str, Prompt], case_file: str) -> Decimal:
    """Appendix F: the bound used only to decide whether the run may start."""
    total = Decimal(0)
    adv_max = max(config.roles[a].max_tokens for a in ADVOCATES)
    for role in ROLES:
        s = config.roles[role]
        prompt_price, completion_price = prices[s.model]
        chars = len(case_file) + len(prompts[role].body) + len(task_message(kind_of(role)))
        if role in JUDGES:
            chars += 4 * adv_max * 4  # the four arguments, at most max_tokens each
        total += Decimal(math.ceil(chars / 3)) * prompt_price
        total += Decimal(s.max_tokens) * completion_price * MAX_ATTEMPTS
    return total


async def _run_case(
    charge_sheet: Mapping[str, Any],
    *,
    repo_root: Path,
    config_path: Path,
    runs_dir: Path,
    db_path: Path | None,
    api_key: str,
    transport: httpx.AsyncBaseTransport | None,
    sleep: Callable[[float], Awaitable[None]],
    clock: Callable[[], float],
    modified: bool,
    run_id: str | None,
) -> RunResult:
    if not api_key or not api_key.strip():
        raise SetupError("no OpenRouter key: set OPENROUTER_API_KEY or fill in .env")
    _check_charge_sheet(charge_sheet)
    config = load_config(config_path)
    try:
        prompts = {role: load_prompt(repo_root, role) for role in ROLES}
    except (OSError, ValueError, KeyError) as exc:
        raise SetupError(f"prompts: {exc}") from exc
    case_file = render_case_file(charge_sheet)
    sha = case_file_sha256(case_file)
    case = charge_sheet["case"]

    client = OpenRouter(api_key.strip(), transport)
    try:
        # ---- pre-flight (Appendix F): prices, then the free quota
        status, prices = await client.models()
        if status in (401, 402):
            return _stopped_early(db_path, run_id, clock, case, modified, sha,
                                  f"stopped: OpenRouter refused the key (HTTP {status})", 3)
        if status != 200:
            return _stopped_early(db_path, run_id, clock, case, modified, sha,
                                  "stopped: OpenRouter's model list could not be read", 2)
        missing = sorted({s.model for s in config.roles.values()} - set(prices))
        if missing:
            raise SetupError(f"config: not in OpenRouter's model list: {', '.join(missing)}")
        cap = config.cost_cap_usd
        if cap == 0:
            paid = sorted({s.model for s in config.roles.values()
                           if prices[s.model] != (Decimal(0), Decimal(0))})
            if paid:
                return _stopped_early(
                    db_path, run_id, clock, case, modified, sha,
                    f"stopped: not free with the cost cap at 0.00: {', '.join(paid)}", 2)
        elif _worst_case(config, prices, prompts, case_file) > cap:
            return _stopped_early(db_path, run_id, clock, case, modified, sha,
                                  "stopped: the worst-case cost is above the cost cap", 2)
        key = await client.key_status()
        if key.status in (401, 402):
            return _stopped_early(db_path, run_id, clock, case, modified, sha,
                                  f"stopped: OpenRouter refused the key (HTTP {key.status})", 3)
        quota_checked = key.remaining is not None
        if key.remaining is not None and key.remaining < MIN_FREE_REQUESTS:
            return _stopped_early(
                db_path, run_id, clock, case, modified, sha,
                f"stopped: only {key.remaining} free requests left today; a run needs "
                f"{MIN_FREE_REQUESTS} to 21", 2)

        # ---- the run
        started = clock()
        rid = run_id or run_id_from(started)
        run_dir = runs_dir / rid
        records = {
            role: RoleRecord(role, prompts[role], config.roles[role].model,
                             config.roles[role].temperature, config.roles[role].max_tokens)
            for role in ROLES
        }
        if db_path is not None:
            dbm.start_run(db_path, run_id=rid, started_at=iso(started),
                          defendant=str(case["defendant"]), act=str(case["what_happened"]),
                          question=str(case["question"]), modified=modified, sha256=sha)
        run = Run(run_id=rid, run_dir=run_dir, db_path=db_path, client=client, config=config,
                  records=records, case_file=case_file, sleep=sleep, clock=clock)
        await run.run()
    finally:
        await client.close()

    if run.stop is not None:
        status_word: Status = "aborted"
        exit_code = run.stop.exit_code
        stop_reason: str | None = run.stop.reason
    elif all(r.valid for r in records.values()):
        status_word, exit_code, stop_reason = "complete", 0, None
    else:
        status_word, exit_code, stop_reason = "incomplete", 1, None
    finished = clock()
    meta = {
        "run_id": rid, "case_id": str(case["id"]), "question": str(case["question"]),
        "status": status_word, "stop_reason": stop_reason, "started_at": iso(started),
        "finished_at": iso(finished), "case_file_sha256": sha, "modified": modified,
        "quota_checked": quota_checked, "cost_cap_usd": config.cost_cap_usd,
    }
    write_run_json(run_dir, meta, records)
    write_budget(run_dir, meta, records)
    write_protocols(run_dir, meta, records)
    if db_path is not None:
        dbm.finish_run(db_path, run_id=rid, status=status_word, finished_at=iso(finished),
                       run_dir=str(run_dir), stop_reason=stop_reason)
    return RunResult(status_word, exit_code, run_dir, stop_reason)


def _stopped_early(
    db_path: Path | None, run_id: str | None, clock: Callable[[], float],
    case: Mapping[str, Any], modified: bool, sha: str, reason: str, exit_code: int,
) -> RunResult:
    """A pre-flight stop: no chat request and no run folder (Appendix E, H.4.1)."""
    if db_path is not None:
        now = clock()
        rid = run_id or run_id_from(now)
        dbm.start_run(db_path, run_id=rid, started_at=iso(now),
                      defendant=str(case["defendant"]), act=str(case["what_happened"]),
                      question=str(case["question"]), modified=modified, sha256=sha)
        dbm.finish_run(db_path, run_id=rid, status="aborted", finished_at=iso(now),
                       run_dir="", stop_reason=reason)
    return RunResult("aborted", exit_code, None, reason)


def run_case(
    charge_sheet: Mapping[str, Any],
    *,
    repo_root: Path,
    config_path: Path,
    runs_dir: Path,
    db_path: Path | None,
    api_key: str,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    clock: Callable[[], float] | None = None,
    modified: bool = False,
    run_id: str | None = None,
) -> RunResult:
    """Run one full case (Appendix N.2). Synchronous; it runs its own event loop."""
    return asyncio.run(_run_case(
        charge_sheet, repo_root=repo_root, config_path=config_path, runs_dir=runs_dir,
        db_path=db_path, api_key=api_key, transport=transport,
        sleep=sleep if sleep is not None else asyncio.sleep,
        clock=clock if clock is not None else time.time,
        modified=modified, run_id=run_id,
    ))
