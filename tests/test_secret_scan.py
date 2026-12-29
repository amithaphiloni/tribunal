"""The search for secrets in the whole Git history (SPEC Part 4).

Every secret here is made up, and put together while the test runs, so that this file does not
hold one itself.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from support import REPO_ROOT

SCRIPT = REPO_ROOT / ".githooks" / "search_history.py"
FAKE_KEY = "sk-or-" + "v1-" + "0123456789abcdef" * 4
SECRETS = {
    "OpenRouter key": FAKE_KEY,
    "GitHub token": "ghp_" + "A1b2" * 9,
    "GitHub token (fine-grained)": "github_" + "pat_" + "A1b2" * 9,
    "OpenRouter account ID": "user_" + "A1b2" * 7,
    "AWS access key": "AKIA" + "ABCD" * 4,
    "Google API key": "AIza" + "A1b2C" * 7,
    "Render key": "rnd_" + "A1b2" * 7,
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
}


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(  # noqa: S603 (fixed words, in a folder of the test)
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",  # noqa: S607
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=none", *args],
        cwd=repo, capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout.strip()


def commit(repo: Path, name: str, data: str | bytes, message: str = "A change") -> str:
    (repo / name).write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    git(repo, "add", "-f", name)
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    folder = tmp_path / "repo"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    commit(folder, "readme.md", "Nothing secret here.\n")
    return folder


def scan(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (our own script)
        [sys.executable, str(SCRIPT)], cwd=repo,
        capture_output=True, text=True, encoding="utf-8", check=False)


def assert_found(repo: Path, where: str, secret: str) -> None:
    done = scan(repo)
    assert done.returncode == 1, done.stdout + done.stderr
    assert where in done.stderr
    assert secret not in done.stdout + done.stderr, "the secret itself is never printed"


def test_a_clean_history_passes_and_says_how_much_was_searched(repo: Path) -> None:
    done = scan(repo)
    assert done.returncode == 0, done.stderr
    assert "2 objects" in done.stdout, "one commit and one file"


@pytest.mark.parametrize("label", SECRETS)
def test_a_secret_that_was_removed_later_is_still_found(repo: Path, label: str) -> None:
    commit(repo, "notes.txt", f"value: {SECRETS[label]}\n")
    commit(repo, "notes.txt", "value: gone\n")
    assert_found(repo, "notes.txt", SECRETS[label])


def test_a_secret_on_another_branch_is_found(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "other")
    commit(repo, "notes.txt", FAKE_KEY)
    git(repo, "checkout", "-q", "main")
    assert_found(repo, "notes.txt", FAKE_KEY)


def test_a_secret_that_only_a_merge_brought_in_is_found(repo: Path) -> None:
    # `git log -p` does not show what a merge commit itself changes.
    git(repo, "checkout", "-q", "-b", "other")
    commit(repo, "other.txt", "other")
    git(repo, "checkout", "-q", "main")
    commit(repo, "main.txt", "main")
    git(repo, "merge", "-q", "--no-commit", "--no-ff", "other")
    (repo / "merged.txt").write_text(FAKE_KEY, encoding="utf-8")
    git(repo, "add", "merged.txt")
    git(repo, "commit", "-q", "-m", "Merge")
    assert_found(repo, "merged.txt", FAKE_KEY)


def test_a_secret_in_a_commit_message_is_found(repo: Path) -> None:
    sha = commit(repo, "notes.txt", "fine", message=f"Use {FAKE_KEY}")
    assert_found(repo, sha[:10], FAKE_KEY)


def test_a_secret_in_a_utf_16_file_is_found(repo: Path) -> None:
    # Older Windows tools write such files, with a zero byte beside every letter.
    commit(repo, "notes.txt", FAKE_KEY.encode("utf-16"))
    assert_found(repo, "notes.txt", FAKE_KEY)


def test_a_local_secrets_file_is_found_whatever_it_holds(repo: Path) -> None:
    commit(repo, ".env.local", "nothing that looks like a key")
    git(repo, "rm", "-q", ".env.local")
    git(repo, "commit", "-q", "-m", "Remove it")
    assert_found(repo, ".env.local", "nothing that looks like a key")


def test_a_copy_without_its_full_history_fails(repo: Path, tmp_path: Path) -> None:
    commit(repo, "notes.txt", FAKE_KEY)
    commit(repo, "notes.txt", "gone")
    git(tmp_path, "clone", "-q", "--depth", "1", repo.as_uri(), "shallow")
    done = scan(tmp_path / "shallow")
    assert done.returncode == 1
    assert "full history" in done.stderr
