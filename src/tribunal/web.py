"""The website (SPEC Appendices H and N.5). It holds no Tribunal logic of its own.

Pages are made on the server and need no script. In public mode the case is read-only: the
request's body is never even read.
"""

import asyncio
import base64
import copy
import hashlib
import io
import logging
import sqlite3
import threading
import time
import zipfile
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from markupsafe import Markup
from starlette.exceptions import HTTPException

from tribunal import database
from tribunal.casefile import case_file_hash
from tribunal.core import run_case
from tribunal.errors import SetupError
from tribunal.history import UnreadableRun, add_missing_runs, read_run
from tribunal.openrouter import PUBLIC_FREE_REQUESTS, read_free_requests
from tribunal.protocol import hearing_view, pages
from tribunal.record import iso_time, run_id_at
from tribunal.roles import JUDGE_TITLES, ROLES
from tribunal.setup import Prompt, check_case, is_modified, load_prompts, read_yaml

log = logging.getLogger(__name__)

INTERRUPTED = "interrupted: the server stopped during the run"
NO_KEY = ("This server has no OpenRouter key, so no trial can start now. "
          "Past cases can be read below.")
SITTING = "The Tribunal is already sitting. One trial is heard at a time."
BEING_ASKED = ("Another visitor is asking for a trial at this moment. Reload this page in a few "
               "seconds to follow it.")
REFUSAL_SECONDS = 30  # how long a refusal because of the quota is remembered (H.4.1)
READ = ["GET", "HEAD"]  # the server leaves out the body of an answer to HEAD (H.5)
STATUS_WORDS = {"running": "deliberating", "aborted": "stopped"}  # the others are shown as is

# The form's names, the charge sheet's names, the labels, and the lines each one needs.
FIELDS = (
    ("defendant", "defendant", "Defendant", 1),
    ("act", "what_happened", "The act", 4),
    ("question", "question", "The question", 3),
)
FILES = {
    "protocol.md": ("text/markdown; charset=utf-8", "the protocol, with the three rulings"),
    "budget.json": ("application/json", "tokens and cost of each agent"),
}


def create_app(
    *,
    repo_root: Path,
    config_path: Path,
    runs_dir: Path,
    db_path: Path,
    api_key: str | None,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    clock: Callable[[], float] | None = None,
    run_in_background: bool = True,
    public: bool = False,
) -> FastAPI:
    site = _Site(
        repo_root=repo_root, config_path=config_path, runs_dir=runs_dir, db_path=db_path,
        api_key=(api_key or "").strip(), transport=transport, sleep=sleep or asyncio.sleep,
        clock=clock or time.time, run_in_background=run_in_background, public=public,
        official=read_yaml(repo_root / "specs" / "charge_sheet.yaml"),
        prompts=load_prompts(repo_root),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        site.open()
        yield

    # No generated API pages: they are not in H.5, and they load scripts from another site.
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.api_route("/", methods=READ)
    def home() -> Response:
        return site.home()

    if public:
        @app.post("/cases")
        def convene_official() -> Response:
            return site.convene(None)
    else:
        @app.post("/cases")
        def convene(
            request: Request,
            defendant: Annotated[str, Form()] = "",
            act: Annotated[str, Form()] = "",
            question: Annotated[str, Form()] = "",
        ) -> Response:
            if _from_another_site(request):
                raise HTTPException(403, "A trial can only be started from this site's own page.")
            return site.convene({"defendant": defendant, "act": act, "question": question})

    @app.api_route("/cases/{case_id}", methods=READ)
    def case(case_id: str) -> Response:
        return site.case(case_id)

    @app.api_route("/cases/{case_id}/run.zip", methods=READ)
    def archive(case_id: str) -> Response:
        return site.archive(case_id)

    @app.api_route("/cases/{case_id}/{name}", methods=READ)
    def file(case_id: str, name: str) -> Response:
        return site.file(case_id, name)

    @app.api_route("/health", methods=READ)
    async def health() -> Response:  # async: it never waits for a busy worker thread
        return PlainTextResponse("ok")

    @app.exception_handler(HTTPException)
    async def refused(_: Request, e: HTTPException) -> Response:
        if e.status_code == 404:
            return site.not_found()
        return _page("message.html.j2", e.status_code, heading="This cannot be done",
                     text=e.detail)

    @app.exception_handler(Exception)
    async def failed(_: Request, e: Exception) -> Response:
        return _page("message.html.j2", 500, heading="Something went wrong",
                     text="Something went wrong; nothing was recorded as a verdict.")

    return app


def _from_another_site(request: Request) -> bool:
    """Whether the browser says that a page of another site sent this form (H.4.1)."""
    origin = request.headers.get("origin")
    if origin is not None and urlsplit(origin).netloc != request.headers.get("host"):
        return True
    return request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none")


def _style() -> tuple[Markup, str]:
    """The style of every page, and the policy that allows this style and nothing else (H.5)."""
    folder = Path(__file__).parent / "templates"
    css = "\n".join((folder / n).read_text(encoding="utf-8") for n in ("record.css", "site.css"))
    digest = base64.b64encode(hashlib.sha256(css.encode("utf-8")).digest()).decode("ascii")
    policy = (f"default-src 'none'; style-src 'sha256-{digest}'; form-action 'self'; "
              "base-uri 'none'; frame-ancestors 'none'")
    return Markup(css), policy  # noqa: S704 (our own files)


STYLE, POLICY = _style()


def _page(template: str, status: int = 200, **values: Any) -> HTMLResponse:
    return HTMLResponse(
        pages.get_template(template).render(style=STYLE, **values), status,
        headers={"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"},
    )


def _when(iso: str) -> str:
    """2026-12-28T12:36:10Z as "28 December 2026, 12:36 UTC"."""
    moment = datetime.fromisoformat(iso)
    return f"{moment.day} {moment:%B %Y, %H:%M} UTC"


def _status_word(status: str) -> str:
    return STATUS_WORDS.get(status, status)


@dataclass
class _Site:
    """What the pages need, and the rule that one trial is heard at a time."""

    repo_root: Path
    config_path: Path
    runs_dir: Path
    db_path: Path
    api_key: str
    transport: httpx.AsyncBaseTransport | None
    sleep: Callable[[float], Awaitable[None]]
    clock: Callable[[], float]
    run_in_background: bool
    public: bool
    official: Mapping[str, Any]
    prompts: dict[str, Prompt]
    kept: set[str] = field(default_factory=set)  # cases that were here when the site started
    convening: threading.Lock = field(default_factory=threading.Lock)
    refusal: tuple[float, str] = (float("-inf"), "")  # when, and why, the quota was too low

    # ---- the start of the site

    def open(self) -> None:
        added = add_missing_runs(self.runs_dir, self.db_path, repo_root=self.repo_root)
        if added:
            log.info("Added %d past cases from %s", len(added), self.runs_dir)
        with database.connect(self.db_path) as con:
            con.execute("UPDATE runs SET status = 'incomplete', stop_reason = ? "
                        "WHERE status = 'running'", (INTERRUPTED,))
            self.kept = {row["id"] for row in con.execute("SELECT id FROM runs")}

    # ---- pages

    def home(self, status: int = 200, *, form: Mapping[str, str] | None = None,
             errors: Mapping[str, str] | None = None, notice: str = "",
             running_id: str | None = None) -> Response:
        case = self.official["case"]
        with database.connect(self.db_path) as con:
            rows = con.execute(
                "SELECT runs.id, status, started_at, modified FROM runs JOIN charge_sheets "
                "ON charge_sheets.id = charge_sheet_id ORDER BY started_at DESC, runs.id DESC"
            ).fetchall()
        return _page(
            "home.html.j2", status, official=case, public=self.public,
            has_key=bool(self.api_key), no_key=NO_KEY,
            fields=[(name, label, lines) for name, _, label, lines in FIELDS],
            form=form or {name: case[key] for name, key, _, _ in FIELDS},
            errors=errors or dict.fromkeys(name for name, *_ in FIELDS),
            notice=notice, running_id=running_id,
            cases=[
                {"id": r["id"], "when": _when(r["started_at"]),
                 "status": _status_word(r["status"]), "modified": r["modified"],
                 "temporary": self._is_temporary(r["id"])}
                for r in rows
            ],
        )

    def case(self, case_id: str) -> Response:
        run = self._find(case_id)
        if run is None:
            return self.not_found()
        values: dict[str, Any] = {"record": None}
        if run["status"] == "running":
            values |= self._progress(case_id)
        else:
            try:
                values = hearing_view(read_run(self.runs_dir / case_id, self.prompts))
            except UnreadableRun as e:
                if run["run_dir"]:
                    log.warning("The files of case %s cannot be read: %s", case_id, e)
        return _page(
            "case.html.j2", run=run, when=_when(run["started_at"]),
            word=_status_word(run["status"]), reason=_sentence(run["stop_reason"]),
            temporary=self._is_temporary(case_id), files=self._files(run), **values,
        )

    def not_found(self) -> Response:
        text = ("New trials are erased when this site restarts, so this one may have been erased."
                if self.public else "Check the address, or choose a case from the list.")
        return _page("message.html.j2", 404, heading="No such case", text=text)

    def _progress(self, case_id: str) -> dict[str, Any]:
        with database.connect(self.db_path) as con:
            finished = {row["role"] for row in con.execute(
                "SELECT role FROM calls WHERE run_id = ? AND valid = 1", (case_id,))}
        agents = [{"name": JUDGE_TITLES.get(role) or self.prompts[role].name,
                   "finished": role in finished} for role in ROLES]
        judges = len(finished & set(JUDGE_TITLES))
        return {"record": None, "agents": agents,
                "done": {"judge": judges, "advocate": len(finished) - judges}}

    # ---- files

    def file(self, case_id: str, name: str) -> Response:
        run = self._find(case_id)
        path = self.runs_dir / case_id / name
        if run is None or name not in FILES or not path.is_file():
            return self.not_found()
        return _download(path.read_bytes(), FILES[name][0], f"{case_id}-{name}")

    def archive(self, case_id: str) -> Response:
        run = self._find(case_id)
        folder = self.runs_dir / case_id
        if run is None or run["status"] == "running" or not folder.is_dir():
            return self.not_found()
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(p for p in folder.rglob("*") if p.is_file()):
                z.write(path, f"{case_id}/{path.relative_to(folder).as_posix()}")
        return _download(data.getvalue(), "application/zip", f"{case_id}.zip")

    def _files(self, run: sqlite3.Row) -> list[tuple[str, str]]:
        folder = self.runs_dir / run["id"]
        if run["status"] == "running" or not folder.is_dir():
            return []
        found = [(name, label) for name, (_, label) in FILES.items() if (folder / name).is_file()]
        return [*found, ("run.zip", "the whole run, with every request and reply")]

    # ---- a new trial

    def convene(self, form: Mapping[str, str] | None) -> Response:
        """Start a trial if every check of H.5 passes, in its order. `form` is None in public."""
        sheet = self.official
        if form is not None:
            form = {name: text.replace("\r\n", "\n").strip() for name, text in form.items()}
            errors = {name: "" if form[name] else f"Write {label.lower()} here; it cannot be empty."
                      for name, _, label, _ in FIELDS}
            if any(errors.values()):
                return self.home(422, form=form, errors=errors)
            sheet = self._sheet(form)
        # Two visitors at the same moment start one trial, and nobody waits for the other.
        if not self.convening.acquire(blocking=False):
            return self.home(409, form=form, notice=BEING_ASKED)
        try:
            if running_id := self._running():
                return self.home(409, form=form, notice=SITTING, running_id=running_id)
            if not self.api_key:
                return self.home(503, form=form, notice=NO_KEY)
            if self.public and (reason := self._quota_problem()):
                return self.home(503, notice=reason)
            run_id = self._store(sheet)
        finally:
            self.convening.release()
        self._start(sheet, run_id)
        return RedirectResponse(f"/cases/{run_id}", status_code=303)

    def _start(self, sheet: Mapping[str, Any], run_id: str) -> None:
        if not self.run_in_background:
            self._hear(sheet, run_id)
            return
        try:
            threading.Thread(target=self._hear, args=(sheet, run_id), daemon=True).start()
        except RuntimeError:  # no room for a thread: the case must not stay `running`
            self._close(run_id, "aborted", "stopped: the server had no room to start the trial")

    def _sheet(self, form: Mapping[str, str]) -> Mapping[str, Any]:
        """The official sheet, or a copy with the edited fields."""
        sheet = copy.deepcopy(dict(self.official))
        sheet["case"].update({key: form[name] for name, key, _, _ in FIELDS})
        return sheet if is_modified(sheet, self.official) else self.official

    def _quota_problem(self) -> str:
        """Why a public trial may not start; empty if it may. A refusal is remembered."""
        now = self.clock()
        since, reason = self.refusal
        if not 0 <= now - since < REFUSAL_SECONDS:
            reason = self._ask_quota()
            self.refusal = (now, reason) if reason else (float("-inf"), "")
        return reason

    def _ask_quota(self) -> str:
        """Ask OpenRouter whether 21 free requests are left today (criterion 13)."""
        left = asyncio.run(
            read_free_requests(self.api_key, self.transport, self.sleep, self.clock))
        if left is None:
            return ("The number of free model requests left today could not be read, so no trial "
                    "can start now. Try again in a few minutes. Past cases can be read below.")
        if left < PUBLIC_FREE_REQUESTS:
            return (f"No trial can start now: a trial may need {PUBLIC_FREE_REQUESTS} free model "
                    f"requests, and {left} are left today. The free quota starts again at 00:00 "
                    "UTC. Past cases can be read below.")
        return ""

    def _store(self, sheet: Mapping[str, Any]) -> str:
        """Store the charge sheet and the run, so that its page exists before it is heard."""
        sha256 = case_file_hash(check_case(sheet))
        with database.connect(self.db_path) as con:
            known = {row["id"] for row in con.execute("SELECT id FROM runs")}
            started = self.clock()
            while (run_id := run_id_at(started)) in known or (self.runs_dir / run_id).exists():
                started += 1  # a second trial within the same second
            database.start_run(
                con, run_id=run_id, started_at=iso_time(started), case=sheet["case"],
                modified=is_modified(sheet, self.official), sha256=sha256,
            )
        return run_id

    def _hear(self, sheet: Mapping[str, Any], run_id: str) -> None:
        """Hear one case to its end. Whatever happens, it does not stay `running`."""
        try:
            run_case(
                sheet, repo_root=self.repo_root, config_path=self.config_path,
                runs_dir=self.runs_dir, db_path=self.db_path, api_key=self.api_key,
                transport=self.transport, sleep=self.sleep, clock=self.clock,
                modified=is_modified(sheet, self.official), run_id=run_id,
            )
        except SetupError as e:
            self._close(run_id, "aborted", f"stopped: {e}")
        except Exception as e:
            log.error("Case %s broke off: %s", run_id, type(e).__name__)
            self._close(run_id, "incomplete", f"interrupted: {type(e).__name__}")

    def _close(self, run_id: str, status: str, reason: str) -> None:
        with database.connect(self.db_path) as con:
            con.execute(
                "UPDATE runs SET status = ?, stop_reason = ?, finished_at = ? "
                "WHERE id = ? AND status = 'running'",
                (status, reason, iso_time(self.clock()), run_id))

    # ---- the database

    def _find(self, case_id: str) -> sqlite3.Row | None:
        with database.connect(self.db_path) as con:
            row: sqlite3.Row | None = con.execute(
                "SELECT runs.*, question, modified FROM runs JOIN charge_sheets "
                "ON charge_sheets.id = charge_sheet_id WHERE runs.id = ?", (case_id,)).fetchone()
        return row

    def _running(self) -> str | None:
        with database.connect(self.db_path) as con:
            row = con.execute("SELECT id FROM runs WHERE status = 'running'").fetchone()
        return row["id"] if row else None

    def _is_temporary(self, case_id: str) -> bool:
        return self.public and case_id not in self.kept


def _sentence(reason: str | None) -> str:
    """A stop reason as a sentence of its own."""
    if not reason:
        return ""
    text = reason[0].upper() + reason[1:]
    return text if text.endswith(".") else text + "."


def _download(data: bytes, media_type: str, filename: str) -> Response:
    return Response(data, media_type=media_type, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Content-Type-Options": "nosniff",
    })
