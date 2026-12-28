"""The command line (SPEC Appendix N.1). It holds no Tribunal logic of its own."""

import os
import re
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from tribunal.core import run_case
from tribunal.errors import SetupError
from tribunal.gates import check_run
from tribunal.setup import is_modified, read_yaml
from tribunal.web import create_app

SETUP_ERROR = 3
RENDER_PORT = 10000  # Render's default when it sets no PORT
KEY_NAME = "OPENROUTER_API_KEY"
DATABASE = Path("data/tribunal.db")
OFFICIAL_SHEET = Path("specs/charge_sheet.yaml")
KEY_LINE = re.compile(rf"^\s*(?:export\s+)?{KEY_NAME}\s*=(.*)$", re.MULTILINE)

app = typer.Typer(help="Tribunal: seven agents, three independent rulings.", no_args_is_help=True)


def read_key(folder: Path) -> str:
    """The key from the environment, or else from the .env file; empty if neither has one."""
    if key := os.environ.get(KEY_NAME, "").strip():
        return key
    env_file = folder / ".env"
    if not env_file.is_file():
        return ""
    match = KEY_LINE.search(env_file.read_text(encoding="utf-8-sig"))
    return match.group(1).strip().strip("\"'").strip() if match else ""


@app.command()
def run(
    config: Annotated[Path, typer.Option("--config")] = Path("config/tribunal.yaml"),
    charge_sheet: Annotated[Path, typer.Option("--charge-sheet")] = OFFICIAL_SHEET,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    """Run one full case (uses the free quota)."""
    root = Path.cwd()
    try:
        sheet = read_yaml(charge_sheet)
        result = run_case(
            sheet, repo_root=root, config_path=config, runs_dir=runs_dir, db_path=DATABASE,
            api_key=read_key(root), modified=is_modified(sheet, read_yaml(OFFICIAL_SHEET)),
        )
    except SetupError as e:
        typer.echo(f"Setup error: {e}", err=True)
        raise typer.Exit(SETUP_ERROR) from e
    typer.echo(f"Status: {result.status}")
    if result.stop_reason:
        typer.echo(f"Reason: {result.stop_reason}")
    if result.run_dir:
        typer.echo(f"Run folder: {result.run_dir}")
    raise typer.Exit(result.exit_code)


@app.command()
def check(
    run_dir: Annotated[Path, typer.Argument()],
    db: Annotated[Path | None, typer.Option("--db")] = None,
) -> None:
    """Run the gates G1-G9 on a run folder."""
    results = check_run(run_dir, repo_root=Path.cwd(), db_path=db)
    for result in results:
        typer.echo(f"{result.gate} PASS" if result.passed else f"{result.gate} FAIL: "
                   f"{result.detail}")
        if result.passed and result.detail:
            typer.echo(f"note: {result.detail}")
    raise typer.Exit(0 if all(r.passed for r in results) else 1)


@app.command()
def serve(port: Annotated[int, typer.Option("--port")] = 8000) -> None:
    """Start the website: on this computer only, or for everyone when hosted on Render."""
    root = Path.cwd()
    host = "127.0.0.1"
    on_render = os.environ.get("RENDER") == "true"  # only Render sets it (SPEC H.7)
    if on_render:
        host = "0.0.0.0"  # noqa: S104 (Render needs it, and public mode is on)
        port = int(os.environ.get("PORT") or RENDER_PORT)
    try:
        site = create_app(
            repo_root=root, config_path=Path("config/tribunal.yaml"), runs_dir=Path("runs"),
            db_path=DATABASE, api_key=read_key(root), public=on_render,
        )
    except SetupError as e:
        typer.echo(f"Setup error: {e}", err=True)
        raise typer.Exit(SETUP_ERROR) from e
    if not on_render:
        typer.echo(f"The Tribunal is at http://{host}:{port} (Ctrl+C stops it)")
    # One process, whatever the host suggests: only then is one trial heard at a time.
    uvicorn.run(site, host=host, port=port, workers=1)
