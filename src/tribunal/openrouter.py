"""The only way to a model: one OpenRouter client per run (SPEC Appendices D, E, F).

It owns the limits that keep a run free and polite: at most 4 requests at once, 15 a
minute and 21 a run, two HTTP retries, and no new request once the run has to stop.
"""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

import httpx

from tribunal.errors import SetupError
from tribunal.setup import Config, RoleSettings

BASE_URL = "https://openrouter.ai/api/v1"
REQUEST_SECONDS = 180.0  # for a whole request (Appendix E)
STATUS_SECONDS = 15.0  # a visitor is waiting for the page
REQUEST_TIMEOUT = httpx.Timeout(REQUEST_SECONDS, connect=15.0)

MAX_AT_ONCE = 4
MAX_PER_MINUTE = 15
MAX_REQUESTS = 21
MIN_FREE_REQUESTS = 7
PUBLIC_FREE_REQUESTS = MAX_REQUESTS  # enough for the longest possible trial (criterion 13)
RETRY_WAITS = (5.0, 20.0)  # two retries at most
MAX_WAIT = 60.0
ACCOUNT_ID = re.compile(r'"user_id"\s*:\s*"([^"]+)"')
RETRIED_STATUSES = {408, 429, 500, 502, 503, 504}

# What makes a first model give way to its backup; so does a request without an HTTP answer.
MODEL_FAILURES = RETRIED_STATUSES | {404}

QUOTA_STOP = "stopped: free quota used up"
CAP_STOP = "stopped: cost cap reached"
LIMIT_STOP = "stopped: request limit reached"
COST_STOP = "cost not reported"

Sleep = Callable[[float], Awaitable[None]]
Clock = Callable[[], float]


class RunStopped(Exception):
    """The run must stop: no new request, no retry. `reason` is shown to the human."""

    def __init__(self, reason: str, exit_code: int = 2) -> None:
        super().__init__(reason)
        self.reason = reason
        self.exit_code = exit_code


class RequestFailed(Exception):
    """One attempt got no answer, retries included. Each request was already reported."""


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int | None
    cached_tokens: int | None
    cost: Decimal


@dataclass(frozen=True)
class ChatAnswer:
    text: str
    model: str  # the model that was asked
    answered_model: str | None  # the model named in the reply
    generation_id: str | None
    usage: Usage | None  # None: OpenRouter did not report the cost
    latency_ms: int


class Journal(Protocol):
    """Where one attempt's requests and replies are recorded as they happen."""

    def sent(self, body: Mapping[str, Any]) -> None: ...

    def received(self, text: str) -> None: ...

    def refused(self, model: str, error: str, latency_ms: int) -> None: ...


@dataclass(frozen=True)
class _Reply:
    """What came back from one HTTP request, whatever it was."""

    status: int | None  # None: no usable HTTP answer
    data: Any
    message: str
    headers: Mapping[str, str]

    @property
    def error(self) -> str:
        return self.message if self.status is None else f"HTTP {self.status}: {self.message}"


async def read_free_requests(api_key: str, transport: httpx.AsyncBaseTransport | None,
                             sleep: Sleep, clock: Clock) -> int | None:
    """How many free requests are left today, or None if OpenRouter does not say."""
    async with httpx.AsyncClient(transport=transport, timeout=STATUS_SECONDS) as http:
        client = OpenRouter(http, api_key, sleep, clock, STATUS_SECONDS)
        return _free_requests_left(await client._send("GET", "/key"))


class OpenRouter:
    def __init__(self, http: httpx.AsyncClient, api_key: str, sleep: Sleep, clock: Clock,
                 seconds: float = REQUEST_SECONDS) -> None:
        self._http = http
        self._seconds = seconds
        self._key = api_key
        self._sleep = sleep
        self._clock = clock
        self._slots = asyncio.Semaphore(MAX_AT_ONCE)
        self._gate = asyncio.Lock()
        self._started: list[float] = []
        self.cost_cap = Decimal(0)
        self.cost = Decimal(0)
        self.stopped: RunStopped | None = None
        self.failed_models: list[str] = []  # first models replaced by a backup (Appendix E)
        self._listed: set[str] = set()

    # ---- before the run

    async def preflight(self, config: Config, prompt_chars: Mapping[str, int],
                        argument_tokens: int) -> bool:
        """Check models, prices and quota. Returns whether the free quota could be read.

        `argument_tokens` is the most that the four unwritten arguments can add to a
        judge's prompt (Appendix F).
        """
        self.cost_cap = config.cost_cap
        prices = await self._prices()
        bound = Decimal(0)
        self._listed = set(prices)
        for role, settings in config.roles.items():
            usable = [m for m in (settings.model, settings.backup_model) if m in prices]
            if not usable:
                raise SetupError(
                    f"The model {settings.model} (for {role}) is not in OpenRouter's model list"
                    + (f", and neither is its backup {settings.backup_model}"
                       if settings.backup_model else "")
                )
            if settings.model not in prices:
                self._mark_failed(settings.model)
            prompt_tokens = -(-prompt_chars[role] // 3)
            if role.startswith("judge_"):
                prompt_tokens += argument_tokens
            worst = Decimal(0)
            for model in usable:
                prompt_price, completion_price = prices[model]
                if prompt_price == completion_price == 0:
                    continue
                if config.cost_cap == 0 or min(prompt_price, completion_price) < 0:
                    raise RunStopped(
                        f"stopped: the model {model} (for {role}) is not free, and the "
                        f"cost cap is {config.cost_cap} USD"
                    )
                worst = max(worst, prompt_tokens * prompt_price
                            + settings.max_tokens * completion_price * 3)
            bound += worst
        if bound > config.cost_cap:
            raise RunStopped(
                f"stopped: in the worst case this run could cost more than the cost cap of "
                f"{config.cost_cap} USD"
            )
        reply = await self._send("GET", "/key")
        if reply.status in (401, 402):
            raise self._fatal(reply)
        remaining = _free_requests_left(reply)
        if remaining is not None and remaining < MIN_FREE_REQUESTS:
            raise RunStopped(
                f"stopped: only {remaining} free requests are left today, and a case needs at "
                f"least {MIN_FREE_REQUESTS}. The free quota starts again at 00:00 UTC."
            )
        return remaining is not None

    async def _prices(self) -> dict[str, tuple[Decimal, Decimal]]:
        reply = await self._send("GET", "/models")
        if reply.status in (401, 402):
            raise self._fatal(reply)
        try:
            if reply.status != 200:
                raise ValueError(reply.error)
            return {
                m["id"]: (Decimal(m["pricing"]["prompt"]), Decimal(m["pricing"]["completion"]))
                for m in reply.data["data"]
            }
        except (KeyError, TypeError, ValueError, InvalidOperation) as e:
            raise RunStopped(f"stopped: OpenRouter's model list could not be read ({e})") from e

    # ---- during the run

    async def chat(self, settings: RoleSettings, messages: list[dict[str, str]],
                   journal: Journal) -> ChatAnswer:
        """Send one chat request, with its HTTP retries and its backup model (Appendix E)."""
        waits = iter(RETRY_WAITS)
        for tries_left in reversed(range(len(RETRY_WAITS) + 1)):
            async with self._slots:
                await self._admit()
                model = self._model_for(settings)
                body = _body(model, settings, messages)
                journal.sent(body)
                began = self._clock()
                reply = await self._send("POST", "/chat/completions", body, journal.received)
                latency_ms = max(0, round((self._clock() - began) * 1000))
                if reply.status == 200:
                    return await self._answer(model, reply.data, latency_ms)
            journal.refused(model, reply.error, latency_ms)
            if reply.status == 429 and not await self._is_per_minute_limit():
                self._stop(RunStopped(QUOTA_STOP))
                raise RequestFailed(reply.error)
            if tries_left and model == settings.model and self._has_backup(settings) and (
                reply.status is None or reply.status in MODEL_FAILURES
            ):
                self._mark_failed(model)
                continue
            if reply.status is not None and reply.status not in RETRIED_STATUSES:
                self._stop(self._fatal(reply))
                raise RequestFailed(reply.error)
            if tries_left:
                await self._sleep(self._wait_before_retry(reply, next(waits)))
        self._stop(RunStopped(
            f"stopped: a model did not answer after 3 tries ({reply.error}). Try again later, "
            "or choose another free model in the configuration."
        ))
        raise RequestFailed(reply.error)

    def _has_backup(self, settings: RoleSettings) -> bool:
        return (settings.backup_model in self._listed
                and settings.backup_model != settings.model)

    def _model_for(self, settings: RoleSettings) -> str:
        """The first model, or its backup once the first has failed in this run."""
        backup = settings.backup_model
        if backup and settings.model in self.failed_models and self._has_backup(settings):
            return backup
        return settings.model

    def _mark_failed(self, model: str) -> None:
        if model not in self.failed_models:
            self.failed_models.append(model)

    async def _admit(self) -> None:
        """Wait for a turn, or refuse the request if the run has to stop."""
        async with self._gate:
            self.check_cost()
            if len(self._started) >= MAX_REQUESTS:
                self._stop(RunStopped(LIMIT_STOP))
            self.raise_if_stopped()
            if len(self._started) >= MAX_PER_MINUTE:
                wait = self._started[-MAX_PER_MINUTE] + 60.0 - self._clock()
                if wait > 0:
                    await self._sleep(min(wait, MAX_WAIT))
                    self.raise_if_stopped()
            self._started.append(self._clock())

    def check_cost(self) -> None:
        if self.cost > self.cost_cap:
            self._stop(RunStopped(CAP_STOP))

    def raise_if_stopped(self) -> None:
        if self.stopped is not None:
            raise self.stopped

    def _stop(self, reason: RunStopped) -> None:
        self.stopped = self.stopped or reason  # the first cause is the one to report

    async def _answer(self, model: str, data: Any, latency_ms: int) -> ChatAnswer:
        generation_id = data.get("id")
        usage = _usage_from_chat(data.get("usage"))
        if usage is None and generation_id:
            usage = await self._usage_from_generation(generation_id)
        if usage is None:
            self._stop(RunStopped(COST_STOP))
        else:
            self.cost += usage.cost
        named = data.get("model")
        return ChatAnswer(answer_text(data), model, named if isinstance(named, str) else None,
                          generation_id, usage, latency_ms)

    async def _usage_from_generation(self, generation_id: str) -> Usage | None:
        reply = await self._send("GET", "/generation", params={"id": generation_id})
        try:
            record = reply.data["data"]
            return Usage(
                int(record["tokens_prompt"]), int(record["tokens_completion"]),
                record.get("native_tokens_reasoning"), record.get("native_tokens_cached"),
                _decimal(record["total_cost"]),
            )
        except (KeyError, TypeError, ValueError):
            return None

    async def _is_per_minute_limit(self) -> bool:
        """Tell the two 429s apart by the key status; when in doubt, it is the daily one."""
        return bool(_free_requests_left(await self._send("GET", "/key")))

    def _wait_before_retry(self, reply: _Reply, default: float) -> float:
        wait = default
        try:
            if "retry-after" in reply.headers:
                wait = float(reply.headers["retry-after"])
            elif "x-ratelimit-reset" in reply.headers:
                wait = float(reply.headers["x-ratelimit-reset"]) / 1000 - self._clock()
        except ValueError:
            wait = default  # such as a Retry-After written as a date
        return min(max(wait, 0.0), MAX_WAIT)

    def _fatal(self, reply: _Reply) -> RunStopped:
        if reply.status == 401:
            return RunStopped(
                f"stopped: OpenRouter refused the key ({reply.error}). Check "
                "OPENROUTER_API_KEY in the .env file.", exit_code=3)
        if reply.status == 402:
            return RunStopped(
                f"stopped: OpenRouter asks for credit ({reply.error}). This project uses free "
                "models only; check the model IDs in the configuration.", exit_code=3)
        if reply.status == 404:
            return RunStopped(
                f"stopped: the model is unavailable ({reply.error}). Check the model ID in the "
                "configuration, and the privacy settings of the OpenRouter account, which must "
                "allow free endpoints.")
        return RunStopped(f"stopped: OpenRouter refused the request ({reply.error})")

    # ---- one HTTP request

    async def _send(self, method: str, path: str, body: Mapping[str, Any] | None = None,
                    save: Callable[[str], None] | None = None,
                    params: Mapping[str, str] | None = None) -> _Reply:
        try:
            # httpx limits each read, and OpenRouter sends blank lines while a model works,
            # so only a limit on the whole request ends a stalled one.
            async with asyncio.timeout(self._seconds):
                response = await self._http.request(
                    method, BASE_URL + path, json=body, params=params,
                    headers={"Authorization": f"Bearer {self._key}"},
                )
        except (httpx.TimeoutException, TimeoutError):
            return _Reply(None, None, "timeout: no answer", {})
        except httpx.TransportError:
            return _Reply(None, None, "connection failed", {})
        text = self._redact(response.text)
        if save is not None:
            save(text)
        try:
            data = json.loads(text, parse_float=Decimal)
        except ValueError:
            data = None
        status = response.status_code
        message = response.reason_phrase
        if isinstance(data, dict) and isinstance(error := data.get("error"), dict):
            message = str(error.get("message") or message)
            if status == 200:
                status = _status_code(error.get("code"))
        elif status == 200 and not isinstance(data, dict):
            return _Reply(None, None, "the answer was not JSON", response.headers)
        return _Reply(status, data, message, response.headers)

    def _redact(self, text: str) -> str:
        """The key and the account ID never reach a file, even if a response quotes them."""
        text = text.replace(self._key, "[key removed]")  # pitfall 15
        for account_id in set(ACCOUNT_ID.findall(text)):
            text = text.replace(account_id, "[account removed]")
        return text


def _body(model: str, settings: RoleSettings, messages: list[dict[str, str]]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model, "messages": messages, "temperature": settings.temperature,
        "max_tokens": settings.max_tokens,
    }
    if settings.hidden_reasoning is not None:
        body["reasoning"] = {"enabled": settings.hidden_reasoning}
    return body


def _status_code(code: Any) -> int:
    try:
        return int(code)
    except (TypeError, ValueError):
        return 502  # an error without a code: the provider failed


def _free_requests_left(reply: _Reply) -> int | None:
    try:
        remaining = reply.data["data"]["free_model_daily_requests"]["remaining"]
        return int(remaining) if reply.status == 200 else None
    except (KeyError, TypeError, ValueError):
        return None


def _decimal(value: Any) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValueError("not a number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as e:
        raise ValueError("not a number") from e
    if not number.is_finite():
        raise ValueError("not a number")
    return number


def _usage_from_chat(usage: Any) -> Usage | None:
    try:
        return Usage(
            int(usage["prompt_tokens"]), int(usage["completion_tokens"]),
            (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
            _decimal(usage["cost"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def answer_text(data: Any) -> str:
    """The text of the answer; empty when it is null, missing or only in `reasoning`."""
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""
    return content if isinstance(content, str) else ""
