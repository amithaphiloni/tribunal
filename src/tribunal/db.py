"""The local SQLite database (SPEC Appendix H.6).

The run folder is the evidence; the database indexes the same runs for the website
and must agree with the files (gate G6). Costs are stored as decimal text.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS charge_sheets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    defendant TEXT NOT NULL,
    act TEXT NOT NULL,
    question TEXT NOT NULL,
    modified INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    charge_sheet_id INTEGER REFERENCES charge_sheets(id),
    status TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    run_dir TEXT,
    stop_reason TEXT
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id),
    role TEXT NOT NULL,
    kind TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    model TEXT,
    prompt_version TEXT,
    generation_id TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    reasoning_tokens INTEGER,
    cached_tokens INTEGER,
    cost_usd TEXT,
    latency_ms INTEGER,
    valid INTEGER NOT NULL DEFAULT 0,
    verdict TEXT,
    error TEXT,
    created_at TEXT
);
"""


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()


@dataclass(frozen=True)
class CallRow:
    run_id: str
    role: str
    kind: str
    attempt: int
    model: str
    prompt_version: str
    generation_id: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    reasoning_tokens: int | None
    cached_tokens: int | None
    cost_usd: Decimal | None
    latency_ms: int | None
    valid: bool
    verdict: str | None
    error: str | None
    created_at: str


def start_run(
    path: Path,
    *,
    run_id: str,
    started_at: str,
    defendant: str,
    act: str,
    question: str,
    modified: bool,
    sha256: str,
) -> None:
    """Write the run's charge sheet and runs row, or take over a runs row that the
    website already made with this run_id (it keeps its charge sheet)."""
    with connect(path) as con:
        existing = con.execute("SELECT id FROM runs WHERE id = ?", (run_id,)).fetchone()
        if existing is not None:
            con.execute(
                "UPDATE runs SET status = 'running', started_at = ? WHERE id = ?",
                (started_at, run_id),
            )
            return
        cur = con.execute(
            "INSERT INTO charge_sheets (created_at, defendant, act, question, modified, sha256)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (started_at, defendant, act, question, int(modified), sha256),
        )
        con.execute(
            "INSERT INTO runs (id, charge_sheet_id, status, started_at, finished_at, run_dir,"
            " stop_reason) VALUES (?, ?, 'running', ?, NULL, '', NULL)",
            (run_id, cur.lastrowid, started_at),
        )


def finish_run(
    path: Path, *, run_id: str, status: str, finished_at: str, run_dir: str,
    stop_reason: str | None,
) -> None:
    with connect(path) as con:
        con.execute(
            "UPDATE runs SET status = ?, finished_at = ?, run_dir = ?, stop_reason = ?"
            " WHERE id = ?",
            (status, finished_at, run_dir, stop_reason, run_id),
        )


def add_call(path: Path, row: CallRow) -> None:
    with connect(path) as con:
        con.execute(
            "INSERT INTO calls (run_id, role, kind, attempt, model, prompt_version,"
            " generation_id, prompt_tokens, completion_tokens, reasoning_tokens, cached_tokens,"
            " cost_usd, latency_ms, valid, verdict, error, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row.run_id, row.role, row.kind, row.attempt, row.model, row.prompt_version,
                row.generation_id, row.prompt_tokens, row.completion_tokens,
                row.reasoning_tokens, row.cached_tokens,
                None if row.cost_usd is None else str(row.cost_usd),
                row.latency_ms, int(row.valid), row.verdict, row.error, row.created_at,
            ),
        )


def calls_with_generation(path: Path, run_id: str) -> list[dict[str, Any]]:
    """The calls rows G6 compares with budget.json (H.6, J)."""
    with connect(path) as con:
        rows = con.execute(
            "SELECT * FROM calls WHERE run_id = ? AND generation_id IS NOT NULL ORDER BY id",
            (run_id,),
        ).fetchall()
    return [dict(r) for r in rows]
