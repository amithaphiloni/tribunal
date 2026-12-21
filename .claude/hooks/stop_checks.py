"""Stop hook: the agent may not finish while the checks are red.

Runs the project's checks (SPEC Part 4) when the Python project exists
(pyproject.toml). If any check fails, exit code 2 sends the output back to
the agent so it keeps working instead of claiming "done". Before the code
exists (Phases 0-2) it does nothing.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

CHECKS = [
    ["uv", "run", "--quiet", "ruff", "check", "."],
    ["uv", "run", "--quiet", "mypy", "src"],
    ["uv", "run", "--quiet", "pytest", "-q"],
]


def main() -> int:
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"):
        return 0  # already continuing because of this hook: avoid a loop
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
    if not (root / "pyproject.toml").exists():
        return 0
    # tests never use the key
    env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
    for cmd in CHECKS:
        result = subprocess.run(cmd, cwd=root, capture_output=True, text=True, env=env)
        if result.returncode != 0:
            tail = (result.stdout + result.stderr)[-3000:]
            print(
                f"Check failed: {' '.join(cmd)}\n{tail}\nFix it before finishing.",
                file=sys.stderr,
            )
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
