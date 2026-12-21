"""The command line (SPEC Appendix N.1).

All commands treat the current folder as the repo root. The key comes from the
environment variable OPENROUTER_API_KEY, or else from that line of ./.env; it is
never printed.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from tribunal.errors import SetupError

app = typer.Typer(help="Tribunal: seven agents, three independent rulings.", no_args_is_help=True)

DB_PATH = Path("data") / "tribunal.db"


def read_key(folder: Path) -> str:
    """N.1: the environment first; an empty value counts as unset, so ./.env is read."""
    key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if key:
        return key
    env_file = folder / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and name.strip() == "OPENROUTER_API_KEY":
                return value.strip().strip("'\"")
    return ""


def _load_charge_sheet(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise SetupError(f"charge sheet: cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SetupError(f"charge sheet: {path} is not a mapping")
    return data


@app.command()
def run(
    config: Annotated[Path, typer.Option("--config")] = Path("config/tribunal.yaml"),
    charge_sheet: Annotated[Path, typer.Option("--charge-sheet")] = Path("specs/charge_sheet.yaml"),
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    """Run one full case (uses 7 to 21 of the free daily requests)."""
    from tribunal.core import run_case

    root = Path.cwd()
    try:
        key = read_key(root)
        if not key:
            raise SetupError(
                "no OpenRouter key: put OPENROUTER_API_KEY=... in .env (never in the repo)"
            )
        result = run_case(
            _load_charge_sheet(charge_sheet), repo_root=root, config_path=config,
            runs_dir=runs_dir, db_path=root / DB_PATH, api_key=key,
        )
    except SetupError as exc:
        typer.echo(f"Setup error: {exc}", err=True)
        raise typer.Exit(3) from exc
    if result.run_dir is not None:
        typer.echo(f"Run folder: {result.run_dir}")
    typer.echo(f"Status: {result.status}")
    if result.stop_reason:
        typer.echo(f"Stop reason: {result.stop_reason}")
    raise typer.Exit(result.exit_code)


@app.command()
def check(
    run_dir: Annotated[Path, typer.Argument()],
    db: Annotated[Path | None, typer.Option("--db")] = None,
) -> None:
    """Run the gates G1-G9 on a run folder."""
    from tribunal.gates import check_run

    results = check_run(run_dir, repo_root=Path.cwd(), db_path=db)
    for r in results:
        typer.echo(f"{r.gate} PASS" if r.passed else f"{r.gate} FAIL: {r.detail}")
    raise typer.Exit(0 if all(r.passed for r in results) else 1)


@app.command()
def serve(port: Annotated[int, typer.Option("--port")] = 8000) -> None:
    """Start the website on 127.0.0.1 (this computer only)."""
    import uvicorn

    from tribunal.web import create_app

    root = Path.cwd()
    application = create_app(
        repo_root=root, config_path=root / "config" / "tribunal.yaml", runs_dir=root / "runs",
        db_path=root / DB_PATH, api_key=read_key(root) or None,
    )
    uvicorn.Server(uvicorn.Config(application, host="127.0.0.1", port=port)).run()
