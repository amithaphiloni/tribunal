"""The model configuration, config/tribunal.yaml (SPEC Appendix G).

Model IDs live only in the configuration, never in the code. Every problem found here
is a setup error (Appendix E): the run stops before any request.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from tribunal.errors import SetupError
from tribunal.specs import ROLES


@dataclass(frozen=True)
class RoleSettings:
    model: str
    temperature: float
    max_tokens: int


@dataclass(frozen=True)
class Config:
    cost_cap_usd: Decimal
    roles: dict[str, RoleSettings]


def _decimal(value: Any, what: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise SetupError(f"config: {what} is not a number: {value!r}") from exc


def load_config(path: Path) -> Config:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SetupError(f"config: {path} does not exist") from exc
    except yaml.YAMLError as exc:
        raise SetupError(f"config: {path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SetupError(f"config: {path} is not a mapping")
    if data.get("schema_version") != 1:
        raise SetupError("config: schema_version must be 1")

    cap = _decimal(data.get("cost_cap_usd", 0), "cost_cap_usd")
    if cap < 0:
        raise SetupError("config: cost_cap_usd cannot be negative")

    defaults = data.get("defaults")
    if not isinstance(defaults, dict):
        raise SetupError("config: 'defaults' must be a mapping")
    overrides = data.get("roles") or {}
    if not isinstance(overrides, dict):
        raise SetupError("config: 'roles' must be a mapping")
    unknown = sorted(set(overrides) - set(ROLES))
    if unknown:
        raise SetupError(f"config: unknown role(s): {', '.join(unknown)}")

    roles: dict[str, RoleSettings] = {}
    for role in ROLES:
        own = overrides.get(role) or {}
        if not isinstance(own, dict):
            raise SetupError(f"config: roles.{role} must be a mapping")
        merged = {**defaults, **own}
        model = merged.get("model")
        if not isinstance(model, str) or not model.strip():
            raise SetupError(
                f"config: no model is set for {role}. Put a free OpenRouter model ID in "
                "defaults.model of config/tribunal.yaml."
            )
        try:
            temperature = float(merged.get("temperature", 0.7))
            max_tokens = int(merged.get("max_tokens", 1500))
        except (TypeError, ValueError) as exc:
            raise SetupError(f"config: bad temperature or max_tokens for {role}") from exc
        if max_tokens <= 0:
            raise SetupError(f"config: max_tokens for {role} must be above 0")
        roles[role] = RoleSettings(model.strip(), temperature, max_tokens)
    return Config(cost_cap_usd=cap, roles=roles)
