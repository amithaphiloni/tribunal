"""The files every run writes: run.json (C.2), budget.json (D), protocol.md (C.1) and
protocol.html (Appendix I, N.5).

The protocol is laid out by code, never by a model (FRAMING assumption A1). The three
rulings stay three: there is no combined verdict, count or total of verdicts anywhere.
Agent text sits between marks, so gate G5 can tell quoted text from the protocol's own.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup

from tribunal.specs import ARGUMENT_ORDER, JUDGE_LETTER, JUDGES, ROLES
from tribunal.validate import split_sections

if TYPE_CHECKING:
    from tribunal.core import RoleRecord

CLOSING_NOTE = "The three rulings are independent and are not combined into one answer."
NO_VALID_RULING = "No valid ruling (failed after 3 attempts)"
NO_VALID_ARGUMENT = "No valid argument (failed after 3 attempts)"
JUDGE_TITLES = {
    "judge_a": "Judge A — Duty and Right",
    "judge_b": "Judge B — Harm and Liberty",
    "judge_c": "Judge C — Power and Responsibility",
}
BENCH_ROWS = (("Verdict", "Verdict"), ("Main principle", "Main principle"), ("Doubt", "Doubt"))
TEMPLATES = Path(__file__).resolve().parent / "templates"


# --------------------------------------------------------------------- JSON with exact decimals

_DEC = "__decimal__"


def _encode(value: Any) -> Any:
    if isinstance(value, Decimal):
        return f"{_DEC}{value}{_DEC}"
    raise TypeError(f"cannot write {type(value).__name__} as JSON")


def dumps_exact(data: Any) -> str:
    """JSON where Decimals are written as exact JSON numbers (Appendix D)."""
    text = json.dumps(data, indent=2, ensure_ascii=False, default=_encode)
    return re.sub(rf'"{_DEC}([^"]*?){_DEC}"', r"\1", text) + "\n"


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


# --------------------------------------------------------------------- run.json and budget.json


def write_run_json(
    run_dir: Path, meta: Mapping[str, Any], records: Mapping[str, RoleRecord]
) -> None:
    data = {
        "schema_version": 1,
        "run_id": meta["run_id"],
        "case_id": meta["case_id"],
        "status": meta["status"],
        "stop_reason": meta["stop_reason"],
        "started_at": meta["started_at"],
        "finished_at": meta["finished_at"],
        "case_file_sha256": meta["case_file_sha256"],
        "modified": meta["modified"],
        "argument_order": list(ARGUMENT_ORDER),
        "quota_checked": meta["quota_checked"],
        "roles": {
            role: {
                "kind": r.kind,
                "model": r.model,
                "temperature": r.temperature,
                "max_tokens": r.max_tokens,
                "prompt_file": r.prompt.rel_path,
                "prompt_version": r.prompt.version,
                "prompt_sha256": r.prompt.sha256,
                "attempts": len(r.attempts),
                "valid": r.valid,
            }
            for role, r in ((role, records[role]) for role in ROLES)
        },
    }
    _write(run_dir / "run.json", dumps_exact(data))


def budget_data(meta: Mapping[str, Any], records: Mapping[str, RoleRecord]) -> dict[str, Any]:
    agents = []
    total_in = total_out = 0
    total_cost = Decimal(0)
    for role in ROLES:
        r = records[role]
        prompt = sum(a.prompt_tokens for a in r.attempts)
        completion = sum(a.completion_tokens for a in r.attempts)
        cost = sum((a.cost_usd for a in r.attempts), Decimal(0))
        agents.append({
            "role": role, "kind": r.kind, "model": r.model,
            "prompt_version": r.prompt.version,
            "attempts": [
                {"attempt": a.attempt, "generation_id": a.generation_id,
                 "prompt_tokens": a.prompt_tokens, "completion_tokens": a.completion_tokens,
                 "reasoning_tokens": a.reasoning_tokens, "cached_tokens": a.cached_tokens,
                 "cost_usd": a.cost_usd, "latency_ms": a.latency_ms, "valid": a.valid}
                for a in r.attempts
            ],
            "prompt_tokens": prompt, "completion_tokens": completion,
            "total_tokens": prompt + completion, "cost_usd": cost,
        })
        total_in += prompt
        total_out += completion
        total_cost += cost
    return {
        "schema_version": 1, "run_id": meta["run_id"], "status": meta["status"],
        "currency": "USD", "source": "openrouter", "cost_cap_usd": meta["cost_cap_usd"],
        "agents": agents,
        "totals": {"prompt_tokens": total_in, "completion_tokens": total_out,
                   "total_tokens": total_in + total_out, "cost_usd": total_cost},
    }


def write_budget(run_dir: Path, meta: Mapping[str, Any], records: Mapping[str, RoleRecord]) -> None:
    _write(run_dir / "budget.json", dumps_exact(budget_data(meta, records)))


# --------------------------------------------------------------------- protocol.md


def _mark(role: str, text: str) -> str:
    return f"<!-- agent:{role} -->{text}<!-- /agent:{role} -->"


def _block(role: str, text: str) -> str:
    return f"<!-- agent:{role} -->\n{text.strip()}\n<!-- /agent:{role} -->"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def sections_of(text: str) -> dict[str, str]:
    return {h: c.strip() for h, c in split_sections(text.strip()) if h}


def _sat(meta: Mapping[str, Any], records: Mapping[str, RoleRecord]) -> bool:
    """The judges sat: every advocate gave a valid argument and the run was not aborted."""
    return meta["status"] != "aborted" and all(records[a].valid for a in ARGUMENT_ORDER)


def _no_ruling_text(meta: Mapping[str, Any], records: Mapping[str, RoleRecord]) -> str:
    if _sat(meta, records):
        return NO_VALID_RULING
    failed = [records[a].prompt.name for a in ARGUMENT_ORDER if not records[a].valid]
    return ("No ruling: the judges did not sit, because no valid argument came from "
            + ", ".join(failed) + " after 3 attempts")


def protocol_md(meta: Mapping[str, Any], records: Mapping[str, RoleRecord],
                budget: Mapping[str, Any]) -> str:
    out: list[str] = [f"# Tribunal protocol: case {meta['case_id']}", ""]
    out += [
        f"- **Question:** {meta['question']}",
        f"- **Run:** {meta['run_id']}",
        f"- **Status:** {meta['status']}",
    ]
    if meta["stop_reason"]:
        out.append(f"- **Stop reason:** {meta['stop_reason']}")
    if meta["modified"]:
        out.append("- **Charge sheet:** modified from the official one")
    out += ["", "| Role | Model | Prompt version |", "|---|---|---|"]
    out += [f"| `{r}` | `{records[r].model}` | {records[r].prompt.version} |" for r in ROLES]

    if meta["status"] != "aborted":
        out += ["", "## The Bench", "", "| | A | B | C |", "|---|---|---|---|"]
        no_ruling = "No valid ruling" if _sat(meta, records) else "No ruling"
        for label, heading in BENCH_ROWS:
            cells = []
            for judge in JUDGES:
                r = records[judge]
                if r.output is None:
                    cells.append(no_ruling if label == "Verdict" else "—")
                else:
                    cells.append(_mark(judge, _cell(sections_of(r.output)[heading])))
            out.append(f"| **{label}** | " + " | ".join(cells) + " |")
        out += ["", "## Rulings"]
        for judge in JUDGES:
            r = records[judge]
            out += ["", f"### {JUDGE_TITLES[judge]}", ""]
            out.append(_block(judge, r.output) if r.output else _no_ruling_text(meta, records))

    out += ["", "## The Arguments Heard"]
    for adv in ARGUMENT_ORDER:
        r = records[adv]
        if r.output is None and meta["status"] == "aborted":
            continue
        out += ["", f"### {r.prompt.name} ({r.prompt.side})", ""]
        out.append(_block(adv, r.output) if r.output else NO_VALID_ARGUMENT)

    t = budget["totals"]
    out += [
        "", "## Budget", "",
        "| Tokens in | Tokens out | Total tokens | Cost (USD) |", "|---|---|---|---|",
        f"| {t['prompt_tokens']} | {t['completion_tokens']} | {t['total_tokens']} "
        f"| {t['cost_usd']} |",
        "",
        "Per agent and per attempt, from OpenRouter's own figures: `budget.json`.",
        "", "---", "", f"*{CLOSING_NOTE}*", "",
    ]
    return "\n".join(out)


# --------------------------------------------------------------------- protocol.html


@cache
def _markdown() -> MarkdownIt:
    # Raw HTML disabled: agent text is escaped, never run (pitfall 12).
    return MarkdownIt("commonmark", {"html": False})


def render_agent_markdown(text: str) -> Markup:
    return Markup(_markdown().render(text))  # noqa: S704 (html=False escapes agent text)


@cache
def environment() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["agent_md"] = render_agent_markdown
    return env


def page_context(meta: Mapping[str, Any], records: Mapping[str, RoleRecord],
                 budget: Mapping[str, Any]) -> dict[str, Any]:
    """What the protocol page and the website's case page show (H.2)."""
    sat = _sat(meta, records)
    judges = []
    for judge in JUDGES:
        r = records[judge]
        judges.append({
            "role": judge, "letter": JUDGE_LETTER[judge], "title": JUDGE_TITLES[judge],
            "short": JUDGE_TITLES[judge].split(" — ")[1],
            "output": r.output, "sections": sections_of(r.output) if r.output else None,
            "no_ruling": _no_ruling_text(meta, records),
        })
    advocates = []
    for adv in ARGUMENT_ORDER:
        r = records[adv]
        advocates.append({"role": adv, "name": r.prompt.name, "side": r.prompt.side,
                          "output": r.output})
    return {
        "meta": meta, "judges": judges, "advocates": advocates, "sat": sat,
        "roles": [{"role": role, "model": records[role].model,
                   "version": records[role].prompt.version} for role in ROLES],
        "budget": budget, "closing_note": CLOSING_NOTE, "no_valid_argument": NO_VALID_ARGUMENT,
    }


def protocol_html(meta: Mapping[str, Any], records: Mapping[str, RoleRecord],
                  budget: Mapping[str, Any]) -> str:
    css = (TEMPLATES / "tribunal.css").read_text(encoding="utf-8")
    return environment().get_template("protocol.html").render(
        css=Markup(css), **page_context(meta, records, budget)  # noqa: S704 (our own file)
    )


def write_protocols(run_dir: Path, meta: Mapping[str, Any],
                    records: Mapping[str, RoleRecord]) -> None:
    budget = budget_data(meta, records)
    _write(run_dir / "protocol.md", protocol_md(meta, records, budget))
    _write(run_dir / "protocol.html", protocol_html(meta, records, budget))
