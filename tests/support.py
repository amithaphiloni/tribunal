"""Shared helpers for the Tribunal tests.

Everything here comes from docs/SPEC.md (version 0.4.0), the prompt files and the
specs/*.yaml files. Nothing here imports or reads the code under src/: the only
calls into the code are the thin wrappers at the bottom (run_with_fake and friends),
which import the public names of SPEC Appendix N inside the function, so that a test
body that calls them gets the NotImplementedError of Phase 3a directly.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import sqlite3
from decimal import Decimal
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
ANSWERS_DIR = TESTS_DIR / "fixtures" / "answers"

# A made-up key. It is not a real OpenRouter key and is never sent anywhere real.
KEY = "sk-or-v1-TESTKEY-not-real-0000"

MODEL = "fake-vendor/fake-model:free"
OTHER_MODEL = "fake-vendor/other-model:free"
PAID_MODEL = "fake-vendor/paid-model"
TINY_PRICE = "0.000001"

# Appendix A: the roles, in this order everywhere (run.json, budget.json).
ROLES: tuple[str, ...] = (
    "jon", "tyrion", "daenerys", "grey_worm", "judge_a", "judge_b", "judge_c",
)
ADVOCATES: tuple[str, ...] = ROLES[:4]
JUDGES: tuple[str, ...] = ROLES[4:]
KIND = {r: ("advocate" if r in ADVOCATES else "judge") for r in ROLES}
SIDE = {"jon": "defense", "tyrion": "defense", "daenerys": "prosecution",
        "grey_worm": "prosecution"}
# Appendix A row 2 and C.2: the fixed order of the arguments given to the judges.
ARGUMENT_ORDER: tuple[str, ...] = ("jon", "daenerys", "tyrion", "grey_worm")
JUDGE_LETTER = {"judge_a": "A", "judge_b": "B", "judge_c": "C"}
# C.1: the heading that starts each ruling block (em dash, U+2014).
RULING_HEADING = {
    "judge_a": "### Judge A \u2014 Duty and Right",
    "judge_b": "### Judge B \u2014 Harm and Liberty",
    "judge_c": "### Judge C \u2014 Power and Responsibility",
}
JUDGE_TITLE = {
    "judge_a": "Duty and Right",
    "judge_b": "Harm and Liberty",
    "judge_c": "Power and Responsibility",
}
# Appendix B (and specs/output_formats.yaml).
ADVOCATE_HEADINGS = ["Position", "Argument", "Strongest point against you", "Doubt", "Closing"]
JUDGE_HEADINGS = ["Verdict", "Main principle", "Reasons", "Strongest objection", "Doubt"]
HEADINGS = {"advocate": ADVOCATE_HEADINGS, "judge": JUDGE_HEADINGS}
VERDICTS = ("JUSTIFIED", "NOT JUSTIFIED")

# C.1 and G5: words the protocol's own text never contains (case ignored).
FORBIDDEN = ("majority", "tally", "average", "consensus", "overall", "final verdict",
             "the tribunal finds")
CLOSING_NOTE = "The three rulings are independent and are not combined into one answer."
NO_VALID_RULING = "No valid ruling (failed after 3 attempts)"
QUOTA_STOP = "stopped: free quota used up"  # Appendix E
COST_STOP = "cost not reported"  # Appendix E
CAP_STOP = "stopped: cost cap reached"  # Appendix E
LIMIT_STOP = "stopped: request limit reached"  # Appendix E
INTERRUPTED_STOP = "interrupted: the server stopped during the run"  # H.4.1
REPAIR_START = "Your answer is invalid:"  # Appendix E
REPAIR_END = "Write the full answer again, in exactly the required form."  # Appendix E
TASK_WORDS = "Answer in exactly this form"  # A.1, message 4
# A.1: the argument titles of message 2, exactly as the SPEC writes them.
ARGUMENT_TITLES = {
    "jon": "### Argument of Jon Snow (defense)",
    "daenerys": "### Argument of Daenerys Targaryen (prosecution)",
    "tyrion": "### Argument of Tyrion Lannister (defense)",
    "grey_worm": "### Argument of Grey Worm (prosecution)",
}
STATUSES = ("running", "complete", "incomplete", "aborted")  # C.3

RUN_ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z$")  # Appendix C
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")  # C.2 example
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


# --------------------------------------------------------------------------- files


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> Any:
    """Load JSON with exact decimals (Appendix D: JSON is parsed with Decimal)."""
    return json.loads(read_text(path), parse_float=Decimal)


def dec(value: Any) -> Decimal:
    """A number from JSON or SQLite as an exact Decimal (accepts int, Decimal or text)."""
    assert value is not None, "a number was expected, got null"
    assert not isinstance(value, bool)
    return Decimal(str(value))


def truthy(value: Any) -> bool:
    """A boolean stored in SQLite (0/1) or JSON."""
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes")
    return bool(value)


# --------------------------------------------------------------- charge sheet, prompts


@cache
def _charge_sheet_cached() -> dict[str, Any]:
    data = yaml.safe_load(read_text(REPO_ROOT / "specs" / "charge_sheet.yaml"))
    assert isinstance(data, dict)
    return data


def load_charge_sheet() -> dict[str, Any]:
    """A fresh copy of specs/charge_sheet.yaml, safe to change in a test."""
    return copy.deepcopy(_charge_sheet_cached())


@cache
def output_formats() -> dict[str, Any]:
    data = yaml.safe_load(read_text(REPO_ROOT / "specs" / "output_formats.yaml"))
    assert isinstance(data, dict)
    return data


def prompt_path(role: str) -> Path:
    folder = "advocates" if KIND[role] == "advocate" else "judges"
    return REPO_ROOT / "prompts" / folder / f"{role}.md"


def prompt_rel_path(role: str) -> str:
    folder = "advocates" if KIND[role] == "advocate" else "judges"
    return f"prompts/{folder}/{role}.md"


_FRONT_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", re.S)
_CHANGELOG_RE = re.compile(r"^## Changelog[ \t]*$", re.M)


def split_prompt(text: str) -> tuple[dict[str, Any], str, str]:
    """Appendix M: (front matter, body, changelog). Raises AssertionError if malformed."""
    text = text.replace("\r\n", "\n")
    m = _FRONT_RE.match(text)
    assert m, "the prompt file must start with a front matter block between --- lines"
    front = yaml.safe_load(m.group(1))
    assert isinstance(front, dict)
    rest = text[m.end():]
    c = _CHANGELOG_RE.search(rest)
    assert c, "the prompt file must have a '## Changelog' line"
    return front, rest[: c.start()], rest[c.end():]


@cache
def prompt_parts(role: str) -> tuple[dict[str, Any], str, str]:
    return split_prompt(read_text(prompt_path(role)))


def prompt_body(role: str) -> str:
    return prompt_parts(role)[1]


def prompt_version(role: str) -> str:
    return str(prompt_parts(role)[0]["version"])


def prompt_sha256(role: str) -> str:
    """Appendix M / C.2: the SHA-256 of the whole prompt file."""
    return sha256_bytes(prompt_path(role).read_bytes())


def prompt_title(role: str) -> str:
    """N.6: the first line of the prompt body, its '# ' title."""
    for line in prompt_body(role).splitlines():
        if line.strip():
            return line.strip()
    raise AssertionError(f"empty prompt body for {role}")


def advocate_display_name(role: str) -> str:
    """The `name` in the advocate's front matter (used in '### Argument of <Name> (<side>)')."""
    return str(prompt_parts(role)[0]["name"])


def argument_heading(role: str) -> str:
    """Appendix A row 2."""
    return f"### Argument of {advocate_display_name(role)} ({SIDE[role]})"


# --------------------------------------------------------------------- answers


def answer(name: str) -> str:
    return read_text(ANSWERS_DIR / f"{name}.md")


GOOD: dict[str, str] = {role: answer(f"good_{role}") for role in ROLES}


def verdict_of(role: str) -> str:
    """The verdict in the good fixture of a judge."""
    return parse_sections(GOOD[role])[0][1].strip()


def parse_sections(text: str) -> list[tuple[str, str]]:
    """The '## ' sections of an answer: [(heading, content)]. Test-side reading of Appendix B."""
    out: list[tuple[str, str]] = []
    heading: str | None = None
    lines: list[str] = []
    for line in text.strip().splitlines():
        if line.startswith("## "):
            if heading is not None:
                out.append((heading, "\n".join(lines)))
            heading, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if heading is not None:
        out.append((heading, "\n".join(lines)))
    return out


def section(text: str, heading: str) -> str:
    for h, content in parse_sections(text):
        if h == heading:
            return content.strip()
    raise AssertionError(f"no section {heading!r}")


def numbered_items(content: str) -> list[str]:
    return [ln.strip() for ln in content.splitlines() if re.match(r"^\s*\d+\.\s", ln)]


def b4_word_count(text: str) -> int:
    """Appendix B.4, test side: whitespace tokens with at least one letter or digit."""
    return sum(1 for tok in text.split() if any(ch.isalnum() for ch in tok))


CITATION_RE = re.compile(r"\[(F\d+|S\d+E\d+)\]")


def citation_is_valid(tag: str) -> bool:
    """B.3 and B.5: F1-F8, or an episode that exists (Seasons 1-6 have Episodes 1-10,
    Season 7 has 1-7, Season 8 has 1-6)."""
    m = re.fullmatch(r"F(\d+)", tag)
    if m:
        return 1 <= int(m.group(1)) <= 8
    m = re.fullmatch(r"S(\d+)E(\d+)", tag)
    assert m
    season, episode = int(m.group(1)), int(m.group(2))
    per_season = {1: 10, 2: 10, 3: 10, 4: 10, 5: 10, 6: 10, 7: 7, 8: 6}
    return season in per_season and 1 <= episode <= per_season[season]


def distinctive_lines(role: str) -> list[str]:
    """Lines of a good answer that no other good answer contains: the numbered points or
    reasons. Used to find one agent's output inside another agent's input."""
    kind = KIND[role]
    heading = "Argument" if kind == "advocate" else "Reasons"
    items = numbered_items(section(GOOD[role], heading))
    # Drop the "1. " so a renderer that renumbers lists still matches.
    return [re.sub(r"^\d+\.\s+", "", item) for item in items]


def position_line(role: str) -> str:
    return section(GOOD[role], "Position")


# --------------------------------------------------------------------- config


def write_config(
    folder: Path,
    *,
    model: str | None = MODEL,
    cost_cap: str = "0.00",
    roles: dict[str, dict[str, Any]] | None = None,
    extra_roles: dict[str, dict[str, Any]] | None = None,
    name: str = "tribunal.yaml",
) -> Path:
    """Write a config in the shape of SPEC Appendix G and return its path."""
    role_map: dict[str, dict[str, Any]] = {r: {} for r in ROLES}
    if roles:
        role_map.update(roles)
    if extra_roles:
        role_map.update(extra_roles)
    model_text = "null" if model is None else json.dumps(model)
    lines = [
        "schema_version: 1",
        f"cost_cap_usd: {cost_cap}",
        "defaults:",
        f"  model: {model_text}",
        "  temperature: 0.7",
        "  max_tokens: 1500",
        "roles:",
    ]
    lines += [f"  {r}: {json.dumps(v)}" for r, v in role_map.items()]
    path = folder / "config" / name
    write_text(path, "\n".join(lines) + "\n")
    return path


def copy_repo(dst: Path) -> Path:
    """Copy what a run and the gates read from the repo (specs, prompts, the pack text)."""
    shutil.copytree(REPO_ROOT / "specs", dst / "specs")
    shutil.copytree(REPO_ROOT / "prompts", dst / "prompts")
    (dst / "docs").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "docs" / "case_pack.md", dst / "docs" / "case_pack.md")
    return dst


def folder_is_empty(path: Path) -> bool:
    return not path.exists() or not any(path.iterdir())


def all_file_bytes(folder: Path) -> list[tuple[Path, bytes]]:
    return [(p, p.read_bytes()) for p in sorted(folder.rglob("*")) if p.is_file()]


# --------------------------------------------------------------------- database


_COUNT_SQL = {
    "charge_sheets": "SELECT COUNT(*) FROM charge_sheets",
    "runs": "SELECT COUNT(*) FROM runs",
    "calls": "SELECT COUNT(*) FROM calls",
}


def table_count(db_path: Path, table: str) -> int:
    """Rows in a table; 0 if the database or the table does not exist."""
    if not db_path.exists():
        return 0
    con = sqlite3.connect(db_path)
    try:
        exists = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if not exists:
            return 0
        return int(con.execute(_COUNT_SQL[table]).fetchone()[0])
    finally:
        con.close()


def db_query(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


def db_execute(db_path: Path, sql: str, params: tuple[Any, ...] = ()) -> None:
    con = sqlite3.connect(db_path)
    try:
        con.execute(sql, params)
        con.commit()
    finally:
        con.close()


def table_columns(db_path: Path, table: str) -> set[str]:
    con = sqlite3.connect(db_path)
    try:
        rows = con.execute("SELECT name FROM pragma_table_info(?)", (table,)).fetchall()
        return {r[0] for r in rows}
    finally:
        con.close()


# --------------------------------------------------------------------- protocol (C.1)


MARK_RE = re.compile(r"<!--\s*agent:([a-z_]+)\s*-->(.*?)<!--\s*/agent:\1\s*-->", re.S)


def strip_marked(md: str) -> str:
    """G5: remove the agent text between the C.1 marks."""
    return MARK_RE.sub("", md)


def marked_text(md: str, role: str) -> str:
    return "\n".join(m.group(2) for m in MARK_RE.finditer(md) if m.group(1) == role)


FORBIDDEN_RE = re.compile(
    r"\b(" + "|".join(w.replace(" ", r"\s+") for w in FORBIDDEN) + r")\b", re.I
)


def forbidden_found(text: str) -> list[str]:
    return [m.group(0) for m in FORBIDDEN_RE.finditer(text)]


def table_rows(md: str) -> list[list[str]]:
    """All Markdown table lines as lists of stripped cells (separator lines dropped)."""
    rows = []
    for line in md.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c)


def md_table(md: str, header: list[str]) -> list[list[str]]:
    """The body rows of the first Markdown table whose header cells (bold marks removed)
    equal `header`. Raises AssertionError if there is no such table."""
    lines = md.splitlines()
    for i, line in enumerate(lines):
        if not line.strip().startswith("|"):
            continue
        if [re.sub(r"[*_]", "", c).strip() for c in _cells(line)] != header:
            continue
        rows: list[list[str]] = []
        for row in lines[i + 1:]:
            if not row.strip().startswith("|"):
                break
            cells = _cells(row)
            if not _is_separator(cells):
                rows.append(cells)
        return rows
    raise AssertionError(f"no table with the header {header}")


def has_bench(md: str) -> bool:
    try:
        bench_rows(md)
    except AssertionError:
        return False
    return True


def bench_rows(md: str) -> dict[str, list[str]]:
    """C.1 part 2: the Bench table. Returns {row label: [cell A, cell B, cell C]}."""
    lines = md.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip().strip("*").strip() for c in s.strip("|").split("|")]
        if cells[-3:] == ["A", "B", "C"]:
            assert len(cells) <= 4, f"the Bench has a fourth column: {line!r}"
            out: dict[str, list[str]] = {}
            for row in lines[i + 1:]:
                r = row.strip()
                if not r.startswith("|"):
                    break
                rc = [c.strip() for c in r.strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in rc if c):
                    continue
                label = re.sub(r"[*_]", "", rc[0]).strip() if len(rc) == 4 else ""
                out[label] = rc[-3:]
            return out
    raise AssertionError("no Bench table with columns A, B and C in protocol.md")


# --------------------------------------------------------------------- HTML (N.5)


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}


class PageOutline(HTMLParser):
    """Reads a page by the marks of N.5: data-ruling and data-agent."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, str | None, str | None]] = []
        self.ruling_order: list[str] = []
        self.ruling_text: dict[str, list[str]] = {}
        self.agent_roles: list[str] = []
        self.agent_text: dict[str, list[str]] = {}
        self.outside: list[str] = []  # visible text outside every data-agent element
        self.all_text: list[str] = []
        # J (G5): every element with data-bench, as (letter, data-agent, data-ruling)
        self.bench_cells: list[tuple[str, str | None, str | None]] = []
        self.bench_texts: dict[str, list[str]] = {}
        self._bench_open: list[str | None] = []  # the data-bench letter of each open element

    def _attrs(self, attrs: list[tuple[str, str | None]]) -> tuple[str | None, str | None]:
        d = dict(attrs)
        return d.get("data-agent"), d.get("data-ruling")

    def _bench(self, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        if "data-bench" in d:
            self.bench_cells.append((d["data-bench"] or "", d.get("data-agent"),
                                     d.get("data-ruling")))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._bench(attrs)
        agent, ruling = self._attrs(attrs)
        if ruling is not None:
            self.ruling_order.append(ruling)
            self.ruling_text.setdefault(ruling, [])
        if agent is not None:
            self.agent_roles.append(agent)
            self.agent_text.setdefault(agent, [])
        if tag not in VOID:
            self._stack.append((tag, agent, ruling))
            self._bench_open.append(dict(attrs).get("data-bench"))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._bench(attrs)
        agent, ruling = self._attrs(attrs)
        if ruling is not None:
            self.ruling_order.append(ruling)
            self.ruling_text.setdefault(ruling, [])
        if agent is not None:
            self.agent_roles.append(agent)
            self.agent_text.setdefault(agent, [])

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                del self._stack[i:]
                del self._bench_open[i:]
                return

    def handle_data(self, data: str) -> None:
        tags = [t for t, _, _ in self._stack]
        if "script" in tags or "style" in tags:
            return
        self.all_text.append(data)
        agents = [a for _, a, _ in self._stack if a is not None]
        rulings = [r for _, _, r in self._stack if r is not None]
        for r in set(rulings):
            self.ruling_text[r].append(data)
        for a in set(agents):
            self.agent_text[a].append(data)
        for letter in {b for b in self._bench_open if b is not None}:
            self.bench_texts.setdefault(letter, []).append(data)
        if not agents:
            self.outside.append(data)

    def text_of_ruling(self, letter: str) -> str:
        return " ".join(self.ruling_text.get(letter, []))

    def text_of_agent(self, role: str) -> str:
        return " ".join(self.agent_text.get(role, []))

    def bench_text(self, letter: str) -> str:
        """The text of every Bench cell with data-bench=<letter>."""
        return " ".join(self.bench_texts.get(letter, []))

    def outside_text(self) -> str:
        return " ".join(self.outside)

    def text(self) -> str:
        return " ".join(self.all_text)


def outline(html_text: str) -> PageOutline:
    p = PageOutline()
    p.feed(html_text)
    p.close()
    return p


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# --------------------------------------------------------------------- damage (gates)


def replace_in_outputs(run_dir: Path, old: str, new: str) -> int:
    """Replace text in every file of a run folder except the saved requests (which hold
    the agents' inputs, not their outputs). Returns the number of files changed."""
    changed = 0
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file() or path.name.endswith(".request.json"):
            continue
        try:
            text = read_text(path)
        except UnicodeDecodeError:
            continue
        if old in text:
            write_text(path, text.replace(old, new))
            changed += 1
    return changed


def replace_in_raw_answer(run_dir: Path, role: str, old: str, new: str) -> None:
    """Damage only the final output raw/<role>.md, which G1, G2, G3 and G8 read (J)."""
    path = run_dir / "raw" / f"{role}.md"
    text = read_text(path)
    assert text.count(old) == 1, (role, old)
    write_text(path, text.replace(old, new))


def edit_json(path: Path, edit: Any) -> None:
    data = json.loads(read_text(path))
    edit(data)
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False))


# --------------------------------------------------------------------- calling the code


def run_with_fake(
    tmp_path: Path,
    fake: Any,
    sleep: Any = None,
    *,
    charge_sheet: dict[str, Any] | None = None,
    config_path: Path | None = None,
    db: bool = True,
    api_key: str = KEY,
    modified: bool = False,
    run_id: str | None = None,
) -> Any:
    """Call tribunal.core.run_case (N.2) with the fake LLM. Call it from a test body.

    The fake sleep's fake clock is passed as `clock` and attached to the fake, so waits
    move time forward and each request records when it arrived."""
    from fakes import FakeSleep

    from tribunal.core import run_case

    if sleep is None:
        sleep = FakeSleep()
    fake.clock = sleep.clock
    return run_case(
        charge_sheet if charge_sheet is not None else load_charge_sheet(),
        repo_root=REPO_ROOT,
        config_path=config_path if config_path is not None else write_config(tmp_path),
        runs_dir=tmp_path / "runs",
        db_path=(tmp_path / "tribunal.db") if db else None,
        api_key=api_key,
        transport=fake.transport,
        sleep=sleep,
        clock=sleep.clock,
        modified=modified,
        run_id=run_id,
    )


def check(run_dir: Path, *, repo_root: Path = REPO_ROOT, db_path: Path | None = None) -> Any:
    """Call tribunal.gates.check_run (N.4)."""
    from tribunal.gates import check_run

    return check_run(run_dir, repo_root=repo_root, db_path=db_path)


def gate_map(results: Any) -> dict[str, Any]:
    return {r.gate: r for r in results}
