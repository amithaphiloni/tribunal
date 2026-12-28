"""What happened in one run, as data. The files and the protocol are written from it."""

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from tribunal.openrouter import Usage
from tribunal.roles import ARGUMENT_ORDER, ROLES, kind_of
from tribunal.setup import Prompt, RoleSettings

MAX_ATTEMPTS = 3  # answers asked of one agent (SPEC Appendix E)

_DECIMAL = re.compile(r'"@decimal:(-?[0-9.]+)"')


def dump_json(data: Any) -> str:
    """JSON whose Decimals are written as exact numbers, never through a float."""
    text = json.dumps(data, indent=2, ensure_ascii=False, default=_encode_decimal)
    return _DECIMAL.sub(r"\1", text) + "\n"


def _encode_decimal(value: Any) -> str:
    if isinstance(value, Decimal):
        return f"@decimal:{plain_decimal(value)}"
    raise TypeError(f"cannot write {type(value).__name__} as JSON")


def plain_decimal(value: Decimal) -> str:
    """A Decimal without an exponent, and 0 as plain "0"."""
    return f"{value:f}" if value else "0"


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def iso_time(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_id_at(seconds: float) -> str:
    return iso_time(seconds).replace(":", "-")


@dataclass(frozen=True)
class Attempt:
    number: int
    generation_id: str | None
    usage: Usage
    latency_ms: int
    valid: bool
    model: str  # the model that was asked
    answered_model: str | None  # the model named in the reply
    error: str | None
    created_at: str


@dataclass
class RoleRecord:
    role: str
    settings: RoleSettings
    prompt: Prompt
    answers: int = 0
    attempts: list[Attempt] = field(default_factory=list)  # those whose cost is known
    output: str | None = None  # the accepted answer

    @property
    def accepted(self) -> Attempt | None:
        return next((a for a in self.attempts if a.valid), None)

    @property
    def answered_model(self) -> str | None:
        return self.accepted.answered_model if self.accepted else None

    @property
    def answered_by_backup(self) -> bool:
        return self.accepted is not None and self.accepted.model != self.settings.model

    @property
    def shown_model(self) -> str:
        """For the protocol: the model that answered, or the first model if none did (C.1)."""
        if self.accepted is None:
            return self.settings.model
        return self.accepted.answered_model or f"{self.accepted.model} (not named in the reply)"

    def budget(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "kind": kind_of(self.role),
            "model": self.settings.model,
            "answered_model": self.answered_model,
            "prompt_version": self.prompt.version,
            "attempts": [
                {
                    "attempt": a.number,
                    "model": a.model,
                    "answered_model": a.answered_model,
                    "generation_id": a.generation_id,
                    "prompt_tokens": a.usage.prompt_tokens,
                    "completion_tokens": a.usage.completion_tokens,
                    "reasoning_tokens": a.usage.reasoning_tokens,
                    "cached_tokens": a.usage.cached_tokens,
                    "cost_usd": a.usage.cost,
                    "latency_ms": a.latency_ms,
                    "valid": a.valid,
                    "error": a.error,
                    "created_at": a.created_at,
                }
                for a in sorted(self.attempts, key=lambda a: a.number)
            ],
            **_sums([a.usage for a in self.attempts]),
        }


def _sums(usages: list[Usage]) -> dict[str, Any]:
    prompt = sum(u.prompt_tokens for u in usages)
    completion = sum(u.completion_tokens for u in usages)
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": prompt + completion,
        "cost_usd": sum((u.cost for u in usages), Decimal(0)),
    }


@dataclass
class RunRecord:
    run_id: str
    case_id: str
    question: str
    case_file_sha256: str
    modified: bool
    cost_cap: Decimal
    quota_checked: bool
    started_at: str
    roles: dict[str, RoleRecord]
    charge_sheet: dict[str, str]  # defendant, act and question
    failed_models: list[str] = field(default_factory=list)
    outside_budget: list[dict[str, Any]] = field(default_factory=list)  # requests (C.2)
    status: str = "running"
    stop_reason: str | None = None
    finished_at: str | None = None

    def gave_up_on(self, role: str) -> bool:
        """The agent used all its attempts and none was valid."""
        return self.roles[role].output is None and self.roles[role].answers >= MAX_ATTEMPTS

    def run_json(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "run_id": self.run_id,
            "case_id": self.case_id,
            "status": self.status,
            "stop_reason": self.stop_reason,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "case_file_sha256": self.case_file_sha256,
            "modified": self.modified,
            "argument_order": list(ARGUMENT_ORDER),
            "quota_checked": self.quota_checked,
            "roles": {
                role: {
                    "kind": kind_of(role),
                    "model": r.settings.model,
                    "backup_model": r.settings.backup_model,
                    "answered_model": r.answered_model,
                    "answered_by_backup": r.answered_by_backup,
                    "hidden_reasoning": r.settings.hidden_reasoning,
                    "temperature": r.settings.temperature,
                    "max_tokens": r.settings.max_tokens,
                    "prompt_file": r.prompt.file,
                    "prompt_version": r.prompt.version,
                    "prompt_sha256": r.prompt.sha256,
                    "attempts": r.answers,
                    "valid": r.output is not None,
                }
                for role, r in self.roles.items()
            },
            "charge_sheet": self.charge_sheet,
            "failed_models": self.failed_models,
            "requests_outside_budget": self.outside_budget,
        }

    def budget_json(self) -> dict[str, Any]:
        records = [self.roles[role] for role in ROLES]
        return {
            "schema_version": 1,
            "run_id": self.run_id,
            "status": self.status,
            "currency": "USD",
            "source": "openrouter",
            "cost_cap_usd": self.cost_cap,
            "agents": [r.budget() for r in records],
            "totals": _sums([a.usage for r in records for a in r.attempts]),
        }
