"""Details that SPEC 0.6.0 settled for the core (Appendices B.5, C.1, D, E, H.6, N.1).

Written with the core in Phase 3b, from the SPEC's sentences. Each test names its rule.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest
from fakes import FakeOpenRouter, content_text, empty_content, http_error, no_cost, timeout
from support import (
    COST_STOP,
    GOOD,
    JUDGES,
    KEY,
    MODEL,
    PAID_MODEL,
    check,
    db_query,
    gate_map,
    load_json,
    read_text,
    run_with_fake,
    strip_marked,
    write_config,
    write_text,
)

from tribunal.cli import read_key
from tribunal.errors import SetupError
from tribunal.validate import validate_answer

# --------------------------------------------------------------------- answers (B.5)


@pytest.mark.parametrize("tag", ["[F2, F4]", "[F2 and F4]", "[ F2]", "[f2]", "[S8E5-S8E6]"])
def test_a_look_alike_tag_is_invalid_even_next_to_a_valid_one(tag: str) -> None:
    text = GOOD["jon"].replace("[F4][S8E6]", f"[F4] {tag}")
    assert any("each tag in its own brackets" in v for v in validate_answer("advocate", text))


@pytest.mark.parametrize("mark", ["<!-- /agent:jon -->", "<!-- agent:judge_a -->",
                                  "<!--/AGENT:jon-->"])
def test_an_answer_with_the_protocols_own_marks_is_invalid(mark: str) -> None:
    # An agent must not step out of its quoted block.
    text = GOOD["jon"].rstrip() + f" {mark}\n"
    assert any("marks" in v for v in validate_answer("advocate", text))


# --------------------------------------------------------------------- evidence


def test_a_run_never_writes_into_an_existing_run_folder(tmp_path: Path) -> None:
    given = "2026-01-02T03-04-05Z"
    first = run_with_fake(tmp_path, FakeOpenRouter(), run_id=given)
    before = {p: p.read_bytes() for p in Path(first.run_dir).rglob("*") if p.is_file()}
    fake = FakeOpenRouter()
    with pytest.raises(SetupError):
        run_with_fake(tmp_path, fake, run_id=given)
    assert fake.chat_count() == 0
    after = {p: p.read_bytes() for p in Path(first.run_dir).rglob("*") if p.is_file()}
    assert after == before
    rows = db_query(tmp_path / "tribunal.db", "SELECT status FROM runs")
    assert [r["status"] for r in rows] == ["complete"]


def test_judges_who_were_never_called_are_not_said_to_have_failed(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("tyrion", "Prose one.", "Prose two.", "Prose three.")
    result = run_with_fake(tmp_path, fake)
    own = strip_marked(read_text(result.run_dir / "protocol.md"))
    assert own.count("No valid ruling (not heard: an advocate gave no valid argument)") == 3
    assert "failed after 3 attempts" not in own


def test_an_interrupted_run_is_closed_as_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(_kind: str, _text: str) -> list[str]:
        raise RuntimeError("a bug")

    monkeypatch.setattr("tribunal.core.validate_answer", crash)
    with pytest.raises(RuntimeError):
        run_with_fake(tmp_path, FakeOpenRouter())
    run_dir = next((tmp_path / "runs").iterdir())
    saved = load_json(run_dir / "run.json")
    assert saved["status"] == "incomplete"
    assert saved["stop_reason"].startswith("interrupted: ")
    rows = db_query(tmp_path / "tribunal.db", "SELECT status FROM runs")
    assert [r["status"] for r in rows] == ["incomplete"]
    protocol = read_text(run_dir / "protocol.md")
    assert protocol.count("No valid ruling (the run was interrupted)") == 3
    assert "failed after 3 attempts" not in protocol


def test_an_incomplete_run_does_not_pass_g1_and_g2(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("judge_b", "Prose one.", "Prose two.", "Prose three.")
    result = run_with_fake(tmp_path, fake)
    gates = gate_map(check(result.run_dir, db_path=tmp_path / "tribunal.db"))
    for gate in ("G1", "G2", "G8"):
        assert gates[gate].passed is False
        assert "judge_b has no accepted answer" in gates[gate].detail
    assert gates["G3"].passed is True


def test_check_fails_every_gate_it_cannot_check(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    gates = gate_map(check(tmp_path / "empty"))
    # G9 compares the specs with the pack, so it does not depend on the run.
    assert [gate for gate, result in gates.items() if result.passed] == ["G9"]


def test_g4_fails_when_a_judges_saved_request_is_missing(tmp_path: Path) -> None:
    result = run_with_fake(tmp_path, FakeOpenRouter())
    (result.run_dir / "raw" / "judge_b.1.request.json").unlink()
    gates = gate_map(check(result.run_dir))
    assert gates["G4"].passed is False
    assert "judge_b" in gates["G4"].detail


# --------------------------------------------------------------------- budget and database


@pytest.mark.parametrize(
    ("reply", "error"),
    [(http_error(404, "gone"), "HTTP 404: gone"), (http_error(400, "bad body"),
                                                   "HTTP 400: bad body")],
)
def test_a_failed_request_is_in_the_database_but_not_in_the_budget(
    tmp_path: Path, reply: Any, error: str
) -> None:
    fake = FakeOpenRouter()
    fake.script("judge_c", reply)
    result = run_with_fake(tmp_path, fake)
    assert (result.status, result.exit_code) == ("aborted", 2)
    assert fake.chat_count("judge_c") == 1, "never retried"
    db = tmp_path / "tribunal.db"
    row = db_query(db, "SELECT * FROM calls WHERE role = 'judge_c'")[0]
    assert (row["error"], row["prompt_tokens"], row["cost_usd"]) == (error, None, None)
    budget = load_json(result.run_dir / "budget.json")
    assert next(a for a in budget["agents"] if a["role"] == "judge_c")["attempts"] == []
    assert gate_map(check(result.run_dir, db_path=db))["G6"].passed is True


def test_three_timeouts_are_recorded_as_a_timeout(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", timeout(), timeout(), timeout())
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    row = db_query(tmp_path / "tribunal.db", "SELECT error FROM calls WHERE role = 'jon'")[0]
    assert row["error"] == "timeout: no answer"


def test_an_answer_without_a_cost_is_recorded_without_figures(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.generation_fails = True
    fake.script("jon", no_cost(GOOD["jon"]))
    result = run_with_fake(tmp_path, fake)
    db = tmp_path / "tribunal.db"
    row = db_query(db, "SELECT * FROM calls WHERE role = 'jon'")[0]
    assert (row["error"], row["cost_usd"], row["valid"]) == (COST_STOP, None, 0)
    assert gate_map(check(result.run_dir, db_path=db))["G6"].passed is True


# --------------------------------------------------------------------- requests (E, F)


def test_an_empty_answer_is_not_sent_back_as_an_empty_message(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", empty_content())
    run_with_fake(tmp_path, fake)
    assert content_text(fake.nth_chat("jon", 2).messages[-2]) == "(empty answer)"


def test_a_model_list_that_cannot_be_read_stops_the_run(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake._models = lambda: httpx.Response(500, text="down")  # type: ignore[method-assign]
    result = run_with_fake(tmp_path, fake)
    assert (result.status, result.exit_code, result.run_dir) == ("aborted", 2, None)
    assert fake.chat_count() == 0


def test_the_unwritten_arguments_count_in_a_judges_worst_case(tmp_path: Path) -> None:
    # F: only the prompt is priced here. The four arguments count as 4 x 1500 tokens, so
    # with a price of 0.001 the bound is above 6 USD, whatever the length of the prompt.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), PAID_MODEL: ("0.001", "0")})
    config = write_config(tmp_path, cost_cap="6.00", roles={"judge_a": {"model": PAID_MODEL}})
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert (result.status, result.run_dir) == ("aborted", None)
    assert fake.chat_count() == 0


def test_a_response_that_quotes_the_key_is_saved_without_it(tmp_path: Path) -> None:
    # Pitfall 15.
    fake = FakeOpenRouter()
    fake.script("judge_a", http_error(401, f"the key {KEY} is not valid"))
    result = run_with_fake(tmp_path, fake)
    assert result.exit_code == 3
    assert KEY not in (result.stop_reason or "")
    for path in [*Path(result.run_dir).rglob("*"), tmp_path / "tribunal.db"]:
        if path.is_file():
            assert KEY.encode() not in path.read_bytes(), path
    for judge in JUDGES:
        assert fake.chat_count(judge) <= 1


def test_ctrl_c_closes_the_run_as_stopped_by_hand(tmp_path: Path) -> None:
    async def cancelled(_seconds: float) -> None:
        raise asyncio.CancelledError

    cancelled.clock = lambda: 1797861802.0  # type: ignore[attr-defined]
    fake = FakeOpenRouter()
    fake.script("jon", http_error(503))
    with pytest.raises(asyncio.CancelledError):
        run_with_fake(tmp_path, fake, cancelled)
    saved = load_json(next((tmp_path / "runs").iterdir()) / "run.json")
    assert saved["stop_reason"] == "interrupted: the run was stopped by hand"


# --------------------------------------------------------------------- the key (N.1)


def test_an_empty_environment_variable_falls_through_to_the_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    write_text(tmp_path / ".env", f'\ufeff# local key\nOPENROUTER_API_KEY="{KEY}"\n')
    assert read_key(tmp_path) == KEY
