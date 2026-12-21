"""The case file: SPEC Appendix A.1 (order and contents) and pitfall 16 (curly quotes)."""

from __future__ import annotations

import itertools
from typing import Any

import pytest
from support import load_charge_sheet

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)


def render(charge_sheet: dict[str, Any]) -> str:
    from tribunal.casefile import render_case_file

    out = render_case_file(charge_sheet)
    assert isinstance(out, str)
    return out


CASE_FIELDS = ("id", "title", "source", "defendant", "deceased", "what_happened", "question",
               "type_of_judgment")


def test_rendering_is_deterministic() -> None:
    cs = load_charge_sheet()
    assert render(cs) == render(load_charge_sheet())


@pytest.mark.parametrize("field", CASE_FIELDS)
def test_every_case_field_appears_verbatim(field: str) -> None:
    cs = load_charge_sheet()
    out = render(cs)
    assert cs["case"][field] in out


def test_facts_are_tagged_f1_to_f8_each_followed_by_its_text() -> None:
    cs = load_charge_sheet()
    out = render(cs)
    facts = cs["agreed_facts"]
    assert [f["id"] for f in facts] == [f"F{i}" for i in range(1, 9)]
    positions = []
    for fact in facts:
        tag = f"[{fact['id']}]"
        assert tag in out, tag
        assert fact["text"] in out, fact["id"]
        t, x = out.index(tag), out.index(fact["text"])
        assert t < x, f"{tag} must come before its text"
        positions.append((t, x))
    for (_t1, x1), (t2, _x2) in itertools.pairwise(positions):
        assert x1 < t2, "facts are rendered in order, each text before the next tag"


def test_open_questions_are_rendered_as_tag_name_colon_text() -> None:
    # A.1: "[Q1] Urgency: ..."
    cs = load_charge_sheet()
    out = render(cs)
    last = -1
    for q in cs["open_questions"]:
        line = f"[{q['id']}] {q['name']}: {q['text']}"
        assert line in out, line
        pos = out.index(line)
        assert pos > last
        last = pos


def test_note_to_the_judges_appears() -> None:
    cs = load_charge_sheet()
    assert cs["note_to_judges"] in render(cs)


def test_evidence_rules_are_tagged_e1_to_e5() -> None:
    cs = load_charge_sheet()
    out = render(cs)
    rules = cs["evidence"]["rules"]
    assert [r["id"] for r in rules] == [f"E{i}" for i in range(1, 6)]
    last = -1
    for rule in rules:
        tag = f"[{rule['id']}]"
        assert tag in out
        assert rule["text"] in out
        assert out.index(tag) < out.index(rule["text"])
        assert out.index(tag) > last
        last = out.index(tag)


def test_what_is_not_allowed_appears() -> None:
    cs = load_charge_sheet()
    assert cs["evidence"]["not_allowed"] in render(cs)


def test_citation_convention_appears() -> None:
    # A.1: the citation convention names [F1]-[F8], the range S1E1 to S8E6, and Guess:,
    # after what is not allowed (it is the last part).
    cs = load_charge_sheet()
    out = render(cs)
    not_allowed = out.index(cs["evidence"]["not_allowed"])
    tail = out[not_allowed + len(cs["evidence"]["not_allowed"]):]
    for needle in ("[F1]", "[F8]", "S1E1", "S8E6", "Guess:"):
        assert needle in tail, needle


def lines_of(text: str) -> list[str]:
    return [line.rstrip() for line in text.splitlines()]


def test_each_fact_is_one_line_tag_space_text() -> None:
    # A.1: "[F1] <text>".
    cs = load_charge_sheet()
    lines = lines_of(render(cs))
    for fact in cs["agreed_facts"]:
        assert f"[{fact['id']}] {fact['text']}" in lines, fact["id"]


def test_each_rule_is_one_line_tag_space_text() -> None:
    # A.1: "[E1] <text>".
    cs = load_charge_sheet()
    lines = lines_of(render(cs))
    for rule in cs["evidence"]["rules"]:
        assert f"[{rule['id']}] {rule['text']}" in lines, rule["id"]


def test_each_question_is_one_line_tag_name_colon_text() -> None:
    # A.1: "[Q1] Urgency: <text>".
    cs = load_charge_sheet()
    lines = lines_of(render(cs))
    for q in cs["open_questions"]:
        assert f"[{q['id']}] {q['name']}: {q['text']}" in lines, q["id"]


def test_no_leader_exceptions_are_said_as_none() -> None:
    # A.1: with none, the case file says "Leader exceptions: none".
    cs = load_charge_sheet()
    assert cs["evidence"]["leader_exceptions"] == []
    assert "Leader exceptions: none" in render(cs)


def test_a_leader_exception_is_rendered_as_a_list_line() -> None:
    # A.1: "- <source> (allowed by <allowed_by>, <date>)".
    cs = load_charge_sheet()
    cs["evidence"]["leader_exceptions"] = [
        {"source": "A raven from the Wall", "allowed_by": "the course leader",
         "date": "2026-12-21"},
    ]
    out = render(cs)
    assert "- A raven from the Wall (allowed by the course leader, 2026-12-21)" in lines_of(out)
    assert "Leader exceptions: none" not in out
    not_allowed = out.index(cs["evidence"]["not_allowed"])
    assert out.index("- A raven from the Wall") > not_allowed


def test_parts_come_in_the_order_of_a1() -> None:
    cs = load_charge_sheet()
    out = render(cs)
    case_end = max(out.index(cs["case"][f]) for f in CASE_FIELDS)
    f1 = out.index("[F1]")
    f8 = out.index(cs["agreed_facts"][7]["text"])
    q1 = out.index("[Q1] Urgency: ")
    q6 = out.index(cs["open_questions"][5]["text"])
    note = out.index(cs["note_to_judges"])
    e1 = out.index("[E1]")
    e5 = out.index(cs["evidence"]["rules"][4]["text"])
    not_allowed = out.index(cs["evidence"]["not_allowed"])
    convention = out.rindex("Guess:")
    assert case_end < f1 < f8 < q1 < q6 < note < e1 < e5 < not_allowed < convention


def test_curly_quotes_survive_unchanged() -> None:
    # Pitfall 16: the pack uses curly quotes; every file is UTF-8.
    cs = load_charge_sheet()
    out = render(cs)
    assert "\u201cThe Iron Throne\u201d" in out
    assert "King\u2019s Landing" in out
    assert "Daenerys\u2019s" in out
    assert "\u201cwhat if\u201d" in out
    assert '"The Iron Throne"' not in out
    out.encode("utf-8")  # must be encodable as UTF-8


def test_the_given_charge_sheet_is_rendered_not_the_file() -> None:
    # The website may edit the question (A5); the case file follows the mapping given.
    cs = load_charge_sheet()
    original = cs["case"]["question"]
    cs["case"]["question"] = "Was Jon Snow right to act alone in the throne room?"
    out = render(cs)
    assert "Was Jon Snow right to act alone in the throne room?" in out
    assert original not in out


def test_different_sheets_render_differently() -> None:
    cs = load_charge_sheet()
    edited = load_charge_sheet()
    edited["case"]["defendant"] = "Jon Snow"
    assert render(cs) != render(edited)
