"""The command line (SPEC Appendix N.1, Appendix E exit codes, Part 3 key handling).

`tribunal run` takes no transport, so these tests route httpx's real transports to the
fake OpenRouter (and block the synchronous one): nothing can reach the network, even
if the code found a key somewhere. Every run happens in a temporary working folder
that holds a copy of specs/, prompts/ and a config, and no .env unless a test adds one.
"""

from __future__ import annotations

import asyncio
import inspect
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
import yaml
from fakes import FakeOpenRouter, FakeSleep
from support import (
    GOOD,
    KEY,
    OTHER_MODEL,
    REPO_ROOT,
    copy_repo,
    db_execute,
    folder_is_empty,
    load_charge_sheet,
    read_text,
    replace_in_outputs,
    run_with_fake,
    write_config,
    write_text,
)
from typer.testing import CliRunner

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)

GATE_LINE = re.compile(r"^G([1-9]) (PASS|FAIL: \S.*)$")


@dataclass
class CliEnv:
    work: Path
    fake: FakeOpenRouter
    sleep: FakeSleep


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CliEnv:
    """A working folder and a fake network. Prepares only; calls no code under src/."""
    work = copy_repo(tmp_path / "work")
    write_config(work)
    monkeypatch.chdir(work)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    fake = FakeOpenRouter()

    async def routed(self: Any, request: httpx.Request) -> httpx.Response:
        return await fake.transport.handle_async_request(request)

    def blocked(self: Any, request: httpx.Request) -> httpx.Response:
        raise AssertionError("a synchronous network request was attempted in a test")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", routed)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)
    sleep = FakeSleep()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    return CliEnv(work, fake, sleep)


def invoke(args: list[str], env: dict[str, str | None] | None = None) -> Any:
    from tribunal.cli import app

    return CliRunner().invoke(app, args, catch_exceptions=False, env=env)


def gate_lines(output: str) -> list[str]:
    return [ln.strip() for ln in output.splitlines() if re.match(r"^G\d", ln.strip())]


def make_run(tmp_path: Path) -> Path:
    result = run_with_fake(tmp_path, FakeOpenRouter())
    assert result.status == "complete"
    return Path(result.run_dir)


def run_folders(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_dir()) if folder.exists() else []


# --------------------------------------------------------------------- tribunal check


def test_check_prints_one_pass_line_per_gate_and_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = make_run(tmp_path)
    monkeypatch.chdir(REPO_ROOT)
    result = invoke(["check", str(run_dir)])
    assert result.exit_code == 0, result.output
    assert gate_lines(result.output) == [f"G{i} PASS" for i in range(1, 10)]


def test_check_with_the_database_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_dir = make_run(tmp_path)
    monkeypatch.chdir(REPO_ROOT)
    result = invoke(["check", str(run_dir), "--db", str(tmp_path / "tribunal.db")])
    assert result.exit_code == 0, result.output
    assert gate_lines(result.output) == [f"G{i} PASS" for i in range(1, 10)]


def test_check_reports_a_failing_gate_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = make_run(tmp_path)
    assert replace_in_outputs(run_dir, "NOT JUSTIFIED", "Not justified.") > 0
    monkeypatch.chdir(REPO_ROOT)
    result = invoke(["check", str(run_dir)])
    assert result.exit_code == 1
    lines = gate_lines(result.output)
    assert len(lines) == 9
    for i, line in enumerate(lines, start=1):
        m = GATE_LINE.match(line)
        assert m and m.group(1) == str(i), line
    assert lines[0].startswith("G1 FAIL: ")


def test_check_compares_the_database_when_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = make_run(tmp_path)
    db = tmp_path / "tribunal.db"
    db_execute(db, "UPDATE calls SET completion_tokens = completion_tokens + 3")
    monkeypatch.chdir(REPO_ROOT)
    result = invoke(["check", str(run_dir), "--db", str(db)])
    assert result.exit_code == 1
    lines = gate_lines(result.output)
    assert lines[5].startswith("G6 FAIL: ")
    without_db = invoke(["check", str(run_dir)])
    assert without_db.exit_code == 0


# --------------------------------------------------------------------- tribunal run


def test_run_without_a_key_exits_3_before_any_request(cli_env: CliEnv) -> None:
    result = invoke(["run"], env={"OPENROUTER_API_KEY": None})
    assert result.exit_code == 3
    assert cli_env.fake.requests == []
    assert folder_is_empty(cli_env.work / "runs")


def test_run_with_an_empty_key_exits_3_before_any_request(cli_env: CliEnv) -> None:
    # N.1: an empty key counts as missing (no .env here).
    result = invoke(["run"], env={"OPENROUTER_API_KEY": ""})
    assert result.exit_code == 3
    assert cli_env.fake.requests == []
    assert folder_is_empty(cli_env.work / "runs")


def test_an_empty_key_variable_falls_back_to_the_env_file(cli_env: CliEnv) -> None:
    # N.1 (0.6.0): an empty OPENROUTER_API_KEY is treated as unset, so ./.env is read.
    write_text(cli_env.work / ".env", f"OPENROUTER_API_KEY={KEY}\n")
    result = invoke(["run"], env={"OPENROUTER_API_KEY": ""})
    assert result.exit_code == 0, result.output
    chats = cli_env.fake.chat_requests()
    assert len(chats) == 7
    assert all(r.headers.get("authorization") == f"Bearer {KEY}" for r in chats)
    assert KEY not in result.output


def test_run_with_an_empty_key_in_the_env_file_exits_3(cli_env: CliEnv) -> None:
    # N.1: the key from ./.env, and an empty key counts as missing.
    write_text(cli_env.work / ".env", "OPENROUTER_API_KEY=\n")
    result = invoke(["run"], env={"OPENROUTER_API_KEY": None})
    assert result.exit_code == 3
    assert cli_env.fake.requests == []
    assert folder_is_empty(cli_env.work / "runs")


def test_check_uses_the_current_directory_as_the_repo_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # N.1: all three commands treat the current directory as the repo root. A copy of
    # the repo whose prompt has changed since the run makes G7 fail there.
    run_dir = make_run(tmp_path)
    other = copy_repo(tmp_path / "other")
    prompt = other / "prompts" / "judges" / "judge_c.md"
    write_text(prompt, read_text(prompt).replace("version: 1.0.0", "version: 1.0.1", 1))
    monkeypatch.chdir(other)
    result = invoke(["check", str(run_dir)])
    assert result.exit_code == 1
    lines = gate_lines(result.output)
    assert lines[6].startswith("G7 FAIL: ")
    monkeypatch.chdir(REPO_ROOT)
    assert invoke(["check", str(run_dir)]).exit_code == 0


def test_run_completes_exits_0_and_prints_the_run_folder(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    result = invoke(["run"])
    assert result.exit_code == 0, result.output
    folders = run_folders(cli_env.work / "runs")
    assert len(folders) == 1
    assert folders[0].name in result.output
    for name in ("protocol.md", "protocol.html", "budget.json", "run.json"):
        assert (folders[0] / name).is_file()
    assert cli_env.fake.chat_count() == 7
    assert KEY not in result.output


def test_run_reads_the_key_from_the_local_env_file(
    cli_env: CliEnv,
) -> None:
    write_text(cli_env.work / ".env", f"OPENROUTER_API_KEY={KEY}\n")
    result = invoke(["run"], env={"OPENROUTER_API_KEY": None})
    assert result.exit_code == 0, result.output
    chats = cli_env.fake.chat_requests()
    assert len(chats) == 7
    assert all(r.headers.get("authorization") == f"Bearer {KEY}" for r in chats)
    assert KEY not in result.output


def test_run_options_choose_config_charge_sheet_and_runs_dir(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    cli_env.fake.set_price(OTHER_MODEL, "0", "0")
    config = write_config(cli_env.work / "alt", model=OTHER_MODEL)
    cs = load_charge_sheet()
    cs["case"]["question"] = "Was Jon Snow right to act alone in the throne room?"
    sheet = cli_env.work / "alt" / "sheet.yaml"
    write_text(sheet, yaml.safe_dump(cs, allow_unicode=True, sort_keys=False))
    out_dir = cli_env.work / "elsewhere"
    result = invoke(["run", "--config", str(config), "--charge-sheet", str(sheet),
                     "--runs-dir", str(out_dir)])
    assert result.exit_code == 0, result.output
    assert len(run_folders(out_dir)) == 1
    assert folder_is_empty(cli_env.work / "runs")
    for rec in cli_env.fake.chat_requests():
        assert rec.json["model"] == OTHER_MODEL
        assert "Was Jon Snow right to act alone" in str(rec.messages[0].get("content"))


def test_run_with_a_judge_that_never_rules_exits_1(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    cli_env.fake.script("judge_b", "No sections, attempt 1.", "No sections, attempt 2.",
                        "No sections, attempt 3.", GOOD["judge_b"])
    result = invoke(["run"])
    assert result.exit_code == 1
    assert cli_env.fake.chat_count("judge_b") == 3


def test_run_with_too_little_free_quota_exits_2(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    cli_env.fake.key_status = 3
    result = invoke(["run"])
    assert result.exit_code == 2
    assert cli_env.fake.chat_count() == 0


def test_run_with_a_charge_sheet_without_a_question_exits_3(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    cs = load_charge_sheet()
    del cs["case"]["question"]
    sheet = cli_env.work / "no_question.yaml"
    write_text(sheet, yaml.safe_dump(cs, allow_unicode=True, sort_keys=False))
    result = invoke(["run", "--charge-sheet", str(sheet)])
    assert result.exit_code == 3
    assert cli_env.fake.chat_count() == 0
    assert folder_is_empty(cli_env.work / "runs")


def test_run_with_a_model_not_set_exits_3(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    write_config(cli_env.work, model=None)
    result = invoke(["run"])
    assert result.exit_code == 3
    assert cli_env.fake.chat_count() == 0


# --------------------------------------------------------------------- tribunal serve


@pytest.mark.parametrize(("args", "port"), [([], 8000), (["--port", "8123"], 8123)])
def test_serve_binds_to_127_0_0_1_only(
    cli_env: CliEnv, monkeypatch: pytest.MonkeyPatch, args: list[str], port: int
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    captured: list[dict[str, Any]] = []
    original_init = uvicorn.Config.__init__
    signature = inspect.signature(original_init)

    def spy_init(self: Any, *a: Any, **kw: Any) -> None:
        bound = signature.bind(self, *a, **kw)
        bound.apply_defaults()
        captured.append(dict(bound.arguments))
        original_init(self, *a, **kw)

    def no_serve(self: Any, sockets: Any = None) -> None:
        self.started = True

    monkeypatch.setattr(uvicorn.Config, "__init__", spy_init)
    monkeypatch.setattr(uvicorn.Server, "run", no_serve)
    invoke(["serve", *args])
    assert captured, "the server was not configured through uvicorn"
    assert all(c["host"] == "127.0.0.1" for c in captured)
    assert captured[-1]["port"] == port
    assert cli_env.fake.chat_count() == 0
