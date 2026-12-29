"""Hosting on Render (SPEC criterion 17, Appendices H.7 and N.1)."""

from __future__ import annotations

import inspect
import re
from pathlib import Path
from typing import Any

import pytest
import typer
import uvicorn
import yaml
from fastapi.testclient import TestClient
from support import KEY, REPO_ROOT, copy_repo, read_text, write_config
from typer.testing import CliRunner


@pytest.fixture
def served(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """What the server was configured with. It never really listens."""
    work = copy_repo(tmp_path / "work")
    write_config(work)
    monkeypatch.chdir(work)
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    for name in ("RENDER", "PORT", "WEB_CONCURRENCY"):
        monkeypatch.delenv(name, raising=False)
    captured: list[dict[str, Any]] = []
    original = uvicorn.Config.__init__
    signature = inspect.signature(original)

    def spy(self: Any, *args: Any, **kwargs: Any) -> None:
        original(self, *args, **kwargs)
        bound = signature.bind(self, *args, **kwargs)
        bound.apply_defaults()
        captured.append({**bound.arguments, "workers": self.workers})

    def no_serve(self: Any, sockets: Any = None) -> None:
        self.started = True

    monkeypatch.setattr(uvicorn.Config, "__init__", spy)
    monkeypatch.setattr(uvicorn.Server, "run", no_serve)
    return captured


def serve(*args: str) -> Any:
    from tribunal.cli import app

    return CliRunner().invoke(app, ["serve", *args], catch_exceptions=False)


def is_public(config: dict[str, Any]) -> bool:
    with TestClient(config["app"]) as client:
        return "<textarea" not in client.get("/").text


def test_on_render_the_site_is_public_on_renders_address_and_port(
    served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("PORT", "10123")
    serve("--port", "8123")
    assert (served[-1]["host"], served[-1]["port"]) == ("0.0.0.0", 10123)  # noqa: S104
    assert is_public(served[-1])


def test_on_render_the_port_defaults_to_10000(
    served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER", "true")
    serve()
    assert served[-1]["port"] == 10000


@pytest.mark.parametrize("value", [None, "", "false", "1", "yes"])
def test_anywhere_else_the_site_is_local(
    served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    # Criterion 17: PORT alone, or another value of RENDER, opens nothing.
    monkeypatch.setenv("PORT", "10123")
    if value is not None:
        monkeypatch.setenv("RENDER", value)
    serve()
    assert (served[-1]["host"], served[-1]["port"]) == ("127.0.0.1", 8000)
    assert not is_public(served[-1])


def test_one_process_serves_whatever_the_host_suggests(
    served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("WEB_CONCURRENCY", "4")
    result = serve()
    assert result.exit_code == 0
    assert served[-1]["workers"] == 1


def test_serve_has_no_option_to_open_the_site_by_hand() -> None:
    # Read from the command itself: the help text hides hidden options, and it is coloured on
    # GitHub, which splits the names.
    from tribunal.cli import app

    command = typer.main.get_command(app).commands["serve"]  # type: ignore[attr-defined]
    names = {name for p in command.params for name in (*p.opts, *p.secondary_opts)}
    assert names == {"--port"}


def test_the_server_starts_without_a_key(
    served: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.setenv("RENDER", "true")
    assert serve().exit_code == 0
    with TestClient(served[-1]["app"]) as client:
        assert "no OpenRouter key" in client.get("/").text


def test_a_broken_setup_is_a_setup_error(served: list[dict[str, Any]]) -> None:
    Path("specs/charge_sheet.yaml").unlink()
    result = serve()
    assert result.exit_code == 3
    assert served == []


# --------------------------------------------------------------------- render.yaml


def blueprint() -> dict[str, Any]:
    data = yaml.safe_load(read_text(REPO_ROOT / "render.yaml"))
    assert isinstance(data, dict)
    return data


def test_render_yaml_describes_one_free_web_service_and_nothing_else() -> None:
    data = blueprint()
    assert set(data) == {"services"}
    assert len(data["services"]) == 1
    service = data["services"][0]
    assert (service["type"], service["runtime"], service["plan"]) == ("web", "python", "free")
    assert service["healthCheckPath"] == "/health"
    assert service["branch"] == "main"
    assert not {"disk", "scaling", "numInstances"} & set(service), "these cost money"
    assert "tribunal serve" in service["startCommand"]


def test_render_yaml_holds_no_key() -> None:
    variables = {v["key"]: v for v in blueprint()["services"][0]["envVars"]}
    assert variables["OPENROUTER_API_KEY"] == {"key": "OPENROUTER_API_KEY", "sync": False}
    assert "RENDER" not in variables, "only Render itself sets it"
    assert re.fullmatch(r"3\.\d+\.\d+", variables["PYTHON_VERSION"]["value"])
    assert "sk-or-" not in read_text(REPO_ROOT / "render.yaml")
