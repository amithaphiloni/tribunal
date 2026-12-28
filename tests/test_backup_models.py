"""Backup models and hidden reasoning (SPEC criterion 14, Appendices C.1, C.2, D, E, F, G, H.6)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from fakes import FakeOpenRouter, FakeSleep, Reply, body_error, http_error, timeout
from support import (
    ADVOCATES,
    JUDGES,
    LIMIT_STOP,
    MODEL,
    QUOTA_STOP,
    REPO_ROOT,
    ROLES,
    check,
    db_execute,
    db_query,
    folder_is_empty,
    gate_map,
    load_json,
    md_table,
    outline,
    read_text,
    run_with_fake,
    strip_marked,
    table_columns,
    write_config,
)

BACKUP = "backup-vendor/backup-model:free"


def fake_with_backup(**kwargs: Any) -> FakeOpenRouter:
    return FakeOpenRouter(models={MODEL: ("0", "0"), BACKUP: ("0", "0")}, **kwargs)


def config(tmp_path: Path, **settings: Any) -> Path:
    own = {"backup_model": BACKUP, **settings}
    return write_config(tmp_path, roles={role: dict(own) for role in ROLES})


def run(tmp_path: Path, fake: FakeOpenRouter, sleep: FakeSleep | None = None,
        **settings: Any) -> Any:
    return run_with_fake(tmp_path, fake, sleep, config_path=config(tmp_path, **settings))


def models_asked(fake: FakeOpenRouter, role: str) -> list[str]:
    return [r.json["model"] for r in fake.chat_requests(role)]


def agent(run_dir: Path, role: str) -> Any:
    agents = load_json(run_dir / "budget.json")["agents"]
    return next(a for a in agents if a["role"] == role)


# --------------------------------------------------------------------- when to switch (E)

FAILURES = {
    "provider_limit": http_error(429, "Provider returned error"),
    "provider_limit_in_a_200": body_error(429, "Provider returned error"),
    "unavailable": http_error(404, "No endpoints found"),
    "timeout": timeout(),
    "408": http_error(408), "500": http_error(500), "502": http_error(502),
    "503": http_error(503), "504": http_error(504),
}


@pytest.mark.parametrize("failure", FAILURES.values(), ids=FAILURES.keys())
def test_the_first_failure_switches_to_the_backup_at_once(
    tmp_path: Path, failure: Reply
) -> None:
    fake = fake_with_backup()
    fake.script("jon", failure)
    sleep = FakeSleep()
    result = run(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert models_asked(fake, "jon") == [MODEL, BACKUP]
    assert sleep.delays == [], "the backup is asked without waiting"
    assert fake.nth_chat("jon", 1).messages == fake.nth_chat("jon", 2).messages
    for judge in JUDGES:
        assert models_asked(fake, judge) == [BACKUP], "the failed model is not asked again"

    saved = load_json(result.run_dir / "run.json")
    assert saved["failed_models"] == [MODEL]
    jon = saved["roles"]["jon"]
    assert (jon["model"], jon["backup_model"]) == (MODEL, BACKUP)
    assert (jon["answered_model"], jon["answered_by_backup"]) == (BACKUP, True)
    assert jon["attempts"] == 1, "a request without an answer is not an attempt"
    assert all(g.passed for g in check(result.run_dir, db_path=tmp_path / "tribunal.db"))


NEVER = {
    "bad_key": (http_error(401), 3, None),
    "no_credit": (http_error(402), 3, None),
    "daily_quota": (http_error(429, then_key=0), 2, QUOTA_STOP),
    "key_status_unreadable": (http_error(429, then_key="error"), 2, QUOTA_STOP),
}


@pytest.mark.parametrize(("reply", "exit_code", "reason"), NEVER.values(), ids=NEVER.keys())
def test_a_bad_key_or_a_used_up_quota_never_switches(
    tmp_path: Path, reply: Reply, exit_code: int, reason: str | None
) -> None:
    fake = fake_with_backup()
    fake.script("judge_a", reply)
    result = run(tmp_path, fake)
    assert (result.status, result.exit_code) == ("aborted", exit_code)
    if reason:
        assert result.stop_reason == reason
    assert all(r.json["model"] == MODEL for r in fake.chat_requests())
    assert load_json(result.run_dir / "run.json")["failed_models"] == []


def test_an_invalid_answer_is_repaired_by_the_same_model(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.script("jon", "Prose without headings.")
    result = run(tmp_path, fake)
    assert result.status == "complete"
    assert models_asked(fake, "jon") == [MODEL, MODEL]
    jon = load_json(result.run_dir / "run.json")["roles"]["jon"]
    assert (jon["answered_model"], jon["answered_by_backup"]) == (MODEL, False)


def test_when_the_backup_fails_too_the_run_stops_after_3_tries(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.script("judge_a", http_error(429), http_error(503, headers={"Retry-After": "7"}),
                http_error(503))
    sleep = FakeSleep()
    result = run(tmp_path, fake, sleep)
    assert (result.status, result.exit_code) == ("aborted", 2)
    assert models_asked(fake, "judge_a") == [MODEL, BACKUP, BACKUP]
    assert sleep.delays == [7.0]


def test_an_unavailable_backup_stops_the_run_and_says_what_to_check(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.script("judge_a", http_error(503), http_error(404, "No endpoints found"))
    result = run(tmp_path, fake)
    assert (result.status, result.exit_code) == ("aborted", 2)
    assert models_asked(fake, "judge_a") == [MODEL, BACKUP]
    assert "privacy" in (result.stop_reason or "")


def test_requests_to_both_models_count_toward_the_21(tmp_path: Path) -> None:
    # 4 refusals + 4 advocates x 3 attempts = 16; the judges would need 9 more.
    fake = fake_with_backup()
    for role in ADVOCATES:
        fake.script(role, http_error(429), "Prose one.", "Prose two.")
    for role in JUDGES:
        fake.script(role, "Prose one.", "Prose two.")
    result = run(tmp_path, fake)
    assert result.stop_reason == LIMIT_STOP
    assert fake.chat_count() == 21
    assert len(db_query(tmp_path / "tribunal.db", "SELECT id FROM calls")) == 21


# --------------------------------------------------------------------- before the run (E, F)


def test_a_first_model_that_is_not_listed_is_replaced_from_the_start(tmp_path: Path) -> None:
    fake = FakeOpenRouter(models={BACKUP: ("0", "0")})
    result = run(tmp_path, fake)
    assert result.status == "complete"
    assert {r.json["model"] for r in fake.chat_requests()} == {BACKUP}
    assert load_json(result.run_dir / "run.json")["failed_models"] == [MODEL]


def test_a_backup_that_is_not_listed_is_not_used(tmp_path: Path) -> None:
    fake = FakeOpenRouter(models={MODEL: ("0", "0")})
    fake.script("jon", http_error(404, "gone"))
    result = run(tmp_path, fake)
    assert (result.status, result.exit_code) == ("aborted", 2)
    assert {r.json["model"] for r in fake.chat_requests()} == {MODEL}


def test_when_neither_model_is_listed_it_is_a_setup_error(tmp_path: Path) -> None:
    from tribunal.errors import SetupError

    fake = FakeOpenRouter(models={"other/model:free": ("0", "0")})
    with pytest.raises(SetupError):
        run(tmp_path, fake)
    assert fake.chat_count() == 0
    assert folder_is_empty(tmp_path / "runs")


def test_a_paid_backup_with_cap_0_stops_before_the_first_call(tmp_path: Path) -> None:
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), BACKUP: ("0.000001", "0")})
    result = run(tmp_path, fake)
    assert (result.status, result.run_dir) == ("aborted", None)
    assert BACKUP in (result.stop_reason or "")
    assert fake.chat_count() == 0


# --------------------------------------------------------------------- what is recorded


def test_every_record_names_the_model_that_really_answered(tmp_path: Path) -> None:
    named = "backup-vendor/backup-model-20261015:free"
    fake = fake_with_backup()
    fake.named_models = {BACKUP: named}
    fake.script("jon", http_error(429, "Provider returned error"))
    result = run(tmp_path, fake)
    run_dir = result.run_dir

    jon = agent(run_dir, "jon")
    assert (jon["model"], jon["answered_model"]) == (MODEL, named)
    attempt = jon["attempts"][0]
    assert (attempt["model"], attempt["answered_model"]) == (BACKUP, named)
    assert attempt["error"] is None
    assert attempt["created_at"]

    rows = db_query(tmp_path / "tribunal.db",
                    "SELECT * FROM calls WHERE role = 'jon' ORDER BY id")
    assert [(r["model"], r["answered_model"]) for r in rows] == [(MODEL, None), (BACKUP, named)]

    saved = load_json(run_dir / "run.json")
    assert saved["roles"]["jon"]["answered_model"] == named
    [refused] = saved["requests_outside_budget"]
    assert refused["error"] == "HTTP 429: Provider returned error"
    assert (refused["role"], refused["attempt"], refused["model"]) == ("jon", 1, MODEL)
    assert (refused["answered_model"], refused["generation_id"]) == (None, None)
    assert {"latency_ms", "created_at"} <= set(refused)

    protocol = read_text(run_dir / "protocol.md")
    table = {r[0].strip("`"): r[1].strip("`")
             for r in md_table(protocol, ["Role", "Model", "Prompt version"])}
    assert table["jon"] == named
    assert table["judge_a"] == named
    [line] = [ln for ln in strip_marked(protocol).splitlines() if "backup" in ln.lower()
              and not ln.startswith("|")]
    assert "jon" in line
    assert "judge_a" in line
    page = outline(read_text(run_dir / "protocol.html"))
    assert named in page.outside_text()


def test_without_a_switch_the_protocol_does_not_mention_a_backup(tmp_path: Path) -> None:
    result = run(tmp_path, fake_with_backup())
    assert "backup" not in strip_marked(read_text(result.run_dir / "protocol.md")).lower()


def test_a_reply_that_names_no_model_is_recorded_as_null(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.named_models = {MODEL: None}
    result = run(tmp_path, fake)
    assert result.status == "complete"
    assert load_json(result.run_dir / "run.json")["roles"]["jon"]["answered_model"] is None
    assert agent(result.run_dir, "jon")["attempts"][0]["answered_model"] is None


def test_the_saved_request_is_the_one_that_was_answered(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.script("jon", http_error(500))
    result = run(tmp_path, fake)
    saved = json.loads(read_text(result.run_dir / "raw" / "jon.1.request.json"))
    assert saved == fake.nth_chat("jon", 2).json


def test_the_charge_sheet_is_in_run_json(tmp_path: Path) -> None:
    from support import load_charge_sheet

    case = load_charge_sheet()["case"]
    result = run(tmp_path, fake_with_backup())
    assert load_json(result.run_dir / "run.json")["charge_sheet"] == {
        "defendant": case["defendant"], "act": case["what_happened"],
        "question": case["question"],
    }


def test_an_answer_without_a_cost_is_listed_outside_the_budget(tmp_path: Path) -> None:
    from fakes import no_cost
    from support import COST_STOP, GOOD

    fake = fake_with_backup()
    fake.generation_fails = True
    fake.script("judge_a", no_cost(GOOD["judge_a"]))
    result = run(tmp_path, fake)
    [entry] = load_json(result.run_dir / "run.json")["requests_outside_budget"]
    assert (entry["role"], entry["error"]) == ("judge_a", COST_STOP)
    assert entry["generation_id"] == fake.response_id("judge_a", 1)


def test_g6_catches_a_wrong_answering_model_in_the_database(tmp_path: Path) -> None:
    result = run(tmp_path, fake_with_backup())
    db = tmp_path / "tribunal.db"
    db_execute(db, "UPDATE calls SET answered_model = 'x/y' WHERE role = 'jon'")
    assert gate_map(check(result.run_dir, db_path=db))["G6"].passed is False


def test_a_database_from_an_older_version_is_upgraded(tmp_path: Path) -> None:
    # The laptop's database was made before `answered_model` existed.
    first = run_with_fake(tmp_path, FakeOpenRouter())
    db = tmp_path / "tribunal.db"
    db_execute(db, "ALTER TABLE calls DROP COLUMN answered_model")
    result = run_with_fake(tmp_path, fake_with_backup(), run_id="2026-12-29T00-00-00Z")
    assert result.status == "complete"
    assert "answered_model" in table_columns(db, "calls")
    assert len(db_query(db, "SELECT id FROM calls")) == 14, "the older rows are kept"
    assert first.run_dir != result.run_dir


# --------------------------------------------------------------------- hidden reasoning (G)


def test_hidden_reasoning_is_switched_off_in_every_request_and_recorded(tmp_path: Path) -> None:
    fake = fake_with_backup()
    fake.script("jon", http_error(503))
    result = run(tmp_path, fake, hidden_reasoning=False)
    assert result.status == "complete"
    assert all(r.json["reasoning"] == {"enabled": False} for r in fake.chat_requests())
    roles = load_json(result.run_dir / "run.json")["roles"]
    assert all(roles[role]["hidden_reasoning"] is False for role in ROLES)


def test_without_the_setting_nothing_is_sent_about_reasoning(tmp_path: Path) -> None:
    fake = fake_with_backup()
    result = run(tmp_path, fake)
    assert all("reasoning" not in r.json for r in fake.chat_requests())
    roles = load_json(result.run_dir / "run.json")["roles"]
    assert all(roles[role]["hidden_reasoning"] is None for role in ROLES)


def test_the_projects_configuration_has_a_backup_and_no_hidden_reasoning() -> None:
    from tribunal.setup import load_config

    for settings in load_config(REPO_ROOT / "config" / "tribunal.yaml").roles.values():
        assert settings.backup_model
        vendors = [m.split("/")[0] for m in (settings.model, settings.backup_model)]
        assert vendors[0] != vendors[1]
        assert settings.hidden_reasoning is False


def test_a_model_that_stalls_with_an_open_connection_times_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # E: 180 seconds in all, whatever the provider sends meanwhile. The test makes each
    # second of that limit last a millisecond.
    real = asyncio.timeout
    monkeypatch.setattr(asyncio, "timeout", lambda s: real(None if s is None else s / 1000))
    fake = fake_with_backup()
    inner = fake.transport

    async def stall(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/chat/completions") and MODEL in request.content.decode():
            await asyncio.sleep(3)
        return await inner.handle_async_request(request)

    fake.transport = httpx.MockTransport(stall)
    result = run(tmp_path, fake)
    assert result.status == "complete"
    saved = load_json(result.run_dir / "run.json")
    assert saved["failed_models"] == [MODEL]
    assert all(r["answered_model"] == BACKUP for r in saved["roles"].values())
    assert {r["error"] for r in saved["requests_outside_budget"]} == {"timeout: no answer"}
