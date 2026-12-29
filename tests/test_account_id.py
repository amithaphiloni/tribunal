"""The OpenRouter account ID never reaches the evidence (SPEC criterion 16, N.6)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fakes import FakeOpenRouter, http_error
from support import ADVOCATES, GOOD, all_file_bytes, check, gate_map, load_json, run_with_fake

ACCOUNT = "user_FAKEaccount0001"
REMOVED = "[account removed]"


def assert_no_account_id(tmp_path: Path) -> None:
    for path, data in all_file_bytes(tmp_path):
        assert ACCOUNT.encode() not in data, path


def test_the_account_id_in_a_refusal_is_not_saved(tmp_path: Path) -> None:
    # As on 21 and 28 December: the replies to refused requests hold "user_id".
    fake = FakeOpenRouter()
    fake.account_id = ACCOUNT
    for role in ADVOCATES:
        fake.script(role, *[http_error(429, "Provider returned error")] * 3)
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.run_dir is not None
    saved = load_json(result.run_dir / "raw" / "jon.1.response.json")
    assert saved["user_id"] == REMOVED
    assert saved["error"]["message"] == "Provider returned error", "the rest is kept"
    assert_no_account_id(tmp_path)


def test_the_account_id_in_an_answer_is_not_saved(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.account_id = ACCOUNT
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert result.run_dir is not None
    saved = load_json(result.run_dir / "raw" / "judge_a.1.response.json")
    assert saved["user_id"] == REMOVED
    assert saved["choices"][0]["message"]["content"] == GOOD["judge_a"]
    assert all(g.passed for g in gate_map(check(result.run_dir)).values())
    assert_no_account_id(tmp_path)


@pytest.mark.parametrize("status", [404, 401, 400])
def test_an_error_message_that_quotes_the_account_id_is_shown_without_it(
    tmp_path: Path, status: int
) -> None:
    # N.6: the value of user_id is removed wherever it appears in the reply.
    fake = FakeOpenRouter()
    fake.account_id = ACCOUNT
    fake.script("judge_a", http_error(status, f"not allowed for {ACCOUNT}"))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert ACCOUNT not in (result.stop_reason or "")
    assert_no_account_id(tmp_path)
