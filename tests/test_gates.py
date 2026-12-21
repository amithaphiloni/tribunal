"""The gates G1-G9 (SPEC Appendix J, N.4).

A good run is made with the fake OpenRouter; then a copy is damaged in one way and the
gate meant to catch that damage must fail (Part 4: each gate has a broken fixture it
must catch). The run is made inside each test body, because run_case is code.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from fakes import FakeOpenRouter, http_error
from support import (
    FORBIDDEN,
    GOOD,
    RULING_HEADING,
    answer,
    check,
    copy_repo,
    db_execute,
    edit_json,
    gate_map,
    read_text,
    replace_in_outputs,
    run_with_fake,
    write_text,
)

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)

GATES = [f"G{i}" for i in range(1, 10)]


def good_run(tmp_path: Path, fake: FakeOpenRouter | None = None) -> Path:
    result = run_with_fake(tmp_path, fake or FakeOpenRouter())
    assert result.status == "complete"
    assert result.run_dir is not None
    return Path(result.run_dir)


def assert_fails(results: Any, gate: str) -> None:
    by_gate = gate_map(results)
    assert by_gate[gate].passed is False, f"{gate} should catch this damage"
    assert isinstance(by_gate[gate].detail, str) and by_gate[gate].detail.strip()


# --------------------------------------------------------------------- good runs


def test_check_run_returns_g1_to_g9_in_order(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    results = check(run_dir)
    assert [r.gate for r in results] == GATES
    for r in results:
        assert isinstance(r.passed, bool)
        assert isinstance(r.detail, str)


def test_a_good_run_passes_every_gate(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    results = check(run_dir)
    assert {r.gate: r.passed for r in results} == dict.fromkeys(GATES, True), [
        (r.gate, r.detail) for r in results if not r.passed
    ]


def test_a_good_run_passes_every_gate_with_the_database(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    results = check(run_dir, db_path=tmp_path / "tribunal.db")
    assert [r.passed for r in results] == [True] * 9, [
        (r.gate, r.detail) for r in results if not r.passed
    ]


def test_a_run_with_repairs_and_retries_passes_every_gate(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", answer("bad_cite_F9"))
    fake.script("judge_c", http_error(503))
    run_dir = good_run(tmp_path, fake)
    results = check(run_dir, db_path=tmp_path / "tribunal.db")
    assert [r.passed for r in results] == [True] * 9, [
        (r.gate, r.detail) for r in results if not r.passed
    ]


def test_an_agent_saying_overall_does_not_trip_g5(tmp_path: Path) -> None:
    # Pitfall 11.
    fake = FakeOpenRouter()
    fake.script("judge_a", answer("good_judge_a_overall"))
    run_dir = good_run(tmp_path, fake)
    results = gate_map(check(run_dir))
    assert results["G5"].passed is True, results["G5"].detail


def test_an_incomplete_run_keeps_three_ruling_blocks(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("judge_b", answer("bad_judge_prose"), answer("bad_verdict_bold"),
                answer("bad_verdict_titlecase"))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "incomplete"
    results = gate_map(check(Path(result.run_dir), db_path=tmp_path / "tribunal.db"))
    for gate in ("G4", "G5", "G6", "G7", "G9"):
        assert results[gate].passed is True, (gate, results[gate].detail)


def test_an_aborted_run_has_no_ruling_blocks_and_passes_g5(tmp_path: Path) -> None:
    # C.1: "none in an aborted run".
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("judge_a", http_error(429, then_key=0))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    results = gate_map(check(Path(result.run_dir), db_path=tmp_path / "tribunal.db"))
    for gate in ("G4", "G5", "G6", "G7", "G9"):
        assert results[gate].passed is True, (gate, results[gate].detail)


# --------------------------------------------------------------------- G1 verdict


@pytest.mark.parametrize("near_miss", ["Not justified.", "**NOT JUSTIFIED**", "NOT JUSTIFIED."])
def test_g1_catches_a_near_miss_verdict(tmp_path: Path, near_miss: str) -> None:
    run_dir = good_run(tmp_path)
    # "NOT JUSTIFIED" is only judge_a's verdict in the outputs (see test_static).
    assert replace_in_outputs(run_dir, "NOT JUSTIFIED", near_miss) > 0
    assert_fails(check(run_dir), "G1")


# --------------------------------------------------------------------- G2 sections


def test_g2_catches_a_misspelled_section(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    assert replace_in_outputs(run_dir, "Strongest point against you",
                              "Strongest point against me") > 0
    assert_fails(check(run_dir), "G2")


def test_g2_catches_a_missing_judge_section(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    assert replace_in_outputs(run_dir, "Strongest objection", "Objection") > 0
    assert_fails(check(run_dir), "G2")


def test_g2_catches_an_extra_heading(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "raw" / "grey_worm.md"
    write_text(path, read_text(path).rstrip() + "\n## Summary\nOne more section.\n")
    assert_fails(check(run_dir), "G2")


def test_g2_catches_an_empty_section(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    doubt = "Whether any working institution was left that could have judged her, since " \
            "almost none remained."
    assert doubt in GOOD["grey_worm"]
    assert replace_in_outputs(run_dir, doubt, "") > 0
    assert_fails(check(run_dir), "G2")


# --------------------------------------------------------------------- G3 closing


def test_g3_catches_a_closing_over_120_words(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    anchor = "Weigh what I knew at that moment, and leave the verdict to the judges."
    longer = anchor + " " + " ".join(["and"] * 60)
    assert replace_in_outputs(run_dir, anchor, longer) > 0
    assert_fails(check(run_dir), "G3")


# --------------------------------------------------------------------- G4 isolation


def add_to_saved_request(run_dir: Path, role: str, text: str) -> None:
    path = run_dir / "raw" / f"{role}.1.request.json"

    def edit(body: Any) -> None:
        last = body["messages"][-1]
        assert isinstance(last["content"], str)
        last["content"] = last["content"] + "\n\n" + text

    edit_json(path, edit)


def test_g4_catches_a_judge_that_saw_another_judges_ruling(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    add_to_saved_request(run_dir, "judge_a", GOOD["judge_b"])
    assert_fails(check(run_dir), "G4")


def test_g4_catches_an_advocate_that_saw_another_advocates_argument(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    add_to_saved_request(run_dir, "jon", GOOD["tyrion"])
    assert_fails(check(run_dir), "G4")


# --------------------------------------------------------------------- G5 no-merge


@pytest.mark.parametrize("word", FORBIDDEN)
def test_g5_catches_a_forbidden_word_in_protocol_md(tmp_path: Path, word: str) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "protocol.md"
    write_text(path, read_text(path).rstrip() + f"\n\n{word.upper()}: JUSTIFIED.\n")
    assert_fails(check(run_dir), "G5")


@pytest.mark.parametrize("word", ["Majority", "overall", "The Tribunal finds"])
def test_g5_catches_a_forbidden_word_in_protocol_html(tmp_path: Path, word: str) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "protocol.html"
    write_text(path, insert_before_body_end(read_text(path), f"<p>{word}: JUSTIFIED</p>"))
    assert_fails(check(run_dir), "G5")


def test_g5_catches_a_fourth_ruling_block_in_protocol_md(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "protocol.md"
    md = read_text(path)
    start = md.index(RULING_HEADING["judge_a"])
    end = md.index(RULING_HEADING["judge_b"])
    write_text(path, md[:end] + md[start:end] + md[end:])
    assert_fails(check(run_dir), "G5")


def test_g5_catches_a_missing_ruling_block_in_protocol_md(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "protocol.md"
    md = read_text(path)
    assert md.count(RULING_HEADING["judge_c"]) == 1
    write_text(path, md.replace(RULING_HEADING["judge_c"], ""))
    assert_fails(check(run_dir), "G5")


def test_g5_catches_a_fourth_ruling_element_in_protocol_html(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    path = run_dir / "protocol.html"
    extra = '<section data-ruling="A"><p>A copy of a ruling.</p></section>'
    write_text(path, insert_before_body_end(read_text(path), extra))
    assert_fails(check(run_dir), "G5")


def insert_before_body_end(html_text: str, fragment: str) -> str:
    m = re.search(r"</body\s*>", html_text, re.I)
    if m is None:
        return html_text + fragment
    return html_text[: m.start()] + fragment + html_text[m.start():]


# --------------------------------------------------------------------- G6 budget


def test_g6_catches_totals_that_do_not_add_up(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)

    def edit(b: Any) -> None:
        b["totals"]["prompt_tokens"] += 1

    edit_json(run_dir / "budget.json", edit)
    assert_fails(check(run_dir), "G6")


def test_g6_catches_attempts_that_do_not_add_up_to_their_agent(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)

    def edit(b: Any) -> None:
        b["agents"][2]["attempts"][0]["completion_tokens"] += 5

    edit_json(run_dir / "budget.json", edit)
    assert_fails(check(run_dir), "G6")


def test_g6_catches_a_cost_that_does_not_add_up(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)

    def edit(b: Any) -> None:
        b["agents"][5]["cost_usd"] = 0.01

    edit_json(run_dir / "budget.json", edit)
    assert_fails(check(run_dir), "G6")


def test_g6_catches_a_database_that_disagrees_with_the_budget(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    db = tmp_path / "tribunal.db"
    db_execute(db, "UPDATE calls SET prompt_tokens = prompt_tokens + 1 WHERE role = ?",
               ("judge_b",))
    assert_fails(check(run_dir, db_path=db), "G6")


def test_g6_ignores_the_database_when_no_path_is_given(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    db = tmp_path / "tribunal.db"
    db_execute(db, "UPDATE calls SET prompt_tokens = prompt_tokens + 1 WHERE role = ?",
               ("judge_b",))
    assert gate_map(check(run_dir))["G6"].passed is True


# --------------------------------------------------------------------- G7 versions


@pytest.mark.parametrize("damage", ["run_version", "run_sha", "budget_version",
                                    "protocol_version"])
def test_g7_catches_a_version_or_hash_that_does_not_match_the_prompts(
    tmp_path: Path, damage: str
) -> None:
    run_dir = good_run(tmp_path)
    if damage == "run_version":
        edit_json(run_dir / "run.json",
                  lambda r: r["roles"]["judge_a"].__setitem__("prompt_version", "9.9.9"))
    elif damage == "run_sha":
        edit_json(run_dir / "run.json",
                  lambda r: r["roles"]["tyrion"].__setitem__("prompt_sha256", "0" * 64))
    elif damage == "budget_version":
        def edit(b: Any) -> None:
            for a in b["agents"]:
                if a["role"] == "judge_c":
                    a["prompt_version"] = "9.9.9"

        edit_json(run_dir / "budget.json", edit)
    else:
        path = run_dir / "protocol.md"
        md = read_text(path)
        assert "1.0.0" in md
        write_text(path, md.replace("1.0.0", "9.9.9"))
    assert_fails(check(run_dir), "G7")


def test_g7_catches_a_prompt_file_changed_after_the_run(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    prompt = repo / "prompts" / "judges" / "judge_b.md"
    write_text(prompt, read_text(prompt).replace("version: 1.0.0", "version: 1.0.1", 1))
    assert_fails(check(run_dir, repo_root=repo), "G7")


# --------------------------------------------------------------------- G8 citations


# "[S3E10]" is the only citation of Daenerys's point 3; "[S8E5]" is the only citation of
# judge_b's reason 1 (both checked in test_static).
@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("[S3E10]", "[S9E1]"),
        ("[S3E10]", "[S8E7]"),
        ("[S3E10]", "[F9]"),
        ("[S3E10]", ""),
        ("[S8E5]", "[F9]"),
        ("[S8E5]", ""),
    ],
)
def test_g8_catches_a_point_or_reason_without_a_valid_citation(
    tmp_path: Path, old: str, new: str
) -> None:
    run_dir = good_run(tmp_path)
    assert replace_in_outputs(run_dir, old, new) > 0
    assert_fails(check(run_dir), "G8")


def test_g8_does_not_require_guess(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    assert replace_in_outputs(run_dir, "Guess: ", "") > 0
    assert gate_map(check(run_dir))["G8"].passed is True


# --------------------------------------------------------------------- G9 fidelity


@pytest.mark.parametrize(
    ("file", "old", "new"),
    [
        ("specs/charge_sheet.yaml", "killed huge numbers", "killed vast numbers"),
        ("specs/charge_sheet.yaml", "TRB-JS-001", "TRB-JS-002"),
        ("specs/output_formats.yaml", "state it fairly, then answer it.",
         "state it fairly, then rebut it."),
    ],
)
def test_g9_catches_a_spec_text_that_drifted_from_the_pack(
    tmp_path: Path, file: str, old: str, new: str
) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    path = repo / file
    text = read_text(path)
    assert old in text
    write_text(path, text.replace(old, new))
    results = gate_map(check(run_dir, repo_root=repo))
    assert results["G9"].passed is False
    assert results["G9"].detail.strip()


def test_g9_passes_on_an_unchanged_copy_of_the_repo(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    results = gate_map(check(run_dir, repo_root=repo))
    assert results["G9"].passed is True, results["G9"].detail
    assert results["G7"].passed is True, results["G7"].detail
