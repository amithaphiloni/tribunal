"""Reading finished run folders back, to rebuild the database (SPEC H.6 and N.5.1).

The run folder is the evidence, so everything here comes from its files. Only an agent's
display name and side are not in them; those come from its prompt file.
"""

import json
import logging
import sqlite3
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from tribunal import database
from tribunal.openrouter import Usage
from tribunal.record import Attempt, RoleRecord, RunRecord
from tribunal.roles import ROLES, kind_of
from tribunal.setup import Prompt, RoleSettings, load_prompts
from tribunal.validate import parse_answer, validate_answer

log = logging.getLogger(__name__)

DAMAGE = (ValueError, KeyError, TypeError, AttributeError, ArithmeticError)  # what bad files cause


class UnreadableRun(Exception):
    """This folder does not hold a finished run that can be read back."""


def add_missing_runs(runs_dir: Path, db_path: Path, *, repo_root: Path) -> list[str]:
    """Add each finished run that the database lacks. Runs already there are left alone."""
    folders = sorted(f for f in runs_dir.iterdir() if f.is_dir()) if runs_dir.is_dir() else []
    with database.connect(db_path) as con:
        known = {row["id"] for row in con.execute("SELECT id FROM runs")}
    prompts = load_prompts(repo_root)
    added = []
    for folder in folders:
        if folder.name in known:
            continue
        try:
            record = read_run(folder, prompts)
            with database.connect(db_path) as con:  # one run is stored whole, or not at all
                _add(con, record, folder)
        except (UnreadableRun, *DAMAGE, sqlite3.IntegrityError, sqlite3.ProgrammingError) as e:
            log.warning("The run folder %s was skipped: %s: %s", folder.name, type(e).__name__, e)
        else:
            added.append(record.run_id)
    return added


def read_run(folder: Path, prompts: Mapping[str, Prompt]) -> RunRecord:
    """The record of a finished run, from run.json, budget.json and raw/<role>.md."""
    try:
        run, budget = _read_json(folder / "run.json"), _read_json(folder / "budget.json")
        record = RunRecord(
            run_id=run["run_id"],
            case_id=run["case_id"],
            question=run["charge_sheet"]["question"].strip(),
            case_file_sha256=run["case_file_sha256"],
            modified=run["modified"],
            cost_cap=Decimal(budget["cost_cap_usd"]),
            quota_checked=run["quota_checked"],
            started_at=run["started_at"],
            roles={
                role: _read_role(folder, role, run["roles"][role], agent, prompts[role])
                for role, agent in zip(ROLES, budget["agents"], strict=True)
            },
            charge_sheet=run["charge_sheet"],
            failed_models=run["failed_models"],
            outside_budget=run["requests_outside_budget"],
            status=run["status"],
            stop_reason=run["stop_reason"],
            finished_at=run["finished_at"],
        )
        datetime.fromisoformat(record.started_at)  # the pages show it
        same_totals = record.budget_json()["totals"] == budget["totals"]
    except (OSError, *DAMAGE) as e:
        raise UnreadableRun(f"{type(e).__name__}: {e}") from e
    if record.run_id != folder.name:
        raise UnreadableRun("its name is not its run ID")
    if record.status not in ("complete", "incomplete", "aborted"):
        raise UnreadableRun(f"its status is {record.status!r}")
    if not same_totals:
        raise UnreadableRun("the totals in budget.json do not match its attempts")
    return record


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def _read_role(folder: Path, role: str, entry: Mapping[str, Any], agent: Mapping[str, Any],
               prompt: Prompt) -> RoleRecord:
    if agent["role"] != role:
        raise ValueError(f"budget.json does not list {role} in its place")
    output = None
    if entry["valid"]:
        output = (folder / "raw" / f"{role}.md").read_text(encoding="utf-8").strip()
        if problems := validate_answer(kind_of(role), output):
            raise ValueError(f"raw/{role}.md is not a valid answer: {problems[0]}")
    return RoleRecord(
        role=role,
        settings=RoleSettings(
            model=entry["model"], backup_model=entry["backup_model"],
            hidden_reasoning=entry["hidden_reasoning"], temperature=float(entry["temperature"]),
            max_tokens=entry["max_tokens"],
        ),
        prompt=replace(prompt, version=entry["prompt_version"], file=entry["prompt_file"],
                       sha256=entry["prompt_sha256"]),
        answers=entry["attempts"],
        attempts=[
            Attempt(
                number=a["attempt"], generation_id=a["generation_id"],
                usage=Usage(a["prompt_tokens"], a["completion_tokens"], a["reasoning_tokens"],
                            a["cached_tokens"], Decimal(a["cost_usd"])),
                latency_ms=a["latency_ms"], valid=a["valid"], model=a["model"],
                answered_model=a["answered_model"], error=a["error"], created_at=a["created_at"],
            )
            for a in agent["attempts"]
        ],
        output=output,
    )


def _add(con: sqlite3.Connection, record: RunRecord, folder: Path) -> None:
    sheet = record.charge_sheet
    database.start_run(
        con, run_id=record.run_id, started_at=record.started_at,
        case={"defendant": sheet["defendant"], "what_happened": sheet["act"],
              "question": sheet["question"]},
        modified=record.modified, sha256=record.case_file_sha256,
    )
    calls = [database.call_outside_budget(record, r) for r in record.outside_budget]
    for role, entry in record.roles.items():
        for attempt in entry.attempts:
            valid = attempt.valid and entry.output is not None
            verdict = parse_answer(entry.output or "").section("Verdict") if valid else None
            calls.append(database.call_of_attempt(record, attempt, role, verdict))
    for call in sorted(calls, key=lambda c: str(c["created_at"])):
        database.add_call(con, call)
    database.finish_run(
        con, run_id=record.run_id, status=record.status, finished_at=str(record.finished_at),
        run_dir=str(folder), stop_reason=record.stop_reason,
    )
