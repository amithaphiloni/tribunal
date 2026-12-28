"""Running one case: four advocates, then three judges (SPEC Parts 2-3, Appendices C-F, N.2)."""

import asyncio
import hashlib
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import httpx

from tribunal import database
from tribunal.errors import SetupError
from tribunal.openrouter import (
    COST_STOP,
    REQUEST_TIMEOUT,
    ChatAnswer,
    OpenRouter,
    RequestFailed,
    RunStopped,
)
from tribunal.protocol import render_html, render_markdown
from tribunal.record import (
    MAX_ATTEMPTS,
    Attempt,
    RoleRecord,
    RunRecord,
    dump_json,
    iso_time,
    plain_decimal,
    run_id_at,
    write_text,
)
from tribunal.roles import ADVOCATES, ARGUMENT_ORDER, JUDGES, ROLES, Kind, kind_of
from tribunal.setup import Config, Prompt, check_case, load_config, load_prompts, load_tasks
from tribunal.validate import parse_answer, validate_answer

Status = Literal["complete", "incomplete", "aborted"]
Message = dict[str, str]


@dataclass(frozen=True)
class RunResult:
    status: Status
    exit_code: int
    run_dir: Path | None
    stop_reason: str | None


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
    if not api_key.strip():
        raise SetupError("There is no OpenRouter key. Put OPENROUTER_API_KEY=... in the .env file.")
    clock = clock or time.time
    config = load_config(config_path)
    case_file = check_case(charge_sheet)
    prompts = load_prompts(repo_root)
    started = clock()
    record = RunRecord(
        run_id=run_id or run_id_at(started),
        case_id=str(charge_sheet["case"]["id"]),
        question=charge_sheet["case"]["question"].strip(),
        case_file_sha256=hashlib.sha256(case_file.encode("utf-8")).hexdigest(),
        modified=modified,
        cost_cap=config.cost_cap,
        quota_checked=False,
        started_at=iso_time(started),
        roles={role: RoleRecord(role, config.roles[role], prompts[role]) for role in ROLES},
    )
    case = _Case(
        charge_sheet=charge_sheet, case_file=case_file, tasks=load_tasks(repo_root),
        prompts=prompts, record=record, run_dir=runs_dir / record.run_id, db_path=db_path,
        clock=clock,
    )
    return asyncio.run(case.run(config, api_key.strip(), transport, sleep or asyncio.sleep))


@dataclass
class _Case:
    """One case while it is being heard."""

    charge_sheet: Mapping[str, Any]
    case_file: str
    tasks: dict[Kind, str]
    prompts: dict[str, Prompt]
    record: RunRecord
    run_dir: Path
    db_path: Path | None
    clock: Callable[[], float]
    client: OpenRouter = field(init=False)

    async def run(self, config: Config, api_key: str, transport: httpx.AsyncBaseTransport | None,
                  sleep: Callable[[float], Awaitable[None]]) -> RunResult:
        async with httpx.AsyncClient(transport=transport, timeout=REQUEST_TIMEOUT) as http:
            self.client = OpenRouter(http, api_key, sleep, self.clock)
            try:
                self.record.quota_checked = await self.client.preflight(
                    config, self._prompt_chars(),
                    sum(config.roles[role].max_tokens for role in ADVOCATES),
                )
            except RunStopped as stop:
                return self._stopped_before_start(stop)
            self._open()  # outside the try: an older run in this folder must not be touched
            try:
                return await self._hear()
            except asyncio.CancelledError:
                self._close("incomplete", "interrupted: the run was stopped by hand")
                raise
            except BaseException as e:
                self._close("incomplete", f"interrupted: {type(e).__name__}")
                raise

    # ---- the hearing

    async def _hear(self) -> RunResult:
        try:
            for stage in (ADVOCATES, JUDGES):
                await self._hear_all(stage)
                if any(self.record.roles[role].output is None for role in stage):
                    return self._close("incomplete", None, exit_code=1)
        except RunStopped as stop:
            return self._close("aborted", stop.reason, exit_code=stop.exit_code)
        return self._close("complete", None, exit_code=0)

    async def _hear_all(self, roles: tuple[str, ...]) -> None:
        """Hear these agents in parallel. Calls already running finish before a stop."""
        results = await asyncio.gather(*(self._hear_one(r) for r in roles), return_exceptions=True)
        self.client.check_cost()
        for result in results:
            if isinstance(result, BaseException) and not isinstance(
                result, RunStopped | RequestFailed
            ):
                raise result
        self.client.raise_if_stopped()

    async def _hear_one(self, role: str) -> None:
        """Up to 3 attempts at one valid answer; the output stays None if none is valid."""
        entry = self.record.roles[role]
        kind = kind_of(role)
        original = self._messages(role)
        messages = original
        for number in range(1, MAX_ATTEMPTS + 1):
            body = {
                "model": entry.settings.model, "messages": messages,
                "temperature": entry.settings.temperature, "max_tokens": entry.settings.max_tokens,
            }
            self.client.raise_if_stopped()
            raw = self.run_dir / "raw"
            write_text(raw / f"{role}.{number}.request.json", dump_json(body))
            response_file = raw / f"{role}.{number}.response.json"

            def save(text: str, path: Path = response_file) -> None:
                write_text(path, text)

            def refused(error: str, latency_ms: int, number: int = number) -> None:
                self._store_call(role, number, None, error, None, latency_ms)

            answer = await self.client.chat(body, save, refused)
            entry.answers = number
            if answer.usage is None:
                self._store_call(role, number, answer, COST_STOP, None, answer.latency_ms)
                self.client.raise_if_stopped()
                return
            violations = validate_answer(kind, answer.text)
            valid = not violations
            entry.attempts.append(
                Attempt(number, answer.generation_id, answer.usage, answer.latency_ms, valid)
            )
            verdict = parse_answer(answer.text).section("Verdict") if valid else None
            self._store_call(role, number, answer, "; ".join(violations) or None, verdict,
                             answer.latency_ms)
            if valid:
                entry.output = answer.text.strip()
                write_text(raw / f"{role}.md", entry.output + "\n")
                return
            messages = [*original, *_repair(answer.text, violations)]

    def _messages(self, role: str) -> list[Message]:
        """A fresh message list for one agent: shared parts first, the format last (A)."""
        messages = [{"role": "system", "content": self.case_file}]
        if role in JUDGES:
            messages.append({"role": "user", "content": self._arguments()})
        messages.append({"role": "system", "content": self.prompts[role].body})
        messages.append({"role": "user", "content": self.tasks[kind_of(role)]})
        return messages

    def _arguments(self) -> str:
        return "\n\n".join(
            f"### Argument of {self.prompts[role].name} ({self.prompts[role].side})\n\n"
            f"{self.record.roles[role].output}"
            for role in ARGUMENT_ORDER
        )

    def _prompt_chars(self) -> dict[str, int]:
        return {
            role: len(self.case_file) + len(self.prompts[role].body)
            + len(self.tasks[kind_of(role)])
            for role in ROLES
        }

    # ---- the evidence

    def _open(self) -> None:
        try:
            (self.run_dir / "raw").mkdir(parents=True)
        except FileExistsError as e:
            raise SetupError(f"The run folder {self.run_dir} already exists") from e
        self._store_start()
        write_text(self.run_dir / "run.json", dump_json(self.record.run_json()))

    def _close(self, status: Status, stop_reason: str | None, exit_code: int = 1) -> RunResult:
        record = self.record
        record.status, record.stop_reason = status, stop_reason
        record.finished_at = iso_time(self.clock())
        write_text(self.run_dir / "run.json", dump_json(record.run_json()))
        write_text(self.run_dir / "budget.json", dump_json(record.budget_json()))
        write_text(self.run_dir / "protocol.md", render_markdown(record))
        write_text(self.run_dir / "protocol.html", render_html(record))
        self._store_end(str(self.run_dir))
        return RunResult(status, exit_code, self.run_dir, stop_reason)

    def _stopped_before_start(self, stop: RunStopped) -> RunResult:
        self.record.status, self.record.stop_reason = "aborted", stop.reason
        self.record.finished_at = iso_time(self.clock())
        self._store_start()
        self._store_end("")
        return RunResult("aborted", stop.exit_code, None, stop.reason)

    def _store_start(self) -> None:
        if self.db_path is not None:
            with database.connect(self.db_path) as con:
                database.start_run(
                    con, run_id=self.record.run_id, started_at=self.record.started_at,
                    case=self.charge_sheet["case"], modified=self.record.modified,
                    sha256=self.record.case_file_sha256,
                )

    def _store_end(self, run_dir: str) -> None:
        if self.db_path is not None:
            with database.connect(self.db_path) as con:
                database.finish_run(
                    con, run_id=self.record.run_id, status=self.record.status,
                    finished_at=str(self.record.finished_at), run_dir=run_dir,
                    stop_reason=self.record.stop_reason,
                )

    def _store_call(self, role: str, number: int, answer: ChatAnswer | None, error: str | None,
                    verdict: str | None, latency_ms: int) -> None:
        """One row for one request sent, answered or not (H.6)."""
        if self.db_path is None:
            return
        entry = self.record.roles[role]
        usage = answer.usage if answer else None
        with database.connect(self.db_path) as con:
            database.add_call(con, {
                "run_id": self.record.run_id, "role": role, "kind": kind_of(role),
                "attempt": number, "model": entry.settings.model,
                "prompt_version": entry.prompt.version,
                "generation_id": answer.generation_id if answer else None,
                "prompt_tokens": usage.prompt_tokens if usage else None,
                "completion_tokens": usage.completion_tokens if usage else None,
                "reasoning_tokens": usage.reasoning_tokens if usage else None,
                "cached_tokens": usage.cached_tokens if usage else None,
                "cost_usd": plain_decimal(usage.cost) if usage else None,
                "latency_ms": latency_ms,
                "valid": int(error is None), "verdict": verdict, "error": error,
                "created_at": iso_time(self.clock()),
            })


def _repair(answer: str, violations: list[str]) -> list[Message]:
    """The last invalid answer and what is wrong with it (Appendix E)."""
    problems = "\n".join(f"- {v}" for v in violations)
    return [
        {"role": "assistant", "content": answer if answer.strip() else "(empty answer)"},
        {"role": "user", "content": f"Your answer is invalid:\n{problems}\n"
                                    "Write the full answer again, in exactly the required form."},
    ]
