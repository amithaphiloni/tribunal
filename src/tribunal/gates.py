"""Verification gates G1-G9 (SPEC Appendices J and N.4). Phase 3a: interface only."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GateResult:
    gate: str
    passed: bool
    detail: str


def check_run(run_dir: Path, *, repo_root: Path, db_path: Path | None = None) -> list[GateResult]:
    raise NotImplementedError("Phase 3b")
