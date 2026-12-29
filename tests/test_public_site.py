"""Public mode, limits, downloads and safety of the website (SPEC criteria 12, 13, 15, 16, 18;
Appendices H.1, H.4, H.4.1, H.5 and N.5; pitfalls 13, 22, 23 and 24)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import html
import inspect
import io
import re
import shutil
import socket
import threading
import time
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import pytest
import uvicorn
from fakes import START_RUN_ID, FakeClock, FakeOpenRouter, FakeSleep, content_text, http_error
from fastapi.testclient import TestClient
from support import (
    JUDGES,
    KEY,
    MODEL,
    OTHER_MODEL,
    REPO_ROOT,
    ROLES,
    all_file_bytes,
    db_query,
    folder_is_empty,
    forbidden_found,
    load_charge_sheet,
    outline,
    squash,
    table_count,
    verdict_of,
    write_config,
)

COMMITTED_RUN = "2026-12-28T12-36-10Z"
BACKUP = "backup-vendor/backup-model:free"
JUNK = "Visitor text zq81 <b>look at me</b>"
FIELDS = ("defendant", "act", "question")


def client_for(tmp_path: Path, fake: FakeOpenRouter, *, public: bool = True,
               api_key: str | None = KEY, background: bool = False,
               transport: httpx.AsyncBaseTransport | None = None,
               config: Path | None = None, **kwargs: Any) -> TestClient:
    from tribunal.web import create_app

    sleep = FakeSleep(FakeClock())
    fake.clock = sleep.clock
    return TestClient(create_app(
        repo_root=REPO_ROOT, config_path=config or write_config(tmp_path),
        runs_dir=tmp_path / "runs", db_path=tmp_path / "tribunal.db", api_key=api_key,
        transport=transport or fake.transport, sleep=sleep, clock=sleep.clock,
        run_in_background=background, public=public,
    ), **kwargs)


def official() -> dict[str, str]:
    case = load_charge_sheet()["case"]
    return {"defendant": case["defendant"], "act": case["what_happened"],
            "question": case["question"]}


def convene(client: TestClient, form: dict[str, str] | None = None) -> Any:
    return client.post("/cases", data=form or {}, follow_redirects=False)


def started(response: Any) -> str:
    assert response.status_code == 303, response.text
    return urlparse(response.headers["location"]).path.removeprefix("/cases/")


def text_of(response: Any) -> str:
    return squash(outline(response.text).text())


def says_temporary(response: Any) -> bool:
    text = text_of(response).lower()
    return "erased" in text and "download" in text


def add_committed_run(tmp_path: Path) -> None:
    shutil.copytree(REPO_ROOT / "runs" / COMMITTED_RUN, tmp_path / "runs" / COMMITTED_RUN)


def nothing_new(tmp_path: Path, runs: int = 0) -> None:
    for table in ("runs", "charge_sheets"):
        assert table_count(tmp_path / "tribunal.db", table) == runs


# --------------------------------------------------------------------- the read-only case


def test_the_public_home_page_shows_the_case_as_text_without_a_field(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake) as client:
        page = client.get("/")
    assert page.status_code == 200
    text = text_of(page)
    for value in official().values():
        assert squash(value) in text
    assert not re.search(r"<(input|textarea|select)\b", page.text)
    assert "Convene the Tribunal" in text
    assert "No cases yet" in text
    assert re.search(r"7\s*[–-]\s*21", text)  # noqa: RUF001 (an en dash is allowed)
    assert says_temporary(page)
    assert fake.requests == []


@pytest.mark.parametrize("form", [
    {}, {"defendant": "", "act": "", "question": ""}, dict.fromkeys(FIELDS, JUNK),
], ids=["nothing", "empty", "other text"])
def test_a_public_trial_judges_the_official_case_whatever_is_sent(
    tmp_path: Path, form: dict[str, str]
) -> None:
    # Criterion 18, pitfall 23.
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake) as client:
        run_id = started(convene(client, form))
        pages = [client.get("/"), client.get(f"/cases/{run_id}")]
    sheet = db_query(tmp_path / "tribunal.db", "SELECT * FROM charge_sheets")
    assert [(s["defendant"], s["act"], s["question"], s["modified"]) for s in sheet] == [
        (*official().values(), 0)]
    for request in fake.chat_requests():
        assert squash(official()["question"]) in squash(content_text(request.messages[0]))
        assert "zq81" not in str(request.json)
    assert all("zq81" not in p.text for p in pages)
    assert all(b"zq81" not in data for _, data in all_file_bytes(tmp_path))


# --------------------------------------------------------------------- when a trial may start


def test_a_public_trial_starts_with_exactly_21_free_requests(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=21)
    with client_for(tmp_path, fake) as client:
        run_id = started(convene(client))
        page = client.get(f"/cases/{run_id}")
    assert outline(page.text).ruling_order == ["A", "B", "C"]


@pytest.mark.parametrize("remaining", [20, 7, 0])
def test_too_few_free_requests_are_explained_and_nothing_is_stored(
    tmp_path: Path, remaining: int
) -> None:
    # Criterion 13, H.1 step 4, pitfall 24.
    add_committed_run(tmp_path)
    fake = FakeOpenRouter(key_remaining=remaining)
    with client_for(tmp_path, fake) as client:
        r = convene(client)
    assert r.status_code == 503
    text = text_of(r)
    assert "21" in text
    assert "00:00 UTC" in text
    assert f"/cases/{COMMITTED_RUN}" in r.text, "past cases can be read meanwhile"
    assert fake.chat_count() == 0
    nothing_new(tmp_path, runs=1)


@pytest.mark.parametrize("status", ["error", None])
def test_an_unreadable_quota_starts_no_public_trial(tmp_path: Path, status: str | None) -> None:
    fake = FakeOpenRouter(key_remaining=status)
    with client_for(tmp_path, fake) as client:
        r = convene(client)
    assert r.status_code == 503
    assert "could not be read" in text_of(r)
    assert fake.chat_count() == 0
    nothing_new(tmp_path)


def test_local_mode_keeps_its_own_limit(tmp_path: Path) -> None:
    fake = FakeOpenRouter(key_remaining=20)
    with client_for(tmp_path, fake, public=False) as client:
        started(convene(client, official()))
    assert fake.chat_count() == 7


@pytest.mark.parametrize("public", [True, False])
@pytest.mark.parametrize("key", [None, "", "  "])
def test_without_a_key_the_site_shows_past_cases_but_starts_no_trial(
    tmp_path: Path, key: str | None, public: bool
) -> None:
    add_committed_run(tmp_path)
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake, api_key=key, public=public) as client:
        home = client.get("/")
        case = client.get(f"/cases/{COMMITTED_RUN}")
        r = convene(client, official())
    assert (home.status_code, case.status_code) == (200, 200)
    assert f"/cases/{COMMITTED_RUN}" in home.text
    assert "no OpenRouter key" in text_of(home)
    assert r.status_code == 503
    assert "no OpenRouter key" in text_of(r)
    assert fake.requests == []
    nothing_new(tmp_path, runs=1)


def test_an_empty_field_is_reported_before_a_missing_key(tmp_path: Path) -> None:
    # H.5: the checks run in this order.
    with client_for(tmp_path, FakeOpenRouter(), api_key=None, public=False) as client:
        assert convene(client, {**official(), "act": " "}).status_code == 422


class Held(httpx.AsyncBaseTransport):
    """Passes requests on, but holds every chat request until `release` is set."""

    def __init__(self, inner: httpx.AsyncBaseTransport) -> None:
        self.inner, self.release = inner, threading.Event()

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/chat/completions"):
            await asyncio.to_thread(self.release.wait, 30)
        return await self.inner.handle_async_request(request)


def wait_for_the_end(client: TestClient, run_id: str) -> Any:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        page = client.get(f"/cases/{run_id}")
        if "deliberating" not in page.text:
            return page
        time.sleep(0.05)
    raise AssertionError("the trial did not end")


def test_a_background_trial_answers_at_once_and_blocks_a_second_one(tmp_path: Path) -> None:
    # Criterion 13, pitfall 13: many visitors, one trial.
    fake = FakeOpenRouter()
    held = Held(fake.transport)
    with client_for(tmp_path, fake, background=True, transport=held) as client:
        run_id = started(convene(client))
        waiting = client.get(f"/cases/{run_id}")
        zipped = client.get(f"/cases/{run_id}/run.zip")
        second = [convene(client) for _ in range(3)]
        held.release.set()
        page = wait_for_the_end(client, run_id)
    assert "The Tribunal is deliberating" in text_of(waiting)
    assert re.search(r"Advocates\s+0\s+of\s+4", text_of(waiting))
    assert zipped.status_code == 404
    for r in second:
        assert r.status_code == 409
        assert f'href="/cases/{run_id}"' in r.text
    assert outline(page.text).ruling_order == ["A", "B", "C"]
    assert fake.chat_count() == 7
    nothing_new(tmp_path, runs=1)


def test_two_visitors_at_the_same_moment_start_one_trial(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    held = Held(fake.transport)
    with client_for(tmp_path, fake, background=True, transport=held) as client:
        codes: list[int] = []
        threads = [threading.Thread(target=lambda: codes.append(convene(client).status_code))
                   for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        held.release.set()
        run_id = db_query(tmp_path / "tribunal.db", "SELECT id FROM runs")[0]["id"]
        wait_for_the_end(client, run_id)
    assert sorted(codes) == [303, 409, 409, 409, 409, 409]
    nothing_new(tmp_path, runs=1)


def test_a_run_that_cannot_start_is_shown_as_stopped(tmp_path: Path) -> None:
    # H.4.1: the case was stored, then the setup turned out to be wrong.
    fake = FakeOpenRouter(models={OTHER_MODEL: ("0", "0")})
    with client_for(tmp_path, fake) as client:
        run_id = started(convene(client))
        page = client.get(f"/cases/{run_id}")
        again = convene(client)
    row = db_query(tmp_path / "tribunal.db", "SELECT * FROM runs WHERE id = ?", (run_id,))[0]
    assert row["status"] == "aborted"
    assert MODEL in row["stop_reason"]
    assert re.search(r"\bstopped\b", text_of(page), re.I)
    assert "JUSTIFIED" not in page.text
    assert folder_is_empty(tmp_path / "runs")
    assert started(again) != run_id, "a later trial is a new case"


# --------------------------------------------------------------------- past cases, notices


def test_committed_runs_are_back_after_a_restart(tmp_path: Path) -> None:
    # Criterion 15: an empty database and the committed folder, as on Render.
    add_committed_run(tmp_path)
    with client_for(tmp_path, FakeOpenRouter()) as client:
        home = client.get("/")
        case = client.get(f"/cases/{COMMITTED_RUN}")
    assert f'href="/cases/{COMMITTED_RUN}"' in home.text
    page = outline(case.text)
    assert page.ruling_order == ["A", "B", "C"]
    assert squash(page.text_of_ruling("A")).count("NOT JUSTIFIED") == 1
    text = squash(page.text())
    assert "25549" in text
    assert "3400" in text
    assert "nvidia/nemotron-3.5-super-vl:free" in text
    assert forbidden_found(page.outside_text()) == []


def test_only_new_public_trials_are_called_temporary(tmp_path: Path) -> None:
    # H.4.1, pitfall 22.
    add_committed_run(tmp_path)
    with client_for(tmp_path, FakeOpenRouter()) as client:
        new = client.get(f"/cases/{started(convene(client))}")
        committed = client.get(f"/cases/{COMMITTED_RUN}")
        unknown = client.get("/cases/2099-01-01T00-00-00Z")
    assert says_temporary(new)
    assert "erased" not in text_of(committed)
    assert unknown.status_code == 404
    assert "No such case" in text_of(unknown)
    assert "erased" in text_of(unknown)


def test_local_mode_has_no_temporary_notice(tmp_path: Path) -> None:
    with client_for(tmp_path, FakeOpenRouter(), public=False) as client:
        pages = [client.get("/"), client.get(f"/cases/{started(convene(client, official()))}")]
    assert all("erased" not in text_of(p) for p in pages)


def test_the_case_page_names_the_model_that_answered(tmp_path: Path) -> None:
    # Criterion 14.
    fake = FakeOpenRouter(models={MODEL: ("0", "0"), BACKUP: ("0", "0")})
    fake.script("judge_c", http_error(429, "Provider returned error"))
    config = write_config(tmp_path, roles={r: {"backup_model": BACKUP} for r in ROLES})
    with client_for(tmp_path, fake, config=config) as client:
        page = client.get(f"/cases/{started(convene(client))}")
    text = text_of(page)
    assert BACKUP in text
    assert "its backup answered for: judge_c" in text


def test_a_missing_run_folder_shows_no_verdict(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake) as client:
        run_id = started(convene(client))
        shutil.rmtree(tmp_path / "runs" / run_id)
        page = client.get(f"/cases/{run_id}")
        files = [client.get(f"/cases/{run_id}/{n}") for n in
                 ("protocol.md", "budget.json", "run.zip")]
    assert page.status_code == 200
    assert "no rulings to show" in text_of(page)
    assert "JUSTIFIED" not in page.text
    assert [f.status_code for f in files] == [404, 404, 404]


# --------------------------------------------------------------------- downloads, health


def test_the_zip_holds_the_whole_run_folder(tmp_path: Path) -> None:
    with client_for(tmp_path, FakeOpenRouter()) as client:
        run_id = started(convene(client))
        page = client.get(f"/cases/{run_id}")
        r = client.get(f"/cases/{run_id}/run.zip")
    assert f'href="/cases/{run_id}/run.zip"' in page.text
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    folder = tmp_path / "runs" / run_id
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        inside = {n: z.read(n) for n in z.namelist()}
    assert inside == {
        f"{run_id}/{p.relative_to(folder).as_posix()}": data
        for p, data in all_file_bytes(folder)
    }
    assert f"{run_id}/raw/judge_a.1.response.json" in inside


@pytest.mark.parametrize("name", ["protocol.md", "budget.json", "run.zip"])
def test_a_file_of_an_unknown_case_gives_404(tmp_path: Path, name: str) -> None:
    (tmp_path / "secret").mkdir()
    (tmp_path / "secret" / name).write_text("private", encoding="utf-8")
    with client_for(tmp_path, FakeOpenRouter()) as client:
        for case in ("2099-01-01T00-00-00Z", "..%2Fsecret", "..", "..%5Csecret"):
            r = client.get(f"/cases/{case}/{name}")
            assert r.status_code == 404, case
            assert "private" not in r.text


def test_health_answers_without_calling_openrouter(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake, api_key=None) as client:
        assert client.get("/health").status_code == 200
    assert fake.requests == []


# --------------------------------------------------------------------- safety


def assert_strict_policy(response: Any) -> None:
    policy = response.headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "unsafe" not in policy
    assert "script-src" not in policy
    assert "http" not in policy
    style = re.search(r"<style>(.*?)</style>", response.text, re.S)
    assert style, "the page has its style inside"
    digest = base64.b64encode(hashlib.sha256(style.group(1).encode()).digest()).decode()
    assert f"'sha256-{digest}'" in policy
    assert not re.search(r"<script|\sstyle=|\son\w+=", response.text)
    assert not re.search(r"(?:src|href)=[\"'](?:https?:)?//", response.text)


def test_every_page_forbids_scripts_and_other_sites(tmp_path: Path) -> None:
    db = tmp_path / "tribunal.db"
    with client_for(tmp_path, FakeOpenRouter(), public=False,
                    raise_server_exceptions=False) as client:
        run_id = started(convene(client, official()))
        pages = [client.get("/"), client.get(f"/cases/{run_id}"), convene(client, {}),
                 client.get("/cases/none"), client.get("/nothing/here"), client.put("/cases")]
        db.write_bytes(b"this is not a database " * 100)
        broken = client.get(f"/cases/{run_id}")
    assert [p.status_code for p in pages] == [200, 200, 422, 404, 404, 405]
    for page in (*pages, broken):
        assert_strict_policy(page)
    assert broken.status_code == 500
    assert "Something went wrong; nothing was recorded as a verdict" in text_of(broken)
    assert "JUSTIFIED" not in broken.text
    assert "Traceback" not in broken.text


def test_neither_the_key_nor_the_account_id_reaches_the_browser(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Criteria 12 and 16.
    fake = FakeOpenRouter()
    fake.account_id = "user_FAKEACCOUNT000000000000"
    fake.script("judge_b", http_error(400, f"bad key {KEY}"))
    with client_for(tmp_path, fake) as client, caplog.at_level("DEBUG"):
        run_id = started(convene(client))
        responses = [client.get(p) for p in (
            "/", f"/cases/{run_id}", f"/cases/{run_id}/protocol.md",
            f"/cases/{run_id}/budget.json", "/health", "/none")]
        archive = client.get(f"/cases/{run_id}/run.zip")
    with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
        texts = [z.read(n).decode() for n in z.namelist()]
    texts += [r.text + str(r.headers) for r in responses] + [caplog.text]
    for text in texts:
        assert KEY not in html.unescape(text)
        assert fake.account_id not in text


def test_the_public_case_page_keeps_three_separate_rulings(tmp_path: Path) -> None:
    with client_for(tmp_path, FakeOpenRouter()) as client:
        run_id = started(convene(client))
        page = outline(client.get(f"/cases/{run_id}").text)
    assert run_id == START_RUN_ID
    for judge, letter in zip(JUDGES, "ABC", strict=True):
        assert verdict_of(judge) in squash(page.text_of_ruling(letter))
        assert verdict_of(judge) in squash(page.bench_text(letter))


# --------------------------------------------------------------------- found by the reviewer


def test_repeated_refusals_do_not_ask_openrouter_each_time(tmp_path: Path) -> None:
    # H.4.1: a refusal because of the quota is remembered for 30 seconds.
    fake = FakeOpenRouter(key_remaining=5)
    with client_for(tmp_path, fake) as client:
        assert [convene(client).status_code for _ in range(5)] == [503] * 5
        assert len(fake.requests_to("/key")) == 1
        assert fake.clock is not None
        fake.clock.advance(31)
        fake.key_status = 50
        started(convene(client))


def test_a_second_visitor_during_the_check_is_told_so(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    asked, release = threading.Event(), threading.Event()

    class SlowKey(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/key") and not asked.is_set():
                asked.set()
                await asyncio.to_thread(release.wait, 30)
            return await fake.transport.handle_async_request(request)

    with client_for(tmp_path, fake, transport=SlowKey()) as client:
        codes: list[int] = []
        first = threading.Thread(target=lambda: codes.append(convene(client).status_code))
        first.start()
        assert asked.wait(30)
        second = threading.Thread(target=lambda: replies.append(convene(client)))
        replies: list[Any] = []
        second.start()
        second.join(5)
        answered_meanwhile = bool(replies)
        release.set()
        first.join()
        second.join()
    assert answered_meanwhile, "the second visitor does not wait"
    assert replies[0].status_code == 409
    assert "Another visitor is asking for a trial at this moment" in text_of(replies[0])
    assert codes == [303]
    nothing_new(tmp_path, runs=1)


def test_health_does_not_wait_for_a_worker_thread(tmp_path: Path) -> None:
    # Many slow visitors use up the worker threads; Render must still get its answer.
    with client_for(tmp_path, FakeOpenRouter()) as client:
        route = next(r for r in client.app.routes  # type: ignore[attr-defined]
                     if getattr(r, "path", "") == "/health")
    assert inspect.iscoroutinefunction(route.endpoint)


@pytest.mark.parametrize("headers", [
    {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"},
    {"Origin": "https://evil.example"}, {"Origin": "null"},
])
def test_another_site_cannot_start_a_local_trial(
    tmp_path: Path, headers: dict[str, str]
) -> None:
    fake = FakeOpenRouter()
    with client_for(tmp_path, fake, public=False) as client:
        r = client.post("/cases", data=official(), headers=headers, follow_redirects=False)
    assert r.status_code == 403
    assert_strict_policy(r)
    assert fake.requests == []
    nothing_new(tmp_path)


@pytest.mark.parametrize("headers", [
    {"Sec-Fetch-Site": "same-origin", "Origin": "http://testserver"},
    {"Origin": "http://testserver"},
])
def test_the_sites_own_form_starts_a_local_trial(
    tmp_path: Path, headers: dict[str, str]
) -> None:
    with client_for(tmp_path, FakeOpenRouter(), public=False) as client:
        started(client.post("/cases", data=official(), headers=headers, follow_redirects=False))


def test_a_deliberating_or_unstarted_trial_carries_the_right_notice(tmp_path: Path) -> None:
    # H.4.1: the page of every new trial says that it is temporary.
    fake = FakeOpenRouter()
    held = Held(fake.transport)
    with client_for(tmp_path, fake, background=True, transport=held) as client:
        run_id = started(convene(client))
        waiting = client.get(f"/cases/{run_id}")
        held.release.set()
        wait_for_the_end(client, run_id)
    assert says_temporary(waiting)
    other = tmp_path / "other"
    with client_for(other, FakeOpenRouter(models={OTHER_MODEL: ("0", "0")})) as client:
        page = client.get(f"/cases/{started(convene(client))}")
    assert "erased" in text_of(page)
    assert "download" not in text_of(page).lower(), "it has no files"


def test_a_trial_whose_thread_cannot_start_does_not_block_the_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = threading.Thread.start

    def refuse(self: threading.Thread) -> None:
        if getattr(self, "_target", None) is not None and self.daemon and "_hear" in repr(
            self._target  # type: ignore[attr-defined]
        ):
            raise RuntimeError("can't start new thread")
        real(self)

    fake = FakeOpenRouter()
    with client_for(tmp_path, fake, background=True) as client:
        with monkeypatch.context() as m:
            m.setattr(threading.Thread, "start", refuse)
            page = client.get(f"/cases/{started(convene(client))}")
        run_id = started(convene(client))
        wait_for_the_end(client, run_id)
    assert re.search(r"\bstopped\b", text_of(page), re.I)
    assert "JUSTIFIED" not in page.text


# --------------------------------------------------------------------- HEAD, seen on the live site


@pytest.mark.parametrize("public", [True, False])
def test_head_is_answered_like_get(tmp_path: Path, public: bool) -> None:
    # H.5: the same status and headers, on every GET route and on error pages.
    add_committed_run(tmp_path)
    case = f"/cases/{COMMITTED_RUN}"
    with client_for(tmp_path, FakeOpenRouter(), public=public) as client:
        for path in ("/", "/health", case, f"{case}/protocol.md", f"{case}/budget.json",
                     f"{case}/run.zip", "/cases/none", f"{case}/none", "/none", "/cases"):
            get, head = client.get(path), client.head(path)
            assert head.status_code == get.status_code, path
            assert dict(head.headers) == dict(get.headers), path
        assert client.head("/").status_code == 200
        assert client.head("/cases/none").status_code == 404


def test_a_real_server_sends_no_body_for_head(tmp_path: Path) -> None:
    # The test client drops a body by itself, so this one reads the connection.
    with client_for(tmp_path, FakeOpenRouter()) as client:
        app = client.app
    listener = socket.create_server(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))  # type: ignore[arg-type]
    thread = threading.Thread(target=server.run, args=([listener],), daemon=True)
    thread.start()
    try:
        with socket.create_connection(listener.getsockname(), timeout=10) as connection:
            connection.sendall(b"HEAD / HTTP/1.1\r\nHost: test\r\nConnection: close\r\n\r\n")
            received = b"".join(iter(lambda: connection.recv(65536), b""))
    finally:
        server.should_exit = True
        thread.join(10)
    head, _, body = received.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.1 200"), head
    assert b"content-security-policy" in head.lower()
    assert body == b""
