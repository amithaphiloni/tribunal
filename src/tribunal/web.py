"""The local website (SPEC Appendices H and N.5). Phase 3a: interface only."""

from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx
from fastapi import FastAPI


def create_app(
    *,
    repo_root: Path,
    config_path: Path,
    runs_dir: Path,
    db_path: Path,
    api_key: str | None,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    clock: Callable[[], float] | None = None,
    run_in_background: bool = True,
) -> FastAPI:
    raise NotImplementedError("Phase 3c")
