"""A fake OpenRouter and a fake sleep for the tests (SPEC Appendix N.6).

The fake is an httpx.MockTransport, so no library is added and nothing leaves the
machine. It answers the four endpoints the client may call under
https://openrouter.ai/api/v1: GET /models, GET /key, POST /chat/completions and
GET /generation?id=...

* It tells which role is calling from the role prompt, the last `system` message
  (Appendix A, message 3; N.6): the first line of the prompt body, its '# ' title.
* Each role has a queue of scripted replies; when the queue is empty the role gets
  its good answer from tests/fixtures/answers/.
* A test sets model prices and the key status (free_model_daily_requests.remaining).
* Every request is recorded (method, path, query, JSON body, headers, role), so tests
  can count chat calls and check isolation and message order.
* It is safe to call concurrently (the advocates run in parallel), and it measures how
  many chat calls were in flight at once.
* With a fake clock attached, it records when each request arrived (pacing, Appendix F).

FakeClock and FakeSleep stand in for `clock` and `sleep` of N.2: the fake sleep returns
at once, records the delay and moves the fake clock forward by it.
"""

from __future__ import annotations

import asyncio
import json
import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from support import GOOD, KIND, MODEL, REPO_ROOT, ROLES, prompt_title

BASE_URL = "https://openrouter.ai/api/v1"
API_PREFIX = "/api/v1"

_UNSET: Any = object()


# --------------------------------------------------------------------- scripted replies


@dataclass
class Reply:
    """One scripted reply to one chat request."""

    kind: str  # answer | http_error | body_error | timeout | no_cost | content
    text: str | None = None
    status: int = 200
    message: str = "fake error"
    headers: dict[str, str] = field(default_factory=dict)
    cost: Any = 0
    generation_cost: Any = 0
    message_fields: dict[str, Any] | None = None  # for kind == "content"
    then_key: Any = _UNSET  # key status to set once this reply has been served
    cached: bool = True  # False: the usage reports no cached_tokens at all


def answer(text: str, *, cost: Any = 0, cached: bool = True) -> Reply:
    """A 200 response whose message content is `text`, with usage.cost = `cost`.
    With cached=False, OpenRouter does not report cached_tokens (Appendix D)."""
    return Reply("answer", text=text, cost=cost, cached=cached)


def http_error(
    status: int,
    message: str = "fake error",
    *,
    headers: dict[str, str] | None = None,
    then_key: Any = _UNSET,
) -> Reply:
    """An HTTP error with the body {"error": {"code": status, "message": ...}} (N.6)."""
    return Reply("http_error", status=status, message=message, headers=headers or {},
                 then_key=then_key)


def body_error(code: int, message: str = "fake error in a 200 body", *,
               then_key: Any = _UNSET) -> Reply:
    """A 200 response whose body holds an error object (Appendix E)."""
    return Reply("body_error", status=code, message=message, then_key=then_key)


def timeout() -> Reply:
    """The request times out: the fake raises httpx.TimeoutException (N.6)."""
    return Reply("timeout")


def no_cost(text: str, *, generation_cost: Any = 0) -> Reply:
    """A good answer whose usage has no `cost`; /generation reports `generation_cost`."""
    return Reply("no_cost", text=text, generation_cost=generation_cost)


def null_content() -> Reply:
    """content: null (pitfall 5)."""
    return Reply("content", message_fields={"role": "assistant", "content": None})


def empty_content() -> Reply:
    """content: "" (pitfall 5)."""
    return Reply("content", message_fields={"role": "assistant", "content": ""})


def reasoning_only(text: str) -> Reply:
    """The answer only in a 'reasoning' field, content empty (pitfall 5)."""
    return Reply("content", message_fields={"role": "assistant", "content": "",
                                            "reasoning": text})


# --------------------------------------------------------------------- recorded requests


@dataclass
class Recorded:
    index: int
    method: str
    path: str  # relative to /api/v1, e.g. "/chat/completions"
    query: dict[str, str]
    json: Any
    headers: dict[str, str]
    role: str | None = None
    status: int | None = None  # status of the fake's answer (None for a timeout)
    at: float | None = None  # the fake clock's time when the request arrived

    @property
    def messages(self) -> list[dict[str, Any]]:
        assert isinstance(self.json, dict)
        msgs = self.json.get("messages")
        assert isinstance(msgs, list)
        return msgs


def content_text(message: dict[str, Any]) -> str:
    """The text of a chat message; accepts a string or a list of text parts."""
    content = message.get("content")
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) for part in content if isinstance(part, dict)
        )
    return str(content)


def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def usage_for(role: str) -> dict[str, int]:
    """Distinct, made-up token figures per role, so sums are meaningful."""
    i = ROLES.index(role)
    return {
        "prompt_tokens": 2500 + 100 * i,
        "completion_tokens": 600 + 10 * i,
        "reasoning_tokens": 3 + i,
        "cached_tokens": 20 * i,
    }


# --------------------------------------------------------------------- the fake


class FakeOpenRouter:
    def __init__(
        self,
        *,
        models: dict[str, tuple[str, str]] | None = None,
        key_remaining: int | str | None = 50,
        repo_root: Path = REPO_ROOT,
    ) -> None:
        self.titles: dict[str, str] = {prompt_title(r): r for r in ROLES}
        assert len(self.titles) == len(ROLES), "two prompt files share a title"
        self.default_answers: dict[str, str] = dict(GOOD)
        # model id -> (prompt price, completion price), as strings like OpenRouter
        self.models: dict[str, tuple[str, str]] = (
            dict(models) if models is not None else {MODEL: ("0", "0")}
        )
        # int: remaining free requests; None: the field is absent; "error": unreadable
        self.key_status: int | str | None = key_remaining
        self.key_error_status: int | None = None  # e.g. 401: GET /key answers this error
        self.clock: FakeClock | None = None  # when set, each request records its time
        self.generation_fails = False
        self.account_id: str | None = None  # when set, replies hold it as "user_id" (N.6)
        # model asked -> model named in the reply; None: the reply names no model (C.2)
        self.named_models: dict[str, str | None] = {}
        self.yield_steps = 0  # > 0: each chat call yields to the event loop this often
        self.requests: list[Recorded] = []
        self.unidentified: list[Recorded] = []
        self._queues: dict[str, deque[Reply]] = defaultdict(deque)
        self._served: dict[str, int] = defaultdict(int)
        self._generations: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self.in_flight = 0
        self.max_in_flight = 0
        self.in_flight_by_kind: dict[str, int] = defaultdict(int)
        self.max_in_flight_by_kind: dict[str, int] = defaultdict(int)
        self.transport = httpx.MockTransport(self._handle)

    # ---- scripting

    def script(self, role: str, *replies: Reply | str) -> None:
        """Queue replies for a role; a plain string is a good-looking answer with that text."""
        assert role in ROLES, role
        for r in replies:
            self._queues[role].append(answer(r) if isinstance(r, str) else r)

    def set_price(self, model: str, prompt: str, completion: str) -> None:
        self.models[model] = (prompt, completion)

    # ---- queries for the tests

    def chat_requests(self, role: str | None = None) -> list[Recorded]:
        return [
            r for r in self.requests
            if r.path == "/chat/completions" and (role is None or r.role == role)
        ]

    def chat_count(self, role: str | None = None) -> int:
        return len(self.chat_requests(role))

    def requests_to(self, path: str) -> list[Recorded]:
        return [r for r in self.requests if r.path == path]

    def nth_chat(self, role: str, n: int) -> Recorded:
        """The n-th chat request (1-based) made for a role, HTTP retries included."""
        reqs = self.chat_requests(role)
        assert len(reqs) >= n, f"{role} made {len(reqs)} chat requests, wanted #{n}"
        return reqs[n - 1]

    def response_id(self, role: str, n: int) -> str:
        """The id of the fake's response to the n-th chat request of a role."""
        return f"gen-{role}-{n}"

    # ---- the transport handler

    async def _handle(self, request: httpx.Request) -> httpx.Response:
        rec = self._record(request)
        if rec.path == "/chat/completions" and request.method == "POST":
            kind = KIND.get(rec.role or "", "unknown")
            with self._lock:
                self.in_flight += 1
                self.in_flight_by_kind[kind] += 1
                self.max_in_flight = max(self.max_in_flight, self.in_flight)
                self.max_in_flight_by_kind[kind] = max(
                    self.max_in_flight_by_kind[kind], self.in_flight_by_kind[kind]
                )
            try:
                for _ in range(self.yield_steps):
                    await asyncio.sleep(0)
                response = self._chat(rec, request)
            finally:
                with self._lock:
                    self.in_flight -= 1
                    self.in_flight_by_kind[kind] -= 1
        elif rec.path == "/models" and request.method == "GET":
            response = self._models()
        elif rec.path == "/key" and request.method == "GET":
            response = self._key()
        elif rec.path == "/generation" and request.method == "GET":
            response = self._generation(rec.query.get("id", ""))
        else:
            response = _error(404, f"fake OpenRouter: no route {request.method} {rec.path}")
        if self.account_id is not None:
            body = {**json.loads(response.content), "user_id": self.account_id}
            response = httpx.Response(response.status_code, json=body)
        rec.status = response.status_code
        return response

    def _record(self, request: httpx.Request) -> Recorded:
        path = request.url.path
        if path.startswith(API_PREFIX):
            path = path[len(API_PREFIX):]
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                body = request.content.decode("utf-8", "replace")
        role = None
        if path == "/chat/completions" and isinstance(body, dict):
            role = self._identify(body.get("messages"))
        with self._lock:
            rec = Recorded(
                index=len(self.requests),
                method=request.method,
                path=path,
                query={k: v for k, v in request.url.params.items()},
                json=body,
                headers={k.lower(): v for k, v in request.headers.items()},
                role=role,
                at=self.clock() if self.clock is not None else None,
            )
            self.requests.append(rec)
        return rec

    def _identify(self, messages: Any) -> str | None:
        """N.6: the role prompt is the last `system` message; its first line is its title."""
        if not isinstance(messages, list):
            return None
        systems = [m for m in messages if isinstance(m, dict) and m.get("role") == "system"]
        if not systems:
            return None
        return self.titles.get(_first_line(content_text(systems[-1])))

    def _chat(self, rec: Recorded, request: httpx.Request) -> httpx.Response:
        role = rec.role
        if role is None:
            with self._lock:
                self.unidentified.append(rec)
            return _error(400, "fake OpenRouter: could not tell the role from the messages")
        with self._lock:
            self._served[role] += 1
            n = self._served[role]
            queue = self._queues[role]
            reply = queue.popleft() if queue else answer(self.default_answers[role])
            if reply.then_key is not _UNSET:
                self.key_status = reply.then_key
        if reply.kind == "timeout":
            rec.status = None
            raise httpx.TimeoutException("fake timeout", request=request)
        if reply.kind == "http_error":
            return _error(reply.status, reply.message, reply.headers)
        if reply.kind == "body_error":
            return httpx.Response(
                200, json={"error": {"code": reply.status, "message": reply.message}}
            )
        gen_id = self.response_id(role, n)
        u = usage_for(role)
        usage: dict[str, Any] = {
            "prompt_tokens": u["prompt_tokens"],
            "completion_tokens": u["completion_tokens"],
            "total_tokens": u["prompt_tokens"] + u["completion_tokens"],
            "cost": reply.cost,
            "prompt_tokens_details": {"cached_tokens": u["cached_tokens"]},
            "completion_tokens_details": {"reasoning_tokens": u["reasoning_tokens"]},
        }
        if reply.kind == "no_cost":
            del usage["cost"]
        if not reply.cached:
            del usage["prompt_tokens_details"]
        if reply.kind == "content":
            message = dict(reply.message_fields or {})
        else:
            message = {"role": "assistant", "content": reply.text}
        model = rec.json.get("model") if isinstance(rec.json, dict) else None
        with self._lock:
            self._generations[gen_id] = {
                "id": gen_id,
                "model": model,
                "total_cost": reply.generation_cost if reply.kind == "no_cost" else reply.cost,
                "tokens_prompt": u["prompt_tokens"],
                "tokens_completion": u["completion_tokens"],
                "native_tokens_reasoning": u["reasoning_tokens"],
                "native_tokens_cached": u["cached_tokens"] if reply.cached else None,
            }
        body = {
            "id": gen_id,
            "provider": "FakeProvider",
            "model": model,
            "object": "chat.completion",
            "created": 1766325802,
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": usage,
        }
        if model in self.named_models:
            body["model"] = self.named_models[model]
            if body["model"] is None:
                del body["model"]
        return httpx.Response(200, json=body)

    def _models(self) -> httpx.Response:
        data = [
            {
                "id": mid,
                "name": mid,
                "context_length": 131072,
                "pricing": {"prompt": p, "completion": c},
            }
            for mid, (p, c) in self.models.items()
        ]
        return httpx.Response(200, json={"data": data})

    def _key(self) -> httpx.Response:
        if self.key_error_status is not None:
            return _error(self.key_error_status, "fake OpenRouter: key status refused")
        status = self.key_status
        if status == "error":
            return _error(500, "fake OpenRouter: key status unavailable")
        data: dict[str, Any] = {"label": "fake", "usage": 0, "limit": None, "is_free_tier": True}
        if isinstance(status, int):
            data["free_model_daily_requests"] = {
                "used": max(0, 50 - status), "limit": 50, "remaining": status,
            }
        return httpx.Response(200, json={"data": data})

    def _generation(self, gen_id: str) -> httpx.Response:
        if self.generation_fails:
            return _error(404, "fake OpenRouter: generation not found")
        with self._lock:
            record = self._generations.get(gen_id)
        if record is None:
            return _error(404, f"fake OpenRouter: no generation {gen_id}")
        return httpx.Response(200, json={"data": record})


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(
        status, json={"error": {"code": status, "message": message}}, headers=headers or {}
    )


# --------------------------------------------------------------------- clock and sleep


START = 1797861802.0  # 2026-12-21T14:03:22Z, the run_id of the SPEC's examples (C.2)
START_RUN_ID = "2026-12-21T14-03-22Z"


class FakeClock:
    """`clock` of N.2: seconds since the epoch. It only moves when the fake sleep (or a
    test) moves it, so times and run IDs are exact."""

    def __init__(self, start: float = START) -> None:
        self.now = float(start)
        self._lock = threading.Lock()

    def __call__(self) -> float:
        with self._lock:
            return self.now

    def advance(self, seconds: float) -> None:
        with self._lock:
            self.now += float(seconds)


class FakeSleep:
    """`sleep` of N.2: returns at once, records every delay and moves its fake clock
    forward by the delay ("a fake sleep may move a fake clock forward").

    It still yields to the event loop once, like asyncio.sleep(0). If it is called an
    absurd number of times, a wait loop is not advancing; it fails instead of hanging.
    """

    def __init__(self, clock: FakeClock | None = None, limit: int = 2000) -> None:
        self.clock = clock if clock is not None else FakeClock()
        self.delays: list[float] = []
        self._limit = limit
        self._lock = threading.Lock()

    async def __call__(self, seconds: float) -> None:
        with self._lock:
            self.delays.append(float(seconds))
            count = len(self.delays)
        if count > self._limit:
            raise AssertionError(f"sleep was called {count} times: a wait loop never ends")
        if seconds > 0:
            self.clock.advance(seconds)
        await _REAL_SLEEP(0)


_REAL_SLEEP = asyncio.sleep


def is_subsequence(needle: list[float], haystack: list[float]) -> bool:
    it = iter(haystack)
    return all(any(abs(x - y) < 1e-6 for y in it) for x in needle)
