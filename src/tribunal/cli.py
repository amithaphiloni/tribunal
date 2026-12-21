"""The command line (SPEC Appendix N.1). Phase 3a: interface only."""

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer(help="Tribunal: seven agents, three independent rulings.", no_args_is_help=True)


@app.command()
def run(
    config: Annotated[Path, typer.Option("--config")] = Path("config/tribunal.yaml"),
    charge_sheet: Annotated[Path, typer.Option("--charge-sheet")] = Path("specs/charge_sheet.yaml"),
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    """Run one full case (uses the free quota)."""
    raise NotImplementedError("Phase 3b")


@app.command()
def check(
    run_dir: Annotated[Path, typer.Argument()],
    db: Annotated[Path | None, typer.Option("--db")] = None,
) -> None:
    """Run the gates G1-G9 on a run folder."""
    raise NotImplementedError("Phase 3b")


@app.command()
def serve(port: Annotated[int, typer.Option("--port")] = 8000) -> None:
    """Start the website on 127.0.0.1."""
    raise NotImplementedError("Phase 3c")
