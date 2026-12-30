"""Released prompt versions are kept, and G7 checks a run against the ones it used (SPEC J, M)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fakes import FakeOpenRouter
from support import (
    REPO_ROOT,
    ROLES,
    check,
    copy_repo,
    edit_json,
    gate_map,
    prompt_path,
    prompt_rel_path,
    prompt_version,
    read_text,
    run_with_fake,
    sha256_bytes,
    split_prompt,
    write_text,
)

RELEASED = Path("prompts") / "released"
NEXT = "9.9.9"


def kept(repo: Path, role: str, version: str) -> Path:
    return repo / RELEASED / role / f"{version}.md"


def good_run(tmp_path: Path) -> Path:
    result = run_with_fake(tmp_path, FakeOpenRouter())
    assert result.run_dir is not None
    return Path(result.run_dir)


def g7(run_dir: Path, repo: Path) -> Any:
    return gate_map(check(run_dir, repo_root=repo))["G7"]


def edit(path: Path, old: str, new: str) -> None:
    text = read_text(path)
    assert text.count(old) >= 1, old
    write_text(path, text.replace(old, new, 1))


def release(repo: Path, role: str, version: str) -> None:
    """A new version, released as Appendix M says: new number, new text, kept copy."""
    path = repo / prompt_rel_path(role)
    edit(path, f"version: {prompt_version(role)}", f"version: {version}")
    edit(path, "## Before you answer, check", "- A new rule.\n\n## Before you answer, check")
    write_text(kept(repo, role, version), read_text(path))


# --------------------------------------------------------------------- the kept copies


@pytest.mark.parametrize("role", ROLES)
def test_every_released_version_is_kept_and_the_current_file_is_one_of_them(role: str) -> None:
    _, _, changelog = split_prompt(read_text(prompt_path(role)))
    versions = re.findall(r"^- (\d+\.\d+\.\d+) \(", changelog, re.M)
    folder = REPO_ROOT / RELEASED / role
    assert sorted(p.name for p in folder.iterdir()) == sorted(f"{v}.md" for v in versions)
    assert kept(REPO_ROOT, role, prompt_version(role)).read_bytes() == (
        prompt_path(role).read_bytes())
    for version in versions:
        front, _, _ = split_prompt(read_text(kept(REPO_ROOT, role, version)))
        assert (front["id"], front["version"]) == (role, version)


def test_only_the_seven_roles_have_kept_copies() -> None:
    assert sorted(p.name for p in (REPO_ROOT / RELEASED).iterdir()) == sorted(ROLES)


# --------------------------------------------------------------------- G7


def test_g7_passes_an_older_run_after_a_new_version_is_released(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    for role in ROLES:
        release(repo, role, NEXT)
    result = g7(run_dir, repo)
    assert result.passed is True, result.detail


def test_g7_fails_when_a_prompt_changes_but_its_version_does_not(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    edit(repo / prompt_rel_path("judge_b"), "Read all four fairly.", "Read all four quickly.")
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "judge_b" in result.detail


@pytest.mark.parametrize("newer", [False, True], ids=["still current", "an older version"])
@pytest.mark.parametrize("old", ["Read all four fairly.", "first version, built"],
                         ids=["the body", "the changelog"])
def test_g7_fails_when_the_kept_copy_that_a_run_used_was_changed(
    tmp_path: Path, newer: bool, old: str
) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    if newer:
        release(repo, "judge_b", NEXT)
    assert g7(run_dir, repo).passed is True
    edit(kept(repo, "judge_b", prompt_version("judge_b")), old, "Something else.")
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "judge_b" in result.detail


@pytest.mark.parametrize("newer", [False, True], ids=["still current", "an older version"])
def test_g7_fails_when_the_kept_copy_that_a_run_needs_is_missing(
    tmp_path: Path, newer: bool
) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    if newer:
        release(repo, "tyrion", NEXT)
    assert g7(run_dir, repo).passed is True
    kept(repo, "tyrion", prompt_version("tyrion")).unlink()
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "tyrion" in result.detail


def test_g7_fails_when_the_current_file_differs_from_the_kept_copy_of_its_version(
    tmp_path: Path,
) -> None:
    # The run used an older version, whose kept copy is intact: G7 still fails.
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    release(repo, "judge_c", NEXT)
    assert g7(run_dir, repo).passed is True
    edit(repo / prompt_rel_path("judge_c"), "- A new rule.", "- Another new rule.")
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "judge_c" in result.detail


def test_g7_fails_when_the_same_change_is_made_to_the_file_and_its_kept_copy(
    tmp_path: Path,
) -> None:
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    for path in (repo / prompt_rel_path("jon"), kept(repo, "jon", prompt_version("jon"))):
        edit(path, "## Before you answer, check", "- A new rule.\n\n## Before you answer, check")
    assert g7(run_dir, repo).passed is False


def test_g7_fails_when_a_run_names_a_released_version_that_it_did_not_send(
    tmp_path: Path,
) -> None:
    # Every file of the run agrees on the wrong version; only the saved request shows it.
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    release(repo, "judge_a", NEXT)
    sha = sha256_bytes(kept(repo, "judge_a", NEXT).read_bytes())
    edit_json(run_dir / "run.json", lambda r: r["roles"]["judge_a"].update(
        prompt_version=NEXT, prompt_sha256=sha))
    edit_json(run_dir / "budget.json", lambda b: next(
        a for a in b["agents"] if a["role"] == "judge_a").update(prompt_version=NEXT))
    protocol = read_text(run_dir / "protocol.md")
    rows = [f"{line[:line.rindex(prompt_version('judge_a'))]}{NEXT} |"
            if line.startswith("| judge_a |") else line for line in protocol.splitlines()]
    write_text(run_dir / "protocol.md", "\n".join(rows) + "\n")
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "judge_a.1.request.json" in result.detail


def test_g7_never_looks_outside_the_kept_copies(tmp_path: Path) -> None:
    run_dir = good_run(tmp_path)
    version = "../../judges/judge_a"
    edit_json(run_dir / "run.json",
              lambda r: r["roles"]["judge_a"].__setitem__("prompt_version", version))
    result = g7(run_dir, REPO_ROOT)
    assert result.passed is False
    assert "not a version" in result.detail


def committed_runs() -> list[Path]:
    """The two real runs of December, made with version 1.0.0 of every prompt."""
    return [REPO_ROOT / "runs" / name for name in ("2026-12-28T12-36-10Z", "2026-12-29T12-55-43Z")]


@pytest.mark.parametrize("run_dir", committed_runs(), ids=lambda p: p.name)
def test_the_committed_runs_pass_every_gate(run_dir: Path) -> None:
    results = check(run_dir)
    assert [r.passed for r in results] == [True] * 9, [
        (r.gate, r.detail) for r in results if not r.passed]
    roles = json.loads(read_text(run_dir / "run.json"))["roles"]
    for role in ROLES:
        assert roles[role]["prompt_version"] == "1.0.0"
        assert sha256_bytes(kept(REPO_ROOT, role, "1.0.0").read_bytes()) == (
            roles[role]["prompt_sha256"])


def test_g7_fails_when_a_kept_copy_is_stored_under_another_version(tmp_path: Path) -> None:
    # The text and its hash are right; only the number of the kept copy is not its own.
    run_dir = good_run(tmp_path)
    repo = copy_repo(tmp_path / "repo")
    write_text(kept(repo, "judge_a", NEXT), read_text(repo / prompt_rel_path("judge_a")))
    edit_json(run_dir / "run.json", lambda r: r["roles"]["judge_a"].update(prompt_version=NEXT))
    result = g7(run_dir, repo)
    assert result.passed is False
    assert "says that it is version" in result.detail
