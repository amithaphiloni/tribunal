"""The case file sent to every agent as message 1 (SPEC Appendix A.1, N.3).

A deterministic rendering of the charge sheet, in the order of A.1. Every text is
copied as it is, curly quotes included (pitfall 16).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

CASE_LABELS = (
    ("id", "Case"),
    ("title", "Title"),
    ("source", "Source"),
    ("defendant", "Defendant"),
    ("deceased", "Deceased"),
    ("what_happened", "What happened"),
    ("question", "Question"),
    ("type_of_judgment", "Type of judgment"),
)

CITATION_CONVENTION = (
    "Cite an agreed fact as [F1] to [F8], and an episode of the HBO series as "
    "[S<season>E<episode>], from S1E1 to S8E6, such as [S8E5]. "
    "Start every prediction or \"what if\" with Guess: and list the facts behind it."
)


def render_case_file(charge_sheet: Mapping[str, Any]) -> str:
    case = charge_sheet["case"]
    evidence = charge_sheet["evidence"]
    lines: list[str] = [f"# Case file {case['id']}", "", "## The case"]
    for key, label in CASE_LABELS:
        lines.append(f"- {label}: {case[key]}")

    lines += ["", "## Agreed facts"]
    lines += [f"[{f['id']}] {f['text']}" for f in charge_sheet["agreed_facts"]]

    lines += ["", "## Open questions"]
    lines += [f"[{q['id']}] {q['name']}: {q['text']}" for q in charge_sheet["open_questions"]]

    lines += ["", "## Note to the judges", str(charge_sheet["note_to_judges"])]

    lines += ["", "## Rules for using evidence"]
    sources = evidence.get("allowed_sources") or []
    if sources:
        lines.append("Use only these sources: " + "; ".join(str(s) for s in sources) + ".")
    lines += [f"[{r['id']}] {r['text']}" for r in evidence["rules"]]

    lines += ["", "## Not allowed as evidence", str(evidence["not_allowed"])]
    exceptions = evidence.get("leader_exceptions") or []
    if exceptions:
        lines.append("Leader exceptions:")
        lines += [
            f"- {e['source']} (allowed by {e['allowed_by']}, {e['date']})" for e in exceptions
        ]
    else:
        lines.append("Leader exceptions: none")

    lines += ["", "## How to cite", CITATION_CONVENTION]
    return "\n".join(lines) + "\n"


def case_file_sha256(case_file: str) -> str:
    """A.1: the SHA-256 of the case file's UTF-8 bytes."""
    return hashlib.sha256(case_file.encode("utf-8")).hexdigest()
