"""Git pre-commit check: refuse any commit that would add a secret.

Blocks (1) staging a local secrets file (.env, .env.*; .env.example is fine) and
(2) added lines that look like an API key, token or private key. Git history keeps
every committed secret forever, so this runs before the commit exists.
Enable once per clone:  git config core.hooksPath .githooks
For the commits that already exist, see search_history.py.
"""

import re
import subprocess
import sys
from pathlib import PurePath

PATTERNS = {
    "OpenRouter key": r"sk-or-v1-[A-Za-z0-9]{20,}",
    "API key (sk-)": r"\bsk-[A-Za-z0-9_-]{32,}",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    "GitHub token (fine-grained)": r"\bgithub_pat_[A-Za-z0-9_]{30,}",
    "OpenRouter account ID": r"\buser_[A-Za-z0-9]{25,}",
    "AWS access key": r"\bAKIA[0-9A-Z]{16}\b",
    "Google API key": r"\bAIza[A-Za-z0-9_-]{35}",
    "Render key": r"\brnd_[A-Za-z0-9]{20,}",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "filled OPENROUTER_API_KEY": r"OPENROUTER_API_KEY\s*=\s*['\"]?[A-Za-z0-9_-]{8,}",
}

ESCAPED = re.compile(r"\\[nrtbf]|\\u[0-9a-fA-F]{4}|%[0-9a-fA-F]{2}")


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, check=True)
    return result.stdout.decode("utf-8", "replace")


def is_secrets_file(path: str) -> bool:
    name = PurePath(path).name
    return (name == ".env" or name.startswith(".env.")) and name != ".env.example"


def secrets_in(text: str) -> list[str]:
    """The kinds of secret that this text seems to hold.

    It is read in four ways, because a neighbour can hide where a secret starts: as it is;
    without zero bytes, so that a UTF-16 file reads like any other; with a space for each
    zero byte; and with a space for each escaped sign, such as the \\n of a JSON file.
    """
    ways = {text, text.replace("\0", ""), text.replace("\0", " "), ESCAPED.sub(" ", text)}
    return [label for label, pattern in PATTERNS.items()
            if any(re.search(pattern, way) for way in ways)]


def has_full_history() -> bool:
    return git("rev-parse", "--is-shallow-repository").strip() == "false"


def main() -> int:
    problems = []
    names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    for path in names.split("\0"):  # with -z, Git does not put quotes around odd names
        if is_secrets_file(path):
            problems.append(f"{path!a}: secrets file must never be committed")

    current, in_header = "?", True
    for line in git("diff", "--cached", "-U0", "--no-color", "--text").split("\n"):
        if line.startswith("diff --git "):
            in_header = True
        elif line.startswith("@@"):
            in_header = False
        elif in_header and line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif not in_header and line.startswith("+"):
            problems += [f"{current!a}: looks like a {label}" for label in secrets_in(line)]

    if problems:
        print("Commit blocked by .githooks/check_secrets.py:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("Remove the secret (keep keys only in .env), then commit again.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
