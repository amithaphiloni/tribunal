"""Reading the machine-readable pack files (specs/*.yaml) and the prompt files.

The output formats are read from specs/output_formats.yaml, so the checker, the
prompts and the gates share one source of truth (SPEC Appendix B).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml

Kind = Literal["advocate", "judge"]

# The repo root when the package runs from the source tree (uv installs it editable).
DEFAULT_ROOT = Path(__file__).resolve().parents[2]

# SPEC Appendix A: the roles, in this order everywhere.
ROLES: tuple[str, ...] = (
    "jon", "tyrion", "daenerys", "grey_worm", "judge_a", "judge_b", "judge_c",
)
ADVOCATES: tuple[str, ...] = ROLES[:4]
JUDGES: tuple[str, ...] = ROLES[4:]
ARGUMENT_ORDER: tuple[str, ...] = ("jon", "daenerys", "tyrion", "grey_worm")
JUDGE_LETTER = {"judge_a": "A", "judge_b": "B", "judge_c": "C"}


def kind_of(role: str) -> Kind:
    return "advocate" if role in ADVOCATES else "judge"


def read_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a YAML mapping")
    return data


@dataclass(frozen=True)
class Section:
    key: str
    heading: str
    instruction: str
    rules: dict[str, Any]


@cache
def output_formats(root: Path = DEFAULT_ROOT) -> dict[str, tuple[Section, ...]]:
    data = read_yaml(root / "specs" / "output_formats.yaml")
    out: dict[str, tuple[Section, ...]] = {}
    for kind in ("advocate", "judge"):
        out[kind] = tuple(
            Section(s["key"], s["heading"], s["instruction"], dict(s.get("rules") or {}))
            for s in data[kind]["sections"]
        )
    return out


@dataclass(frozen=True)
class Prompt:
    role: str
    kind: Kind
    name: str
    side: str | None
    version: str
    body: str
    rel_path: str
    sha256: str


_FRONT_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", re.S)
_CHANGELOG_RE = re.compile(r"^## Changelog[ \t]*$", re.M)


def prompt_rel_path(role: str) -> str:
    folder = "advocates" if kind_of(role) == "advocate" else "judges"
    return f"prompts/{folder}/{role}.md"


def load_prompt(root: Path, role: str) -> Prompt:
    """SPEC Appendix M: only the body is sent; runs record the version and file hash."""
    rel = prompt_rel_path(role)
    raw = (root / rel).read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n")
    m = _FRONT_RE.match(text)
    if not m:
        raise ValueError(f"{rel}: no front matter")
    front = yaml.safe_load(m.group(1))
    if not isinstance(front, dict):
        raise ValueError(f"{rel}: front matter is not a mapping")
    rest = text[m.end():]
    c = _CHANGELOG_RE.search(rest)
    if not c:
        raise ValueError(f"{rel}: no '## Changelog' line")
    return Prompt(
        role=role,
        kind=kind_of(role),
        name=str(front["name"]),
        side=front.get("side"),
        version=str(front["version"]),
        body=rest[: c.start()].strip() + "\n",
        rel_path=rel,
        sha256=hashlib.sha256(raw).hexdigest(),
    )
