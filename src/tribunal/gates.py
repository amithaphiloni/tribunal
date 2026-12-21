"""Verification gates G1-G9 (SPEC Appendix J, N.4).

The gates read only the run folder, the repo's prompts and specs, and optionally the
database. They never call a model. Each returns passed or failed with a reason.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar

import yaml

from tribunal import db as dbm
from tribunal.report import JUDGE_TITLES
from tribunal.specs import ADVOCATES, JUDGES, ROLES, kind_of, load_prompt, output_formats
from tribunal.validate import (
    CITATION_RE,
    citation_is_valid,
    count_words,
    numbered_items,
    split_sections,
)

FORBIDDEN = ("majority", "tally", "average", "consensus", "overall", "final verdict",
             "the tribunal finds")
FORBIDDEN_RE = re.compile(
    r"\b(" + "|".join(w.replace(" ", r"\s+") for w in FORBIDDEN) + r")\b", re.I
)
MARK_RE = re.compile(r"<!--\s*agent:([a-z_]+)\s*-->(.*?)<!--\s*/agent:\1\s*-->", re.S)
MIN_PARAGRAPH_WORDS = 20  # J: G4 compares paragraphs of at least 20 words


@dataclass(frozen=True)
class GateResult:
    gate: str
    passed: bool
    detail: str


class _Run:
    """The files of one run folder, read once."""

    def __init__(self, run_dir: Path) -> None:
        self.dir = run_dir
        self.run_json = self._json("run.json")
        self.budget = self._json("budget.json")

    def _json(self, name: str) -> Any:
        path = self.dir / name
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)

    def text(self, name: str) -> str | None:
        path = self.dir / name
        return path.read_text(encoding="utf-8") if path.is_file() else None

    def outputs(self) -> dict[str, str]:
        """J: the final output of each role, raw/<role>.md."""
        out = {}
        for role in ROLES:
            text = self.text(f"raw/{role}.md")
            if text is not None:
                out[role] = text
        return out

    @property
    def status(self) -> str:
        return str((self.run_json or {}).get("status", ""))


def _result(gate: str, problems: list[str], ok: str) -> GateResult:
    if problems:
        return GateResult(gate, False, "; ".join(problems[:5])
                          + (f" (and {len(problems) - 5} more)" if len(problems) > 5 else ""))
    return GateResult(gate, True, ok)


def _sections(text: str) -> list[tuple[str, str]]:
    return [(h, c.strip()) for h, c in split_sections(text.strip())]


# --------------------------------------------------------------------- G1, G2, G3, G8


def g1_verdict(run: _Run) -> GateResult:
    problems = []
    for role, text in run.outputs().items():
        if kind_of(role) != "judge":
            continue
        verdict = dict(_sections(text)).get("Verdict")
        if verdict not in ("JUSTIFIED", "NOT JUSTIFIED"):
            problems.append(f"{role}: the verdict is {verdict!r}")
    return _result("G1", problems, "every verdict is exactly JUSTIFIED or NOT JUSTIFIED")


def g2_sections(run: _Run) -> GateResult:
    problems = []
    roles = (run.run_json or {}).get("roles") or {}
    outputs = run.outputs()
    for role, info in roles.items():
        if info.get("valid") and role not in outputs:
            problems.append(f"{role}: valid in run.json but raw/{role}.md is missing")
    for role, text in outputs.items():
        expected = [s.heading for s in output_formats()[kind_of(role)]]
        found = _sections(text)
        if found and found[0][0] == "":
            problems.append(f"{role}: text before the first heading")
        headings = [h for h, _ in found if h]
        if headings != expected:
            problems.append(f"{role}: headings {headings} instead of {expected}")
            continue
        for heading, content in found:
            if heading and not content:
                problems.append(f"{role}: section '{heading}' is empty")
    return _result("G2", problems, "every output has its 5 sections, in order, non-empty")


def g3_closing(run: _Run) -> GateResult:
    problems = []
    for role, text in run.outputs().items():
        if kind_of(role) != "advocate":
            continue
        closing = dict(_sections(text)).get("Closing", "")
        words = count_words(closing)
        if words > 120:
            problems.append(f"{role}: the closing has {words} words")
    return _result("G3", problems, "every closing has 120 words or fewer")


def g8_citations(run: _Run) -> GateResult:
    problems = []
    for role, text in run.outputs().items():
        heading = "Argument" if kind_of(role) == "advocate" else "Reasons"
        items = numbered_items(dict(_sections(text)).get(heading, ""))
        if not items:
            problems.append(f"{role}: no numbered items under '{heading}'")
        for i, item in enumerate(items, start=1):
            if not any(citation_is_valid(t) for t in CITATION_RE.findall(item)):
                problems.append(f"{role}: item {i} of '{heading}' cites no valid fact or episode")
        bad = sorted({t for t in CITATION_RE.findall(text) if not citation_is_valid(t)})
        if bad:
            problems.append(f"{role}: citations that do not exist: {', '.join(bad)}")
    return _result("G8", problems, "every point and reason cites a valid fact or episode")


# --------------------------------------------------------------------- G4 isolation


def _squash(text: str) -> str:
    return " ".join(text.split())


def _paragraphs(text: str) -> list[str]:
    paras = [_squash(p) for p in re.split(r"\n\s*\n", text)]
    return [p for p in paras if count_words(p) >= MIN_PARAGRAPH_WORDS]


def _request_texts(run: _Run, role: str) -> list[str]:
    texts = []
    for path in sorted((run.dir / "raw").glob(f"{role}.*.request.json")):
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
            parts = [str(m.get("content") or "") for m in body.get("messages", [])]
        except (ValueError, AttributeError):
            parts = [path.read_text(encoding="utf-8")]
        texts.append(_squash("\n".join(parts)))
    return texts


def g4_isolation(run: _Run) -> GateResult:
    problems = []
    outputs = run.outputs()
    for group in (JUDGES, ADVOCATES):
        for role in group:
            requests = _request_texts(run, role)
            for other in group:
                if other == role or other not in outputs:
                    continue
                for para in _paragraphs(outputs[other]):
                    if any(para in req for req in requests):
                        problems.append(f"{role}'s request holds output of {other}")
                        break
    return _result("G4", problems, "no agent received another agent's output of its kind")


# --------------------------------------------------------------------- G5 no-merge


class _Page(HTMLParser):
    VOID: ClassVar[frozenset[str]] = frozenset(
        {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
         "source", "track", "wbr"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.rulings = 0
        self.outside: list[str] = []

    def _open(self, tag: str, attrs: list[tuple[str, str | None]], void: bool) -> None:
        names = {k for k, _ in attrs}
        if "data-ruling" in names:
            self.rulings += 1
        if not void and tag not in self.VOID:
            self.stack.append((tag, "data-agent" in names))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open(tag, attrs, True)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        tags = [t for t, _ in self.stack]
        if "script" in tags or "style" in tags:
            return
        if not any(agent for _, agent in self.stack):
            self.outside.append(data)


def g5_no_merge(run: _Run) -> GateResult:
    problems = []
    expected = 0 if run.status == "aborted" else 3
    md = run.text("protocol.md")
    if md is None:
        problems.append("protocol.md is missing")
    else:
        own = MARK_RE.sub("", md)
        words = sorted({m.group(0).lower() for m in FORBIDDEN_RE.finditer(own)})
        if words:
            problems.append(f"protocol.md says {', '.join(words)} outside agent text")
        headings = [ln.strip() for ln in own.splitlines() if ln.startswith("### Judge ")]
        wanted = [f"### {JUDGE_TITLES[j]}" for j in JUDGES] if expected else []
        if headings != wanted:
            problems.append(f"protocol.md has {len(headings)} ruling blocks, not {expected}")
    html = run.text("protocol.html")
    if html is None:
        problems.append("protocol.html is missing")
    else:
        page = _Page()
        page.feed(html)
        page.close()
        if page.rulings != expected:
            problems.append(f"protocol.html has {page.rulings} ruling elements, not {expected}")
        words = sorted({m.group(0).lower()
                        for m in FORBIDDEN_RE.finditer(" ".join(page.outside))})
        if words:
            problems.append(f"protocol.html says {', '.join(words)} outside agent text")
    return _result("G5", problems,
                   f"{expected} separate ruling blocks; no combined verdict anywhere")


# --------------------------------------------------------------------- G6 budget


def _dec(value: Any) -> Decimal:
    return Decimal(str(value)) if value is not None else Decimal(0)


def g6_budget(run: _Run, db_path: Path | None) -> GateResult:
    problems: list[str] = []
    b = run.budget
    if not isinstance(b, dict):
        return GateResult("G6", False, "budget.json is missing or unreadable")
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    total_cost = Decimal(0)
    for a in b.get("agents", []):
        attempts = a.get("attempts", [])
        for key in ("prompt_tokens", "completion_tokens"):
            if sum(x[key] for x in attempts) != a[key]:
                problems.append(f"{a['role']}: attempts do not add up to its {key}")
        if a["total_tokens"] != a["prompt_tokens"] + a["completion_tokens"]:
            problems.append(f"{a['role']}: total_tokens is not in + out")
        if sum((_dec(x["cost_usd"]) for x in attempts), Decimal(0)) != _dec(a["cost_usd"]):
            problems.append(f"{a['role']}: attempts do not add up to its cost")
        for key in totals:
            totals[key] += a[key]
        total_cost += _dec(a["cost_usd"])
    t = b.get("totals", {})
    for key, value in totals.items():
        if t.get(key) != value:
            problems.append(f"totals.{key} is {t.get(key)}, the agents add up to {value}")
    if _dec(t.get("cost_usd")) != total_cost:
        problems.append(f"totals.cost_usd is {t.get('cost_usd')}, the agents add up to "
                        f"{total_cost}")
    if db_path is not None:
        problems += _compare_database(b, db_path)
    return _result("G6", problems, "attempts, agents and totals add up exactly"
                   + (" and the database agrees" if db_path is not None else ""))


def _compare_database(b: dict[str, Any], db_path: Path) -> list[str]:
    """H.6 and J: budget.json against the calls rows that have a generation_id."""
    if not db_path.is_file():
        return [f"the database {db_path} does not exist"]
    rows = dbm.calls_with_generation(db_path, str(b.get("run_id")))
    by_gen = {r["generation_id"]: r for r in rows}
    attempts = [(a["role"], x) for a in b.get("agents", []) for x in a.get("attempts", [])]
    problems = []
    if len(rows) != len(attempts):
        problems.append(f"the database has {len(rows)} answered calls, budget.json has "
                        f"{len(attempts)} attempts")
    for role, x in attempts:
        row = by_gen.get(x.get("generation_id"))
        if row is None:
            problems.append(f"{role}: attempt {x.get('attempt')} is not in the database")
            continue
        for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens",
                    "attempt"):
            if row[key] != x.get(key):
                problems.append(f"{role}: {key} differs from the database")
        if _dec(row["cost_usd"]) != _dec(x.get("cost_usd")) or bool(row["valid"]) != x["valid"]:
            problems.append(f"{role}: cost or validity differs from the database")
    return problems


# --------------------------------------------------------------------- G7 versions


def _protocol_versions(md: str) -> dict[str, str]:
    out = {}
    for line in md.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0].strip("`") in ROLES:
            out[cells[0].strip("`")] = cells[2]
    return out


def g7_versions(run: _Run, repo_root: Path) -> GateResult:
    problems = []
    rj_roles = (run.run_json or {}).get("roles") or {}
    budget_versions = {a["role"]: a.get("prompt_version")
                       for a in (run.budget or {}).get("agents", [])}
    md_versions = _protocol_versions(run.text("protocol.md") or "")
    for role in ROLES:
        try:
            prompt = load_prompt(repo_root, role)
        except (OSError, ValueError) as exc:
            problems.append(f"{role}: the prompt file cannot be read ({exc})")
            continue
        info = rj_roles.get(role) or {}
        if info.get("prompt_version") != prompt.version:
            problems.append(f"{role}: run.json has version {info.get('prompt_version')}, "
                            f"the prompt file {prompt.version}")
        if info.get("prompt_sha256") != prompt.sha256:
            problems.append(f"{role}: run.json's prompt hash does not match the file")
        if budget_versions.get(role) != prompt.version:
            problems.append(f"{role}: budget.json has version {budget_versions.get(role)}")
        if md_versions.get(role) != prompt.version:
            problems.append(f"{role}: protocol.md has version {md_versions.get(role)}")
    return _result("G7", problems, "versions and hashes match the prompt files")


# --------------------------------------------------------------------- G9 fidelity


def _normal(text: str) -> str:
    return " ".join(re.sub(r"[*>|]", " ", text).split())


def _strings(value: Any, key: str | None = None) -> list[str]:
    if isinstance(value, str):
        return [] if key == "id" else [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() if k != "schema_version" for s in _strings(v, k)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v, key)]
    return []


def g9_fidelity(repo_root: Path) -> GateResult:
    try:
        pack = _normal((repo_root / "docs" / "case_pack.md").read_text(encoding="utf-8"))
        sheet = yaml.safe_load((repo_root / "specs" / "charge_sheet.yaml")
                               .read_text(encoding="utf-8"))
        formats = yaml.safe_load((repo_root / "specs" / "output_formats.yaml")
                                 .read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return GateResult("G9", False, f"cannot read the pack or the specs: {exc}")
    texts = _strings(sheet)
    texts += [s["instruction"] for kind in ("advocate", "judge")
              for s in formats[kind]["sections"]]
    missing = [t for t in texts if _normal(t) not in pack]
    return _result("G9", [f"not verbatim in the pack: {t[:70]!r}" for t in missing],
                   f"{len(texts)} texts appear verbatim in docs/case_pack.md")


# --------------------------------------------------------------------- all gates


def check_run(run_dir: Path, *, repo_root: Path, db_path: Path | None = None) -> list[GateResult]:
    run = _Run(run_dir)
    return [
        g1_verdict(run),
        g2_sections(run),
        g3_closing(run),
        g4_isolation(run),
        g5_no_merge(run),
        g6_budget(run, db_path),
        g7_versions(run, repo_root),
        g8_citations(run),
        g9_fidelity(repo_root),
    ]
