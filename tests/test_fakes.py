"""Self-tests of the test tools: the fake OpenRouter (N.6), the fake sleep (N.2) and the
readers of protocols and pages (C.1, N.5). They need no code under src/, so they run now.

If these tools were wrong, the tests that use them would judge the code wrongly.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fakes import (
    BASE_URL,
    START,
    START_RUN_ID,
    FakeClock,
    FakeOpenRouter,
    FakeSleep,
    body_error,
    content_text,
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
    ARGUMENT_ORDER,
    CLOSING_NOTE,
    GOOD,
    JUDGES,
    MODEL,
    ROLES,
    RULING_HEADING,
    argument_heading,
    bench_rows,
    forbidden_found,
    has_bench,
    marked_text,
    md_table,
    outline,
    prompt_body,
    read_text,
    replace_in_outputs,
    replace_in_raw_answer,
    strip_marked,
    write_text,
)


def messages_for(role: str, extra: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """A message list in the order of SPEC Appendix A."""
    msgs: list[dict[str, Any]] = [{"role": "system", "content": "# Case file\n[F1] ..."}]
    if role in JUDGES:
        args = "\n\n".join(f"{argument_heading(a)}\n{GOOD[a]}" for a in ARGUMENT_ORDER)
        msgs.append({"role": "user", "content": args})
    msgs.append({"role": "system", "content": prompt_body(role)})
    msgs.append({"role": "user", "content": "Answer in exactly this form."})
    return msgs + (extra or [])


async def call(fake: FakeOpenRouter, method: str, path: str, body: Any = None,
               params: dict[str, str] | None = None) -> httpx.Response:
    async with httpx.AsyncClient(transport=fake.transport, base_url=BASE_URL,
                                 headers={"Authorization": "Bearer test"}) as client:
        return await client.request(method, path.lstrip("/"), json=body, params=params)


def chat(fake: FakeOpenRouter, role: str, **extra: Any) -> httpx.Response:
    body = {"model": MODEL, "messages": messages_for(role), **extra}
    return asyncio.run(call(fake, "POST", "/chat/completions", body))


# --------------------------------------------------------------------- the fake OpenRouter


@pytest.mark.parametrize("role", ROLES)
def test_the_fake_tells_each_role_and_gives_its_good_answer(role: str) -> None:
    fake = FakeOpenRouter()
    r = chat(fake, role)
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == f"gen-{role}-1"
    assert data["model"] == MODEL
    assert data["choices"][0]["message"] == {"role": "assistant", "content": GOOD[role]}
    assert data["choices"][0]["finish_reason"] == "stop"
    u = usage_for(role)
    assert data["usage"]["prompt_tokens"] == u["prompt_tokens"]
    assert data["usage"]["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"]
    assert data["usage"]["cost"] == 0
    assert data["usage"]["completion_tokens_details"]["reasoning_tokens"] == u["reasoning_tokens"]
    assert data["usage"]["prompt_tokens_details"]["cached_tokens"] == u["cached_tokens"]
    assert fake.chat_count(role) == 1
    rec = fake.nth_chat(role, 1)
    assert rec.method == "POST"
    assert rec.path == "/chat/completions"
    assert rec.json["model"] == MODEL
    assert rec.headers["authorization"] == "Bearer test"


def test_the_fake_reads_content_given_as_text_parts() -> None:
    fake = FakeOpenRouter()
    msgs = messages_for("judge_c")
    msgs[2] = {"role": "system", "content": [{"type": "text", "text": prompt_body("judge_c")}]}
    asyncio.run(call(fake, "POST", "/chat/completions", {"model": MODEL, "messages": msgs}))
    assert fake.chat_requests()[0].role == "judge_c"
    assert content_text(msgs[2]) == prompt_body("judge_c")


def test_the_fake_rejects_a_request_whose_role_it_cannot_tell() -> None:
    fake = FakeOpenRouter()
    body = {"model": MODEL, "messages": [{"role": "user", "content": "hello"}]}
    r = asyncio.run(call(fake, "POST", "/chat/completions", body))
    assert r.status_code == 400
    assert len(fake.unidentified) == 1


def test_a_repair_conversation_is_still_told_apart() -> None:
    fake = FakeOpenRouter()
    extra = [{"role": "assistant", "content": GOOD["judge_b"]},
             {"role": "user", "content": "Fix these violations."}]
    body = {"model": MODEL, "messages": messages_for("judge_a", extra)}
    asyncio.run(call(fake, "POST", "/chat/completions", body))
    assert fake.chat_requests()[0].role == "judge_a"


def test_scripted_replies_come_in_order_then_the_good_answer() -> None:
    fake = FakeOpenRouter()
    fake.script("jon", "first", http_error(503, headers={"Retry-After": "7"}), "third")
    r1, r2, r3, r4 = (chat(fake, "jon") for _ in range(4))
    assert r1.json()["choices"][0]["message"]["content"] == "first"
    assert r2.status_code == 503
    assert r2.headers["retry-after"] == "7"
    assert r2.json() == {"error": {"code": 503, "message": "fake error"}}
    assert r3.json()["id"] == "gen-jon-3"
    assert r4.json()["choices"][0]["message"]["content"] == GOOD["jon"]
    assert [rec.status for rec in fake.chat_requests("jon")] == [200, 503, 200, 200]


def test_a_200_with_an_error_body() -> None:
    fake = FakeOpenRouter()
    fake.script("tyrion", body_error(502))
    r = chat(fake, "tyrion")
    assert r.status_code == 200
    assert r.json()["error"]["code"] == 502


def test_a_timeout_raises_httpx_timeout_exception() -> None:
    fake = FakeOpenRouter()
    fake.script("daenerys", timeout())
    with pytest.raises(httpx.TimeoutException):
        chat(fake, "daenerys")
    assert fake.chat_count("daenerys") == 1


def test_missing_cost_and_the_generation_record() -> None:
    fake = FakeOpenRouter()
    fake.script("grey_worm", no_cost(GOOD["grey_worm"], generation_cost=0.05))
    r = chat(fake, "grey_worm")
    assert "cost" not in r.json()["usage"]
    g = asyncio.run(call(fake, "GET", "/generation", params={"id": "gen-grey_worm-1"}))
    data = g.json()["data"]
    assert data["total_cost"] == 0.05
    u = usage_for("grey_worm")
    assert data["tokens_prompt"] == u["prompt_tokens"]
    assert data["tokens_completion"] == u["completion_tokens"]
    assert data["native_tokens_reasoning"] == u["reasoning_tokens"]
    assert data["native_tokens_cached"] == u["cached_tokens"]
    assert fake.requests_to("/generation")[0].query == {"id": "gen-grey_worm-1"}
    fake.generation_fails = True
    g2 = asyncio.run(call(fake, "GET", "/generation", params={"id": "gen-grey_worm-1"}))
    assert g2.status_code == 404


@pytest.mark.parametrize("reply", [null_content(), reasoning_only("text")])
def test_empty_content_replies(reply: Any) -> None:
    fake = FakeOpenRouter()
    fake.script("jon", reply)
    message = chat(fake, "jon").json()["choices"][0]["message"]
    assert message == reply.message_fields
    assert not message["content"]


def test_models_prices_and_key_status() -> None:
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), "x/paid": ("0.000001", "0.000002")})
    models = asyncio.run(call(fake, "GET", "/models")).json()["data"]
    assert {m["id"]: m["pricing"] for m in models} == {
        MODEL: {"prompt": "0", "completion": "0"},
        "x/paid": {"prompt": "0.000001", "completion": "0.000002"},
    }
    key = asyncio.run(call(fake, "GET", "/key")).json()["data"]["free_model_daily_requests"]
    assert key == {"used": 0, "limit": 50, "remaining": 50}
    fake.key_status = None
    assert "free_model_daily_requests" not in asyncio.run(call(fake, "GET", "/key")).json()["data"]
    fake.key_status = "error"
    assert asyncio.run(call(fake, "GET", "/key")).status_code == 500


def test_a_reply_can_change_the_key_status() -> None:
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("jon", http_error(429, then_key=0))
    assert chat(fake, "jon").status_code == 429
    key = asyncio.run(call(fake, "GET", "/key")).json()["data"]
    assert key["free_model_daily_requests"]["remaining"] == 0


def test_the_fake_is_safe_and_measurable_under_concurrency() -> None:
    fake = FakeOpenRouter()
    fake.yield_steps = 20

    async def four() -> list[httpx.Response]:
        async with httpx.AsyncClient(transport=fake.transport, base_url=BASE_URL) as client:
            return await asyncio.gather(*(
                client.post("chat/completions",
                            json={"model": MODEL, "messages": messages_for(r)})
                for r in ("jon", "tyrion", "daenerys", "grey_worm")
            ))

    responses = asyncio.run(four())
    assert [r.status_code for r in responses] == [200] * 4
    assert fake.max_in_flight == 4
    assert fake.max_in_flight_by_kind["advocate"] == 4
    assert fake.in_flight == 0
    assert sorted(r.index for r in fake.requests) == [0, 1, 2, 3]


def test_the_fake_sleep_records_and_returns_at_once() -> None:
    sleep = FakeSleep()

    async def waits() -> None:
        await sleep(5)
        await sleep(20.0)

    asyncio.run(waits())
    assert sleep.delays == [5.0, 20.0]
    assert is_subsequence([5.0, 20.0], [1.0, 5.0, 4.0, 20.0])
    assert not is_subsequence([20.0, 5.0], [5.0, 20.0])


def test_the_fake_sleep_stops_an_endless_wait_loop() -> None:
    sleep = FakeSleep(limit=3)

    async def loop() -> None:
        while True:
            await sleep(1)

    with pytest.raises(AssertionError):
        asyncio.run(loop())


def test_the_fake_sleep_moves_its_fake_clock() -> None:
    # N.2: "A fake sleep may move a fake clock forward."
    clock = FakeClock()
    assert clock() == START
    assert datetime.fromtimestamp(START, tz=UTC).strftime("%Y-%m-%dT%H-%M-%SZ") == START_RUN_ID
    sleep = FakeSleep(clock)
    asyncio.run(sleep(12.5))
    assert clock() == START + 12.5
    assert sleep.clock is clock
    assert FakeSleep().clock() == START


def test_the_fake_records_when_each_request_arrived() -> None:
    fake = FakeOpenRouter()
    assert chat(fake, "jon").status_code == 200
    assert fake.nth_chat("jon", 1).at is None
    fake.clock = FakeClock()
    fake.clock.advance(3)
    chat(fake, "jon")
    assert fake.nth_chat("jon", 2).at == START + 3


def test_the_role_is_read_from_the_last_system_message() -> None:
    # N.6: the role prompt is the last system message; an earlier one does not count.
    fake = FakeOpenRouter()
    msgs = messages_for("judge_a")
    msgs[0] = {"role": "system", "content": prompt_body("jon")}
    asyncio.run(call(fake, "POST", "/chat/completions", {"model": MODEL, "messages": msgs}))
    assert fake.chat_requests()[0].role == "judge_a"


def test_the_key_status_can_answer_an_error() -> None:
    fake = FakeOpenRouter()
    fake.key_error_status = 401
    r = asyncio.run(call(fake, "GET", "/key"))
    assert r.status_code == 401
    assert r.json()["error"]["code"] == 401


def test_a_reply_can_leave_out_cached_tokens() -> None:
    fake = FakeOpenRouter()
    fake.script("tyrion", reply_answer(GOOD["tyrion"], cached=False))
    usage = chat(fake, "tyrion").json()["usage"]
    assert "prompt_tokens_details" not in usage
    assert "cached_tokens" not in json.dumps(usage)
    assert usage["completion_tokens_details"]["reasoning_tokens"] == (
        usage_for("tyrion")["reasoning_tokens"]
    )


# --------------------------------------------------------------------- protocol readers


def sample_protocol() -> str:
    """A protocol written by hand from SPEC C.1, to test the readers."""
    rows = "\n".join(f"| {r} | {MODEL} | 1.0.0 |" for r in ROLES)
    bench = (
        "| | A | B | C |\n|---|---|---|---|\n"
        "| **Verdict** | <!-- agent:judge_a -->NOT JUSTIFIED<!-- /agent:judge_a --> "
        "| No valid ruling (failed after 3 attempts) "
        "| <!-- agent:judge_c -->JUSTIFIED<!-- /agent:judge_c --> |\n"
        "| **Main principle** | <!-- agent:judge_a -->Rule.<!-- /agent:judge_a --> | "
        "| <!-- agent:judge_c -->Power.<!-- /agent:judge_c --> |\n"
        "| **Doubt** | <!-- agent:judge_a -->D.<!-- /agent:judge_a --> | "
        "| <!-- agent:judge_c -->E.<!-- /agent:judge_c --> |\n"
    )
    rulings = "\n".join(
        f"{RULING_HEADING[j]}\n<!-- agent:{j} -->\nOverall, the tribunal finds.\n"
        f"<!-- /agent:{j} -->"
        for j in JUDGES
    )
    return (
        f"# Protocol\n\n| Role | Model | Prompt version |\n|---|---|---|\n{rows}\n\n"
        f"## The Bench\n\n{bench}\n## Rulings\n\n{rulings}\n\n## The Arguments Heard\n\n"
        f"<!-- agent:jon -->\n{GOOD['jon']}<!-- /agent:jon -->\n\n"
        f"## Budget\n\nTotals; see budget.json.\n\n*{CLOSING_NOTE}*\n"
    )


def test_the_markdown_readers_follow_c1() -> None:
    md = sample_protocol()
    assert len(md_table(md, ["Role", "Model", "Prompt version"])) == 7
    bench = bench_rows(md)
    assert set(bench) == {"Verdict", "Main principle", "Doubt"}
    assert marked_text(bench["Verdict"][0], "judge_a") == "NOT JUSTIFIED"
    assert "No valid ruling" in bench["Verdict"][1]
    assert has_bench(md)
    assert not has_bench("# Protocol\n\nStopped.\n")
    own = strip_marked(md)
    assert "Overall" not in own
    assert forbidden_found(own) == []
    assert forbidden_found(md) != []
    assert GOOD["jon"].strip() in marked_text(md, "jon")


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Totally fine, the totals add up.", []),
        ("The OVERALL picture", ["OVERALL"]),
        ("a final\nverdict", ["final\nverdict"]),
        ("The Tribunal Finds", ["The Tribunal Finds"]),
        ("averaged", []),
        ("by majority", ["majority"]),
    ],
)
def test_forbidden_words_are_matched_as_words_ignoring_case(text: str, found: list[str]) -> None:
    assert forbidden_found(text) == found


def test_the_page_reader_follows_n5() -> None:
    page = (
        "<html><head><style>.average{}</style><title>Case</title></head><body>"
        "<section data-ruling='A'><h3>Judge A</h3><p data-agent='judge_a'>Overall, "
        "<b>no</b>.</p><br></section>"
        "<section data-ruling=\"B\"><p>No valid ruling (failed after 3 attempts)</p></section>"
        "<section data-ruling='C'><p data-agent='judge_c'>JUSTIFIED</p><img src='x.png'></section>"
        "<div data-agent='jon'>&lt;script&gt;alert(1)&lt;/script&gt;</div>"
        "<p>The three rulings are independent.</p></body></html>"
    )
    o = outline(page)
    assert o.ruling_order == ["A", "B", "C"]
    assert "Overall" in o.text_of_ruling("A")
    assert "No valid ruling" in o.text_of_ruling("B")
    assert o.text_of_agent("judge_c") == "JUSTIFIED"
    assert "<script>" in o.text_of_agent("jon")
    assert sorted(set(o.agent_roles)) == ["jon", "judge_a", "judge_c"]
    assert forbidden_found(o.outside_text()) == []
    assert "Judge A" in o.outside_text()
    assert o.bench_cells == []


def test_the_page_reader_finds_bench_cells() -> None:
    page = (
        "<table><tr><td data-bench='A' data-agent='judge_a'>NOT JUSTIFIED</td>"
        "<td data-bench=\"B\" data-agent=\"judge_b\">JUSTIFIED</td>"
        "<td data-bench='C' data-ruling='C' data-agent='judge_c'>JUSTIFIED</td></tr></table>"
    )
    o = outline(page)
    assert o.bench_cells == [("A", "judge_a", None), ("B", "judge_b", None),
                             ("C", "judge_c", "C")]
    assert o.ruling_order == ["C"]
    assert o.bench_text("A") == "NOT JUSTIFIED"
    assert o.bench_text("B") == "JUSTIFIED"
    assert o.bench_text("D") == ""


def test_replace_in_raw_answer_changes_only_that_file(tmp_path: Path) -> None:
    write_text(tmp_path / "raw" / "judge_a.md", "## Verdict\nNOT JUSTIFIED\n")
    write_text(tmp_path / "protocol.md", "NOT JUSTIFIED")
    replace_in_raw_answer(tmp_path, "judge_a", "NOT JUSTIFIED", "Not justified.")
    assert read_text(tmp_path / "raw" / "judge_a.md") == "## Verdict\nNot justified.\n"
    assert read_text(tmp_path / "protocol.md") == "NOT JUSTIFIED"


def test_replace_in_outputs_leaves_saved_requests_alone(tmp_path: Path) -> None:
    write_text(tmp_path / "raw" / "jon.1.request.json", '{"x": "NOT JUSTIFIED"}')
    write_text(tmp_path / "raw" / "judge_a.md", "## Verdict\nNOT JUSTIFIED\n")
    write_text(tmp_path / "protocol.md", "NOT JUSTIFIED")
    assert replace_in_outputs(tmp_path, "NOT JUSTIFIED", "Not justified.") == 2
    assert "NOT JUSTIFIED" in read_text(tmp_path / "raw" / "jon.1.request.json")
    assert read_text(tmp_path / "protocol.md") == "Not justified."
