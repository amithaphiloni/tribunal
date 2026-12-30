"""The seven roles and the fixed words around them (SPEC Appendix A and C.1)."""

from typing import Literal

Kind = Literal["advocate", "judge"]

ADVOCATES = ("jon", "tyrion", "daenerys", "grey_worm")
JUDGES = ("judge_a", "judge_b", "judge_c")
ROLES = ADVOCATES + JUDGES

# The fixed order in which every judge reads the arguments (FRAMING A2).
ARGUMENT_ORDER = ("jon", "daenerys", "tyrion", "grey_worm")

JUDGE_LETTERS = {"judge_a": "A", "judge_b": "B", "judge_c": "C"}
JUDGE_TITLES = {
    "judge_a": "Judge A — Duty and Right",
    "judge_b": "Judge B — Harm and Liberty",
    "judge_c": "Judge C — Power and Responsibility",
}


def kind_of(role: str) -> Kind:
    return "advocate" if role in ADVOCATES else "judge"


def prompt_file(role: str) -> str:
    """The role's prompt file, relative to the repo root, with forward slashes."""
    return f"prompts/{kind_of(role)}s/{role}.md"


def released_file(role: str, version: str) -> str:
    """The kept copy of a released version of the role's prompt (SPEC Appendix M)."""
    return f"prompts/released/{role}/{version}.md"
