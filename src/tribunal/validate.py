"""Checking agent answers (SPEC Appendices B and N.3).

Each rule is its own function, because the gates G1, G2, G3 and G8 check the same
rules on a finished run. An answer is never corrected here, only accepted or rejected.
"""

import re
from dataclasses import dataclass

from tribunal.roles import Kind

VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")
MAX_CLOSING_WORDS = 120
MIN_ITEM_WORDS = 5  # of a point or a reason, besides its citations (B.5)

# Must equal specs/output_formats.yaml; tribunal.setup refuses to run if they differ.
HEADINGS: dict[Kind, tuple[str, ...]] = {
    "advocate": ("Position", "Argument", "Strongest point against you", "Doubt", "Closing"),
    "judge": ("Verdict", "Main principle", "Reasons", "Strongest objection", "Doubt"),
}

FACT_TAGS = {f"F{n}" for n in range(1, 9)}
EPISODES = {1: 10, 2: 10, 3: 10, 4: 10, 5: 10, 6: 10, 7: 7, 8: 6}
EPISODE_TAGS = {f"S{s}E{e}" for s, last in EPISODES.items() for e in range(1, last + 1)}
VALID_TAGS = FACT_TAGS | EPISODE_TAGS

TAG_LIKE = re.compile(r"\[\s*([FS]\d[^\[\]\n]*)\]", re.IGNORECASE)
IN_BRACKETS = re.compile(r"\[[^\[\]]*\]")
ITEM_START = re.compile(r"^ {0,3}\d+\.\s+\S")
PROTOCOL_MARK = re.compile(r"<!--\s*/?agent:", re.IGNORECASE)


@dataclass(frozen=True)
class Answer:
    preamble: str
    sections: list[tuple[str, str]]

    def section(self, heading: str) -> str | None:
        return next((content for name, content in self.sections if name == heading), None)


def parse_answer(text: str) -> Answer:
    """Split an answer at its `## ` headings; contents lose only surrounding whitespace."""
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for line in text.strip().splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            preamble.append(line)
    return Answer(
        "\n".join(preamble).strip(), [(name, "\n".join(body).strip()) for name, body in sections]
    )


def count_words(text: str) -> int:
    """Whitespace-separated tokens holding at least one letter or digit (B.4)."""
    return sum(any(ch.isalnum() for ch in token) for token in text.split())


def _real_words(text: str) -> int:
    """Words with a letter, not counting what stands in square brackets, such as a citation."""
    return sum(any(ch.isalpha() for ch in word) for word in IN_BRACKETS.sub(" ", text).split())


def numbered_items(content: str) -> list[str]:
    """The numbered points of a section, each with the lines that continue it."""
    items: list[list[str]] = []
    for line in content.splitlines():
        if ITEM_START.match(line):
            items.append([line])
        elif items:
            items[-1].append(line)
    return ["\n".join(lines) for lines in items]


def section_violations(kind: Kind, answer: Answer) -> list[str]:
    """The five sections, in order, non-empty, nothing before or beside them (G2)."""
    expected = HEADINGS[kind]
    found = [name for name, _ in answer.sections]
    out = []
    if answer.preamble:
        out.append(
            f'The answer must start with the line "## {expected[0]}": put no text and no '
            "code block before it."
        )
    if found != list(expected):
        shown = ", ".join(found) if found else "none"
        out.append(
            f"The ## headings must be exactly, in this order: {', '.join(expected)}. "
            f"Found: {shown}."
        )
    out += [
        f'The section "{name}" is empty.'
        for name, content in answer.sections
        if name in expected and not content
    ]
    out += [
        f'The section "{name}" has no words.'
        for name, content in answer.sections
        if name in expected and content and not _real_words(content)
    ]
    out += [
        f"{heading} {n} says too little: it needs at least {MIN_ITEM_WORDS} words besides its "
        "citations."
        for heading in ("Argument", "Reasons")
        for n, item in enumerate(numbered_items(answer.section(heading) or ""), start=1)
        if _real_words(item) < MIN_ITEM_WORDS
    ]
    if kind == "advocate":
        argument = answer.section("Argument")
        if argument and (n := len(numbered_items(argument))) != 3:
            out.append(f"The Argument must have exactly 3 numbered points; found {n}.")
    else:
        reasons = answer.section("Reasons")
        if reasons and (n := len(numbered_items(reasons))) < 2:
            out.append(f"The Reasons must have at least 2 numbered reasons; found {n}.")
    return out


def verdict_violations(answer: Answer) -> list[str]:
    """The verdict is exactly one of the two allowed strings (G1)."""
    verdict = answer.section("Verdict")
    if not verdict or verdict in VERDICTS:  # a missing or empty one is a section violation
        return []
    return ["The Verdict must be exactly JUSTIFIED or NOT JUSTIFIED, with nothing else."]


def closing_violations(answer: Answer) -> list[str]:
    """The advocate's closing is at most 120 words (G3)."""
    words = count_words(answer.section("Closing") or "")
    if words <= MAX_CLOSING_WORDS:
        return []
    return [f"The Closing has {words} words; the limit is {MAX_CLOSING_WORDS}."]


def citation_violations(kind: Kind, text: str) -> list[str]:
    """Every tag exists, and every point or reason has at least one (G8)."""
    out = []
    bad = dict.fromkeys(m.group(1) for m in TAG_LIKE.finditer(text) if not _is_valid_tag(m))
    out += [
        f"[{tag.strip()}] is not a valid citation: use [F1] to [F8] or an episode from [S1E1] "
        "to [S8E6], each tag in its own brackets."
        for tag in bad
    ]
    heading, label = ("Argument", "point") if kind == "advocate" else ("Reasons", "reason")
    items = numbered_items(parse_answer(text).section(heading) or "")
    out += [
        f"{heading} {label} {n} cites no valid fact or episode, such as [F2] or [S8E5]."
        for n, item in enumerate(items, start=1)
        if not any(_is_valid_tag(m) for m in TAG_LIKE.finditer(item))
    ]
    return out


def _is_valid_tag(match: re.Match[str]) -> bool:
    return match.group(0) == f"[{match.group(1)}]" and match.group(1) in VALID_TAGS


def validate_answer(kind: Kind, text: str) -> list[str]:
    """The violations of Appendix B in plain words; an empty list means valid."""
    if not text.strip():
        return ["The answer is empty."]
    answer = parse_answer(text)
    out = section_violations(kind, answer)
    out += verdict_violations(answer) if kind == "judge" else closing_violations(answer)
    out += citation_violations(kind, text)
    if PROTOCOL_MARK.search(text):
        out.append("The answer must not contain the marks that the protocol puts around it.")
    return out
