"""Rebuilding the database from the run folders (SPEC criterion 15, Appendices H.6 and N.5.1)."""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fakes import START_RUN_ID, FakeOpenRouter, answer, http_error, no_cost
from support import (
    GOOD,
    MODEL,
    REPO_ROOT,
    ROLES,
    check,
    db_execute,
    db_query,
    edit_json,
    gate_map,
    load_charge_sheet,
    run_with_fake,
    table_count,
    write_config,
    write_text,
)

BACKUP = "backup-vendor/backup-model:free"
COMMITTED_RUN = "2026-12-28T12-36-10Z"  # the first complete real run


def rebuild(tmp_path: Path, name: str = "rebuilt.db") -> tuple[Path, list[str]]:
    from tribunal.history import add_missing_runs

    db = tmp_path / name
    return db, add_missing_runs(tmp_path / "runs", db, repo_root=REPO_ROOT)


def stored(db: Path) -> dict[str, list[dict[str, Any]]]:
    """Every row without the numbers SQLite gives out, calls in a fixed order."""
    calls = db_query(db, "SELECT * FROM calls")
    for row in calls:
        del row["id"]
    return {
        "sheets": db_query(
            db, "SELECT created_at, defendant, act, question, modified, sha256 "
                "FROM charge_sheets ORDER BY created_at"),
        "runs": db_query(
            db, "SELECT id, status, started_at, finished_at, run_dir, stop_reason "
                "FROM runs ORDER BY id"),
        "calls": sorted(calls, key=lambda r: [str(v) for v in r.values()]),
    }


def complete(fake: FakeOpenRouter) -> None:
    pass


def with_repairs_and_a_backup(fake: FakeOpenRouter) -> None:
    fake.script("jon", http_error(429, "Provider returned error"))
    fake.script("judge_b", "Only prose.", answer(GOOD["judge_b"]))


def judge_without_a_ruling(fake: FakeOpenRouter) -> None:
    fake.script("judge_c", "One.", "Two.", "Three.")


def stopped_by_the_quota(fake: FakeOpenRouter) -> None:
    fake.script("judge_a", http_error(429, then_key=0))


def cost_unknown(fake: FakeOpenRouter) -> None:
    fake.script("tyrion", no_cost(GOOD["tyrion"], generation_cost=None))


CASES: dict[str, tuple[Callable[[FakeOpenRouter], None], str]] = {
    "complete": (complete, "complete"),
    "repairs_and_backup": (with_repairs_and_a_backup, "complete"),
    "incomplete": (judge_without_a_ruling, "incomplete"),
    "quota": (stopped_by_the_quota, "aborted"),
    "cost_unknown": (cost_unknown, "aborted"),
}


def make_run(tmp_path: Path, script: Callable[[FakeOpenRouter], None] = complete,
             **kwargs: Any) -> Any:
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), BACKUP: ("0", "0")}, key_remaining=40)
    script(fake)
    config = write_config(tmp_path, roles={r: {"backup_model": BACKUP} for r in ROLES})
    return run_with_fake(tmp_path, fake, config_path=config, **kwargs)


@pytest.mark.parametrize(("script", "status"), CASES.values(), ids=CASES.keys())
def test_the_rebuilt_database_equals_the_one_the_run_wrote(
    tmp_path: Path, script: Callable[[FakeOpenRouter], None], status: str
) -> None:
    result = make_run(tmp_path, script)
    assert result.status == status
    db, added = rebuild(tmp_path)
    assert added == [START_RUN_ID]
    assert stored(db) == stored(tmp_path / "tribunal.db")
    assert gate_map(check(result.run_dir, db_path=db))["G6"].passed


def test_an_edited_charge_sheet_is_rebuilt_as_modified(tmp_path: Path) -> None:
    sheet = load_charge_sheet()
    sheet["case"]["question"] = "Was Jon Snow right to act alone?"
    make_run(tmp_path, charge_sheet=sheet, modified=True)
    db, _ = rebuild(tmp_path)
    assert stored(db) == stored(tmp_path / "tribunal.db")
    row = stored(db)["sheets"][0]
    assert (row["question"], row["modified"]) == ("Was Jon Snow right to act alone?", 1)


def test_a_run_already_in_the_database_is_never_changed(tmp_path: Path) -> None:
    make_run(tmp_path)
    db, _ = rebuild(tmp_path)
    db_execute(db, "UPDATE runs SET stop_reason = 'a note'")
    before = stored(db)
    assert rebuild(tmp_path)[1] == []
    assert stored(db) == before


def test_several_runs_are_added_oldest_first(tmp_path: Path) -> None:
    for run_id in ("2026-12-23T10-00-00Z", "2026-12-22T10-00-00Z"):
        make_run(tmp_path, run_id=run_id)
    db, added = rebuild(tmp_path)
    assert added == ["2026-12-22T10-00-00Z", "2026-12-23T10-00-00Z"]
    assert table_count(db, "calls") == 14


def _no_budget(folder: Path) -> None:
    (folder / "budget.json").unlink()


def _broken_json(folder: Path) -> None:
    write_text(folder / "run.json", "{")


def _older_format(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.pop("charge_sheet"))


def _never_finished(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(status="running", finished_at=None))


def _answer_missing(folder: Path) -> None:
    (folder / "raw" / "judge_a.md").unlink()


def _wrong_totals(folder: Path) -> None:
    edit_json(folder / "budget.json", lambda d: d["totals"].update(prompt_tokens=1))


def _unknown_status(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(status="won"))


def _another_run_id(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(run_id="2020-01-01T00-00-00Z"))


def _requests_null(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(requests_outside_budget=None))


def _request_without_role(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(requests_outside_budget=[{"attempt": 1}]))


def _no_defendant(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d["charge_sheet"].pop("defendant"))


def _act_is_a_list(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d["charge_sheet"].update(act=["a"]))


def _start_is_not_a_time(folder: Path) -> None:
    edit_json(folder / "run.json", lambda d: d.update(started_at="yesterday"))


def _ruling_cut_short(folder: Path) -> None:
    write_text(folder / "raw" / "judge_a.md", "## Verdict\nJUSTIFIED\n")


@pytest.mark.parametrize("damage", [
    _requests_null, _request_without_role, _no_defendant, _act_is_a_list, _start_is_not_a_time,
    _ruling_cut_short,
    _no_budget, _broken_json, _older_format, _never_finished, _answer_missing, _wrong_totals,
    _unknown_status, _another_run_id,
])
def test_an_unreadable_folder_is_skipped_with_a_log_line_and_the_others_are_added(
    tmp_path: Path, damage: Callable[[Path], None], caplog: pytest.LogCaptureFixture
) -> None:
    for run_id in ("2026-12-22T10-00-00Z", "2026-12-23T10-00-00Z"):
        make_run(tmp_path, run_id=run_id)
    damage(tmp_path / "runs" / "2026-12-22T10-00-00Z")
    with caplog.at_level(logging.WARNING):
        db, added = rebuild(tmp_path)
    assert added == ["2026-12-23T10-00-00Z"]
    assert table_count(db, "runs") == 1
    assert table_count(db, "charge_sheets") == 1
    assert table_count(db, "calls") == 7
    assert "2026-12-22T10-00-00Z" in caplog.text


def test_no_runs_folder_and_stray_files_are_fine(tmp_path: Path) -> None:
    assert rebuild(tmp_path)[1] == []
    write_text(tmp_path / "runs" / "notes.txt", "not a run")
    assert rebuild(tmp_path)[1] == []


def test_the_committed_real_run_is_rebuilt_with_the_same_figures(tmp_path: Path) -> None:
    folder = tmp_path / "runs" / COMMITTED_RUN
    shutil.copytree(REPO_ROOT / "runs" / COMMITTED_RUN, folder)
    db, added = rebuild(tmp_path)
    assert added == [COMMITTED_RUN]
    assert gate_map(check(folder, db_path=db))["G6"].passed
    verdicts = db_query(db, "SELECT role, verdict FROM calls WHERE kind = 'judge' ORDER BY role")
    assert verdicts == [
        {"role": "judge_a", "verdict": "NOT JUSTIFIED"},
        {"role": "judge_b", "verdict": "JUSTIFIED"},
        {"role": "judge_c", "verdict": "JUSTIFIED"},
    ]
