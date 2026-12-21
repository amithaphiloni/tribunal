"""The case file sent to every agent (SPEC Appendices A.1 and N.3). Phase 3a: interface only."""

from collections.abc import Mapping
from typing import Any


def render_case_file(charge_sheet: Mapping[str, Any]) -> str:
    raise NotImplementedError("Phase 3b")
