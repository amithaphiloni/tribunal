"""Checking agent answers (SPEC Appendices B and N.3). Phase 3a: interface only."""

from typing import Literal


def validate_answer(kind: Literal["advocate", "judge"], text: str) -> list[str]:
    raise NotImplementedError("Phase 3b")


def count_words(text: str) -> int:
    raise NotImplementedError("Phase 3b")
