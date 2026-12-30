"""Verification gates G1-G9 (SPEC Appendices J and N.4).

The gates read a finished run from its files, not from the program's memory, so they
also catch a run that was damaged or edited after it was written.
"""

import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import partial
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from tribunal.casefile import case_file_hash
from tribunal.core import (
    EMPTY_ANSWER,
    REPAIR_END,
    REPAIR_START,
    argument_title,
    arguments_message,
)
from tribunal.errors import SetupError
from tribunal.openrouter import answer_text
from tribunal.protocol import BENCH_ROWS, bench_cell
from tribunal.roles import (
    ADVOCATES,
    ARGUMENT_ORDER,
    JUDGE_LETTERS,
    JUDGE_TITLES,
    JUDGES,
    ROLES,
    Kind,
    kind_of,
    prompt_file,
)
from tribunal.setup import Prompt, load_prompt, load_released_prompt, read_yaml
from tribunal.validate import (
    Answer,
    citation_violations,
    closing_violations,
    count_words,
    numbered_items,
    parse_answer,
    section_violations,
    verdict_violations,
)

MIN_PARAGRAPH_WORDS = 20
FORBIDDEN = re.compile(
    r"\b(majority|tally|average|consensus|overall|final\s+verdict|the\s+tribunal\s+finds)\b",
    re.IGNORECASE,
)
MARKED = re.compile(r"<!--\s*agent:([a-z_]+)\s*-->(.*?)<!--\s*/agent:\1\s*-->", re.DOTALL)
QUOTE_MARK = re.compile(r"^[ \t]*>[ \t]?", re.MULTILINE)  # how a request quotes a text (A.3)
PREDICTION = re.compile(r"\b(would|will|might)\b", re.IGNORECASE)
RULING_HEADINGS = [f"### {JUDGE_TITLES[judge]}" for judge in JUDGES]
TOKEN_FIELDS = ("prompt_tokens", "completion_tokens")


@dataclass(frozen=True)
class GateResult:
    gate: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class _Run:
    run_dir: Path
    repo_root: Path
    db_path: Path | None

    def text(self, name: str) -> str:
        return (self.run_dir / name).read_text(encoding="utf-8")

    def json(self, name: str) -> Any:
        return json.loads(self.text(name), parse_float=Decimal)

    def output(self, role: str) -> str | None:
        """The accepted answer raw/<role>.md, or None if there is none."""
        path = self.run_dir / "raw" / f"{role}.md"
        return path.read_text(encoding="utf-8") if path.is_file() else None


def check_run(run_dir: Path, *, repo_root: Path, db_path: Path | None = None) -> list[GateResult]:
    run = _Run(run_dir, repo_root, db_path)
    checks: list[tuple[str, Callable[[_Run], Iterator[str]]]] = [
        ("G1", partial(_answers, JUDGES, lambda _, a, __: verdict_violations(a))),
        ("G2", partial(_answers, ROLES, lambda kind, a, _: section_violations(kind, a))),
        ("G3", partial(_answers, ADVOCATES, lambda _, a, __: closing_violations(a))),
        ("G4", _isolation),
        ("G5", _no_merge),
        ("G6", _budget),
        ("G7", _versions),
        ("G8", partial(_answers, ROLES, lambda kind, _, text: citation_violations(kind, text))),
        ("G9", _fidelity),
    ]
    results = []
    for gate, check in checks:
        try:
            problems = list(check(run))
        except (OSError, SetupError, sqlite3.Error, ValueError, KeyError, TypeError,
                AttributeError, IndexError) as e:
            # A file that is missing or has the wrong shape is a failure, never a pass.
            problems = [f"cannot be checked: {type(e).__name__}: {e}"]
        detail = "; ".join(" ".join(p.split()) for p in problems)
        if gate == "G8" and not problems:
            detail = _guess_note(run)
        results.append(GateResult(gate, not problems, detail))
    return results


# ---- G1, G2, G3, G8: the accepted answers


def _answers(roles: tuple[str, ...], rule: Callable[[Kind, Answer, str], list[str]],
             run: _Run) -> Iterator[str]:
    for role in roles:
        text = run.output(role)
        if text is None:
            yield f"{role} has no accepted answer"
            continue
        for violation in rule(kind_of(role), parse_answer(text), text):
            yield f"{role}: {violation}"


def _guess_note(run: _Run) -> str:
    """A hint for the human, never a failure (B.3): predictions that are not labelled."""
    unlabelled = 0
    for role in ROLES:
        answer = parse_answer(run.output(role) or "")
        items = numbered_items(answer.section("Argument") or answer.section("Reasons") or "")
        unlabelled += sum(bool(PREDICTION.search(i)) and "Guess:" not in i for i in items)
    return f"{unlabelled} points may hold a prediction without Guess:" if unlabelled else ""


# ---- G4: isolation


def _isolation(run: _Run) -> Iterator[str]:
    raw = run.run_dir / "raw"
    yield from _missing_files(run)
    yield from _unexpected_messages(run)
    yield from _other_answers(run)
    if not any(raw.glob("*.request.json")):
        yield "there are no saved requests to check"
    for role in ROLES:
        if run.output(role) is not None and not any(raw.glob(f"{role}.*.request.json")):
            yield f"{role} has an answer but no saved request"
    # What every agent of a group reads anyway: quoting it leaks nothing.
    case_file = _plain_words(_case_file(run))
    arguments = [_plain_words(run.output(role) or "") for role in ADVOCATES]
    for group, common in ((ADVOCATES, [case_file]), (JUDGES, [case_file, *arguments])):
        written = {role: {p for p in _paragraphs_written(run, role)
                          if not any(p in text for text in common)} for role in group}
        for role in group:
            for path in sorted(raw.glob(f"{role}.*.request.json")):
                body = json.loads(path.read_text(encoding="utf-8"))
                sent = _plain_words("\n\n".join(m["content"] for m in body["messages"]))
                for other in group:
                    if other != role and any(p in sent for p in written[other]):
                        yield f"{path.name} contains text written by {other}"


def _requests(run: _Run, role: str) -> Iterator[tuple[Path, int, list[dict[str, str]]]]:
    """Each saved request of this role: its file, its attempt and its messages."""
    for path in sorted((run.run_dir / "raw").glob(f"{role}.*.request.json")):
        messages = json.loads(path.read_text(encoding="utf-8"))["messages"]
        yield path, int(path.name.split(".")[1]), messages


def _case_file(run: _Run) -> str:
    """The case file that this run recorded by its hash; empty if no request holds it."""
    recorded = run.json("run.json")["case_file_sha256"]
    return next((messages[0]["content"] for role in ROLES
                 for _, _, messages in _requests(run, role)
                 if messages and case_file_hash(messages[0]["content"]) == recorded), "")


def _missing_files(run: _Run) -> Iterator[str]:
    for agent in run.json("budget.json")["agents"]:
        for attempt in agent["attempts"]:
            for part in ("request", "response"):
                name = f"{agent['role']}.{attempt['attempt']}.{part}.json"
                if not (run.run_dir / "raw" / name).is_file():
                    yield f"{name} is missing"
    for request in run.json("run.json").get("requests_outside_budget", []):  # may have no reply
        name = f"{request['role']}.{request['attempt']}.request.json"
        if not (run.run_dir / "raw" / name).is_file():
            yield f"{name} is missing"


def _unexpected_messages(run: _Run) -> Iterator[str]:
    """What differs from the messages of Appendix A and, after an invalid answer, Appendix E."""
    recorded = run.json("run.json")["case_file_sha256"]
    arguments = _expected_arguments(run)
    for role in ROLES:
        kind = kind_of(role)
        first = ["system", "user", "system", "user"] if kind == "judge" else [
            "system", "system", "user"]
        for path, attempt, messages in _requests(run, role):
            repair = ["assistant", "user"] if attempt > 1 else []
            if [m["role"] for m in messages] != [*first, *repair]:
                yield f"{path.name} does not hold exactly the expected messages"
                continue
            texts = [m["content"] for m in messages]
            if case_file_hash(texts[0]) != recorded:
                yield f"{path.name} does not hold the case file of this run"
            if kind == "judge":
                if _line_ends(texts[1]) not in arguments:
                    yield f"{path.name} does not hold exactly the four accepted arguments"
            if repair:
                before = _reply(run, role, attempt - 1)
                if texts[-2] != (before if before.strip() else EMPTY_ANSWER):
                    yield f"{path.name} does not repeat the answer before it"
                if _violations_sent(texts[-1]) != _violations_recorded(run, role, attempt - 1):
                    yield f"{path.name} does not name exactly the recorded violations"


def _expected_arguments(run: _Run) -> tuple[str, ...]:
    """Message 2 as the program makes it (A.3), and as it did before SPEC 0.10.0."""
    recorded = run.json("run.json")["roles"]
    heard = [(load_released_prompt(run.repo_root, role, recorded[role]["prompt_version"]),
              (run.output(role) or "").strip()) for role in ARGUMENT_ORDER]
    before = "\n\n".join(f"{argument_title(prompt)}\n\n{output}" for prompt, output in heard)
    return arguments_message(heard), before


def _reply(run: _Run, role: str, attempt: int) -> str:
    """The text that the model answered, read as the program reads it."""
    return answer_text(json.loads(run.text(f"raw/{role}.{attempt}.response.json")))


def _violations_sent(repair: str) -> str | None:
    """The violations in the message that asks for a repair; None if it has another form."""
    lines = repair.split("\n")
    if (lines[0], lines[-1]) != (REPAIR_START, REPAIR_END) or not all(
        line.startswith("- ") for line in lines[1:-1]
    ):
        return None
    return _collapse("; ".join(line[2:] for line in lines[1:-1]))


def _violations_recorded(run: _Run, role: str, attempt: int) -> str:
    agent = next(a for a in run.json("budget.json")["agents"] if a["role"] == role)
    return _collapse(next(a["error"] for a in agent["attempts"] if a["attempt"] == attempt))


def _other_answers(run: _Run) -> Iterator[str]:
    """The accepted answers that are not the reply to the role's valid attempt."""
    for agent in run.json("budget.json")["agents"]:
        role = agent["role"]
        replies = [_line_ends(_reply(run, role, a["attempt"])).strip()
                   for a in agent["attempts"] if a["valid"]]
        output = run.output(role)
        if replies != ([] if output is None else [output.strip()]):
            yield f"raw/{role}.md is not the reply that was accepted"


def _line_ends(text: str) -> str:
    """With plain line ends: Git writes every text file so, but not the inside of JSON."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _paragraphs_written(run: _Run, role: str) -> set[str]:
    """Every paragraph of 20 words or more in any answer of this role, valid or not."""
    texts = [run.output(role) or ""]
    for path in (run.run_dir / "raw").glob(f"{role}.*.response.json"):
        try:
            texts.append(answer_text(json.loads(path.read_text(encoding="utf-8"))))
        except ValueError:
            continue  # this reply is not JSON, so it holds no answer
    paragraphs = (_plain_words(p) for text in texts for p in re.split(r"\n\s*\n", text))
    return {p for p in paragraphs if count_words(p) >= MIN_PARAGRAPH_WORDS}


def _plain_words(text: str) -> str:
    """The words without line breaks and quotation marks, so that quoting hides nothing."""
    return _collapse(QUOTE_MARK.sub("", text))


def _collapse(text: str) -> str:
    return " ".join(text.split())


# ---- G5: no merged verdict


def _no_merge(run: _Run) -> Iterator[str]:
    aborted = run.json("run.json")["status"] == "aborted"
    yield from _misquoted(run, aborted)
    own = MARKED.sub("", run.text("protocol.md"))
    yield from _forbidden("protocol.md", own)
    headings = [line.strip() for line in own.splitlines() if line.startswith("### Judge ")]
    if headings != ([] if aborted else RULING_HEADINGS):
        yield f"protocol.md must hold exactly the rulings A, B, C; found {headings or 'none'}"
    page = _Page()
    page.feed(run.text("protocol.html"))
    page.close()
    yield from _forbidden("protocol.html", " ".join(page.own_text))
    if page.rulings != ([] if aborted else ["A", "B", "C"]):
        yield f"protocol.html must hold exactly the rulings A, B, C; found {page.rulings or 'none'}"
    for judge, letter in JUDGE_LETTERS.items():
        output = None if aborted else run.output(judge)
        verdict = "" if output is None else str(parse_answer(output).section("Verdict"))
        if _collapse(" ".join(page.first_bench_cell.get(letter, []))) != verdict:
            yield f"protocol.html shows another verdict of {judge} in the Bench"
        ruling = _collapse(" ".join(page.ruling_text.get(letter, [])))
        if not ruling.startswith(f"Verdict {verdict} Main principle " if verdict else ""):
            yield f"protocol.html shows another verdict of {judge} in the ruling"


def _misquoted(run: _Run, aborted: bool) -> Iterator[str]:
    """The roles whose words in protocol.md are not those of their accepted answer (C.1)."""
    quoted: dict[str, list[str]] = {role: [] for role in ROLES}
    for role, text in MARKED.findall(run.text("protocol.md")):
        quoted.setdefault(role, []).append(text.strip())
    for role, texts in quoted.items():
        output = run.output(role)
        expected = [] if output is None or (aborted and role in JUDGES) else [output.strip()]
        if expected and role in JUDGES:
            answer = parse_answer(expected[0])
            expected = [*(bench_cell(answer.section(row) or "") for row in BENCH_ROWS), *expected]
        if texts != expected:
            yield f"protocol.md does not quote {role} exactly"


def _forbidden(name: str, text: str) -> Iterator[str]:
    for word in dict.fromkeys(m.group(0).lower() for m in FORBIDDEN.finditer(text)):
        yield f'{name} uses "{_collapse(word)}" in the Tribunal\'s own text'


class _Page(HTMLParser):
    """Reads a page by its marks: the rulings, the first Bench cell and the ruling of each judge,
    and the text outside every data-agent element."""

    VOID = frozenset("area base br col embed hr img input link meta source track wbr".split())

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rulings: list[str] = []
        self.own_text: list[str] = []
        self.first_bench_cell: dict[str, list[str]] = {}
        self.ruling_text: dict[str, list[str]] = {}
        # (tag, its text is not the page's own, where the text of an agent goes)
        self._open: list[tuple[str, bool, list[str] | None]] = []
        self._ruling = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        names = dict(attrs)
        if "data-ruling" in names:
            self._ruling = names["data-ruling"] or ""
            self.rulings.append(self._ruling)
        words: list[str] | None = None
        if "data-agent" in names and names["data-agent"] in JUDGES:
            if (letter := names.get("data-bench")) is None:
                words = self.ruling_text.setdefault(self._ruling, [])
            elif letter not in self.first_bench_cell:
                words = self.first_bench_cell[letter] = []
        if tag not in self.VOID:
            skipped = "data-agent" in names or tag in ("style", "script")
            self._open.append((tag, skipped, words))

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i][0] == tag:
                del self._open[i:]
                return

    def handle_data(self, data: str) -> None:
        if not any(skipped for _, skipped, _ in self._open):
            self.own_text.append(data)
        for _, _, words in self._open:
            if words is not None:
                words.append(data)


# ---- G6: budget


def _budget(run: _Run) -> Iterator[str]:
    budget = run.json("budget.json")
    agents = budget["agents"]
    if [a["role"] for a in agents] != list(ROLES):
        yield "budget.json does not list the seven roles in order"
    for agent in agents:
        yield from _sum_problems(agent["role"], agent, agent["attempts"])
    yield from _sum_problems("the totals", budget["totals"], agents)
    if run.db_path is not None:
        yield from _database_problems(run.db_path, budget)


def _sum_problems(name: str, total: Any, parts: list[Any]) -> Iterator[str]:
    for field in (*TOKEN_FIELDS, "cost_usd"):
        expected = sum((Decimal(p[field]) for p in parts), Decimal(0))
        if Decimal(total[field]) != expected:
            yield f"{name}: {field} is {total[field]}, but its parts add up to {expected}"
    if total["total_tokens"] != sum(total[field] for field in TOKEN_FIELDS):
        yield f"{name}: total_tokens is not tokens in plus tokens out"


def _database_problems(db_path: Path, budget: Any) -> Iterator[str]:
    if not db_path.is_file():
        yield f"the database {db_path} does not exist"
        return
    con = sqlite3.connect(db_path)
    try:
        run = con.execute("SELECT status FROM runs WHERE id = ?", (budget["run_id"],)).fetchone()
        rows = con.execute(
            "SELECT role, attempt, model, answered_model, prompt_version, generation_id, "
            "prompt_tokens, completion_tokens, reasoning_tokens, cached_tokens, cost_usd, "
            "valid FROM calls WHERE run_id = ? AND cost_usd IS NOT NULL", (budget["run_id"],),
        ).fetchall()
    finally:
        con.close()
    if run is None:
        yield "the database does not have this run"
        return
    if run[0] != budget["status"]:
        yield f"the database says {run[0]}, budget.json says {budget['status']}"
    stored = {(r[0], r[1]): (*r[2:10], Decimal(r[10]), bool(r[11])) for r in rows}
    listed = {
        (a["role"], t["attempt"]): (
            t.get("model", a["model"]), t.get("answered_model"), a["prompt_version"],
            t["generation_id"], t["prompt_tokens"],
            t["completion_tokens"], t["reasoning_tokens"], t["cached_tokens"],
            Decimal(t["cost_usd"]), t["valid"],
        )
        for a in budget["agents"] for t in a["attempts"]
    }
    for role, attempt in sorted(stored.keys() | listed.keys()):
        if stored.get((role, attempt)) != listed.get((role, attempt)):
            yield f"the database and budget.json differ on {role}, attempt {attempt}"


# ---- G7: versions


def _versions(run: _Run) -> Iterator[str]:
    recorded = run.json("run.json")["roles"]
    budget = {a["role"]: a for a in run.json("budget.json")["agents"]}
    table = _protocol_table(run.text("protocol.md"))
    yield from _different_tasks(run)
    for role in ROLES:
        yield from _unreleased(run.repo_root, role)
        version = recorded[role]["prompt_version"]
        if recorded[role]["prompt_file"] != prompt_file(role):
            yield f"{role}: run.json names the prompt file {recorded[role]['prompt_file']}"
        for name, named in (("budget.json", budget[role]["prompt_version"]),
                            ("protocol.md", table.get(role))):
            if named != version:
                yield f"{role}: {name} says version {named}, run.json says {version}"
        try:
            used = load_released_prompt(run.repo_root, role, version)
        except SetupError as e:
            yield f"{role}: {e}"
            continue
        if recorded[role]["prompt_sha256"] != used.sha256:
            yield f"{role}: version {version} is not the text that the run recorded"
        yield from _other_prompt_sent(run, role, used)


def _unreleased(repo_root: Path, role: str) -> Iterator[str]:
    """Whether the current prompt file is the kept copy of its own version, byte for byte."""
    current = load_prompt(repo_root, role)
    try:
        released = load_released_prompt(repo_root, role, current.version)
    except SetupError as e:
        yield f"{role}: the current prompt is not released: {e}"
        return
    if current.sha256 != released.sha256:
        yield (f"{role}: the current prompt file differs from the kept copy of its version "
               f"{current.version}")


def _other_prompt_sent(run: _Run, role: str, used: Prompt) -> Iterator[str]:
    """The saved requests that did not send this prompt as the role prompt, the last system
    message (Appendix A)."""
    for path, _, messages in _requests(run, role):
        sent = [m["content"] for m in messages if m["role"] == "system"]
        if not sent or sent[-1] != used.body:
            yield f"{path.name} did not send version {used.version} of the prompt of {role}"


def _different_tasks(run: _Run) -> Iterator[str]:
    """The task, the message after the role prompt, is the same for all agents of a kind."""
    seen: dict[Kind, tuple[str, str]] = {}
    for role in ROLES:
        for path, _, messages in _requests(run, role):
            prompts = [n for n, m in enumerate(messages) if m["role"] == "system"]
            task = messages[prompts[-1] + 1]["content"]
            name, text = seen.setdefault(kind_of(role), (path.name, task))
            if task != text:
                yield f"{path.name} and {name} were not given the same task"


def _protocol_table(protocol: str) -> dict[str, str]:
    """Role to prompt version, from the table in the protocol's header."""
    versions = {}
    for line in MARKED.sub("", protocol).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 3 and cells[0] in ROLES:
            versions[cells[0]] = cells[2]
    return versions


# ---- G9: fidelity to the pack


def _fidelity(run: _Run) -> Iterator[str]:
    pack = _plain((run.repo_root / "docs" / "case_pack.md").read_text(encoding="utf-8"))
    sheet = read_yaml(run.repo_root / "specs" / "charge_sheet.yaml")
    formats = read_yaml(run.repo_root / "specs" / "output_formats.yaml")
    texts = list(_strings(sheet))
    texts += [s["instruction"] for kind in ("advocate", "judge") for s in formats[kind]["sections"]]
    for text in texts:
        if _plain(text) not in pack:
            yield f'not in the case pack word for word: "{_collapse(text)[:80]}"'


def _strings(value: Any) -> Iterator[str]:
    """Every text of the charge sheet except the values of `id` keys."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, child in value.items():
            if key != "id":
                yield from _strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _strings(child)


def _plain(text: str) -> str:
    return _collapse(re.sub(r"[*>|]", "", text))
