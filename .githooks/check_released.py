"""Kept prompt versions never change (SPEC Part 4 and Appendix M).

Older runs are checked against the kept copies in prompts/released/. Gate G7 cannot see that
a copy was changed if no committed run used that version, so this asks the Git history: a
commit may add a kept copy, and nothing else. GitHub runs it on every pull request.

Run it from the repository:  python .githooks/check_released.py
"""

import sys

from check_secrets import git, has_full_history

FOLDER = "prompts/released"


def main() -> int:
    if not has_full_history():
        print("This copy does not hold the full history, so the kept prompts cannot be checked.",
              file=sys.stderr)
        return 1
    # -m also shows what a merge itself changes; a renamed copy counts as deleted.
    found = git("log", "HEAD", "--full-history", "-m", "--no-renames", "--diff-filter=a",
                "--name-only", "--format=", "-z", "--", FOLDER)
    if changed := sorted({name.strip() for name in found.split("\0") if name.strip()}):
        print("Kept prompt versions were changed or deleted. Release a new version instead:",
              file=sys.stderr)
        for name in changed:
            print(f"  - {name}", file=sys.stderr)
        return 1
    print("No kept prompt version was ever changed or deleted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
