"""Search the whole Git history for secrets (SPEC Part 4).

The commit hook only works where it was enabled, and only on new commits. This looks at
every version of every file on every branch, at every commit message, and at the names of
files, branches and tags, with the same patterns. GitHub runs it on every pull request. A
finding never shows the secret itself.
Not searched: what is inside compressed files, such as .docx, and other repositories.

Run it from the repository:  python .githooks/search_history.py
"""

import os
import subprocess
import sys
from collections.abc import Iterator

from check_secrets import git, has_full_history, is_secrets_file, secrets_in

EVERYTHING = ("--all", "HEAD")


def main() -> int:
    if not has_full_history():
        print("This copy does not hold the full history, so it cannot be searched.",
              file=sys.stderr)
        return 1
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"  # `git replace` must not hide an original
    names = git("log", *EVERYTHING, "-m", "--name-only", "--format=", "-z").split("\0")
    refs = git("for-each-ref", "--format=%(refname)").split("\n")
    problems = [f"{shown(name)}: secrets file was committed"
                for name in sorted(set(names)) if is_secrets_file(name)]
    for kind, found in (("file", names), ("branch or tag", refs)):
        problems += [f"the name of a {kind} looks like a {label}"
                     for label in sorted({x for name in found for x in secrets_in(name)})]
    listed = [line.partition(" ")
              for line in git("rev-list", "--objects", *EVERYTHING).split("\n") if line]
    searched = 0
    for (sha, _, path), (kind, text) in zip(
        listed, read_objects([sha for sha, _, _ in listed]), strict=True
    ):
        if kind == "tree":  # a folder: its files are listed one by one
            continue
        searched += 1
        problems += [f"{shown(path) or kind} ({sha[:10]}): looks like a {label}"
                     for label in secrets_in(text)]
    if problems:
        print("Secrets in the Git history (they are not shown here):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("Withdraw each one at its provider first: removing it here is not enough.",
              file=sys.stderr)
        return 1
    print(f"No secret in the Git history: {searched} objects searched.")
    return 0


def shown(name: str) -> str:
    """The name for a message, in plain letters, unless it holds a secret itself."""
    return "(a name that holds a secret)" if secrets_in(name) else ascii(name)[1:-1]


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
        # Twice: without its zero bytes a UTF-16 file reads like any other; with spaces in
        # their place, the word before a zero byte does not hide the start of a secret.
        both = body.replace(b"\0", b"") + b"\n" + body.replace(b"\0", b" ")
        yield kind, (both if b"\0" in body else body).decode("utf-8", "replace")
        start = end + 1 + int(size) + 1


if __name__ == "__main__":
    sys.exit(main())
