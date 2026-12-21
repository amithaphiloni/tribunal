"""PreToolUse guard for agents working in this repo.

CLAUDE.md advises; this hook enforces. It blocks (exit code 2) any tool call
that would:
  - rewrite or bypass Git history and checks (force push, rebase, reset --hard,
    commit --amend, filter-branch/filter-repo, --no-verify);
  - merge a pull request (only the human merges, with branch protection on);
  - read or edit a local secrets file (.env, .env.*; .env.example is allowed).
The reason is printed to stderr, which Claude Code shows to the agent.
"""

import json
import re
import sys
from pathlib import PurePath

SHELL_RULES = [
    (
        r"\bgit\s+push\b[^|;&]*\s(--force\b|--force-with-lease\b|-f\b)",
        "force push rewrites shared history",
    ),
    (r"\bgit\s+rebase\b", "rebase rewrites history; the course forbids it"),
    (r"\bgit\s+reset\s+--hard\b", "reset --hard throws away work"),
    (r"\bgit\s+commit\b[^|;&]*--amend\b", "amend rewrites a commit; make a new commit instead"),
    (r"\bgit\s+(filter-branch|filter-repo)\b", "history rewrite is forbidden"),
    (r"--no-verify\b", "skipping Git hooks bypasses the secret check"),
    (r"\bgh\s+pr\s+merge\b", "only the human merges pull requests"),
    (
        r"\b(cat|type|Get-Content|gc|less|more|head|tail|grep|rg|sed|awk|source|cp|copy|Copy-Item|python|node)\b"
        r"[^|;&]*\.env(?![\w.])",
        "reading the local secrets file (.env) is not allowed",
    ),
]

FILE_TOOLS = {"Read", "Edit", "Write", "NotebookEdit"}


def is_secret_file(path: str) -> bool:
    name = PurePath(path.replace("\\", "/")).name
    return (name == ".env" or name.startswith(".env.")) and name != ".env.example"


def main() -> int:
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}

    if tool in {"Bash", "PowerShell"}:
        command = tool_input.get("command", "")
        for pattern, reason in SHELL_RULES:
            if re.search(pattern, command):
                print(f"Blocked by .claude/hooks/guard.py: {reason}.", file=sys.stderr)
                return 2

    if tool in FILE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if is_secret_file(path):
            print(
                "Blocked by .claude/hooks/guard.py: secrets files (.env) are off-limits.",
                file=sys.stderr,
            )
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
