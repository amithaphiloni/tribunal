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


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], capture_output=True, text=True, encoding="utf-8", check=True
    )
    return result.stdout


def is_secrets_file(path: str) -> bool:
    name = PurePath(path).name
    return (name == ".env" or name.startswith(".env.")) and name != ".env.example"


def main() -> int:
    problems = []
    for path in git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines():
        if is_secrets_file(path):
            problems.append(f"{path}: secrets file must never be committed")

    current = "?"
    for line in git("diff", "--cached", "-U0", "--no-color").splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            for label, pattern in PATTERNS.items():
                if re.search(pattern, line):
                    problems.append(f"{current}: looks like a {label}")

    if problems:
        print("Commit blocked by .githooks/check_secrets.py:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("Remove the secret (keep keys only in .env), then commit again.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
