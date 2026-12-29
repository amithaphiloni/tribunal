"""Search the whole Git history for secrets (SPEC Part 4).

The commit hook only works where it was enabled, and only on new commits. This looks at
every version of every file on every branch, and at every commit message, with the same
patterns. GitHub runs it on every pull request. A finding never shows the secret itself.
Not searched: what is inside compressed files, such as .docx.

Run it from the repository:  python .githooks/search_history.py
"""

import re
import subprocess
import sys
from collections.abc import Iterator

from check_secrets import PATTERNS, git, is_secrets_file

EVERYTHING = ("--all", "HEAD")


def main() -> int:
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        print("This copy does not hold the full history, so it cannot be searched.",
              file=sys.stderr)
        return 1
    names = git("log", *EVERYTHING, "-m", "--name-only", "--format=").splitlines()
    problems = [f"{path}: secrets file was committed"
                for path in sorted(set(names)) if is_secrets_file(path)]
    listed = [line.partition(" ")
              for line in git("rev-list", "--objects", *EVERYTHING).splitlines()]
    searched = 0
    for (sha, _, path), (kind, text) in zip(
        listed, read_objects([sha for sha, _, _ in listed]), strict=True
    ):
        if kind == "tree":  # a folder: its files are listed one by one
            continue
        searched += 1
        problems += [f"{path or kind} ({sha[:10]}): looks like a {label}"
                     for label, pattern in PATTERNS.items() if re.search(pattern, text)]
    if problems:
        print("Secrets in the Git history (they are not shown here):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("Withdraw each one at its provider first: removing it here is not enough.",
              file=sys.stderr)
        return 1
    print(f"No secret in the Git history: {searched} objects searched.")
    return 0


def read_objects(shas: list[str]) -> Iterator[tuple[str, str]]:
    """The kind and the text of each object, in this order."""
    data = subprocess.run(
        ["git", "cat-file", "--batch"], input="\n".join(shas).encode(),
        capture_output=True, check=True
    ).stdout
    start = 0
    while start < len(data):
        end = data.index(b"\n", start)
        _, kind, size = data[start:end].decode().split()
        body = data[end + 1 : end + 1 + int(size)]
        # Without the zero bytes, a UTF-16 file reads like any other.
        yield kind, body.replace(b"\0", b"").decode("utf-8", "replace")
        start = end + 1 + int(size) + 1


if __name__ == "__main__":
    sys.exit(main())
