"""The SQLite index of runs (SPEC Appendix H.6). The run folder stays the evidence."""

import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from tribunal.record import Attempt, RunRecord, plain_decimal
from tribunal.roles import kind_of

SCHEMA = """
CREATE TABLE IF NOT EXISTS charge_sheets (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    defendant TEXT NOT NULL,
    act TEXT NOT NULL,
    question TEXT NOT NULL,
    modified INTEGER NOT NULL CHECK (modified IN (0, 1)),
    sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    charge_sheet_id INTEGER NOT NULL REFERENCES charge_sheets (id),
    status TEXT NOT NULL CHECK (status IN ('running', 'complete', 'incomplete', 'aborted')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    run_dir TEXT NOT NULL,
    stop_reason TEXT
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES runs (id),
    role TEXT NOT NULL,
    kind TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    model TEXT NOT NULL,
    answered_model TEXT,
    prompt_version TEXT NOT NULL,
    generation_id TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    reasoning_tokens INTEGER,
    cached_tokens INTEGER,
    cost_usd TEXT,
    latency_ms INTEGER,
    valid INTEGER NOT NULL CHECK (valid IN (0, 1)),
    verdict TEXT CHECK (verdict IN ('JUSTIFIED', 'NOT JUSTIFIED')),
    error TEXT,
    created_at TEXT NOT NULL
);
"""


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """One transaction: everything inside is stored together, or not at all."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    try:
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        columns = {row["name"] for row in con.execute("PRAGMA table_info(calls)")}
        if "answered_model" not in columns:  # a database made before SPEC 0.9.0
            con.execute("ALTER TABLE calls ADD COLUMN answered_model TEXT")
        con.execute("PRAGMA foreign_keys = ON")
        with con:
            yield con
    finally:
        con.close()


def start_run(con: sqlite3.Connection, *, run_id: str, started_at: str, case: Mapping[str, Any],
              modified: bool, sha256: str) -> None:
    """Store the charge sheet and the run, unless the website already stored them."""
    if con.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone():
        con.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))
        return
    sheet_id = con.execute(
        "INSERT INTO charge_sheets (created_at, defendant, act, question, modified, sha256) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (started_at, case["defendant"], case["what_happened"], case["question"], int(modified),
         sha256),
    ).lastrowid
    con.execute(
        "INSERT INTO runs (id, charge_sheet_id, status, started_at, run_dir) "
        "VALUES (?, ?, 'running', ?, '')",
        (run_id, sheet_id, started_at),
    )


def finish_run(con: sqlite3.Connection, *, run_id: str, status: str, finished_at: str,
               run_dir: str, stop_reason: str | None) -> None:
    con.execute(
        "UPDATE runs SET status = ?, finished_at = ?, run_dir = ?, stop_reason = ? WHERE id = ?",
        (status, finished_at, run_dir, stop_reason, run_id),
    )


def add_call(con: sqlite3.Connection, call: Mapping[str, Any]) -> None:
    con.execute(
        "INSERT INTO calls (run_id, role, kind, attempt, model, answered_model, prompt_version, "
        "generation_id, prompt_tokens, completion_tokens, reasoning_tokens, cached_tokens, "
        "cost_usd, latency_ms, valid, verdict, error, created_at) VALUES (:run_id, :role, :kind, "
        ":attempt, :model, :answered_model, :prompt_version, :generation_id, :prompt_tokens, "
        ":completion_tokens, :reasoning_tokens, :cached_tokens, :cost_usd, :latency_ms, :valid, "
        ":verdict, :error, :created_at)",
        dict(call),
    )


def call_of_attempt(run: RunRecord, attempt: Attempt, role: str,
                    verdict: str | None) -> dict[str, Any]:
    """The row of an answer whose cost is known."""
    usage = attempt.usage
    return {
        "run_id": run.run_id, "role": role, "kind": kind_of(role), "attempt": attempt.number,
        "model": attempt.model, "answered_model": attempt.answered_model,
        "prompt_version": run.roles[role].prompt.version, "generation_id": attempt.generation_id,
        "prompt_tokens": usage.prompt_tokens, "completion_tokens": usage.completion_tokens,
        "reasoning_tokens": usage.reasoning_tokens, "cached_tokens": usage.cached_tokens,
        "cost_usd": plain_decimal(usage.cost), "latency_ms": attempt.latency_ms,
        "valid": int(attempt.valid), "verdict": verdict, "error": attempt.error,
        "created_at": attempt.created_at,
    }


def call_outside_budget(run: RunRecord, request: Mapping[str, Any]) -> dict[str, Any]:
    """The row of a request without figures (`requests_outside_budget`, C.2)."""
    return {
        **request, "run_id": run.run_id, "kind": kind_of(request["role"]),
        "prompt_version": run.roles[request["role"]].prompt.version,
        "prompt_tokens": None, "completion_tokens": None, "reasoning_tokens": None,
        "cached_tokens": None, "cost_usd": None, "valid": 0, "verdict": None,
    }
