"""The checks on GitHub (SPEC Part 4): every pull request and `main`, no secrets, read-only."""

from __future__ import annotations

import re
from typing import Any

import yaml
from support import REPO_ROOT, read_text

FOLDER = REPO_ROOT / ".github" / "workflows"


def workflow() -> dict[Any, Any]:
    data = yaml.safe_load(read_text(FOLDER / "checks.yml"))
    assert isinstance(data, dict)
    return data


def steps() -> list[dict[str, Any]]:
    return [step for job in workflow()["jobs"].values() for step in job["steps"]]


def test_the_checks_run_on_every_pull_request_and_on_main() -> None:
    events = workflow()[True]  # YAML 1.1 reads the word `on` as true
    assert set(events) == {"pull_request", "push"}, "pull_request_target would expose more"
    assert not events["pull_request"], "no filter: every pull request is checked"
    assert events["push"] == {"branches": ["main"]}


def test_all_three_tools_run_and_none_may_fail_quietly() -> None:
    commands = [step["run"] for step in steps() if "run" in step]
    for command in ("uv run --frozen ruff check .", "uv run --frozen mypy src",
                    "uv run --frozen pytest"):
        assert any(c.startswith(command) for c in commands), command
    assert not re.search(r"continue-on-error|\|\| true", read_text(FOLDER / "checks.yml"))


def test_the_checks_have_no_secret_and_can_only_read() -> None:
    assert sorted(p.name for p in FOLDER.iterdir()) == ["checks.yml"]
    text = read_text(FOLDER / "checks.yml")
    assert "secrets" not in "\n".join(
        line for line in text.splitlines() if not line.strip().startswith("#"))
    assert "OPENROUTER" not in text
    assert workflow()["permissions"] == {"contents": "read"}
    assert all("permissions" not in job for job in workflow()["jobs"].values())
    checkout = next(s for s in steps() if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["persist-credentials"] is False


def test_actions_are_pinned_and_versions_match_the_host() -> None:
    used = [step["uses"] for step in steps() if "uses" in step]
    assert used
    for action in used:
        assert re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", action), action
    host = yaml.safe_load(read_text(REPO_ROOT / "render.yaml"))["services"][0]["envVars"]
    versions = {v["key"]: v.get("value") for v in host}
    setup = next(s for s in steps() if "setup-uv" in s.get("uses", ""))["with"]
    assert setup["version"] == versions["UV_VERSION"]
    assert setup["python-version"] == versions["PYTHON_VERSION"]


def test_the_security_checks_run_in_the_job_that_blocks_a_merge() -> None:
    # Part 4: the rule for `main` names one job, so a check in another job would block nothing.
    assert [job["name"] for job in workflow()["jobs"].values()] == ["pytest, ruff and mypy"]
    commands = [step["run"] for step in steps() if "run" in step]
    history = "uv run --frozen python .githooks/search_history.py"
    assert history in commands
    checkout = next(s for s in steps() if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["fetch-depth"] == 0, "the whole history"
    assert any(c.startswith("uv audit --frozen") for c in commands)
    assert not re.search(r"--ignore|--no-dev|--no-group", "\n".join(commands))
    runs = next(c for c in commands if "tribunal check" in c)
    assert "for run in runs/*/" in runs
    assert 'tribunal check "$run" || failed=1' in runs
    assert runs.strip().endswith("done\nexit $failed"), "a failed gate fails the job"
    assert "uv run --frozen python .githooks/check_released.py" in commands
    # A failing step must not hide the result of the ones after it (the first is ruff).
    after_ruff = steps()[4:]
    assert len(after_ruff) == 6
    assert all(step["if"] == "${{ !cancelled() }}" for step in after_ruff)
