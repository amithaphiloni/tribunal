"""Answer checking: SPEC Appendix B, B.4 word count, pitfalls 1-4 and 19 (N.3).

Expected values come from SPEC Appendix B and Part 5, never from the code.
"""

from __future__ import annotations

import pytest
from support import GOOD, KIND, ROLES, answer, section

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)


def validate(kind: str, text: str) -> list[str]:
    from tribunal.validate import validate_answer

    result = validate_answer(kind, text)
    assert isinstance(result, list)
    assert all(isinstance(v, str) and v.strip() for v in result), (
        "violations are plain-word strings"
    )
    return result


def count(text: str) -> int:
    from tribunal.validate import count_words

    return count_words(text)


JON_POINT_2_TAGS = "[F4][S8E6]"  # the citations of point 2 in good_jon.md


def jon_with_point_2_citing(tags: str) -> str:
    text = GOOD["jon"]
    assert text.count(JON_POINT_2_TAGS) == 1
    return text.replace(JON_POINT_2_TAGS, tags)


def judge_with_verdict(role: str, verdict_line: str) -> str:
    text = GOOD[role]
    old = "## Verdict\n" + section(text, "Verdict") + "\n"
    assert text.count(old) == 1
    return text.replace(old, "## Verdict\n" + verdict_line + "\n")


# ------------------------------------------------------------------ good answers


@pytest.mark.parametrize("role", ROLES)
def test_good_answers_have_no_violations(role: str) -> None:
    assert validate(KIND[role], GOOD[role]) == []


def test_only_surrounding_whitespace_is_trimmed_and_that_is_allowed() -> None:
    # N.3: only surrounding whitespace is trimmed.
    assert validate("judge", "\n\n   " + GOOD["judge_a"] + "\n\n  \n") == []
    assert validate("advocate", "\r\n" + GOOD["tyrion"] + "   ") == []


def test_verdict_with_surrounding_whitespace_is_valid() -> None:
    # Pitfall 2: "Only surrounding whitespace is trimmed."
    assert validate("judge", judge_with_verdict("judge_b", "   JUSTIFIED   ")) == []
    assert validate("judge", judge_with_verdict("judge_a", "\tNOT JUSTIFIED  ")) == []


def test_blank_lines_around_section_content_are_surrounding_whitespace() -> None:
    text = GOOD["judge_c"].replace("\n## ", "\n\n## ").replace("## Verdict\n", "## Verdict\n\n")
    assert validate("judge", text) == []


def test_closing_of_exactly_120_words_is_valid() -> None:
    # Pitfall 3 boundary; B.4 counts citation tags and not a lone dash.
    assert validate("advocate", answer("good_closing_120")) == []


def test_two_reasons_are_enough_for_a_judge() -> None:
    # B.2 / output_formats: at least two reasons. good_judge_c has exactly two.
    assert validate("judge", GOOD["judge_c"]) == []


def test_three_reasons_are_valid_too() -> None:
    assert validate("judge", GOOD["judge_a"]) == []


def test_a_missing_guess_prefix_is_never_a_violation() -> None:
    # N.3 and B.3: Guess: is only a warning.
    text = GOOD["tyrion"]
    assert "Guess: " in text
    assert validate("advocate", text.replace("Guess: ", "")) == []
    assert "Guess:" not in GOOD["jon"]
    assert validate("advocate", GOOD["jon"]) == []


@pytest.mark.parametrize(
    "tags",
    ["[F1]", "[F8]", "[S1E1]", "[S8E6]", "[S3E10]", "[F2][S8E5]", "[S6E10]", "[S7E7]",
     "[S8E1]"],
)
def test_valid_citations_are_accepted(tags: str) -> None:
    # B.3 and B.5: F1-F8 and episodes that exist (Seasons 1-6: 10, Season 7: 7, Season 8: 6).
    assert validate("advocate", jon_with_point_2_citing(tags)) == []


# ------------------------------------------------------------------ B.5 validity details


@pytest.mark.parametrize("tags", ["[S7E8]", "[S1E11]", "[S6E11]", "[S7E10]"])
def test_an_episode_that_does_not_exist_is_rejected(tags: str) -> None:
    # B.5: Season 7 has Episodes 1-7; Seasons 1-6 have Episodes 1-10.
    assert validate("advocate", jon_with_point_2_citing(tags)) != []


@pytest.mark.parametrize("tags", ["[F4][F9]", "[F9][F4]", "[S8E6][S7E8]", "[F4][S8E7]"])
def test_one_invalid_tag_next_to_a_valid_one_is_rejected(tags: str) -> None:
    # B.5: "One invalid tag, such as [F9], makes the answer invalid, even next to a
    # valid one."
    assert validate("advocate", jon_with_point_2_citing(tags)) != []


def test_an_invalid_tag_outside_the_points_is_rejected() -> None:
    # B.5: every citation tag anywhere in the answer must be valid.
    text = GOOD["jon"]
    doubt = section(text, "Doubt")
    assert text.count(doubt) == 1
    assert validate("advocate", text.replace(doubt, doubt + " [F9]")) != []
    judge = GOOD["judge_b"]
    objection = section(judge, "Strongest objection")
    assert judge.count(objection) == 1
    assert validate("judge", judge.replace(objection, objection + " [S9E1]")) != []


@pytest.mark.parametrize(
    ("role", "preamble"),
    [("jon", "Here is my answer.\n"), ("judge_c", "Ruling of Judge C\n\n"),
     ("tyrion", "# Tyrion Lannister\n")],
)
def test_text_before_the_first_heading_is_rejected(role: str, preamble: str) -> None:
    # B.5: the answer must start with its first heading.
    assert validate(KIND[role], preamble + GOOD[role]) != []


def test_blank_lines_between_a_heading_and_its_content_are_allowed() -> None:
    # B.5: blank lines between a heading and its content are allowed.
    text = GOOD["jon"].replace("## Position\n", "## Position\n\n\n")
    text = text.replace("## Closing\n", "## Closing\n\n")
    assert validate("advocate", text) == []


# ------------------------------------------------------------------ bad answers


BAD_ADVOCATE = [
    "bad_advocate_order",          # pitfall 3: wrong order
    "bad_advocate_extra_heading",  # pitfall 3: extra ## heading
    "bad_closing_121",             # pitfall 3: closing of 121 words
    "bad_point_no_citation",       # pitfall 4
    "bad_cite_F9",                 # pitfall 4
    "bad_cite_S9E1",               # pitfall 4
    "bad_cite_S8E7",               # B.3: past S8E6
    "bad_empty",                   # pitfall 5
    "bad_codeblock",               # pitfall 19
    "bad_two_points",              # B.1: exactly 3 points
    "bad_four_points",             # B.1: exactly 3 points
    "bad_empty_section",           # output_formats: non_empty
]

BAD_JUDGE = [
    "bad_judge_prose",               # pitfall 1
    "bad_verdict_bold",              # pitfall 2
    "bad_verdict_titlecase",         # pitfall 2
    "bad_verdict_because",           # pitfall 2
    "bad_judge_one_reason",          # B.2: at least two reasons
    "bad_judge_reason_no_citation",  # pitfall 4
    "bad_judge_four_sections",       # pitfall 3: wrong section count
    "bad_empty",                     # pitfall 5
]


@pytest.mark.parametrize("name", BAD_ADVOCATE)
def test_bad_advocate_answers_are_rejected(name: str) -> None:
    assert validate("advocate", answer(name)) != []


@pytest.mark.parametrize("name", BAD_JUDGE)
def test_bad_judge_answers_are_rejected(name: str) -> None:
    assert validate("judge", answer(name)) != []


@pytest.mark.parametrize(
    "verdict_line",
    [
        "**JUSTIFIED**",
        "Justified.",
        "JUSTIFIED, because the danger was real.",
        "justified",
        "JUSTIFIED.",
        "Not Justified",
        "NOT JUSTIFIED!",
        "`JUSTIFIED`",
        "Verdict: JUSTIFIED",
        "JUSTIFIED or NOT JUSTIFIED",
        "JUSTIFIED\nThe danger was real.",
        "",
    ],
)
def test_near_miss_verdicts_are_rejected_not_normalized(verdict_line: str) -> None:
    # Pitfall 2 and B.2: exactly JUSTIFIED or NOT JUSTIFIED, and nothing else.
    assert validate("judge", judge_with_verdict("judge_b", verdict_line)) != []


@pytest.mark.parametrize("tags", ["[F9]", "[F0]", "[S9E1]", "[S8E7]", "[S0E1]", ""])
def test_point_without_a_valid_citation_is_rejected(tags: str) -> None:
    # Pitfall 4: citations are checked against F1-F8 and the range S1E1-S8E6.
    assert validate("advocate", jon_with_point_2_citing(tags)) != []


def test_judge_reason_with_invalid_citation_is_rejected() -> None:
    text = GOOD["judge_c"]
    assert text.count("[F3]") == 1
    assert validate("judge", text.replace("[F3]", "[F9]")) != []


def test_wrong_section_order_for_a_judge_is_rejected() -> None:
    text = GOOD["judge_a"]
    principle = "## Main principle\n" + section(text, "Main principle") + "\n"
    reasons = "## Reasons\n" + section(text, "Reasons") + "\n"
    swapped = text.replace(principle, "@@P@@").replace(reasons, principle).replace("@@P@@", reasons)
    assert swapped != text
    assert validate("judge", swapped) != []


def test_heading_must_be_spelled_exactly() -> None:
    text = GOOD["jon"].replace("## Strongest point against you", "## Strongest Point Against You")
    assert validate("advocate", text) != []


def test_duplicated_heading_is_rejected() -> None:
    text = GOOD["grey_worm"].rstrip() + "\n## Doubt\nA second doubt.\n"
    assert validate("advocate", text) != []


def test_whitespace_only_answer_is_rejected() -> None:
    assert validate("advocate", "   \n\t\n") != []
    assert validate("judge", "\n\n") != []


def test_an_answer_is_checked_against_its_own_kind() -> None:
    assert validate("judge", GOOD["jon"]) != []
    assert validate("advocate", GOOD["judge_a"]) != []


def test_judge_code_block_is_rejected() -> None:
    # Pitfall 19 for a judge: the answer wrapped in a fenced block.
    wrapped = "```markdown\n" + GOOD["judge_b"].strip() + "\n```\n"
    assert validate("judge", wrapped) != []


# ------------------------------------------------------------------ B.4 word count


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", 0),
        ("   \n\t ", 0),
        ("one two three", 3),
        ("Jon \u2014 acted [F6] .", 3),         # a lone dash or dot is not a word
        ("Guess: the [S8E5] burning", 4),       # a citation tag is a word
        ("[F2][F4]", 1),                        # one whitespace token
        ("can't  stop\n\nnow", 3),
        ("2 dragons", 2),                       # a digit makes a word
        ("\u2014 \u2013 - ... !! ?", 0),
        ("King\u2019s Landing burned.", 3),
        ("x", 1),
    ],
)
def test_count_words_follows_b4(text: str, expected: int) -> None:
    assert count(text) == expected


def test_count_words_on_the_boundary_closings() -> None:
    assert count(section(answer("good_closing_120"), "Closing")) == 120
    assert count(section(answer("bad_closing_121"), "Closing")) == 121
