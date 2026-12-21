"""Running one case (SPEC Appendix N.2). Phase 3a: interface only, not built yet."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

Status = Literal["complete", "incomplete", "aborted"]


@dataclass(frozen=True)
class RunResult:
    status: Status
    exit_code: int
    run_dir: Path | None
    stop_reason: str | None


def run_case(
    charge_sheet: Mapping[str, Any],
    *,
    repo_root: Path,
    config_path: Path,
    runs_dir: Path,
    db_path: Path | None,
    api_key: str,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    clock: Callable[[], float] | None = None,
    modified: bool = False,
    run_id: str | None = None,
) -> RunResult:
    raise NotImplementedError("Phase 3b")
