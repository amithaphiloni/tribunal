"""The project's own choice of models (SPEC Appendix G, "The choice of the project")."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from fakes import FakeOpenRouter, FakeSleep, http_error
from support import JUDGES, REPO_ROOT, ROLES, check, load_json, read_text, run_with_fake

CONFIG = REPO_ROOT / "config" / "tribunal.yaml"
NAMES = {"Jon Snow": "jon", "Tyrion": "tyrion", "Daenerys": "daenerys", "Grey Worm": "grey_worm",
         "Judge A": "judge_a", "Judge B": "judge_b", "Judge C": "judge_c"}
SIDES = {"defense": ("jon", "tyrion"), "prosecution": ("daenerys", "grey_worm")}


def table_in_the_spec() -> dict[str, tuple[str, str]]:
    part = read_text(REPO_ROOT / "docs" / "SPEC.md").split("**The choice of the project**")[1]
    rows = re.findall(r"^\| ([^|`]+) \| `([^`]+)` \| `([^`]+)` \|$", part.split("\n## ")[0], re.M)
    return {NAMES[name]: (first, backup)
            for names, first, backup in rows for name in names.split(", ")}


def chosen() -> dict[str, tuple[str, str]]:
    """What the program reads from the config: (first model, backup) for each role."""
    from tribunal.setup import load_config

    return {role: (s.model, str(s.backup_model)) for role, s in load_config(CONFIG).roles.items()}


def vendor(model: str) -> str:
    return model.split("/")[0]


def test_every_role_has_the_models_of_the_spec() -> None:
    expected = table_in_the_spec()
    assert sorted(expected) == sorted(ROLES), "the SPEC's table names every role once"
    assert chosen() == expected


def test_every_role_names_its_own_model_and_backup() -> None:
    # Not taken from the defaults: a change of the defaults must not move a role unseen.
    roles: dict[str, Any] = yaml.safe_load(read_text(CONFIG))["roles"]
    assert sorted(roles) == sorted(ROLES)
    for role in ROLES:
        assert {"model", "backup_model"} <= set(roles[role] or {}), role


@pytest.mark.parametrize("place", [0, 1], ids=["first model", "backup"])
@pytest.mark.parametrize("side", SIDES)
def test_each_side_has_one_advocate_on_each_model(side: str, place: int) -> None:
    models = chosen()
    both = {vendor(models[role][place]) for role in SIDES[side]}
    assert len(both) == 2, f"both advocates of the {side} use one provider"
    assert {models[r][place] for r in SIDES[side]} == {m[place] for m in models.values()}


def test_the_judges_use_both_models() -> None:
    models = chosen()
    assert len({vendor(models[judge][0]) for judge in JUDGES}) == 2


def fake_with_the_chosen_models() -> FakeOpenRouter:
    return FakeOpenRouter(models={m: ("0", "0") for pair in chosen().values() for m in pair})


def test_every_role_is_asked_on_its_own_model(tmp_path: Path) -> None:
    fake = fake_with_the_chosen_models()
    result = run_with_fake(tmp_path, fake, config_path=CONFIG)
    assert result.status == "complete"
    expected = {role: [first] for role, (first, _) in table_in_the_spec().items()}
    assert {r: [c.json["model"] for c in fake.chat_requests(r)] for r in ROLES} == expected
    saved = load_json(result.run_dir / "run.json")["roles"]
    assert {r: [saved[r]["answered_model"]] for r in ROLES} == expected


@pytest.mark.parametrize("down", sorted({first for first, _ in table_in_the_spec().values()}))
def test_when_one_model_is_down_every_role_is_on_the_other(tmp_path: Path, down: str) -> None:
    fake = fake_with_the_chosen_models()
    models = table_in_the_spec()
    for role, (first, _) in models.items():
        if first == down and role not in JUDGES:  # the judges come later and never ask it
            fake.script(role, http_error(429, "Provider returned error"))
    result = run_with_fake(tmp_path, fake, FakeSleep(), config_path=CONFIG)
    assert result.status == "complete"
    (other,) = {first for first, _ in models.values()} - {down}
    saved = load_json(result.run_dir / "run.json")
    assert {saved["roles"][r]["answered_model"] for r in ROLES} == {other}
    assert saved["failed_models"] == [down]
    failed = [(g.gate, g.detail) for g in check(result.run_dir) if not g.passed]
    assert failed == []
