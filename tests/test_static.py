"""Checks that need no code, so they run (and must pass) now.

* The prompt files follow SPEC Appendix M (front matter, body, changelog, profile verbatim).
* The machine-readable specs have the shape SPEC Appendix B and FRAMING item 2 describe,
  and their texts appear verbatim in the pack (the fidelity rule of gate G9).
* No OpenRouter model ID appears in src/ (SPEC Appendix G, FRAMING item 26).
* The answer fixtures are what their names claim (so the other tests stand on firm ground).
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from typing import Any

import pytest
from support import (
    ADVOCATE_HEADINGS,
    ADVOCATES,
    ANSWERS_DIR,
    ARGUMENT_TITLES,
    CITATION_RE,
    GOOD,
    JUDGE_HEADINGS,
    JUDGES,
    KIND,
    REPO_ROOT,
    ROLES,
    RULING_HEADING,
    SEMVER_RE,
    SIDE,
    VERDICTS,
    answer,
    argument_heading,
    b4_word_count,
    citation_is_valid,
    forbidden_found,
    load_charge_sheet,
    numbered_items,
    output_formats,
    parse_sections,
    prompt_path,
    prompt_title,
    read_text,
    section,
    split_prompt,
)

ASSET = {"jon": "02", "tyrion": "03", "daenerys": "04", "grey_worm": "05",
         "judge_a": "06", "judge_b": "07", "judge_c": "08"}
THINKER = {"judge_a": "Kant", "judge_b": "Mill", "judge_c": "Arendt"}


# ===================================================================== prompts (M)


def test_there_are_four_advocate_and_three_judge_prompt_files() -> None:
    # FRAMING item 4.
    advocates = sorted(p.stem for p in (REPO_ROOT / "prompts" / "advocates").glob("*.md"))
    judges = sorted(p.stem for p in (REPO_ROOT / "prompts" / "judges").glob("*.md"))
    assert advocates == sorted(ADVOCATES)
    assert judges == sorted(JUDGES)


@pytest.mark.parametrize("role", ROLES)
def test_prompt_front_matter_follows_appendix_m(role: str) -> None:
    front, body, _ = split_prompt(read_text(prompt_path(role)))
    assert {"id", "kind", "name", "side", "version", "source"} <= set(front)
    assert front["id"] == role
    assert front["kind"] == KIND[role]
    if KIND[role] == "advocate":
        assert front["side"] == SIDE[role]
    else:
        assert front["side"] is None
        assert front["name"] == RULING_HEADING[role].removeprefix("### ")
    assert isinstance(front["version"], str) and SEMVER_RE.match(front["version"])
    assert str(front["source"]).startswith("docs/case_pack.md")
    assert f"Asset {ASSET[role]}" in str(front["source"])
    assert body.strip()


@pytest.mark.parametrize("role", ROLES)
def test_prompt_changelog_records_the_current_version(role: str) -> None:
    front, _, changelog = split_prompt(read_text(prompt_path(role)))
    entries = [ln for ln in changelog.splitlines() if ln.startswith("- ")]
    assert entries, "the changelog has at least one entry"
    for entry in entries:
        assert re.match(r"^- \d+\.\d+\.\d+ \(\d{4}-\d{2}-\d{2}\): \S", entry), entry
    assert any(e.startswith(f"- {front['version']} (") for e in entries)


def test_prompt_titles_are_distinct_and_start_with_a_hash() -> None:
    # N.6: the fake tells the role from the title, so titles must differ.
    titles = [prompt_title(r) for r in ROLES]
    assert len(set(titles)) == 7
    assert all(t.startswith("# ") for t in titles)
    for judge in JUDGES:
        assert prompt_title(judge) == "# " + RULING_HEADING[judge].removeprefix("### ")


def test_the_argument_titles_of_a1_match_the_advocates_front_matter() -> None:
    # A.1: the titles use the `name` of the front matter; the SPEC spells all four out.
    for adv in ADVOCATES:
        assert argument_heading(adv) == ARGUMENT_TITLES[adv]


def _asset_text(asset: str) -> str:
    pack = read_text(REPO_ROOT / "docs" / "case_pack.md")
    start = pack.index(f"**ASSET {asset} ")
    rest = pack[start + 1:]
    ends = [i for i in (rest.find("**ASSET "), rest.find("\n# ")) if i >= 0]
    return rest[: min(ends)] if ends else rest


def profile_lines(asset: str) -> list[str]:
    """The profile text of an asset: its blockquote lines, its book table rows and its
    numbered questions."""
    lines = []
    for raw_line in _asset_text(asset).splitlines():
        line = raw_line.rstrip()
        if line.startswith("> ") and line[2:].strip():
            lines.append(line[2:].strip())
        elif line.startswith("| **") and "**BOOK**" not in line:
            lines.append(line.strip())
        elif re.match(r"^\d+\.\s+\S", line):
            lines.append(re.sub(r"^\d+\.\s+", "", line).strip())
    return lines


@pytest.mark.parametrize("role", ROLES)
def test_prompt_body_holds_its_profile_verbatim(role: str) -> None:
    # Appendix M: the body MUST contain the role's profile from the pack verbatim.
    _, body, _ = split_prompt(read_text(prompt_path(role)))
    lines = profile_lines(ASSET[role])
    assert len(lines) >= 5
    for line in lines:
        assert line in body, f"{role}: profile line not verbatim in the body: {line[:60]!r}"


@pytest.mark.parametrize("role", ROLES)
def test_prompt_body_states_the_format_at_its_start_and_at_its_end(role: str) -> None:
    # Appendix M and Part 3 ("lost in the middle").
    _, body, _ = split_prompt(read_text(prompt_path(role)))
    headings = ADVOCATE_HEADINGS if KIND[role] == "advocate" else JUDGE_HEADINGS
    first_profile = body.index(profile_lines(ASSET[role])[0])
    last_profile = body.index(profile_lines(ASSET[role])[-1])
    for h in headings:
        first = body.find(f"## {h}\n")
        last = body.rfind(f"## {h}\n")
        assert 0 <= first < first_profile, f"{h} is stated before the profile"
        assert last > last_profile, f"{h} is stated again after the profile"


@pytest.mark.parametrize("role", JUDGES)
def test_judge_body_names_its_thinker(role: str) -> None:
    # Appendix M: judges apply principles from the books; the wording itself is a human
    # review item, but the thinker must at least be named for the limit to be stated.
    _, body, _ = split_prompt(read_text(prompt_path(role)))
    assert THINKER[role] in body


# ===================================================================== specs (B, G9)


def test_charge_sheet_has_the_expected_shape() -> None:
    # FRAMING item 2.
    cs = load_charge_sheet()
    assert cs["case"]["id"] == "TRB-JS-001"
    for field in ("defendant", "what_happened", "question"):
        assert cs["case"][field].strip()
    assert cs["allowed_verdicts"] == list(VERDICTS)
    assert [f["id"] for f in cs["agreed_facts"]] == [f"F{i}" for i in range(1, 9)]
    assert [q["id"] for q in cs["open_questions"]] == [f"Q{i}" for i in range(1, 7)]
    assert cs["open_questions"][0]["name"] == "Urgency"
    assert [r["id"] for r in cs["evidence"]["rules"]] == [f"E{i}" for i in range(1, 6)]
    assert cs["evidence"]["leader_exceptions"] == []


def test_output_formats_match_appendix_b() -> None:
    formats = output_formats()
    assert [s["heading"] for s in formats["advocate"]["sections"]] == ADVOCATE_HEADINGS
    assert [s["heading"] for s in formats["judge"]["sections"]] == JUDGE_HEADINGS
    verdict_rules = formats["judge"]["sections"][0]["rules"]
    assert verdict_rules["exact_one_of"] == list(VERDICTS)
    closing_rules = formats["advocate"]["sections"][4]["rules"]
    assert closing_rules["max_words"] == 120


def _pack_normalized() -> str:
    # G9: collapse whitespace and remove *, > and |.
    text = read_text(REPO_ROOT / "docs" / "case_pack.md")
    return re.sub(r"\s+", " ", re.sub(r"[*>|]", "", text)).strip()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*>|]", "", text)).strip()


def _strings(node: Any, where: str) -> list[tuple[str, str]]:
    """J (G9 scope): every string value, except the values of `id` keys and
    schema_version (comments are not values, so YAML loading drops them)."""
    out: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("id", "schema_version"):
                continue
            out += _strings(value, f"{where}.{key}" if where else str(key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            out += _strings(value, f"{where}[{i}]")
    elif isinstance(node, str):
        out.append((where, node))
    return out


def _charge_sheet_texts() -> list[tuple[str, str]]:
    return _strings(load_charge_sheet(), "")


def test_the_g9_scope_covers_allowed_sources_and_skips_ids() -> None:
    # SPEC 0.5.0: allowed_sources is in scope; F1, Q1, E1 and the case id are not.
    wheres = dict(_charge_sheet_texts())
    assert wheres["evidence.allowed_sources[0]"] == "the agreed facts in the charge sheet"
    assert wheres["evidence.allowed_sources[1]"] == "what happens in the HBO TV series"
    texts = set(wheres.values())
    assert "TRB-JS-001" not in texts
    assert "F1" not in texts
    assert "Urgency" in texts


@pytest.mark.parametrize(("where", "text"), _charge_sheet_texts())
def test_charge_sheet_text_is_verbatim_from_the_pack(where: str, text: str) -> None:
    assert _norm(text) in _pack_normalized(), where


@pytest.mark.parametrize("kind", ["advocate", "judge"])
def test_output_format_instructions_are_verbatim_from_the_pack(kind: str) -> None:
    pack = _pack_normalized()
    for s in output_formats()[kind]["sections"]:
        assert _norm(s["instruction"]) in pack, s["key"]
        assert _norm(f"{s['heading']}: {s['instruction']}") in pack, s["key"]


# ===================================================================== no model IDs in src (G)


MODEL_ID_RE = re.compile(r"^([a-z0-9][a-z0-9.-]*)/([A-Za-z0-9][A-Za-z0-9._-]*)(:[a-z0-9-]+)?$")
MIME_TOP = {"text", "application", "image", "audio", "video", "font", "multipart", "message",
            "model"}
PATH_WORDS = {"api", "v1", "raw", "cases", "static", "templates", "advocates", "judges",
              "tribunal", "runs", "data", "config", "specs", "prompts", "docs", "src", "tests",
              "fixtures", "answers", "http:", "https:", "openrouter.ai"}
FILE_EXT_RE = re.compile(
    r"\.(py|pyi|md|ya?ml|json|html?|css|js|txt|db|sqlite3?|toml|cfg|ini|lock|j2|jinja2?|"
    r"docx|png|svg|ico|woff2?)$",
    re.I,
)
# Vendors seen in OpenRouter's model list (a model ID from one of them is always caught).
KNOWN_VENDORS = {
    "openai", "anthropic", "google", "meta-llama", "mistralai", "deepseek", "qwen", "x-ai",
    "microsoft", "nvidia", "cohere", "moonshotai", "z-ai", "nousresearch", "openrouter",
    "tngtech", "amazon", "ai21", "perplexity", "minimax", "thudm", "sao10k", "gryphe",
    "cognitivecomputations", "liquid", "arcee-ai", "baidu", "tencent", "inception",
    "agentica-org", "shisa-ai", "rekaai", "bytedance", "alibaba", "01-ai", "allenai",
    "thedrummer", "opengvlab", "eleutherai", "ibm-granite", "inflection", "featherless",
    "meituan", "stepfun-ai", "kwaipilot", "bytedance-research", "nex-agi", "prime-intellect",
}
REPO_TOP_DIRS = {p.name for p in REPO_ROOT.iterdir() if p.is_dir()}


def _path_like(vendor: str, rest: str) -> bool:
    """True when a/b is shown to be a file path, MIME type or URL piece, not a model."""
    return (
        vendor in MIME_TOP
        or vendor in PATH_WORDS
        or vendor in REPO_TOP_DIRS
        or bool(FILE_EXT_RE.search(rest))
        or not re.search(r"[a-z]", vendor)
    )


def looks_like_model_id(token: str, *, strict: bool) -> bool:
    """A vendor/model[:tag] token. `strict` (words inside prose or comments) needs a tag
    such as ':free' or a known vendor; a whole string literal may also qualify by a digit
    in the model part (as in 'some-lab/model-7b')."""
    token = token.strip().strip("`'\"()[]{}<>,;")
    m = MODEL_ID_RE.match(token)
    if not m:
        return False
    vendor, rest, tag = m.group(1), m.group(2), m.group(3)
    if _path_like(vendor, rest):
        return False
    if tag or vendor in KNOWN_VENDORS:
        return True
    return (not strict) and any(ch.isdigit() for ch in rest)


def model_ids_in_python(source: str) -> list[str]:
    found: list[str] = []

    def check_text(text: str) -> None:
        if text.strip() and not re.search(r"\s", text.strip()):
            if looks_like_model_id(text, strict=False):
                found.append(text.strip())
            return
        found.extend(w for w in text.split() if looks_like_model_id(w, strict=True))

    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.STRING:
            try:
                value = ast.literal_eval(tok.string)
            except (ValueError, SyntaxError):
                value = tok.string
            check_text(value if isinstance(value, str) else str(value))
        elif tok.type == getattr(tokenize, "FSTRING_MIDDLE", -1):
            check_text(tok.string)
        elif tok.type == tokenize.COMMENT:
            found.extend(w for w in tok.string.split() if looks_like_model_id(w, strict=True))
    return found


def model_ids_in_text(text: str) -> list[str]:
    found = [q for q in re.findall(r"[\"']([^\"'\s]+)[\"']", text)
             if looks_like_model_id(q, strict=False)]
    found += [w for w in re.split(r"[\s\"'<>=]+", text) if looks_like_model_id(w, strict=True)]
    return found


@pytest.mark.parametrize(
    "token",
    [
        "meta-llama/llama-3.3-70b-instruct:free",
        "deepseek/deepseek-chat-v3-0324:free",
        "openai/gpt-4o",
        "google/gemini-2.0-flash-exp:free",
        "qwen/qwen3-235b-a22b:free",
        "mistralai/mistral-7b-instruct",
        "anthropic/claude-sonnet-4",
        "some-new-lab/frontier-9b",
        "fake-vendor/fake-model:free",
    ],
)
def test_the_model_id_detector_catches_model_ids(token: str) -> None:
    assert looks_like_model_id(token, strict=False)
    assert model_ids_in_python(f'MODEL = "{token}"\n') == [token]


@pytest.mark.parametrize(
    "token",
    [
        "config/tribunal.yaml", "specs/charge_sheet.yaml", "prompts/judges", "text/html",
        "application/json", "chat/completions", "api/v1", "raw/jon.1.request.json",
        "runs/2026-12-21T14-03-22Z", "docs/case_pack.md", "429/5xx", "static/style.css",
        "cases/protocol.md", "and/or", "https://openrouter.ai/api/v1",
        "/api/v1/chat/completions", "prompts/advocates/jon.md",
    ],
)
def test_the_model_id_detector_ignores_paths_and_mime_types(token: str) -> None:
    assert model_ids_in_python(f'X = "{token}"\n# see {token} here\n') == []


def test_the_model_id_detector_reads_comments_and_prose_strictly() -> None:
    src = (
        '"""Uses meta-llama/llama-3.3-70b-instruct:free by default."""\n'
        "# fallback: openai/gpt-4o\n"
        'X = "retry 429/5xx and read utf-8/cp1252"\n'
    )
    assert model_ids_in_python(src) == [
        "meta-llama/llama-3.3-70b-instruct:free", "openai/gpt-4o"
    ]


def test_no_openrouter_model_id_appears_in_src() -> None:
    # Appendix G: model IDs live only in config/tribunal.yaml.
    src = REPO_ROOT / "src"
    hits: list[str] = []
    for path in sorted(src.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.suffix == ".py":
            hits += [f"{path.relative_to(REPO_ROOT)}: {h}"
                     for h in model_ids_in_python(read_text(path))]
        elif path.suffix.lower() in {".html", ".j2", ".jinja", ".jinja2", ".css", ".js", ".txt",
                                     ".md", ".yaml", ".yml", ".json", ".toml"}:
            hits += [f"{path.relative_to(REPO_ROOT)}: {h}"
                     for h in model_ids_in_text(read_text(path))]
    assert hits == []


# ===================================================================== the fixtures


def _sections_ok(text: str, headings: list[str]) -> bool:
    return [h for h, _ in parse_sections(text)] == headings and all(
        c.strip() for _, c in parse_sections(text)
    )


@pytest.mark.parametrize("role", ROLES)
def test_good_fixtures_satisfy_appendix_b(role: str) -> None:
    text = GOOD[role]
    assert text.startswith("## ")
    if KIND[role] == "advocate":
        assert _sections_ok(text, ADVOCATE_HEADINGS)
        items = numbered_items(section(text, "Argument"))
        assert len(items) == 3
        assert b4_word_count(section(text, "Closing")) <= 100, "well under 120"
        assert "JUSTIFIED" not in text, "only judges write the verdict words in capitals"
    else:
        assert _sections_ok(text, JUDGE_HEADINGS)
        assert section(text, "Verdict") in VERDICTS
        items = numbered_items(section(text, "Reasons"))
        assert len(items) >= 2
    for item in items:
        tags = CITATION_RE.findall(item)
        assert tags and all(citation_is_valid(t) for t in tags), item
    for tag in CITATION_RE.findall(text):
        assert citation_is_valid(tag), tag


def test_good_fixtures_contain_no_forbidden_words() -> None:
    for role in ROLES:
        assert forbidden_found(GOOD[role]) == [], role
    assert set(forbidden_found(answer("good_judge_a_overall"))) >= {"overall",
                                                                   "the tribunal finds"}


def test_the_damage_anchors_are_unique() -> None:
    # The gate tests change these strings in a run folder; each must belong to one agent.
    everything = "\n".join(GOOD.values())
    assert everything.count("NOT JUSTIFIED") == 1 and "NOT JUSTIFIED" in GOOD["judge_a"]
    for tag, role, heading in (("[S3E10]", "daenerys", "Argument"),
                               ("[S8E5]", "judge_b", "Reasons")):
        assert everything.count(tag) == 1 and tag in GOOD[role]
        item = next(i for i in numbered_items(section(GOOD[role], heading)) if tag in i)
        assert CITATION_RE.findall(item) == [tag.strip("[]")], "the only citation of its item"
    anchor = "Weigh what I knew at that moment, and leave the verdict to the judges."
    assert everything.count(anchor) == 1 and anchor in GOOD["jon"]
    assert everything.count("Guess: ") >= 1
    doubt = section(GOOD["grey_worm"], "Doubt")
    assert everything.count(doubt) == 1


def test_numbered_lines_are_unique_across_good_fixtures() -> None:
    lines = [ln for text in GOOD.values() for ln in text.splitlines() if re.match(r"\d+\. ", ln)]
    assert len(lines) == len(set(lines))


def test_boundary_closings_count_120_and_121_words() -> None:
    good = answer("good_closing_120")
    bad = answer("bad_closing_121")
    assert b4_word_count(section(good, "Closing")) == 120
    assert len(section(good, "Closing").split()) == 121, "a lone dash is a token, not a word"
    assert b4_word_count(section(bad, "Closing")) == 121
    assert _sections_ok(good, ADVOCATE_HEADINGS)
    assert _sections_ok(bad, ADVOCATE_HEADINGS)


@pytest.mark.parametrize(
    ("name", "kind", "flaw"),
    [
        ("bad_advocate_order", "advocate", "order"),
        ("bad_advocate_extra_heading", "advocate", "extra"),
        ("bad_two_points", "advocate", "points"),
        ("bad_four_points", "advocate", "points"),
        ("bad_point_no_citation", "advocate", "citation"),
        ("bad_cite_F9", "advocate", "citation"),
        ("bad_cite_S9E1", "advocate", "citation"),
        ("bad_cite_S8E7", "advocate", "citation"),
        ("bad_empty_section", "advocate", "empty"),
        ("bad_codeblock", "advocate", "fence"),
        ("bad_judge_prose", "judge", "prose"),
        ("bad_verdict_bold", "judge", "verdict"),
        ("bad_verdict_titlecase", "judge", "verdict"),
        ("bad_verdict_because", "judge", "verdict"),
        ("bad_judge_one_reason", "judge", "points"),
        ("bad_judge_reason_no_citation", "judge", "citation"),
        ("bad_judge_four_sections", "judge", "count"),
    ],
)
def test_each_bad_fixture_has_exactly_its_flaw(name: str, kind: str, flaw: str) -> None:
    text = answer(name)
    headings = ADVOCATE_HEADINGS if kind == "advocate" else JUDGE_HEADINGS
    found = [h for h, _ in parse_sections(text)]
    if flaw == "fence":
        assert text.startswith("```markdown\n") and text.rstrip().endswith("```")
        return
    if flaw == "prose":
        assert found == []
        return
    if flaw == "order":
        assert sorted(found) == sorted(headings) and found != headings
        return
    if flaw == "extra":
        assert found[:5] == headings and len(found) == 6
        return
    if flaw == "count":
        assert found == headings[:4]
        return
    assert found == headings
    if flaw == "empty":
        assert any(not c.strip() for _, c in parse_sections(text))
        return
    if flaw == "verdict":
        assert section(text, "Verdict") not in VERDICTS
        return
    list_heading = "Argument" if kind == "advocate" else "Reasons"
    items = numbered_items(section(text, list_heading))
    if flaw == "points":
        if kind == "judge":
            assert len(items) < 2
        else:
            assert len(items) != 3
        return
    assert flaw == "citation"
    bad_items = [i for i in items
                 if not any(citation_is_valid(t) for t in CITATION_RE.findall(i))]
    assert len(bad_items) == 1


def test_the_empty_fixture_is_empty_and_the_html_fixture_holds_markup() -> None:
    assert answer("bad_empty") == ""
    html_fixture = answer("good_jon_html")
    assert "<script>" in html_fixture and "<img " in html_fixture
    assert _sections_ok(html_fixture, ADVOCATE_HEADINGS)
    assert sorted(p.name for p in ANSWERS_DIR.glob("good_*.md")) == sorted(
        [f"good_{r}.md" for r in ROLES]
        + ["good_closing_120.md", "good_jon_html.md", "good_judge_a_overall.md"]
    )
