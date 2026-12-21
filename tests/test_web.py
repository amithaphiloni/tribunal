"""The website (SPEC Appendix H, N.5; criteria 10, 11 and 12; pitfalls 12 and 13).

Every test builds the app with tribunal.web.create_app inside the test body, with
run_in_background=False so a POST finishes its run before it answers (N.5).
"""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
from fakes import START_RUN_ID, FakeClock, FakeOpenRouter, FakeSleep, content_text, http_error
from fastapi.testclient import TestClient
from support import (
    ADVOCATES,
    GOOD,
    INTERRUPTED_STOP,
    JUDGE_LETTER,
    JUDGE_TITLE,
    JUDGES,
    KEY,
    KIND,
    MODEL,
    QUOTA_STOP,
    REPO_ROOT,
    ROLES,
    RUN_ID_RE,
    answer,
    db_execute,
    db_query,
    distinctive_lines,
    folder_is_empty,
    forbidden_found,
    load_charge_sheet,
    load_json,
    outline,
    position_line,
    prompt_version,
    read_text,
    section,
    squash,
    table_count,
    truthy,
    verdict_of,
    write_config,
)

pytestmark = pytest.mark.xfail(
    strict=True, raises=NotImplementedError,
    reason="Phase 3a: written from the SPEC before the code",
)

RUNNING_ID = "2001-01-01T00-00-00Z"


def make_client(tmp_path: Path, fake: FakeOpenRouter) -> TestClient:
    """The app of N.5 with the fake LLM, a fake sleep and its fake clock. Use it with
    `with`, so the app starts as a real server would (H.4.1, interrupted runs)."""
    from tribunal.web import create_app

    sleep = FakeSleep(FakeClock())
    fake.clock = sleep.clock
    app = create_app(
        repo_root=REPO_ROOT,
        config_path=write_config(tmp_path),
        runs_dir=tmp_path / "runs",
        db_path=tmp_path / "tribunal.db",
        api_key=KEY,
        transport=fake.transport,
        sleep=sleep,
        clock=sleep.clock,
        run_in_background=False,
    )
    return TestClient(app)


def official_form() -> dict[str, str]:
    case = load_charge_sheet()["case"]
    return {"defendant": case["defendant"], "act": case["what_happened"],
            "question": case["question"]}


def post_case(client: TestClient, form: dict[str, str]) -> Any:
    return client.post("/cases", data=form, follow_redirects=False)


def case_id_from(response: Any) -> str:
    assert response.status_code == 303, response.status_code
    path = urlparse(response.headers["location"]).path
    m = re.fullmatch(r"/cases/([^/]+)", path)
    assert m, path
    assert RUN_ID_RE.match(m.group(1))
    return m.group(1)


def submit(client: TestClient, form: dict[str, str] | None = None) -> tuple[str, Any]:
    run_id = case_id_from(post_case(client, form or official_form()))
    page = client.get(f"/cases/{run_id}")
    assert page.status_code == 200
    return run_id, page


def visible(page_html: str) -> str:
    return squash(outline(page_html).text())


def has_field(page_html: str, name: str) -> bool:
    return re.search(rf"name=[\"']{name}[\"']", page_html) is not None


class _FieldsAndIds(HTMLParser):
    """Collects the attributes of named fields and the text of elements with an id."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.fields: dict[str, dict[str, str | None]] = {}
        self.text_by_id: dict[str, list[str]] = {}
        self._open: list[tuple[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        name = d.get("name")
        if tag in ("input", "textarea", "select") and name:
            self.fields[name] = d
        element_id = d.get("id")
        if element_id is not None:
            self.text_by_id.setdefault(element_id, [])
        if tag not in ("input", "br", "img", "meta", "link", "hr"):
            self._open.append((tag, element_id))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        if tag in ("input", "textarea", "select") and d.get("name"):
            self.fields[str(d["name"])] = d
        if d.get("id") is not None:
            self.text_by_id.setdefault(str(d["id"]), [])

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i][0] == tag:
                del self._open[i:]
                return

    def handle_data(self, data: str) -> None:
        for _, element_id in self._open:
            if element_id is not None:
                self.text_by_id[element_id].append(data)


def assert_error_beside(page_html: str, field: str) -> None:
    """H.4.1: the message sits in an element with id="<field>-error", and the field
    points to it with aria-describedby."""
    p = _FieldsAndIds()
    p.feed(page_html)
    p.close()
    error_id = f"{field}-error"
    assert error_id in p.text_by_id, f'no element with id="{error_id}"'
    assert "".join(p.text_by_id[error_id]).strip(), "the error message is empty"
    assert field in p.fields, field
    described = (p.fields[field].get("aria-describedby") or "").split()
    assert error_id in described, f"the {field} field does not point to its error"


def nothing_stored(tmp_path: Path, runs: int = 0, sheets: int = 0) -> None:
    db = tmp_path / "tribunal.db"
    assert table_count(db, "runs") == runs
    assert table_count(db, "charge_sheets") == sheets


def insert_running_run(
    tmp_path: Path, done: tuple[str, ...] = (), failed: tuple[str, ...] = ()
) -> None:
    """H.6: a run that is still `running`. `done` roles have a valid call (valid = 1);
    `failed` roles have an invalid one (valid = 0). Progress comes from the calls table
    only (H.4.1), so no answer files are written. Needs a first run in the database (it
    borrows that run's charge sheet and folder layout)."""
    db = tmp_path / "tribunal.db"
    first = db_query(db, "SELECT * FROM runs")[0]
    run_dir_value = str(Path(first["run_dir"]).parent / RUNNING_ID)
    db_execute(
        db,
        "INSERT INTO runs (id, charge_sheet_id, status, started_at, finished_at, run_dir, "
        "stop_reason) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (RUNNING_ID, first["charge_sheet_id"], "running", "2001-01-01T00:00:00Z", None,
         run_dir_value, None),
    )
    (tmp_path / "runs" / RUNNING_ID / "raw").mkdir(parents=True, exist_ok=True)
    rows = [(role, 1) for role in done] + [(role, 0) for role in failed]
    for i, (role, valid) in enumerate(rows):
        db_execute(
            db,
            "INSERT INTO calls (id, run_id, role, kind, attempt, model, prompt_version, "
            "generation_id, prompt_tokens, completion_tokens, reasoning_tokens, cached_tokens, "
            "cost_usd, latency_ms, valid, verdict, error, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (900001 + i, RUNNING_ID, role, KIND[role], 1, MODEL, prompt_version(role),
             f"gen-running-{role}", 2500, 600, 0, 0, "0", 1000, valid,
             verdict_of(role) if valid and role in JUDGES else None,
             None if valid else "the answer has no sections", "2001-01-01T00:00:10Z"),
        )


def assert_in_order(text: str, needles: list[str]) -> None:
    last = -1
    for needle in needles:
        pos = text.find(needle, last + 1)
        assert pos > last, f"{needle!r} missing or out of order"
        last = pos


# --------------------------------------------------------------------- GET /


def test_home_page_shows_the_prefilled_form_and_an_empty_docket(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        r = client.get("/")
    assert r.status_code == 200
    page = r.text
    text = visible(page)
    for name in ("defendant", "act", "question"):
        assert has_field(page, name), name
    unescaped = squash(html.unescape(page))
    for value in official_form().values():
        assert squash(value) in unescaped
    assert "No cases yet" in text
    assert "Convene the Tribunal" in text
    assert re.search(r"7\s*[\u2013-]\s*21", text), "the note on 7-21 free daily requests"
    assert re.search(r"action=[\"'][^\"']*/cases[\"']", page)
    assert re.search(r"method=[\"']post[\"']", page, re.I)
    assert fake.requests == [], "showing the form calls no model"


# --------------------------------------------------------------------- POST /cases


def test_a_valid_submission_redirects_303_and_stores_the_case(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        r = post_case(client, official_form())
    run_id = case_id_from(r)
    assert run_id == START_RUN_ID, "the run ID is the start time read from the clock"
    assert fake.chat_count() == 7
    db = tmp_path / "tribunal.db"
    runs = db_query(db, "SELECT * FROM runs")
    assert [(x["id"], x["status"]) for x in runs] == [(run_id, "complete")]
    sheets = db_query(db, "SELECT * FROM charge_sheets")
    assert len(sheets) == 1
    form = official_form()
    assert sheets[0]["defendant"] == form["defendant"]
    assert sheets[0]["act"] == form["act"]
    assert sheets[0]["question"] == form["question"]
    assert not truthy(sheets[0]["modified"])
    assert (tmp_path / "runs" / run_id / "protocol.md").is_file()
    assert load_json(tmp_path / "runs" / run_id / "run.json")["modified"] is False


@pytest.mark.parametrize("field", ["defendant", "act", "question"])
def test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing(
    tmp_path: Path, field: str
) -> None:
    # Criterion 10, H.1 step 3, pitfall 10.
    fake = FakeOpenRouter()
    form = official_form()
    form[field] = ""
    with make_client(tmp_path, fake) as client:
        r = post_case(client, form)
    assert r.status_code == 422
    for name in ("defendant", "act", "question"):
        assert has_field(r.text, name), "the form comes back"
    assert_error_beside(r.text, field)
    nothing_stored(tmp_path)
    assert table_count(tmp_path / "tribunal.db", "calls") == 0
    assert folder_is_empty(tmp_path / "runs")
    assert fake.requests == [], "no call is made"


@pytest.mark.parametrize("field", ["defendant", "act", "question"])
def test_a_field_left_out_is_treated_as_empty(tmp_path: Path, field: str) -> None:
    # H.4.1: a field left out of the request entirely is treated like an empty field.
    fake = FakeOpenRouter()
    form = official_form()
    del form[field]
    with make_client(tmp_path, fake) as client:
        r = post_case(client, form)
    assert r.status_code == 422
    for name in ("defendant", "act", "question"):
        assert has_field(r.text, name), "the form comes back"
    assert_error_beside(r.text, field)
    nothing_stored(tmp_path)
    assert folder_is_empty(tmp_path / "runs")
    assert fake.requests == []


def test_whitespace_around_the_official_text_is_not_a_modification(tmp_path: Path) -> None:
    # H.4.1: "modified" is decided after trimming surrounding whitespace.
    fake = FakeOpenRouter()
    form = {k: f"  {v}\n " for k, v in official_form().items()}
    with make_client(tmp_path, fake) as client:
        run_id = case_id_from(post_case(client, form))
    sheet = db_query(tmp_path / "tribunal.db", "SELECT * FROM charge_sheets")[0]
    assert not truthy(sheet["modified"])
    assert load_json(tmp_path / "runs" / run_id / "run.json")["modified"] is False


def test_a_case_while_one_is_running_gets_409_and_stores_nothing(tmp_path: Path) -> None:
    # Pitfall 13, H.1 step 4, H.5.
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        submit(client)
        insert_running_run(tmp_path)
        sheets_before = table_count(tmp_path / "tribunal.db", "charge_sheets")
        chats_before = fake.chat_count()
        r = post_case(client, official_form())
    assert r.status_code == 409
    assert re.search(rf"href=[\"'][^\"']*/cases/{RUNNING_ID}[\"']", r.text), (
        "a link to the running case"
    )
    for name in ("defendant", "act", "question"):
        assert has_field(r.text, name)
    nothing_stored(tmp_path, runs=2, sheets=sheets_before)
    assert fake.chat_count() == chats_before
    assert len([p for p in (tmp_path / "runs").iterdir() if p.is_dir()]) == 2


def test_an_edited_charge_sheet_is_used_and_marked_modified(tmp_path: Path) -> None:
    # A5 (FRAMING): an edited sheet is labelled "modified".
    fake = FakeOpenRouter()
    form = official_form()
    form["question"] = "Was Jon Snow right to act alone in the throne room?"
    with make_client(tmp_path, fake) as client:
        run_id, page = submit(client, form)
    assert "Was Jon Snow right to act alone in the throne room?" in visible(page.text)
    sheet = db_query(tmp_path / "tribunal.db", "SELECT * FROM charge_sheets")[0]
    assert sheet["question"] == form["question"]
    assert truthy(sheet["modified"])
    assert load_json(tmp_path / "runs" / run_id / "run.json")["modified"] is True
    official_question = official_form()["question"]
    for rec in fake.chat_requests():
        first = content_text(rec.messages[0])
        assert form["question"] in first
        assert official_question not in first


# --------------------------------------------------------------------- the case page


def test_the_complete_case_page_shows_three_rulings_side_by_side(tmp_path: Path) -> None:
    # Criterion 11, H.2, N.5, G5 on the case page.
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        run_id, r = submit(client)
    page = outline(r.text)
    text = squash(page.text())
    assert page.ruling_order == ["A", "B", "C"]
    for judge in JUDGES:
        ruling = squash(page.text_of_ruling(JUDGE_LETTER[judge]))
        assert verdict_of(judge) in ruling
        assert squash(section(GOOD[judge], "Main principle")) in ruling
    assert "NOT JUSTIFIED" not in squash(page.text_of_ruling("B"))
    assert "NOT JUSTIFIED" not in squash(page.text_of_ruling("C"))
    assert_in_order(text, [JUDGE_TITLE[j] for j in JUDGES])
    assert set(ROLES) <= set(page.agent_roles)
    assert set(page.agent_roles) <= set(ROLES)
    assert forbidden_found(page.outside_text()) == []
    assert re.search(r"\bcomplete\b", text, re.I)
    assert "No valid ruling" not in text
    assert "deliberating" not in text.lower()
    question = squash(official_form()["question"])
    assert question in text
    for adv in ADVOCATES:
        assert squash(position_line(adv)) in squash(page.text_of_agent(adv))
    # H.2 order: question, verdicts with principles, reasons, then the arguments heard.
    a_principle = squash(section(GOOD["judge_a"], "Main principle"))
    a_reason = squash(distinctive_lines("judge_a")[0])
    assert text.index(question) < text.index(a_principle) < text.index(a_reason)
    last_judge = max(text.index(squash(section(GOOD[j], "Doubt"))) for j in JUDGES)
    first_argument = min(text.index(squash(position_line(a))) for a in ADVOCATES)
    assert last_judge < first_argument
    # The ledger: models and prompt versions; the downloads.
    assert MODEL in text
    assert prompt_version("judge_a") in text
    assert re.search(rf"href=[\"'][^\"']*/cases/{run_id}/protocol\.md[\"']", r.text)
    assert re.search(rf"href=[\"'][^\"']*/cases/{run_id}/budget\.json[\"']", r.text)


def test_the_downloads_serve_the_run_files(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        run_id, _ = submit(client)
        md = client.get(f"/cases/{run_id}/protocol.md")
        bj = client.get(f"/cases/{run_id}/budget.json")
    run_dir = tmp_path / "runs" / run_id
    assert md.status_code == 200
    assert md.text == read_text(run_dir / "protocol.md")
    assert bj.status_code == 200
    assert json.loads(bj.text) == json.loads(read_text(run_dir / "budget.json"))


def test_the_docket_links_past_cases(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        run_id, _ = submit(client)
        home = client.get("/")
    assert re.search(rf"href=[\"'][^\"']*/cases/{run_id}[\"']", home.text)
    assert "No cases yet" not in visible(home.text)


def test_a_running_case_shows_deliberating_with_progress_and_refreshes(tmp_path: Path) -> None:
    # H.1 step 5, H.4 deliberating, criterion 11.
    # H.4.1: the counts come from the calls table (rows with valid = 1, per kind), and
    # the page refreshes with <meta http-equiv="refresh" content="5">.
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        submit(client)
        insert_running_run(tmp_path, done=("jon", "daenerys", "tyrion"), failed=("grey_worm",))
        r = client.get(f"/cases/{RUNNING_ID}")
    assert r.status_code == 200
    text = visible(r.text)
    assert "The Tribunal is deliberating" in text
    assert re.search(r"Advocates\s+3\s+of\s+4", text), "an invalid call is not counted"
    assert re.search(r"Judges\s+0\s+of\s+3", text)
    assert re.search(r'<meta http-equiv="refresh" content="5"\s*/?>', r.text)
    assert "JUSTIFIED" not in text


def test_judge_progress_is_counted_from_valid_calls(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        submit(client)
        insert_running_run(tmp_path, done=(*ADVOCATES, "judge_b"), failed=("judge_a",))
        r = client.get(f"/cases/{RUNNING_ID}")
    text = visible(r.text)
    assert re.search(r"Advocates\s+4\s+of\s+4", text)
    assert re.search(r"Judges\s+1\s+of\s+3", text)


def test_an_unknown_case_gives_404_no_such_case(tmp_path: Path) -> None:
    # H.4: an unknown case ID gives HTTP 404 and says "No such case".
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        r = client.get("/cases/2099-01-01T00-00-00Z")
    assert r.status_code == 404
    assert "No such case" in r.text
    assert "JUSTIFIED" not in r.text


def test_a_run_left_running_becomes_incomplete_when_the_website_starts(
    tmp_path: Path,
) -> None:
    # H.4.1 and pitfall 14: a run still `running` when the website starts was
    # interrupted; it becomes `incomplete` with the stop reason of H.4.1.
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        submit(client)
        insert_running_run(tmp_path, done=("jon",))
    with make_client(tmp_path, FakeOpenRouter()) as client:
        r = client.get(f"/cases/{RUNNING_ID}")
    row = db_query(tmp_path / "tribunal.db", "SELECT * FROM runs WHERE id = ?", (RUNNING_ID,))
    assert row[0]["status"] == "incomplete"
    assert row[0]["stop_reason"] == INTERRUPTED_STOP
    assert r.status_code == 200
    text = visible(r.text)
    assert re.search(r"\bincomplete\b", text, re.I)
    assert "The Tribunal is deliberating" not in text
    assert "JUSTIFIED" not in text
    others = db_query(tmp_path / "tribunal.db", "SELECT status FROM runs WHERE id != ?",
                      (RUNNING_ID,))
    assert [o["status"] for o in others] == ["complete"], "finished runs are left alone"


def test_interrupted_runs_are_converted_at_startup_before_any_request(tmp_path: Path) -> None:
    # H.4.1 (0.6.0): "when the website starts (the app's startup, before it serves the
    # first request)". The running row is added after the app is built but before it
    # starts, and is checked before any request is sent.
    with make_client(tmp_path, FakeOpenRouter()) as client:
        submit(client)
    client = make_client(tmp_path, FakeOpenRouter())
    insert_running_run(tmp_path, done=("jon",))
    db = tmp_path / "tribunal.db"
    with client:
        rows = db_query(db, "SELECT status, stop_reason FROM runs WHERE id = ?", (RUNNING_ID,))
        assert rows == [{"status": "incomplete", "stop_reason": INTERRUPTED_STOP}]


def test_a_run_stopped_at_pre_flight_shows_the_stopped_state(tmp_path: Path) -> None:
    # H.4.1: a run stopped at pre-flight has its runs row (aborted, its stop reason, an
    # empty run_dir), and its case page shows the "stopped" state.
    fake = FakeOpenRouter(key_remaining=3)
    with make_client(tmp_path, fake) as client:
        run_id = case_id_from(post_case(client, official_form()))
        r = client.get(f"/cases/{run_id}")
    assert fake.chat_count() == 0
    rows = db_query(tmp_path / "tribunal.db", "SELECT * FROM runs")
    assert len(rows) == 1
    assert rows[0]["id"] == run_id
    assert rows[0]["status"] == "aborted"
    assert (rows[0]["stop_reason"] or "").strip()
    assert rows[0]["run_dir"] in (None, "")
    assert folder_is_empty(tmp_path / "runs")
    assert r.status_code == 200
    text = visible(r.text)
    assert re.search(r"\bstopped\b", text, re.I)
    assert "JUSTIFIED" not in text
    assert outline(r.text).ruling_order == []


def test_the_case_page_shows_the_verdicts_as_the_bench(tmp_path: Path) -> None:
    # H.2 item 2 (0.6.0): the three verdicts side by side are the Bench of C.1; its cells
    # carry data-bench (A, B, C) and data-agent, never data-ruling (J). Exactly 3 elements
    # carry data-ruling.
    fake = FakeOpenRouter()
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    page = outline(r.text)
    assert page.ruling_order == ["A", "B", "C"]
    assert {letter for letter, _, _ in page.bench_cells} == {"A", "B", "C"}
    for letter, agent_role, ruling in page.bench_cells:
        assert ruling is None, "a Bench cell never carries data-ruling"
        assert agent_role == {v: k for k, v in JUDGE_LETTER.items()}[letter]
    for judge in JUDGES:
        assert verdict_of(judge) in squash(page.bench_text(JUDGE_LETTER[judge]))
    letters = [letter for letter, _, _ in page.bench_cells]
    assert sorted("ABC", key=letters.index) == ["A", "B", "C"], "A, B, C order"


def test_a_judge_without_a_valid_ruling_is_shown_as_a_failure(tmp_path: Path) -> None:
    # Criteria 6 and 11, H.4 incomplete.
    fake = FakeOpenRouter()
    fake.script("judge_b", answer("bad_judge_prose"), answer("bad_verdict_bold"),
                answer("bad_verdict_titlecase"))
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    page = outline(r.text)
    text = squash(page.text())
    assert page.ruling_order == ["A", "B", "C"]
    b = squash(page.text_of_ruling("B"))
    assert "No valid ruling" in b
    assert "failed after 3 attempts" in b
    assert "JUSTIFIED" not in b
    assert verdict_of("judge_a") in squash(page.text_of_ruling("A"))
    assert verdict_of("judge_c") in squash(page.text_of_ruling("C"))
    assert re.search(r"\bincomplete\b", text, re.I)


def test_an_advocate_failure_shows_incomplete_and_no_verdicts(tmp_path: Path) -> None:
    fake = FakeOpenRouter()
    fake.script("daenerys", "Attempt one in prose.", "Attempt two in prose.",
                "Attempt three in prose.")
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    text = visible(r.text)
    assert re.search(r"\bincomplete\b", text, re.I)
    assert "JUSTIFIED" not in text
    assert fake.chat_count("judge_a") == 0


def test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts(tmp_path: Path) -> None:
    # H.1 step 7, H.4 stopped, FRAMING item 22.
    fake = FakeOpenRouter(key_remaining=40)
    fake.script("judge_a", http_error(429, then_key=0))
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    page = outline(r.text)
    text = squash(page.text())
    assert re.search(r"\bstopped\b", text, re.I)
    assert QUOTA_STOP in text.lower()
    assert "JUSTIFIED" not in text
    assert page.ruling_order == []
    assert forbidden_found(page.outside_text()) == []


def test_a_run_stopped_by_an_unavailable_model_says_what_to_check(tmp_path: Path) -> None:
    # Pitfall 8, H.1 step 7.
    fake = FakeOpenRouter()
    fake.script("jon", http_error(404, "No endpoints found matching your data policy"))
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    text = visible(r.text)
    assert re.search(r"\bstopped\b", text, re.I)
    assert "privacy" in text.lower()
    assert "JUSTIFIED" not in text
    assert outline(r.text).ruling_order == []


def test_agent_html_is_escaped_on_the_case_page(tmp_path: Path) -> None:
    # Pitfall 12.
    fake = FakeOpenRouter()
    fake.script("jon", answer("good_jon_html"))
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    assert "<script>alert(" not in r.text
    assert "<img src=x" not in r.text
    assert "agent-script-xss" in r.text
    assert "&lt;script&gt;" in r.text
    assert "agent-script-xss" in outline(r.text).text_of_agent("jon")


def test_an_agent_saying_overall_is_not_a_merge_on_the_case_page(tmp_path: Path) -> None:
    # Pitfall 11, G5 on the case page.
    fake = FakeOpenRouter()
    fake.script("judge_a", answer("good_judge_a_overall"))
    with make_client(tmp_path, fake) as client:
        _, r = submit(client)
    page = outline(r.text)
    assert "overall" in page.text_of_agent("judge_a")
    assert forbidden_found(page.outside_text()) == []
    assert page.ruling_order == ["A", "B", "C"]


def test_the_api_key_is_never_sent_to_the_browser(tmp_path: Path) -> None:
    # Criterion 12, FRAMING item 24.
    fake = FakeOpenRouter()
    responses: list[Any] = []
    with make_client(tmp_path, fake) as client:
        responses.append(client.get("/"))
        empty = official_form()
        empty["act"] = ""
        responses.append(post_case(client, empty))
        posted = post_case(client, official_form())
        responses.append(posted)
        run_id = case_id_from(posted)
        for suffix in ("", "/protocol.md", "/budget.json"):
            responses.append(client.get(f"/cases/{run_id}{suffix}"))
        insert_running_run(tmp_path, done=("jon",))
        responses.append(client.get(f"/cases/{RUNNING_ID}"))
        responses.append(post_case(client, official_form()))
        linked: set[str] = set()
        for resp in list(responses):
            for m in re.finditer(r"(?:href|src)=[\"'](/[^\"'#?]*)", resp.text):
                linked.add(m.group(1))
        for path in sorted(linked):
            responses.append(client.get(path))
    for resp in responses:
        assert KEY not in resp.text, resp.url
        assert KEY not in str(resp.headers), resp.url
