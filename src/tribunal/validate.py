"""Checking agent answers against SPEC Appendix B (N.3).

An answer is never repaired here: only surrounding whitespace is trimmed (pitfall 2).
Every rule that fails is reported in plain words, so a repair request can quote them.
"""

from __future__ import annotations

import re
from typing import Literal

from tribunal.specs import Section, output_formats

CITATION_RE = re.compile(r"\[(F\d+|S\d+E\d+)\]")
NUMBERED_RE = re.compile(r"^\s*\d+\.\s")

# B.5: the episodes that exist.
EPISODES_PER_SEASON = {1: 10, 2: 10, 3: 10, 4: 10, 5: 10, 6: 10, 7: 7, 8: 6}


def count_words(text: str) -> int:
    """B.4: whitespace-separated tokens with at least one letter or digit."""
    return sum(1 for token in text.split() if any(ch.isalnum() for ch in token))


def citation_is_valid(tag: str) -> bool:
    """B.3 and B.5: [F1]-[F8], or an episode that exists in the series."""
    m = re.fullmatch(r"F(\d+)", tag)
    if m:
        return 1 <= int(m.group(1)) <= 8
    m = re.fullmatch(r"S(\d+)E(\d+)", tag)
    if not m:
        return False
    season, episode = int(m.group(1)), int(m.group(2))
    return season in EPISODES_PER_SEASON and 1 <= episode <= EPISODES_PER_SEASON[season]


def split_sections(text: str) -> list[tuple[str, str]]:
    """The `## ` sections of an answer, as (heading, content). Text before the first
    heading is returned under the heading ''."""
    out: list[tuple[str, str]] = []
    heading = ""
    lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if heading or any(ln.strip() for ln in lines):
                out.append((heading, "\n".join(lines)))
            heading, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if heading or any(ln.strip() for ln in lines):
        out.append((heading, "\n".join(lines)))
    return out


def numbered_items(content: str) -> list[str]:
    """Numbered items; lines that follow an item belong to it until the next one."""
    items: list[str] = []
    for line in content.splitlines():
        if NUMBERED_RE.match(line):
            items.append(line.strip())
        elif items and line.strip():
            items[-1] += " " + line.strip()
    return items


def _check_section(section: Section, content: str) -> list[str]:
    rules = section.rules
    name = section.heading
    problems: list[str] = []
    if rules.get("non_empty") and not content:
        problems.append(f"Section '{name}' is empty.")
    if "exact_one_of" in rules:
        allowed = [str(v) for v in rules["exact_one_of"]]
        if content not in allowed:
            problems.append(
                f"Section '{name}' must be exactly " + " or ".join(allowed)
                + f", and nothing else (found {content[:60]!r})."
            )
    if "max_words" in rules:
        words = count_words(content)
        if words > int(rules["max_words"]):
            problems.append(
                f"Section '{name}' has {words} words; the limit is {rules['max_words']}."
            )
    items = numbered_items(content)
    if "numbered_items_exact" in rules and len(items) != int(rules["numbered_items_exact"]):
        problems.append(
            f"Section '{name}' must have exactly {rules['numbered_items_exact']} numbered "
            f"points (found {len(items)})."
        )
    if "numbered_items_min" in rules and len(items) < int(rules["numbered_items_min"]):
        problems.append(
            f"Section '{name}' must have at least {rules['numbered_items_min']} numbered "
            f"items (found {len(items)})."
        )
    if rules.get("each_item_cites_evidence"):
        for i, item in enumerate(items, start=1):
            tags = CITATION_RE.findall(item)
            if not any(citation_is_valid(t) for t in tags):
                problems.append(
                    f"Item {i} of '{name}' cites no valid fact or episode "
                    "([F1]-[F8], or an episode from [S1E1] to [S8E6])."
                )
    return problems


def validate_answer(kind: Literal["advocate", "judge"], text: str) -> list[str]:
    """Return the violations of Appendix B; an empty list means the answer is valid."""
    sections = output_formats()[kind]
    expected = [s.heading for s in sections]
    text = text.strip()
    if not text:
        return ["The answer is empty."]

    problems: list[str] = []
    if not text.startswith("## "):
        problems.append(
            "The answer must start with its first heading, '## " + expected[0]
            + "'; there is text before it (or the answer is inside a code block)."
        )
    found = split_sections(text)
    headings = [h for h, _ in found if h]
    if headings != expected:
        problems.append(
            "The headings must be exactly, in this order: "
            + ", ".join(f"'## {h}'" for h in expected)
            + ". Found: " + (", ".join(f"'## {h}'" for h in headings) or "none") + "."
        )
    else:
        contents = [c.strip() for h, c in found if h]
        for section, content in zip(sections, contents, strict=True):
            problems.extend(_check_section(section, content))

    bad_tags = sorted({t for t in CITATION_RE.findall(text) if not citation_is_valid(t)})
    if bad_tags:
        problems.append(
            "These citations do not exist: " + ", ".join(f"[{t}]" for t in bad_tags)
            + ". Use [F1]-[F8], or an episode from [S1E1] to [S8E6] that exists."
        )
    return problems
