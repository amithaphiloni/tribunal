"""The protocol: three rulings side by side, never merged (SPEC Appendices C.1, I and N.5).

This is plain code, not a model (FRAMING A1). It quotes the agents between marks and
adds only fixed words of its own.
"""

from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined
from markdown_it import MarkdownIt
from markupsafe import Markup

from tribunal.casefile import one_line
from tribunal.record import RunRecord, plain_decimal
from tribunal.roles import ADVOCATES, ARGUMENT_ORDER, JUDGE_LETTERS, JUDGE_TITLES, JUDGES, ROLES
from tribunal.validate import parse_answer

CLOSING_NOTE = "The three rulings are independent and are not combined into one answer."
FAILED_RULING = "No valid ruling (failed after 3 attempts)"
UNHEARD_RULING = "No valid ruling (not heard: an advocate gave no valid argument)"
INTERRUPTED_RULING = "No valid ruling (the run was interrupted)"
BENCH_ROWS = ("Verdict", "Main principle", "Doubt")

# Agent text may format itself, but it may not bring HTML, links or images (pitfall 12).
_markdown = MarkdownIt("commonmark", {"html": False}).disable(["link", "image", "autolink"])
pages = Environment(
    loader=PackageLoader("tribunal"), autoescape=True, undefined=StrictUndefined,
    trim_blocks=True, lstrip_blocks=True,
)


def quote(role: str, text: str, *, inline: bool = False) -> str:
    """Agent text between its marks; everything outside marks is the Tribunal's own."""
    gap = "" if inline else "\n"
    return f"<!-- agent:{role} -->{gap}{text}{gap}<!-- /agent:{role} -->"


def missing_ruling(record: RunRecord, judge: str) -> str:
    """Why this judge has no ruling. A judge is never blamed for a failure elsewhere."""
    if record.gave_up_on(judge):
        return FAILED_RULING
    if any(record.gave_up_on(role) for role in ADVOCATES):
        return UNHEARD_RULING
    return INTERRUPTED_RULING


def backup_note(record: RunRecord) -> str:
    """Which roles a backup model answered for; empty if none (C.1)."""
    roles = [role for role in ROLES if record.roles[role].answered_by_backup]
    if not roles:
        return ""
    return (f"The first model failed, so its backup answered for: {', '.join(roles)}. "
            "The reasons are in `run.json`.")


def render_markdown(record: RunRecord) -> str:
    parts = [
        f"# Protocol of case {record.case_id}",
        f"**Question:** {one_line(record.question)}",
        "\n".join([
            f"- **Run:** {record.run_id}",
            f"- **Status:** {record.status}",
            *([f"- **Stop reason:** {record.stop_reason}"] if record.stop_reason else []),
            f"- **Charge sheet:** {'modified' if record.modified else 'official'}",
        ]),
        "\n".join([
            "| Role | Model | Prompt version |",
            "|---|---|---|",
            *(f"| {role} | {record.roles[role].shown_model} "
              f"| {record.roles[role].prompt.version} |" for role in ROLES),
        ]),
        *([note] if (note := backup_note(record)) else []),
    ]
    if record.status != "aborted":
        parts += ["## The Bench", _bench_table(record), "## Rulings"]
        for judge in JUDGES:
            output = record.roles[judge].output
            parts += [
                f"### {JUDGE_TITLES[judge]}",
                quote(judge, output) if output is not None else missing_ruling(record, judge),
            ]
    heard = [(role, text) for role in ARGUMENT_ORDER if (text := record.roles[role].output)]
    if heard:
        parts.append("## The Arguments Heard")
        for role, text in heard:
            prompt = record.roles[role].prompt
            parts += [f"### {prompt.name} ({prompt.side})", quote(role, text)]
    totals = record.budget_json()["totals"]
    parts += [
        "## Budget",
        f"- Tokens in: {totals['prompt_tokens']}\n"
        f"- Tokens out: {totals['completion_tokens']}\n"
        f"- Tokens in total: {totals['total_tokens']}\n"
        f"- Cost: {plain_decimal(totals['cost_usd'])} USD\n\n"
        "The figures of each agent and each attempt are in `budget.json`.",
        f"*{CLOSING_NOTE}*",
    ]
    return "\n\n".join(parts) + "\n"


def bench_cell(text: str) -> str:
    """A section on one line, as it stands in a cell of the Bench."""
    return " ".join(text.split()).replace("|", "\\|")


def _bench_table(record: RunRecord) -> str:
    rows = ["| | A | B | C |", "|---|---|---|---|"]
    for heading in BENCH_ROWS:
        cells = []
        for judge in JUDGES:
            text = _section(record, judge, heading)
            if text is not None:
                cells.append(quote(judge, bench_cell(text), inline=True))
            else:
                cells.append("No valid ruling" if heading == "Verdict" else "—")
        rows.append(f"| {heading} | {' | '.join(cells)} |")
    return "\n".join(rows)


def _section(record: RunRecord, role: str, heading: str) -> str | None:
    output = record.roles[role].output
    return None if output is None else parse_answer(output).section(heading)


# ---- HTML


def agent_html(text: str) -> Markup:
    """Agent Markdown as safe HTML. Its headings sit below the page's own."""
    tokens = _markdown.parse(text)
    for token in tokens:
        if token.type in ("heading_open", "heading_close"):
            token.tag = "h4"
    # Raw HTML is disabled above, so everything the agent wrote is escaped here.
    return Markup(_markdown.renderer.render(tokens, _markdown.options, {}))  # noqa: S704


def judge_views(record: RunRecord) -> list[dict[str, Any]]:
    """What a page shows of each judge, in the order A, B, C."""
    views = []
    for judge in JUDGES:
        output = record.roles[judge].output
        letter, title = JUDGE_LETTERS[judge], JUDGE_TITLES[judge]
        sections = [] if output is None else parse_answer(output).sections
        views.append({
            "role": judge, "letter": letter, "title": title,
            "name": title.split(" — ")[1],
            "sections": [(name, agent_html(content)) for name, content in sections],
            "cells": {name: agent_html(c) for name, c in sections if name in BENCH_ROWS},
            "missing": missing_ruling(record, judge) if output is None else None,
        })
    return views


def argument_views(record: RunRecord) -> list[dict[str, Any]]:
    """The arguments heard, in the order the judges read them."""
    return [
        {"role": role, "name": record.roles[role].prompt.name,
         "side": record.roles[role].prompt.side,
         "sections": [(name, agent_html(content)) for name, content in parse_answer(text).sections]}
        for role in ARGUMENT_ORDER if (text := record.roles[role].output)
    ]


def hearing_view(record: RunRecord) -> dict[str, Any]:
    """What `_hearing.html.j2` shows, in the printable protocol and on the case page alike."""
    return {
        "record": record,
        "budget": record.budget_json(),
        "backup_note": backup_note(record).replace("`", ""),
        "judges": [] if record.status == "aborted" else judge_views(record),
        "arguments": argument_views(record),
        "bench_rows": BENCH_ROWS,
        "closing_note": CLOSING_NOTE,
        "usd": plain_decimal,
    }


def render_html(record: RunRecord) -> str:
    return pages.get_template("protocol.html.j2").render(**hearing_view(record))
