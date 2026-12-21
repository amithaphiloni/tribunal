"""The one OpenRouter client (SPEC Part 3, Appendices D, E, F, N.6).

It makes single requests and reports what happened; the decisions (retry, repair,
stop) are taken by the run. The key travels only in the Authorization header, and
the saved evidence is only the JSON body and the response text (pitfall 15).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import httpx

BASE_URL = "https://openrouter.ai/api/v1"
TIMEOUT_S = 180.0


def parse_json(text: str) -> Any:
    """JSON with exact decimals (Appendix D)."""
    return json.loads(text, parse_float=Decimal)


@dataclass
class ChatOutcome:
    """The result of one chat request."""

    status: int | None  # HTTP status, or the code of an error body; None for a timeout
    body: Any = None  # the parsed JSON body (None if not JSON or a timeout)
    text: str = ""  # the response text as received (saved as evidence)
    error: str | None = None  # for a failure: "HTTP <status>: <message>" or "timeout: ..."
    headers: dict[str, str] = field(default_factory=dict)
    latency_ms: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True)
class KeyStatus:
    status: int | None  # HTTP status of GET /key (None: could not be reached)
    remaining: int | None  # free_model_daily_requests.remaining, None if absent or unreadable


class OpenRouter:
    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None) -> None:
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            transport=transport,
            timeout=TIMEOUT_S,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def models(self) -> tuple[int, dict[str, tuple[Decimal, Decimal]]]:
        """GET /models: the HTTP status and {model id: (prompt price, completion price)}."""
        try:
            r = await self._client.get("/models")
        except httpx.HTTPError:
            return 0, {}
        if r.status_code != 200:
            return r.status_code, {}
        prices: dict[str, tuple[Decimal, Decimal]] = {}
        for m in parse_json(r.text).get("data") or []:
            pricing = m.get("pricing") or {}
            try:
                prices[str(m["id"])] = (
                    Decimal(str(pricing.get("prompt", "0"))),
                    Decimal(str(pricing.get("completion", "0"))),
                )
            except (KeyError, ArithmeticError, ValueError):
                continue
        return 200, prices

    async def key_status(self) -> KeyStatus:
        """GET /key: the free requests left today (Appendix F)."""
        try:
            r = await self._client.get("/key")
        except httpx.HTTPError:
            return KeyStatus(None, None)
        if r.status_code != 200:
            return KeyStatus(r.status_code, None)
        try:
            data = parse_json(r.text).get("data") or {}
            remaining = (data.get("free_model_daily_requests") or {}).get("remaining")
        except (ValueError, AttributeError):
            return KeyStatus(200, None)
        if isinstance(remaining, bool) or not isinstance(remaining, int):
            return KeyStatus(200, None)
        return KeyStatus(200, remaining)

    async def generation_cost(self, generation_id: str) -> Decimal | None:
        """GET /generation?id=: the fallback for a missing usage.cost (Appendix D)."""
        try:
            r = await self._client.get("/generation", params={"id": generation_id})
        except httpx.HTTPError:
            return None
        if r.status_code != 200:
            return None
        try:
            cost = (parse_json(r.text).get("data") or {}).get("total_cost")
        except (ValueError, AttributeError):
            return None
        if cost is None or isinstance(cost, bool):
            return None
        return Decimal(str(cost))

    async def chat(self, body: dict[str, Any]) -> ChatOutcome:
        """POST /chat/completions once. A 200 whose body holds an error is reported as
        that error's code (Appendix E)."""
        start = time.monotonic()
        try:
            r = await self._client.post("/chat/completions", json=body)
        except httpx.TimeoutException as exc:
            return ChatOutcome(None, error=f"timeout: {exc or 'no answer in time'}",
                               text=json.dumps({"error": f"timeout: {exc}"}),
                               latency_ms=_ms(start))
        except httpx.HTTPError as exc:
            return ChatOutcome(None, error=f"timeout: connection failed: {exc}",
                               text=json.dumps({"error": f"connection failed: {exc}"}),
                               latency_ms=_ms(start))
        latency = _ms(start)
        headers = {k.lower(): v for k, v in r.headers.items()}
        try:
            parsed = parse_json(r.text)
        except ValueError:
            parsed = None
        err = parsed.get("error") if isinstance(parsed, dict) else None
        if r.status_code != 200 or err is not None:
            code = r.status_code
            message = r.text[:300]
            if isinstance(err, dict):
                if r.status_code == 200 and isinstance(err.get("code"), int):
                    code = int(err["code"])
                message = str(err.get("message", message))
            elif r.status_code == 200:
                code = 502  # a 200 without a usable body: treated as a bad gateway answer
            return ChatOutcome(code, body=parsed, text=r.text, headers=headers,
                               error=f"HTTP {code}: {message}", latency_ms=latency)
        if not isinstance(parsed, dict):
            return ChatOutcome(502, text=r.text, headers=headers, latency_ms=latency,
                               error="HTTP 502: the response was not JSON")
        return ChatOutcome(200, body=parsed, text=r.text, headers=headers, latency_ms=latency)


def _ms(start: float) -> int:
    return max(0, int((time.monotonic() - start) * 1000))
