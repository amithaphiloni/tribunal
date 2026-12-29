"""The case file sent to every agent (SPEC Appendices A.1 and N.3)."""

import hashlib
from collections.abc import Mapping
from typing import Any

CASE_LABELS = (
    ("id", "Case ID"),
    ("title", "Title"),
    ("source", "Source"),
    ("defendant", "Defendant"),
    ("deceased", "Deceased"),
    ("what_happened", "What happened"),
    ("question", "Question"),
    ("type_of_judgment", "Type of judgment"),
)

CITATION_CONVENTION = """\
- Cite an agreed fact with its tag, from [F1] to [F8].
- Cite an episode of the HBO series as [S<season>E<episode>], from S1E1 to S8E6.
- Write each tag in its own brackets, such as [F2][F4].
- Start any prediction or "what if" with Guess:"""


def render_case_file(charge_sheet: Mapping[str, Any]) -> str:
    """Render the charge sheet as Markdown, always the same way for the same sheet."""
    case = charge_sheet["case"]
    evidence = charge_sheet["evidence"]
    exceptions = [
        f"- {e['source']} (allowed by {e['allowed_by']}, {e['date']})"
        for e in evidence.get("leader_exceptions") or []
    ]
    parts = [
        "# The case file",
        "## The case",
        "\n".join(f"- {label}: {case[key]}" for key, label in CASE_LABELS),
        "## Agreed facts",
        "\n".join(f"[{f['id']}] {f['text']}" for f in charge_sheet["agreed_facts"]),
        "## Open questions",
        "\n".join(f"[{q['id']}] {q['name']}: {q['text']}" for q in charge_sheet["open_questions"]),
        "## Note to the judges",
        charge_sheet["note_to_judges"],
        "## Rules for using evidence",
        "\n".join(f"[{r['id']}] {r['text']}" for r in evidence["rules"]),
        "## Not allowed as evidence",
        evidence["not_allowed"],
        "\n".join(["Leader exceptions:", *exceptions]) if exceptions else "Leader exceptions: none",
        "## How to cite",
        CITATION_CONVENTION,
    ]
    return "\n\n".join(parts) + "\n"


def case_file_hash(case_file: str) -> str:
    """The SHA-256 that identifies a case file in every record of a run (A.1)."""
    return hashlib.sha256(case_file.encode("utf-8")).hexdigest()
