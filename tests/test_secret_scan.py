"""The search for secrets in the whole Git history (SPEC Part 4).

Every secret here is made up, and put together while the test runs, so that this file does not
hold one itself.
"""

from __future__ import annotations

import importlib
import re
import subprocess
import sys
from pathlib import Path

import pytest
from support import REPO_ROOT

HOOKS = REPO_ROOT / ".githooks"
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
    "API key (sk-)": "sk-" + "A1b2" * 9,
    "filled OPENROUTER_API_KEY": "OPENROUTER_API_" + "KEY=" + "abcd1234",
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


def scan(repo: Path, script: str = "search_history.py") -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (our own script)
        [sys.executable, str(HOOKS / script)], cwd=repo,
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


# --------------------------------------------------------------------- found by the reviewer


def test_the_list_of_made_up_secrets_covers_every_pattern(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(HOOKS))
    patterns = importlib.import_module("check_secrets").PATTERNS
    assert set(SECRETS) == set(patterns)


def test_every_kind_of_secret_beside_a_zero_byte_is_found(repo: Path) -> None:
    # Dumps and databases hold such text: the word before must not hide the start of the secret.
    for n, secret in enumerate(SECRETS.values()):
        (repo / f"dump{n}.bin").write_text(f"name\0{secret}\0next\0", "utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "Dumps")
    done = scan(repo)
    assert done.returncode == 1
    for n, label in enumerate(SECRETS):
        assert re.search(rf"dump{n}\.bin \(\w+\): looks like a {re.escape(label)}\n", done.stderr)


def test_a_secret_on_a_branch_that_exists_only_on_the_server_is_found(
    repo: Path, tmp_path: Path
) -> None:
    # GitHub's copy holds the other branches as remote ones.
    git(repo, "checkout", "-q", "-b", "other")
    commit(repo, "notes.txt", FAKE_KEY)
    git(repo, "checkout", "-q", "main")
    git(tmp_path, "clone", "-q", repo.as_uri(), "copy")
    assert_found(tmp_path / "copy", "notes.txt", FAKE_KEY)


def test_a_secrets_file_in_a_folder_with_an_accent_is_found(repo: Path) -> None:
    (repo / "clés").mkdir()
    commit(repo, "clés/.env", "x")
    assert_found(repo, "secrets file was committed", FAKE_KEY)


def test_a_secret_in_the_name_of_a_file_is_found_and_not_shown(repo: Path) -> None:
    commit(repo, f"{FAKE_KEY}.txt", SECRETS["AWS access key"])
    assert_found(repo, "the name of a file", FAKE_KEY)
    assert_found(repo, "looks like a AWS access key", SECRETS["AWS access key"])


@pytest.mark.parametrize("kind", ["branch", "tag"])
def test_a_secret_in_the_name_of_a_branch_or_tag_is_found_and_not_shown(
    repo: Path, kind: str
) -> None:
    git(repo, kind, FAKE_KEY)
    assert_found(repo, "the name of a branch or tag", FAKE_KEY)


def test_a_replaced_object_does_not_hide_the_original(repo: Path) -> None:
    commit(repo, "notes.txt", FAKE_KEY)
    commit(repo, "clean.txt", "clean")
    git(repo, "replace", git(repo, "rev-parse", "HEAD:notes.txt"),
        git(repo, "rev-parse", "HEAD:clean.txt"))
    assert_found(repo, "notes.txt", FAKE_KEY)


def test_an_odd_file_name_does_not_stop_an_honest_search(repo: Path) -> None:
    commit(repo, "a\u2028b\u0085c.txt", "fine")
    done = scan(repo)
    assert done.returncode == 0, done.stderr


# --------------------------------------------------------------------- the check before a commit


@pytest.mark.parametrize(
    ("name", "text"),
    [("notes.txt", FAKE_KEY), ("notes.txt", f"++ {SECRETS['AWS access key']}"), ("clés/.env", "x")],
    ids=["a key", "a line that starts with ++", "a folder with an accent"],
)
def test_the_check_before_a_commit_refuses(repo: Path, name: str, text: str) -> None:
    (repo / name).parent.mkdir(exist_ok=True)
    (repo / name).write_text(text + "\n", encoding="utf-8")
    git(repo, "add", "-f", name)
    done = scan(repo, "check_secrets.py")
    assert done.returncode == 1
    assert "Commit blocked" in done.stderr


def test_the_check_before_a_commit_lets_an_honest_change_through(repo: Path) -> None:
    (repo / "notes.txt").write_text("fine\n", encoding="utf-8")
    git(repo, "add", "notes.txt")
    assert scan(repo, "check_secrets.py").returncode == 0


# --------------------------------------------------------------------- kept prompt versions

KEPT = "prompts/released/jon/1.0.0.md"


@pytest.fixture
def released(repo: Path) -> Path:
    (repo / KEPT).parent.mkdir(parents=True)
    commit(repo, KEPT, "The first version.\n")
    return repo


def test_new_kept_versions_are_fine(released: Path) -> None:
    git(released, "checkout", "-q", "-b", "next")
    commit(released, "prompts/released/jon/1.1.0.md", "The next version.\n")
    git(released, "checkout", "-q", "main")
    commit(released, "readme.md", "Something else.\n")
    git(released, "merge", "-q", "--no-ff", "-m", "Merge", "next")
    done = scan(released, "check_released.py")
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("how", ["changed", "changed and put back", "deleted", "renamed",
                                 "changed by a merge"])
def test_a_kept_version_can_never_change(released: Path, how: str) -> None:
    if how == "deleted":
        git(released, "rm", "-q", KEPT)
        git(released, "commit", "-q", "-m", "Delete it")
    elif how == "renamed":
        git(released, "mv", KEPT, "prompts/released/jon/1.0.1.md")
        git(released, "commit", "-q", "-m", "Rename it")
    elif how == "changed by a merge":
        git(released, "checkout", "-q", "-b", "next")
        commit(released, "next.txt", "next")
        git(released, "checkout", "-q", "main")
        commit(released, "main.txt", "main")
        git(released, "merge", "-q", "--no-commit", "--no-ff", "next")
        commit(released, KEPT, "Another text.\n")
    else:
        commit(released, KEPT, "Another text.\n")
        if how == "changed and put back":
            commit(released, KEPT, "The first version.\n")
    done = scan(released, "check_released.py")
    assert done.returncode == 1
    assert KEPT in done.stderr


def test_kept_versions_cannot_be_checked_without_the_full_history(
    released: Path, tmp_path: Path
) -> None:
    git(tmp_path, "clone", "-q", "--depth", "1", released.as_uri(), "shallow")
    done = scan(tmp_path / "shallow", "check_released.py")
    assert done.returncode == 1
    assert "full history" in done.stderr


# --------------------------------------------------------------------- the reviewer's second round


@pytest.mark.parametrize("before", ["\\n", "\\\\t", "\\u000a", "%3D"], ids=repr)
def test_every_kind_of_secret_after_an_escaped_sign_is_found(repo: Path, before: str) -> None:
    # Saved replies are JSON, where a line break is written as a backslash and an n.
    for n, secret in enumerate(SECRETS.values()):
        (repo / f"reply{n}.json").write_text(f'{{"content": "id:{before}{secret}"}}', "utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "Replies")
    done = scan(repo)
    for n, label in enumerate(SECRETS):
        assert re.search(rf"reply{n}\.json \(\w+\): looks like a {re.escape(label)}\n", done.stderr)


@pytest.mark.parametrize("data", [FAKE_KEY.encode("utf-16"), f"x\0{FAKE_KEY}\0".encode()],
                         ids=["utf-16", "zero bytes"])
def test_the_check_before_a_commit_reads_files_with_zero_bytes(repo: Path, data: bytes) -> None:
    (repo / "notes.txt").write_bytes(data)
    git(repo, "add", "notes.txt")
    assert scan(repo, "check_secrets.py").returncode == 1
