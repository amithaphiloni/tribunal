"""docs/SECURITY.md names the test behind each defence: those tests must exist."""

from __future__ import annotations

import re

from support import REPO_ROOT, read_text

DOCUMENT = read_text(REPO_ROOT / "docs" / "SECURITY.md")


def test_every_test_that_the_security_review_names_exists() -> None:
    named = re.findall(r"`(\w+)::(test_\w+)`", DOCUMENT)
    assert len(named) >= 20
    for module, name in named:
        path = REPO_ROOT / "tests" / f"test_{module}.py"
        assert path.is_file(), module
        assert re.search(rf"^def {name}\(", read_text(path), re.M), f"{module}::{name}"


def test_the_security_review_says_that_prompt_injection_is_not_solved() -> None:
    assert "prompt injection is bounded, not solved" in DOCUMENT
