"""Reading and checking everything a run needs before it may start (SPEC Appendices A, G, M).

Every problem found here is a SetupError: nothing has been sent and nothing written yet.
"""

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from tribunal.casefile import render_case_file
from tribunal.errors import SetupError
from tribunal.roles import ROLES, Kind, prompt_file, released_file
from tribunal.validate import HEADINGS

REQUIRED_CASE_FIELDS = {
    "defendant": "the defendant",
    "what_happened": "the act (what_happened)",
    "question": "the question",
}
FRONT_MATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n(.*)\Z", re.DOTALL)
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
CHANGELOG = re.compile(r"^## Changelog[ \t]*$", re.MULTILINE)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RoleOverride(_Strict):
    model: str | None = None
    backup_model: str | None = None
    hidden_reasoning: bool | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, gt=0)


class Defaults(_Strict):
    model: str | None = None
    backup_model: str | None = None
    hidden_reasoning: bool | None = None
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=1500, gt=0)


class ConfigFile(_Strict):
    schema_version: int
    cost_cap_usd: Decimal = Field(default=Decimal(0), ge=0)
    defaults: Defaults
    roles: dict[str, RoleOverride] = Field(default_factory=dict)


@dataclass(frozen=True)
class RoleSettings:
    model: str
    backup_model: str | None
    hidden_reasoning: bool | None  # None: nothing is sent about it
    temperature: float
    max_tokens: int


@dataclass(frozen=True)
class Config:
    cost_cap: Decimal
    roles: dict[str, RoleSettings]


@dataclass(frozen=True)
class Prompt:
    role: str
    name: str
    side: str | None
    version: str
    body: str
    file: str
    sha256: str


def read_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        raise SetupError(f"Cannot read {path}: {e}") from e
    except yaml.YAMLError as e:
        raise SetupError(f"{path} is not valid YAML: {e}") from e


def load_config(path: Path) -> Config:
    data = read_yaml(path)
    try:
        parsed = ConfigFile.model_validate(data)
    except ValidationError as e:
        problems = "; ".join(
            f"{'.'.join(map(str, err['loc'])) or 'file'}: {err['msg']}" for err in e.errors()
        )
        raise SetupError(f"{path} is not a valid configuration: {problems}") from e
    if unknown := sorted(set(parsed.roles) - set(ROLES)):
        raise SetupError(f"{path} names unknown roles: {', '.join(unknown)}")
    roles = {}
    for role in ROLES:
        own = parsed.roles.get(role) or RoleOverride()
        model = own.model or parsed.defaults.model
        if not model:
            raise SetupError(
                f"No model is set for {role}. Put a free OpenRouter model ID in {path}, "
                "under defaults: model."
            )
        roles[role] = RoleSettings(
            model=model,
            backup_model=own.backup_model or parsed.defaults.backup_model,
            hidden_reasoning=_first(own.hidden_reasoning, parsed.defaults.hidden_reasoning),
            temperature=_first(own.temperature, parsed.defaults.temperature),
            max_tokens=_first(own.max_tokens, parsed.defaults.max_tokens),
        )
    return Config(parsed.cost_cap_usd, roles)


def _first[T](own: T | None, default: T) -> T:
    return default if own is None else own


def split_prompt(text: str) -> tuple[dict[str, Any], str]:
    """The front matter and the body of a prompt file; the changelog is dropped (Appendix M)."""
    match = FRONT_MATTER.match(text.replace("\r\n", "\n"))
    if match is None:
        raise ValueError("it has no front matter between two --- lines")
    front = yaml.safe_load(match.group(1))
    if not isinstance(front, dict):
        raise ValueError("its front matter is not a list of fields")
    pieces = CHANGELOG.split(match.group(2), maxsplit=1)
    if len(pieces) != 2:
        raise ValueError("it has no '## Changelog' line")
    return front, pieces[0].strip()


def load_prompt(repo_root: Path, role: str) -> Prompt:
    """The role's current prompt: the only one that is ever sent to a model."""
    return _read_prompt(repo_root, role, prompt_file(role))


def load_released_prompt(repo_root: Path, role: str, version: str) -> Prompt:
    """The kept copy of a released version, to check a run against (Appendix M, G7)."""
    if not VERSION.fullmatch(version):
        raise SetupError(f"{version!r} is not a version of a prompt")
    prompt = _read_prompt(repo_root, role, released_file(role, version))
    if prompt.version != version:
        raise SetupError(f"The kept copy {prompt.file} says that it is version {prompt.version}")
    return prompt


def _read_prompt(repo_root: Path, role: str, file: str) -> Prompt:
    try:
        data = (repo_root / file).read_bytes()
        front, body = split_prompt(data.decode("utf-8"))
        if front["id"] != role:
            raise ValueError(f"its id is {front['id']!r}, not {role!r}")
        return Prompt(
            role=role,
            name=str(front["name"]),
            side=front.get("side"),
            version=str(front["version"]),
            body=body,
            file=file,
            sha256=hashlib.sha256(data).hexdigest(),
        )
    except KeyError as e:
        raise SetupError(f"The prompt file {file} has no {e} in its front matter") from e
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise SetupError(f"The prompt file {file} cannot be used: {e}") from e


def check_case(charge_sheet: Mapping[str, Any]) -> str:
    """Check the charge sheet and return its case file."""
    case = charge_sheet.get("case") if isinstance(charge_sheet, Mapping) else None
    if not isinstance(case, Mapping):
        raise SetupError("The charge sheet has no case")
    for key, label in REQUIRED_CASE_FIELDS.items():
        if not isinstance(case.get(key), str) or not case[key].strip():
            raise SetupError(f"The charge sheet is missing {label}")
    try:
        return render_case_file(charge_sheet)
    except (KeyError, TypeError, AttributeError) as e:
        raise SetupError(f"The charge sheet is incomplete: {type(e).__name__} {e}") from e


def is_modified(sheet: Any, official: Any) -> bool:
    """Whether the defendant, the act or the question differs from the official sheet (H.4.1)."""
    try:
        return any(
            sheet["case"][key].strip() != official["case"][key].strip()
            for key in ("defendant", "what_happened", "question")
        )
    except (KeyError, TypeError, AttributeError):
        return True  # run_case says what is missing


def load_tasks(repo_root: Path) -> dict[Kind, str]:
    """Message 4 for each kind of agent, built from specs/output_formats.yaml (A.1)."""
    path = repo_root / "specs" / "output_formats.yaml"
    formats = read_yaml(path)
    tasks: dict[Kind, str] = {}
    try:
        for kind, headings in HEADINGS.items():
            sections = formats[kind]["sections"]
            if tuple(s["heading"] for s in sections) != headings:
                raise SetupError(f"{path}: the {kind} headings differ from the ones checked")
            form = "\n".join(f"## {s['heading']}\n<{s['instruction']}>" for s in sections)
            tasks[kind] = (
                "Now give your answer to the case. Answer in exactly this form: these five "
                "headings, in this order, with your own text in place of each <...>. Start with "
                "the first heading, and put no code block around your answer.\n\n" + form
            )
    except (KeyError, TypeError) as e:
        raise SetupError(f"{path} does not have the expected shape: {e}") from e
    return tasks


def load_prompts(repo_root: Path) -> dict[str, Prompt]:
    return {role: load_prompt(repo_root, role) for role in ROLES}
