"""Running a case: SPEC Part 2 criteria 1-9, Appendices A, C, D, E and F (N.2).

Every test calls tribunal.core.run_case with the fake OpenRouter of tests/fakes.py.
Expected values come from the SPEC, never from the code.
"""

from __future__ import annotations

import json
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fakes import (
    FakeOpenRouter,
    FakeSleep,
    body_error,
    content_text,
    empty_content,
    http_error,
    is_subsequence,
    no_cost,
    null_content,
    reasoning_only,
    timeout,
    usage_for,
)
from fakes import answer as reply_answer
from support import (
    ADVOCATE_HEADINGS,
    ADVOCATES,
    ARGUMENT_ORDER,
    CLOSING_NOTE,
    COST_STOP,
    GOOD,
    JUDGE_HEADINGS,
    JUDGE_LETTER,
    JUDGES,
    KEY,
    KIND,
    MODEL,
    NO_VALID_RULING,
    OTHER_MODEL,
    PAID_MODEL,
    QUOTA_STOP,
    ROLES,
    RULING_HEADING,
    RUN_ID_RE,
    SHA256_RE,
    TIMESTAMP_RE,
    TINY_PRICE,
    all_file_bytes,
    answer,
    argument_heading,
    bench_rows,
    db_query,
    dec,
    distinctive_lines,
    folder_is_empty,
    forbidden_found,
    has_bench,
    load_charge_sheet,
    load_json,
    marked_text,
    md_table,
    outline,
    position_line,
    prompt_body,
    prompt_rel_path,
    prompt_sha256,
    prompt_title,
    prompt_version,
    read_text,
    run_with_fake,
    section,
    sha256_bytes,
    squash,
    strip_marked,
    table_columns,
    truthy,
    verdict_of,
    write_config,
    write_text,
)

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)


# --------------------------------------------------------------------- helpers


def render_case_file(cs: dict[str, Any]) -> str:
    from tribunal.casefile import render_case_file as render

    return render(cs)


def run_dir_of(result: Any) -> Path:
    assert result.run_dir is not None
    return Path(result.run_dir)


def raw(run_dir: Path, name: str) -> Path:
    return run_dir / "raw" / name


def run_json(run_dir: Path) -> Any:
    return load_json(run_dir / "run.json")


def budget(run_dir: Path) -> Any:
    return load_json(run_dir / "budget.json")


def agent(budget_data: Any, role: str) -> Any:
    matches = [a for a in budget_data["agents"] if a["role"] == role]
    assert len(matches) == 1
    return matches[0]


def all_text(rec: Any) -> str:
    return "\n".join(content_text(m) for m in rec.messages)


def prose(role: str, n: int) -> str:
    """An answer with no sections at all, unique to a role and attempt (pitfall 1)."""
    return f"Attempt {n} by {role}: I will answer in prose without any headings at all."


def bad_judge_a() -> str:
    """judge_a's own answer with a bold verdict (pitfall 2)."""
    text = GOOD["judge_a"]
    assert "\nNOT JUSTIFIED\n" in text
    return text.replace("\nNOT JUSTIFIED\n", "\n**NOT JUSTIFIED**\n")


def assert_in_order(text: str, needles: list[str]) -> None:
    last = -1
    for needle in needles:
        pos = text.find(needle, last + 1)
        assert pos > last, f"{needle!r} missing or out of order"
        last = pos


def assert_stopped_before_any_chat(result: Any, fake: FakeOpenRouter, tmp_path: Path) -> None:
    assert result.status == "aborted"
    assert result.exit_code == 2
    assert result.run_dir is None
    assert fake.chat_count() == 0
    assert folder_is_empty(tmp_path / "runs")


# --------------------------------------------------------------------- the good run


def test_a_good_run_is_complete_and_writes_its_folder(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert result.exit_code == 0
    assert result.stop_reason is None
    run_dir = run_dir_of(result)
    assert run_dir.parent.resolve() == (tmp_path / "runs").resolve()
    assert RUN_ID_RE.match(run_dir.name), run_dir.name
    for name in ("protocol.md", "protocol.html", "budget.json", "run.json"):
        assert (run_dir / name).is_file(), name
    for role in ROLES:
        assert raw(run_dir, f"{role}.1.request.json").is_file()
        assert raw(run_dir, f"{role}.1.response.json").is_file()
        assert not raw(run_dir, f"{role}.2.request.json").exists()
        assert read_text(raw(run_dir, f"{role}.md")).strip() == GOOD[role].strip()


def test_exactly_seven_chat_calls_four_advocates_then_three_judges(tmp_path: Path) -> None:
    # Criterion 1.
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake)
    chats = fake.chat_requests()
    assert fake.unidentified == []
    assert len(chats) == 7
    assert sorted(r.role or "" for r in chats) == sorted(ROLES)
    advocate_idx = [r.index for r in chats if r.role in ADVOCATES]
    judge_idx = [r.index for r in chats if r.role in JUDGES]
    assert max(advocate_idx) < min(judge_idx)


def test_chat_requests_use_the_configured_model_and_parameters(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake)
    for rec in fake.chat_requests():
        assert rec.method == "POST"
        assert rec.json["model"] == MODEL
        assert dec(rec.json["temperature"]) == Decimal("0.7")
        assert rec.json["max_tokens"] == 1500


def test_the_key_authenticates_every_openrouter_request(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake)
    assert fake.requests
    for rec in fake.chat_requests():
        assert any(KEY in v for v in rec.headers.values())


def test_advocate_messages_follow_appendix_a(tmp_path: Path) -> None:
    cs = load_charge_sheet()
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake, charge_sheet=cs)
    case_file = render_case_file(load_charge_sheet())
    for role in ADVOCATES:
        msgs = fake.nth_chat(role, 1).messages
        assert [m["role"] for m in msgs] == ["system", "system", "user"], role
        assert content_text(msgs[0]).strip() == case_file.strip()
        assert content_text(msgs[1]).strip() == prompt_body(role).strip()
        task = content_text(msgs[2])
        assert_in_order(task, [f"## {h}" for h in ADVOCATE_HEADINGS])
        assert "answer in exactly this form" in task.lower()


def test_judge_messages_follow_appendix_a(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake)
    case_file = render_case_file(load_charge_sheet())
    arguments_seen = set()
    for role in JUDGES:
        msgs = fake.nth_chat(role, 1).messages
        assert [m["role"] for m in msgs] == ["system", "user", "system", "user"], role
        assert content_text(msgs[0]).strip() == case_file.strip()
        args = content_text(msgs[1])
        arguments_seen.add(args)
        # The four arguments in fixed order, each under its heading (A row 2).
        needles = []
        for adv in ARGUMENT_ORDER:
            needles += [argument_heading(adv), position_line(adv)]
        assert_in_order(args, needles)
        for adv in ADVOCATES:
            assert args.count(argument_heading(adv)) == 1
            for line in distinctive_lines(adv):
                assert line in args
        assert content_text(msgs[2]).strip() == prompt_body(role).strip()
        task = content_text(msgs[3])
        assert_in_order(task, [f"## {h}" for h in JUDGE_HEADINGS])
        assert "answer in exactly this form" in task.lower()
    assert len(arguments_seen) == 1, "message 2 is the same for all three judges"


def test_the_case_file_is_shared_and_its_hash_recorded(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    firsts = {content_text(r.messages[0]) for r in fake.chat_requests()}
    assert len(firsts) == 1, "message 1 is the same for all 7 agents"
    case_file = render_case_file(load_charge_sheet())
    expected = sha256_bytes(case_file.encode("utf-8"))
    assert run_json(run_dir_of(result))["case_file_sha256"] == expected


def test_only_the_prompt_body_is_sent(tmp_path: Path) -> None:
    # Appendix M: the front matter and the changelog are never sent to a model.
    fake = FakeOpenRouter()
    run_with_fake(tmp_path, fake)
    for rec in fake.chat_requests():
        text = all_text(rec)
        assert "## Changelog" not in text
        assert f"version: {prompt_version(rec.role or '')}" not in text
        assert "source: docs/case_pack.md" not in text
        assert prompt_title(rec.role or "") in text


# --------------------------------------------------------------------- isolation


def test_judges_never_receive_another_judges_output(tmp_path: Path) -> None:
    # Criterion 4 and A.2. judge_a needs a repair, so its second request is built
    # while the other judges may already have answered.
    fake = FakeOpenRouter()
    fake.script("judge_a", bad_judge_a())
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("judge_a") == 2
    run_dir = run_dir_of(result)
    for judge in JUDGES:
        sent = [all_text(r) for r in fake.chat_requests(judge)]
        saved = [read_text(p) for p in sorted((run_dir / "raw").glob(f"{judge}.*.request.json"))]
        assert len(saved) == len(sent)
        for other in JUDGES:
            if other == judge:
                continue
            for line in [*distinctive_lines(other), section(GOOD[other], "Doubt")]:
                for text in sent:
                    assert line not in text, f"{judge} received output of {other}"
                for text in saved:
                    assert json.dumps(line)[1:-1] not in text and line not in text


def test_advocates_never_receive_another_advocates_output(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("tyrion", prose("tyrion", 1))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    for adv in ADVOCATES:
        for other in ADVOCATES:
            if other == adv:
                continue
            for rec in fake.chat_requests(adv):
                text = all_text(rec)
                for line in [*distinctive_lines(other), position_line(other)]:
                    assert line not in text, f"{adv} received output of {other}"


# --------------------------------------------------------------------- repair retries


def test_a_repair_resends_the_same_messages_plus_the_answer_and_the_violations(
    tmp_path: Path,
) -> None:
    # Appendix E, repair row; criterion 1 (retries are recorded, not extra agents).
    bad = answer("bad_cite_F9")
    fake = FakeOpenRouter()
    fake.script("jon", bad)
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert result.exit_code == 0
    assert fake.chat_count("jon") == 2
    first = fake.nth_chat("jon", 1).messages
    second = fake.nth_chat("jon", 2).messages
    assert len(second) == len(first) + 2
    assert second[: len(first)] == first
    assert second[-2]["role"] == "assistant"
    assert content_text(second[-2]).strip() == bad.strip()
    assert second[-1]["role"] == "user"
    assert content_text(second[-1]).strip()

    run_dir = run_dir_of(result)
    for n in (1, 2):
        assert raw(run_dir, f"jon.{n}.request.json").is_file()
        assert raw(run_dir, f"jon.{n}.response.json").is_file()
    saved = json.loads(read_text(raw(run_dir, "jon.2.request.json")))
    assert saved == fake.nth_chat("jon", 2).json
    assert read_text(raw(run_dir, "jon.md")).strip() == GOOD["jon"].strip()

    rj = run_json(run_dir)
    assert rj["roles"]["jon"]["attempts"] == 2
    assert rj["roles"]["jon"]["valid"] is True
    b = budget(run_dir)
    assert len(b["agents"]) == 7
    jon = agent(b, "jon")
    assert [a["attempt"] for a in jon["attempts"]] == [1, 2]
    assert [a["valid"] for a in jon["attempts"]] == [False, True]

    # The judges hear the accepted answer, never the rejected one.
    for judge in JUDGES:
        args = content_text(fake.nth_chat(judge, 1).messages[1])
        assert "[F9]" not in args
        assert "[F4][S8E6]" in args


def test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling(tmp_path: Path) -> None:
    # Pitfall 1, criterion 6, Appendix E.
    bads = [answer("bad_judge_prose"), answer("bad_verdict_bold"),
            answer("bad_verdict_titlecase")]
    fake = FakeOpenRouter()
    fake.script("judge_b", *bads, GOOD["judge_b"])  # a 4th answer must never be asked for
    result = run_with_fake(tmp_path, fake)
    assert result.status == "incomplete"
    assert result.exit_code == 1
    assert fake.chat_count("judge_b") == 3

    first = fake.nth_chat("judge_b", 1).messages
    for n, previous in ((2, bads[0]), (3, bads[1])):
        msgs = fake.nth_chat("judge_b", n).messages
        assert msgs[: len(first)] == first
        assert msgs[-2]["role"] == "assistant"
        assert content_text(msgs[-2]).strip() == previous.strip()
        assert msgs[-1]["role"] == "user"

    run_dir = run_dir_of(result)
    assert not raw(run_dir, "judge_b.md").exists()
    for n in (1, 2, 3):
        assert raw(run_dir, f"judge_b.{n}.request.json").is_file()
        assert raw(run_dir, f"judge_b.{n}.response.json").is_file()
    assert not raw(run_dir, "judge_b.4.request.json").exists()

    rj = run_json(run_dir)
    assert rj["status"] == "incomplete"
    assert rj["roles"]["judge_b"]["attempts"] == 3
    assert rj["roles"]["judge_b"]["valid"] is False
    for judge in ("judge_a", "judge_c"):
        assert rj["roles"][judge]["valid"] is True
    jb = agent(budget(run_dir), "judge_b")
    assert [a["valid"] for a in jb["attempts"]] == [False, False, False]

    md = read_text(run_dir / "protocol.md")
    assert NO_VALID_RULING in strip_marked(md)
    for judge in JUDGES:
        assert strip_marked(md).count(RULING_HEADING[judge]) == 1
    bench = bench_rows(md)
    b_cell = bench["Verdict"][1]
    assert "JUSTIFIED" not in b_cell
    assert "No valid ruling" in b_cell
    assert verdict_of("judge_a") in bench["Verdict"][0]
    assert verdict_of("judge_c") in bench["Verdict"][2]
    block_b = md[md.index(RULING_HEADING["judge_b"]): md.index(RULING_HEADING["judge_c"])]
    assert "JUSTIFIED" not in strip_marked(block_b)


def tyrion_bad(n: int) -> str:
    text = GOOD["tyrion"]
    if n == 1:
        return prose("tyrion", 1)
    if n == 2:
        assert "[F4]" in text
        return text.replace("[F4]", "[F9]")
    point_3 = next(ln for ln in text.splitlines() if ln.startswith("3. "))
    return text.replace(point_3 + "\n", "")


def test_an_advocate_that_never_answers_validly_stops_before_the_judges(
    tmp_path: Path,
) -> None:
    fake = FakeOpenRouter()
    fake.script("tyrion", tyrion_bad(1), tyrion_bad(2), tyrion_bad(3), GOOD["tyrion"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "incomplete"
    assert result.exit_code == 1
    assert fake.chat_count("tyrion") == 3
    for judge in JUDGES:
        assert fake.chat_count(judge) == 0
    run_dir = run_dir_of(result)
    for name in ("protocol.md", "budget.json", "run.json"):
        assert (run_dir / name).is_file()
    rj = run_json(run_dir)
    assert rj["roles"]["tyrion"] == {**rj["roles"]["tyrion"], "attempts": 3, "valid": False}
    for judge in JUDGES:
        assert rj["roles"][judge]["attempts"] == 0
        assert rj["roles"][judge]["valid"] is False
    assert list(rj["roles"]) == list(ROLES)
    rows = db_query(tmp_path / "tribunal.db", "SELECT status FROM runs")
    assert [r["status"] for r in rows] == ["incomplete"]


def test_the_hard_limit_is_21_requests(tmp_path: Path) -> None:
    # Appendix E: 7 roles x 3 attempts.
    fake = FakeOpenRouter()
    for adv in ADVOCATES:
        fake.script(adv, prose(adv, 1), prose(adv, 2))  # the third answer is good
    for judge in JUDGES:
        fake.script(judge, prose(judge, 1), prose(judge, 2), prose(judge, 3), GOOD[judge])
    result = run_with_fake(tmp_path, fake)
    assert fake.chat_count() == 21
    assert result.status == "incomplete"
    assert result.exit_code == 1


@pytest.mark.parametrize("kind", ["null", "empty", "reasoning_only"])
def test_an_empty_answer_is_repaired_and_its_raw_response_saved(
    tmp_path: Path, kind: str
) -> None:
    # Pitfall 5.
    reply = {"null": null_content(), "empty": empty_content(),
             "reasoning_only": reasoning_only(GOOD["jon"])}[kind]
    fake = FakeOpenRouter()
    fake.script("jon", reply)
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 2
    run_dir = run_dir_of(result)
    saved = json.loads(read_text(raw(run_dir, "jon.1.response.json")))
    assert saved["choices"][0]["message"] == reply.message_fields
    assert run_json(run_dir)["roles"]["jon"]["attempts"] == 2
    assert [a["valid"] for a in agent(budget(run_dir), "jon")["attempts"]] == [False, True]


def test_an_answer_in_a_code_block_is_repaired_not_stripped(tmp_path: Path) -> None:
    # Pitfall 19.
    fake = FakeOpenRouter()
    fake.script("jon", answer("bad_codeblock"))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 2
    run_dir = run_dir_of(result)
    assert run_json(run_dir)["roles"]["jon"]["attempts"] == 2
    assert "```" not in read_text(raw(run_dir, "jon.md"))


def test_a_near_miss_verdict_is_repaired_not_normalized(tmp_path: Path) -> None:
    # Pitfall 2.
    fake = FakeOpenRouter()
    fake.script("judge_a", bad_judge_a())
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("judge_a") == 2
    run_dir = run_dir_of(result)
    attempts = agent(budget(run_dir), "judge_a")["attempts"]
    assert [a["valid"] for a in attempts] == [False, True]
    bench = bench_rows(read_text(run_dir / "protocol.md"))
    assert squash(marked_text(bench["Verdict"][0], "judge_a")) == "NOT JUSTIFIED"


# --------------------------------------------------------------------- HTTP errors (E)


@pytest.mark.parametrize("status", [408, 500, 502, 503, 504])
def test_transient_http_errors_are_retried_with_backoff(tmp_path: Path, status: int) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", http_error(status))
    sleep = FakeSleep()
    result = run_with_fake(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert result.exit_code == 0
    assert fake.chat_count("jon") == 2
    assert fake.nth_chat("jon", 1).json == fake.nth_chat("jon", 2).json, "the same request"
    assert 5.0 in sleep.delays
    run_dir = run_dir_of(result)
    # An HTTP retry is not a new attempt (Appendix C); the files keep the last response.
    assert run_json(run_dir)["roles"]["jon"]["attempts"] == 1
    attempts = agent(budget(run_dir), "jon")["attempts"]
    assert len(attempts) == 1
    assert attempts[0]["generation_id"] == fake.response_id("jon", 2)
    assert json.loads(read_text(raw(run_dir, "jon.1.response.json")))["id"] == (
        fake.response_id("jon", 2)
    )
    assert not raw(run_dir, "jon.2.request.json").exists()


def test_a_timeout_is_retried(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", timeout())
    sleep = FakeSleep()
    result = run_with_fake(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 2
    assert 5.0 in sleep.delays
    assert run_json(run_dir_of(result))["roles"]["jon"]["attempts"] == 1


def test_the_second_retry_waits_20_seconds(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", http_error(500), timeout())
    sleep = FakeSleep()
    result = run_with_fake(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 3
    assert is_subsequence([5.0, 20.0], sleep.delays), sleep.delays


def test_after_two_retries_the_run_is_aborted(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", http_error(503), http_error(503), http_error(503), GOOD["jon"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == 2
    assert fake.chat_count("jon") == 3
    for judge in JUDGES:
        assert fake.chat_count(judge) == 0


def test_retry_after_is_obeyed(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", http_error(503, headers={"Retry-After": "7"}))
    sleep = FakeSleep()
    result = run_with_fake(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert 7.0 in sleep.delays


def test_rate_limit_reset_wait_is_capped_at_60_seconds(tmp_path: Path) -> None:
    # A reset an hour away (in ms, as OpenRouter sends it) is waited for at most 60 s.
    reset_ms = str(int((time.time() + 3600) * 1000))
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("jon", http_error(429, headers={"X-RateLimit-Reset": reset_ms}))
    sleep = FakeSleep()
    result = run_with_fake(tmp_path, fake, sleep)
    assert result.status == "complete"
    assert 60.0 in sleep.delays
    assert max(sleep.delays) <= 60.0


def test_a_per_minute_429_is_told_apart_by_the_key_status_and_retried(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("jon", http_error(429))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 2
    first_429 = fake.nth_chat("jon", 1).index
    assert any(r.index > first_429 for r in fake.requests_to("/key")), (
        "the key status is read after the 429"
    )


@pytest.mark.parametrize("then_key", [0, "error"], ids=["remaining_0", "key_unreadable"])
def test_the_daily_quota_429_stops_at_once(tmp_path: Path, then_key: Any) -> None:
    # Pitfall 7 and Appendix E.
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("jon", http_error(429, then_key=then_key), GOOD["jon"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == 2
    assert result.stop_reason == QUOTA_STOP
    assert fake.chat_count("jon") == 1, "never retried"
    for judge in JUDGES:
        assert fake.chat_count(judge) == 0
    run_dir = run_dir_of(result)
    rj = run_json(run_dir)
    assert rj["status"] == "aborted"
    assert rj["stop_reason"] == QUOTA_STOP
    assert budget(run_dir)["status"] == "aborted"


@pytest.mark.parametrize("status", [401, 402])
def test_401_and_402_stop_without_retry_exit_3(tmp_path: Path, status: int) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", http_error(status), GOOD["jon"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == 3
    assert fake.chat_count("jon") == 1
    for judge in JUDGES:
        assert fake.chat_count(judge) == 0


def test_404_stops_and_tells_the_human_what_to_check(tmp_path: Path) -> None:
    # Pitfall 8 and Appendix E.
    fake = FakeOpenRouter()
    fake.script("jon", http_error(404, "No endpoints found matching your data policy"),
                GOOD["jon"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == 2
    assert fake.chat_count("jon") == 1
    reason = (result.stop_reason or "").lower()
    assert "model" in reason
    assert "privacy" in reason


def test_a_200_with_an_error_body_is_handled_as_its_code(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", body_error(502))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count("jon") == 2
    assert run_json(run_dir_of(result))["roles"]["jon"]["attempts"] == 1


@pytest.mark.parametrize(
    ("code", "then_key", "exit_code", "stop_reason"),
    [(429, 0, 2, QUOTA_STOP), (401, None, 3, None), (404, None, 2, None)],
)
def test_a_200_with_a_fatal_error_body_stops(
    tmp_path: Path, code: int, then_key: Any, exit_code: int, stop_reason: str | None
) -> None:
    fake = FakeOpenRouter(key_remaining=40)
    reply = body_error(code, then_key=then_key) if then_key is not None else body_error(code)
    fake.script("jon", reply, GOOD["jon"])
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == exit_code
    assert fake.chat_count("jon") == 1
    if stop_reason is not None:
        assert result.stop_reason == stop_reason


# --------------------------------------------------------------------- cost (D, E, F)


def test_a_missing_cost_is_read_from_the_generation_record(tmp_path: Path) -> None:
    # Pitfall 9 and Appendix D.
    fake = FakeOpenRouter()
    fake.script("jon", no_cost(GOOD["jon"], generation_cost=0.05))
    config = write_config(tmp_path, cost_cap="5.00")
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert result.status == "complete"
    gens = fake.requests_to("/generation")
    assert [g.query.get("id") for g in gens] == [fake.response_id("jon", 1)]
    jon = agent(budget(run_dir_of(result)), "jon")
    assert dec(jon["attempts"][0]["cost_usd"]) == Decimal("0.05")
    assert dec(jon["cost_usd"]) == Decimal("0.05")


def test_when_no_cost_can_be_read_the_run_fails_without_inventing_one(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.generation_fails = True
    fake.script("jon", no_cost(GOOD["jon"]))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.exit_code == 2
    assert result.stop_reason == COST_STOP


def test_costs_are_summed_exactly_as_decimals(tmp_path: Path) -> None:
    # Criterion 7 and Appendix D: float sums would give 0.9999999999999999.
    costs = {"jon": 0.1, "tyrion": 0.2, "daenerys": 0.1, "grey_worm": 0.2,
             "judge_a": 0.1, "judge_b": 0.2, "judge_c": 0.1}
    fake = FakeOpenRouter()
    for role, cost in costs.items():
        fake.script(role, reply_answer(GOOD[role], cost=cost))
    config = write_config(tmp_path, cost_cap="5.00")
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert result.status == "complete"
    b = budget(run_dir_of(result))
    for role, cost in costs.items():
        assert dec(agent(b, role)["cost_usd"]) == Decimal(str(cost))
    assert dec(b["totals"]["cost_usd"]) == Decimal("1.0")
    rows = db_query(tmp_path / "tribunal.db", "SELECT cost_usd FROM calls")
    assert sum((dec(r["cost_usd"]) for r in rows), Decimal(0)) == Decimal("1.0")


def test_no_new_call_starts_once_the_cap_is_passed(tmp_path: Path) -> None:
    # Appendix F, during the run: 4 x 0.10 > 0.25, so no judge may start.
    fake = FakeOpenRouter()
    for adv in ADVOCATES:
        fake.script(adv, reply_answer(GOOD[adv], cost=0.1))
    config = write_config(tmp_path, cost_cap="0.25")
    result = run_with_fake(tmp_path, fake, config_path=config)
    for judge in JUDGES:
        assert fake.chat_count(judge) == 0
    assert result.status != "complete"
    assert result.exit_code != 0


@pytest.mark.parametrize("where", ["default", "one_role"])
def test_a_paid_model_with_cap_0_stops_before_the_first_call(tmp_path: Path, where: str) -> None:
    # Criterion 9 and Appendix F.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), PAID_MODEL: (TINY_PRICE, TINY_PRICE)})
    if where == "default":
        config = write_config(tmp_path, model=PAID_MODEL)
    else:
        config = write_config(tmp_path, roles={"judge_b": {"model": PAID_MODEL}})
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert_stopped_before_any_chat(result, fake, tmp_path)


def test_a_model_with_only_a_completion_price_is_not_free(tmp_path: Path) -> None:
    # Appendix F: free means both prices are "0".
    fake = FakeOpenRouter(models={MODEL: ("0", TINY_PRICE)})
    result = run_with_fake(tmp_path, fake)
    assert_stopped_before_any_chat(result, fake, tmp_path)


def test_a_paid_model_under_a_raised_cap_may_run(tmp_path: Path) -> None:
    # Appendix F: with a cap above 0 the worst-case bound decides.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), PAID_MODEL: (TINY_PRICE, TINY_PRICE)})
    config = write_config(tmp_path, cost_cap="5.00", roles={"judge_b": {"model": PAID_MODEL}})
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert result.status == "complete"
    assert fake.nth_chat("judge_b", 1).json["model"] == PAID_MODEL


def test_a_paid_model_whose_worst_case_passes_the_cap_stops(tmp_path: Path) -> None:
    # The bound for one role is at least 1500 x 0.000001 x 3 = 0.0045 > 0.001.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), PAID_MODEL: (TINY_PRICE, TINY_PRICE)})
    config = write_config(tmp_path, cost_cap="0.001", roles={"judge_b": {"model": PAID_MODEL}})
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert_stopped_before_any_chat(result, fake, tmp_path)


def test_fewer_than_7_free_requests_left_stops_before_the_first_call(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=6)
    result = run_with_fake(tmp_path, fake)
    assert_stopped_before_any_chat(result, fake, tmp_path)
    assert fake.requests_to("/key"), "the key status is read before the run"


def test_exactly_7_free_requests_left_is_enough(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=7)
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.chat_count() == 7


def test_an_absent_quota_field_lets_the_run_go_on(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=None)
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"


# --------------------------------------------------------------------- setup errors


SETUP_CASES = [
    "missing_key", "model_not_set", "unknown_role", "model_not_listed", "broken_yaml",
    "no_defendant", "no_act", "no_question", "empty_defendant", "empty_act", "empty_question",
]


@pytest.mark.parametrize("case", SETUP_CASES)
def test_setup_errors_raise_before_any_chat_request_or_folder(tmp_path: Path, case: str) -> None:
    # Appendix E row 1, N.2, pitfall 10.
    from tribunal.errors import SetupError

    fake = FakeOpenRouter()
    cs = load_charge_sheet()
    kwargs: dict[str, Any] = {}
    if case == "missing_key":
        kwargs["api_key"] = ""
    elif case == "model_not_set":
        kwargs["config_path"] = write_config(tmp_path, model=None)
    elif case == "unknown_role":
        kwargs["config_path"] = write_config(tmp_path, extra_roles={"judge_d": {}})
    elif case == "model_not_listed":
        kwargs["config_path"] = write_config(tmp_path, model="fake-vendor/not-listed:free")
    elif case == "broken_yaml":
        path = tmp_path / "config" / "tribunal.yaml"
        write_text(path, "schema_version: 1\ndefaults: [unclosed\n  model: x\n")
        kwargs["config_path"] = path
    else:
        field = {"defendant": "defendant", "act": "what_happened",
                 "question": "question"}[case.split("_", 1)[1]]
        if case.startswith("no_"):
            del cs["case"][field]
        else:
            cs["case"][field] = ""
    kwargs["charge_sheet"] = cs
    with pytest.raises(SetupError):
        run_with_fake(tmp_path, fake, **kwargs)
    assert fake.chat_count() == 0
    assert folder_is_empty(tmp_path / "runs")
    if case == "missing_key":
        assert fake.requests == [], "nothing is sent without a key"


# --------------------------------------------------------------------- run.json (C.2)


def test_run_json_has_the_shape_of_c2(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    run_dir = run_dir_of(result)
    rj = run_json(run_dir)
    assert rj["schema_version"] == 1
    assert rj["run_id"] == run_dir.name
    assert rj["case_id"] == "TRB-JS-001"
    assert rj["status"] == "complete"
    assert rj["stop_reason"] is None
    assert TIMESTAMP_RE.match(rj["started_at"])
    assert TIMESTAMP_RE.match(rj["finished_at"])
    assert rj["run_id"] == rj["started_at"][:19].replace(":", "-") + "Z"
    assert rj["finished_at"] >= rj["started_at"]
    assert SHA256_RE.match(rj["case_file_sha256"])
    assert rj["modified"] is False
    assert rj["argument_order"] == list(ARGUMENT_ORDER)
    assert list(rj["roles"]) == list(ROLES)
    for role in ROLES:
        r = rj["roles"][role]
        assert r["kind"] == KIND[role]
        assert r["model"] == MODEL
        assert dec(r["temperature"]) == Decimal("0.7")
        assert r["max_tokens"] == 1500
        assert str(r["prompt_file"]).replace("\\", "/") == prompt_rel_path(role)
        assert r["prompt_version"] == prompt_version(role)
        assert r["prompt_sha256"] == prompt_sha256(role)
        assert r["attempts"] == 1
        assert r["valid"] is True


def test_a_modified_charge_sheet_is_flagged(tmp_path: Path) -> None:
    cs = load_charge_sheet()
    cs["case"]["question"] = "Was Jon Snow right to act alone in the throne room?"
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake, charge_sheet=cs, modified=True)
    assert run_json(run_dir_of(result))["modified"] is True
    for rec in fake.chat_requests():
        assert "Was Jon Snow right to act alone in the throne room?" in content_text(
            rec.messages[0]
        )


def test_a_per_role_model_override_is_used_and_recorded(tmp_path: Path) -> None:
    # Appendix G and criterion 8.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), OTHER_MODEL: ("0", "0")})
    config = write_config(
        tmp_path, roles={"judge_c": {"model": OTHER_MODEL, "temperature": 0.2, "max_tokens": 900}}
    )
    result = run_with_fake(tmp_path, fake, config_path=config)
    assert result.status == "complete"
    req = fake.nth_chat("judge_c", 1).json
    assert req["model"] == OTHER_MODEL
    assert dec(req["temperature"]) == Decimal("0.2")
    assert req["max_tokens"] == 900
    assert fake.nth_chat("judge_b", 1).json["model"] == MODEL
    run_dir = run_dir_of(result)
    rj = run_json(run_dir)
    assert rj["roles"]["judge_c"]["model"] == OTHER_MODEL
    assert rj["roles"]["judge_c"]["max_tokens"] == 900
    assert rj["roles"]["judge_b"]["model"] == MODEL
    assert agent(budget(run_dir), "judge_c")["model"] == OTHER_MODEL
    rows = md_table(read_text(run_dir / "protocol.md"), ["Role", "Model", "Prompt version"])
    assert sum(OTHER_MODEL in " ".join(r) for r in rows) == 1


def test_saved_requests_are_the_json_bodies_sent(tmp_path: Path) -> None:
    # Appendix C and pitfall 15: the JSON body, never the headers.
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    run_dir = run_dir_of(result)
    for role in ROLES:
        saved = json.loads(read_text(raw(run_dir, f"{role}.1.request.json")))
        assert saved == fake.nth_chat(role, 1).json
        response = json.loads(read_text(raw(run_dir, f"{role}.1.response.json")))
        assert response["id"] == fake.response_id(role, 1)


# --------------------------------------------------------------------- budget.json (D)


def test_budget_json_has_the_shape_of_d_and_exact_sums(tmp_path: Path) -> None:
    # Criterion 7.
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    run_dir = run_dir_of(result)
    b = budget(run_dir)
    assert b["schema_version"] == 1
    assert b["run_id"] == run_dir.name
    assert b["status"] == "complete"
    assert b["currency"] == "USD"
    assert b["source"] == "openrouter"
    assert dec(b["cost_cap_usd"]) == Decimal("0")
    assert [a["role"] for a in b["agents"]] == list(ROLES)
    totals = {"prompt_tokens": 0, "completion_tokens": 0}
    total_cost = Decimal(0)
    for a in b["agents"]:
        role = a["role"]
        u = usage_for(role)
        assert a["kind"] == KIND[role]
        assert a["model"] == MODEL
        assert a["prompt_version"] == prompt_version(role)
        assert len(a["attempts"]) == 1
        att = a["attempts"][0]
        assert att["attempt"] == 1
        assert att["generation_id"] == fake.response_id(role, 1)
        assert att["prompt_tokens"] == u["prompt_tokens"]
        assert att["completion_tokens"] == u["completion_tokens"]
        assert att["reasoning_tokens"] == u["reasoning_tokens"]
        assert att["cached_tokens"] == u["cached_tokens"]
        assert dec(att["cost_usd"]) == Decimal(0)
        assert isinstance(att["latency_ms"], int) and not isinstance(att["latency_ms"], bool)
        assert att["latency_ms"] >= 0
        assert att["valid"] is True
        assert a["prompt_tokens"] == u["prompt_tokens"]
        assert a["completion_tokens"] == u["completion_tokens"]
        assert a["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"]
        assert dec(a["cost_usd"]) == Decimal(0)
        totals["prompt_tokens"] += a["prompt_tokens"]
        totals["completion_tokens"] += a["completion_tokens"]
        total_cost += dec(a["cost_usd"])
    t = b["totals"]
    assert t["prompt_tokens"] == totals["prompt_tokens"]
    assert t["completion_tokens"] == totals["completion_tokens"]
    assert t["total_tokens"] == totals["prompt_tokens"] + totals["completion_tokens"]
    assert dec(t["cost_usd"]) == total_cost


def test_failed_attempts_are_counted_in_the_budget(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", prose("jon", 1))
    result = run_with_fake(tmp_path, fake)
    b = budget(run_dir_of(result))
    jon = agent(b, "jon")
    u = usage_for("jon")
    assert jon["prompt_tokens"] == 2 * u["prompt_tokens"]
    assert jon["completion_tokens"] == 2 * u["completion_tokens"]
    assert b["totals"]["prompt_tokens"] == sum(a["prompt_tokens"] for a in b["agents"])
    assert b["totals"]["prompt_tokens"] == sum(
        usage_for(r)["prompt_tokens"] for r in ROLES
    ) + u["prompt_tokens"]


# --------------------------------------------------------------------- database (H.6)


H6_COLUMNS = {
    "charge_sheets": {"id", "created_at", "defendant", "act", "question", "modified", "sha256"},
    "runs": {"id", "charge_sheet_id", "status", "started_at", "finished_at", "run_dir",
             "stop_reason"},
    "calls": {"id", "run_id", "role", "kind", "attempt", "model", "prompt_version",
              "generation_id", "prompt_tokens", "completion_tokens", "reasoning_tokens",
              "cached_tokens", "cost_usd", "latency_ms", "valid", "verdict", "error",
              "created_at"},
}


def test_the_database_holds_the_same_figures(tmp_path: Path) -> None:
    # Criterion 7 and H.6.
    fake = FakeOpenRouter()
    fake.script("jon", prose("jon", 1))
    result = run_with_fake(tmp_path, fake)
    run_dir = run_dir_of(result)
    db = tmp_path / "tribunal.db"
    for table, cols in H6_COLUMNS.items():
        assert cols <= table_columns(db, table), table
    runs = db_query(db, "SELECT * FROM runs")
    assert len(runs) == 1
    run = runs[0]
    assert run["id"] == run_dir.name
    assert run["status"] == "complete"
    assert Path(run["run_dir"]).name == run_dir.name
    sheets = db_query(db, "SELECT * FROM charge_sheets WHERE id = ?", (run["charge_sheet_id"],))
    assert len(sheets) == 1
    cs = load_charge_sheet()["case"]
    assert sheets[0]["defendant"] == cs["defendant"]
    assert sheets[0]["act"] == cs["what_happened"]
    assert sheets[0]["question"] == cs["question"]
    assert not truthy(sheets[0]["modified"])

    calls = db_query(db, "SELECT * FROM calls WHERE run_id = ?", (run_dir.name,))
    b = budget(run_dir)
    assert len(calls) == sum(len(a["attempts"]) for a in b["agents"]) == 8
    for a in b["agents"]:
        rows = sorted((c for c in calls if c["role"] == a["role"]), key=lambda c: c["attempt"])
        assert [c["attempt"] for c in rows] == [x["attempt"] for x in a["attempts"]]
        for row, att in zip(rows, a["attempts"], strict=True):
            assert row["kind"] == a["kind"]
            assert row["model"] == a["model"]
            assert row["prompt_version"] == a["prompt_version"]
            assert row["generation_id"] == att["generation_id"]
            assert row["prompt_tokens"] == att["prompt_tokens"]
            assert row["completion_tokens"] == att["completion_tokens"]
            assert row["reasoning_tokens"] == att["reasoning_tokens"]
            assert row["cached_tokens"] == att["cached_tokens"]
            assert isinstance(row["cost_usd"], str), "cost_usd is decimal text"
            assert dec(row["cost_usd"]) == dec(att["cost_usd"])
            assert truthy(row["valid"]) is att["valid"]
    for judge in JUDGES:
        row = next(c for c in calls if c["role"] == judge)
        assert row["verdict"] == verdict_of(judge)
    for adv in ADVOCATES:
        assert all(c["verdict"] is None for c in calls if c["role"] == adv)
    assert sum(c["prompt_tokens"] for c in calls) == b["totals"]["prompt_tokens"]
    assert sum(c["completion_tokens"] for c in calls) == b["totals"]["completion_tokens"]


def test_no_database_is_written_when_db_path_is_none(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake, db=False)
    assert result.status == "complete"
    assert not list(tmp_path.glob("*.db"))


@pytest.mark.parametrize("scenario", ["complete", "incomplete", "aborted"])
def test_one_status_word_everywhere(tmp_path: Path, scenario: str) -> None:
    # C.3: the same word in RunResult, run.json, budget.json and the database.
    fake = FakeOpenRouter()
    if scenario == "incomplete":
        fake.script("judge_b", *(prose("judge_b", n) for n in (1, 2, 3)))
    elif scenario == "aborted":
        fake.script("judge_a", http_error(404))
    result = run_with_fake(tmp_path, fake)
    assert result.status == scenario
    assert result.exit_code == {"complete": 0, "incomplete": 1, "aborted": 2}[scenario]
    run_dir = run_dir_of(result)
    assert run_json(run_dir)["status"] == scenario
    assert budget(run_dir)["status"] == scenario
    rows = db_query(tmp_path / "tribunal.db", "SELECT status FROM runs WHERE id = ?",
                    (run_dir.name,))
    assert [r["status"] for r in rows] == [scenario]


@pytest.mark.parametrize("scenario", ["complete", "auth_error", "repair"])
def test_the_key_appears_nowhere_in_the_evidence(tmp_path: Path, scenario: str) -> None:
    # Part 3, pitfall 15, criterion 12.
    fake = FakeOpenRouter()
    if scenario == "auth_error":
        fake.script("grey_worm", http_error(401, "invalid key"))
    elif scenario == "repair":
        fake.script("judge_c", prose("judge_c", 1))
    result = run_with_fake(tmp_path, fake)
    assert KEY not in str(result.stop_reason or "")
    run_dir = run_dir_of(result)
    files = all_file_bytes(run_dir)
    assert files
    for path, data in files:
        assert KEY.encode() not in data, path
        assert b"Bearer " not in data, path
    for path in (run_dir / "raw").glob("*.request.json"):
        saved = json.loads(read_text(path))
        assert not any(k.lower() in ("headers", "authorization") for k in saved), path
    for path, data in all_file_bytes(tmp_path):
        if path.suffix == ".db" or path.name.startswith("tribunal.db"):
            assert KEY.encode() not in data


# --------------------------------------------------------------------- concurrency (Part 3, F)


def test_advocates_and_judges_run_in_parallel_at_most_4_at_once(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.yield_steps = 50
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    assert fake.max_in_flight <= 4
    assert fake.max_in_flight_by_kind["advocate"] >= 2
    assert fake.max_in_flight_by_kind["judge"] >= 2


# --------------------------------------------------------------------- protocol.md (C.1)


def test_the_protocol_has_the_parts_of_c1_in_order(tmp_path: Path) -> None:
    # Criteria 5 and 8.
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    run_dir = run_dir_of(result)
    md = read_text(run_dir / "protocol.md")
    own = strip_marked(md)
    cs = load_charge_sheet()["case"]

    # 1. Header
    assert "TRB-JS-001" in own
    assert cs["question"] in own
    assert run_dir.name in own
    assert "complete" in own
    rows = md_table(md, ["Role", "Model", "Prompt version"])
    assert len(rows) == 7
    for role in ROLES:
        key = role.replace("_", " ")
        matching = [r for r in rows if key in r[0].lower().replace("_", " ")]
        assert len(matching) == 1, role
        assert MODEL in matching[0][1]
        assert prompt_version(role) in matching[0][2]

    # 2. The Bench: columns A, B, C; rows Verdict, Main principle, Doubt; nothing more.
    assert "The Bench" in own
    bench = bench_rows(md)
    assert set(bench) == {"Verdict", "Main principle", "Doubt"}
    for i, judge in enumerate(JUDGES):
        assert squash(marked_text(bench["Verdict"][i], judge)) == verdict_of(judge)
        assert squash(section(GOOD[judge], "Main principle")) in squash(
            marked_text(bench["Main principle"][i], judge)
        )
        assert squash(section(GOOD[judge], "Doubt")) in squash(
            marked_text(bench["Doubt"][i], judge)
        )

    # 3. Rulings, each in its own block, A, B, C.
    assert_in_order(md, ["The Bench"] + [RULING_HEADING[j] for j in JUDGES]
                    + ["The Arguments Heard"])
    for i, judge in enumerate(JUDGES):
        start = md.index(RULING_HEADING[judge])
        end = (md.index(RULING_HEADING[JUDGES[i + 1]]) if i < 2
               else md.index("The Arguments Heard"))
        block = marked_text(md[start:end], judge)
        for line in distinctive_lines(judge):
            assert line in block
        assert squash(section(GOOD[judge], "Strongest objection")) in squash(block)

    # 4. The Arguments Heard, verbatim, inside each advocate's marks.
    for adv in ADVOCATES:
        assert GOOD[adv].strip() in marked_text(md, adv)

    # 5. Budget, pointing to budget.json, after the arguments.
    assert md.rindex("budget.json") > md.index("The Arguments Heard")

    # 6. The fixed closing note, last.
    tail = md.rstrip().rstrip("*_ \n")
    assert tail.endswith(CLOSING_NOTE.rstrip(".")) or tail.endswith(CLOSING_NOTE)
    assert md.rindex(CLOSING_NOTE.rstrip(".")) > md.rindex("budget.json")


def test_all_agent_text_in_the_protocol_sits_between_marks(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    md = read_text(run_dir_of(result) / "protocol.md")
    for role in ROLES:
        opens = md.count(f"<!-- agent:{role} -->")
        closes = md.count(f"<!-- /agent:{role} -->")
        assert opens == closes >= 1, role
    own = strip_marked(md)
    for role in ROLES:
        for line in distinctive_lines(role):
            assert line not in own, f"agent text of {role} outside its marks"
    assert forbidden_found(own) == []
    ruling_headings = [ln for ln in own.splitlines() if ln.startswith("### Judge ")]
    assert ruling_headings == [RULING_HEADING[j] for j in JUDGES]


def test_the_html_protocol_has_the_marks_of_n5(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    result = run_with_fake(tmp_path, fake)
    page = outline(read_text(run_dir_of(result) / "protocol.html"))
    assert page.ruling_order == ["A", "B", "C"]
    assert set(ROLES) <= set(page.agent_roles)
    assert set(page.agent_roles) <= set(ROLES)
    for judge in JUDGES:
        assert verdict_of(judge) in page.text_of_ruling(JUDGE_LETTER[judge])
    assert forbidden_found(page.outside_text()) == []
    assert CLOSING_NOTE in squash(page.text())


def test_an_agent_saying_overall_is_quoted_text_not_a_merge(tmp_path: Path) -> None:
    # Pitfall 11.
    fake = FakeOpenRouter()
    fake.script("judge_a", answer("good_judge_a_overall"))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    run_dir = run_dir_of(result)
    md = read_text(run_dir / "protocol.md")
    assert "overall" in marked_text(md, "judge_a")
    assert forbidden_found(strip_marked(md)) == []
    page = outline(read_text(run_dir / "protocol.html"))
    assert "overall" in page.text_of_agent("judge_a")
    assert forbidden_found(page.outside_text()) == []


def test_an_aborted_run_has_no_bench_and_no_rulings(tmp_path: Path) -> None:
    # C.1: the header gives the stop reason, then the arguments already heard.
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("judge_a", http_error(429, then_key=0))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "aborted"
    assert result.stop_reason == QUOTA_STOP
    run_dir = run_dir_of(result)
    md = read_text(run_dir / "protocol.md")
    own = strip_marked(md)
    assert QUOTA_STOP in own
    assert not has_bench(md)
    assert "The Bench" not in own
    for judge in JUDGES:
        assert RULING_HEADING[judge] not in md
    assert "JUSTIFIED" not in md
    for adv in ADVOCATES:
        assert GOOD[adv].strip() in marked_text(md, adv)
    assert md.index(QUOTA_STOP) < md.index(GOOD["jon"].strip())
    assert forbidden_found(own) == []
    page = outline(read_text(run_dir / "protocol.html"))
    assert page.ruling_order == []


def test_the_escaping_of_agent_html_in_protocol_html(tmp_path: Path) -> None:
    # Pitfall 12.
    fake = FakeOpenRouter()
    fake.script("jon", answer("good_jon_html"))
    result = run_with_fake(tmp_path, fake)
    assert result.status == "complete"
    html_text = read_text(run_dir_of(result) / "protocol.html")
    assert "<script>alert('agent-script-xss')" not in html_text
    assert "<img src=x" not in html_text
    assert "agent-script-xss" in html_text
    assert "&lt;script&gt;" in html_text
