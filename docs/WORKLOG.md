# Worklog

One dated entry per phase, written as the work happens. Each entry records what
was asked, what was done, what was verified, what changed in the spec, and why.

---

## 2026-12-21: Phase 0, setup and framing

**Asked.** Set up the repo and frame the project: CLAUDE.md, FRAMING.md (problem,
testable definition of done, out of scope), this worklog, .gitignore, .env.example,
and a stack proposal. Install nothing until the stack is approved.

**Done.**
- Repo setup (agent, at the human's request): `git init`, copied the case pack from
  Downloads to `docs/`, committed it as `Add case asset pack from course` (e989500),
  created the public GitHub repo `amithaphiloni/tribunal` and pushed.
- Read the whole case pack (text extracted to a temporary scratch file, not committed).
  Pandoc is not installed, so `docs/case_pack.md` is not created yet (open question).
- Wrote `CLAUDE.md`, `docs/FRAMING.md`, `docs/WORKLOG.md`, `.gitignore`,
  `.env.example`, and `.gitattributes` (LF line endings so Windows and CI agree;
  .docx marked binary).

**Verified.**
- `git check-ignore -v .env` → ignored by `.gitignore:2`; `.env.example` is not ignored.
- Every definition-of-done item in FRAMING.md names a command or a file to check.
- The fixed rules in CLAUDE.md match the pack's "How to use this pack" section
  (sequence, isolation, no merging, evidence sources, judges not impersonating thinkers).

**Spec changes.** None yet (no SPEC.md). Framing decisions that later phases depend on:
- The deliverable is a CLI that writes files. A UI is out of scope.
- The definition of done includes CI branch protection (item 14), because "no gate,
  no merge" can only be checked if merge is blocked mechanically.

**Stack proposal (awaiting approval).**
- **Python 3.12+ managed by `uv`.** One tool gives a lockfile, a reproducible env
  and fast CI. Python is already on the machine.
- **`httpx` (async) calling OpenRouter's REST API directly**, not an SDK. The
  response `usage` field (tokens, cost) is read as-is, so nothing is estimated
  and nothing is hidden by an SDK layer.
- **`asyncio.gather`** to run the 4 advocates and then the 3 judges in parallel,
  each with its own fresh message list (isolation by construction).
- **`pydantic`** for the charge sheet, config, agent outputs and budget schemas;
  **`pyyaml`** for the charge sheet and the model config.
- **`pytest`** with a fake LLM client injected in place of httpx, so tests and
  gates run without a key or network.
- **`typer`** for a small CLI (`tribunal run`, `tribunal check <run_dir>`).
- **GitHub Actions** running `uv run pytest` plus `tribunal check` on fixture runs.
- **Pandoc** (system tool) only for the one-off conversion of the case pack.

---

## 2026-12-21: Phase 1, specification (two turns of the spiral)

From this entry on, each entry follows the 7 parts of a workflow (lesson 3, module 4).

### Intent
Turn the pack into a specification that an agent can build from without guessing, and
that the course can grade: a machine-readable charge sheet, and a SPEC that covers the
architecture, schemas, formats, errors and a cost cap. The human added three intents
during the phase: a distinctive UI, **the project must cost nothing**, and, after reading
lessons 3–8, **build the website too and apply every lesson**.

Human decisions at the start, answering the Phase 0 questions: the stack is approved;
install pandoc; one branch and PR per phase; commit chosen run outputs; cost cap $1 (later
$0, see below). Phase 0 was committed and pushed before this phase started (5 commits on
`main`): the human approved them, and the agent ran the commands.

### Spec
- **Turn 1** (spec 0.1.0):
  - `specs/charge_sheet.yaml` (F1–F8, Q1–Q6, E1–E5, allowed verdicts) and `specs/output_formats.yaml`;
  - SPEC with 12 sections;
  - a static `protocol.html` view;
  - citation tags and gate G8, and gate G9;
  - cost cap $1, then **$0 (free only)** after the human's decision.
- **Turn 2** (spec 0.2.0), after the lessons:
  - SPEC restructured into **five parts** (goal and reason, success criteria, architectural
    guidance, validation approach, known pitfalls), with the formats moved to appendices;
  - the **website and SQLite database** added (Appendix H), with the UI specified at lesson
    5's altitude (flow, hierarchy, interaction, feedback), not colours and pixels;
  - **18 known pitfalls**;
  - the message order changed (shared prefix first, format at the start and the end);
  - tests from the spec before code; ruff and mypy added;
  - human-only merge;
  - the list of planned modules removed;
  - the interview record kept (Appendix K).
- FRAMING rewritten to lesson 3's four deliverables. It gained a **stakeholder list**, a problem
  statement that no longer describes the solution, a user model, the constraints, an
  assumptions list A1–A7, and DoD items 20–29 (website, database, bad answers, static
  checks, merge readiness).

### Context
- Read: the whole pack, and all 11 lesson decks from 2026-12-21 (text, speaker notes and the
  slides that are only images). The "group T" decks differ only in news slides.
- CLAUDE.md rewritten (101 lines, under the 200-line limit) to cover lesson 7's four kinds of
  content: standards and processes, what good work looks like, how work is approached, and
  when to stop and ask. It also gained commit rules (the body says why) and the human-only merge.
- Added `.claude/rules/prompts.md`, a path-scoped rule that loads only when `prompts/**` is touched.

### Plan
Phase plan change (lesson 8: tests before code; lesson 4: the web app). Phase 3 now runs in
three steps:
- **3a:** tests written from the SPEC by a separate agent that is shown the spec, not the code;
- **3b:** the core, the CLI and one real free run;
- **3c:** the website and the database.

Phase 4 still adds CI, branch-protection checks and the broken cases. Phases 2 and 5 are unchanged.

### Execution
- Branch `phase-1-spec`. Installed pandoc 3.15 (winget, user scope).
- `docs/case_pack.md` produced by `pandoc -t gfm --wrap=none`. Pandoc carried one list numbering
  through the whole document (the judge format started at 6, the facts at 11), so the lists were
  restarted at 1. That is the only change, and it is noted in the file header. Tables and profiles came through intact.
- Enforcement added (lesson 7: "a file advises; a hook enforces"; lesson 8):
  - `.claude/hooks/guard.py` (PreToolUse) blocks force-push, rebase, hard reset, amend,
    history rewrites, skipping hooks, merging PRs, and any read or edit of the local secrets file;
  - `.claude/hooks/stop_checks.py` (Stop) runs ruff, mypy and pytest before the agent may
    finish, once `pyproject.toml` exists;
  - `.githooks/pre-commit` with `check_secrets.py` refuses staged secrets files and key-like strings;
  - `.github/pull_request_template.md` holds the Merge-Readiness Pack's 5 parts;
  - **branch protection on `main`**: PRs are required, admins are included, force pushes and
    deletions are blocked, and conversations must be resolved. The required CI checks are added in Phase 4.
- `docs/context_tests.md`: 15 test questions for CLAUDE.md.
- `.gitignore`: `data/` (the database) and `.claude/settings.local.json`.

### Verification (commands and results)
- **Spec fidelity (G9, run early as a scratch script):** 39 texts from the YAML files were searched
  in `case_pack.md`. The case-insensitive run found 39 of 39. The **strict run first failed on 8**:
  I had capitalized instructions that the pack writes in lowercase ("Position: one sentence…").
  After the fix, 39 of 39.
- **Guard hook, pipe-tested with 13 sample inputs:** the 8 that must be blocked (force push in 2
  spellings, amend, no-verify, PR merge, reading the secrets file from bash, from PowerShell and
  with the Read tool) all exited 2 with a reason. The 5 that must pass (a normal push of the phase
  branch, reading `.env.example` twice, `git check-ignore`, `gh pr create`) all exited 0.
- **Guard hook, live in this session:** a shell read of the secrets file was refused by the hook.
- **Guard hook, a false positive found in real use:** the guard blocked my own command that wrote
  this worklog entry with a shell heredoc, because the text *mentioned* a force push. The guard reads
  the whole command, including text that is only being written to a file. Decision: keep the guard
  strict, since a false block is safe and a false pass is not, and write documents with the file
  editor instead of shell heredocs. Recorded as a known limitation of the guard.
- **Secret check, deliberately broken case:** staged a file containing a fake `sk-or-v1-…` key, then
  ran `git commit`. The result was "Commit blocked … looks like a OpenRouter key", exit code 1. The
  file was unstaged and deleted afterwards.
- **Stop hook:** with no `pyproject.toml` yet, it exits 0 (pipe-tested).
- **Context tests:** a fresh agent (Haiku), given only CLAUDE.md, answered the 15 questions in
  `docs/context_tests.md`. **15 of 15 matched** the expected answers.
- **Branch protection:** `gh api …/branches/main/protection` reports `enforce_admins: true`,
  `pr_required: true`, `force_push: false`, `deletions: false`.

### Audit trail: spec changes and why
| # | Change | Why |
|---|---|---|
| 1 | Static `protocol.html` added | The human asked for a creative UI |
| 2 | Citation tags, gate G8 | "Each point backed by facts" was not checkable |
| 3 | Gate G9 | The charge sheet could drift from the pack |
| 4 | Protocol writer = code (assumption A1, open) | The pack does not say. Code cannot merge verdicts, and it keeps 7 agents |
| 5 | Fixed alternating argument order (A2, open) | The pack does not say. Fixed makes runs comparable |
| 6 | Strict verdict string | The pack: "JUSTIFIED or NOT JUSTIFIED, and nothing else" |
| 7 | Worst-case bound used only for go/no-go | Resolves the conflict between "cost cap" and "never estimate" |
| 8 | Cost cap $1 → **$0**; quota guard (about 50 free requests a day, 20 a minute, failures count: OpenRouter FAQ, read 2026-12-21); HTTP retries 3 → 2; the daily-quota 429 is never retried | The human: "this project is for free" |
| 9 | SPEC in five parts; prose; no module list | Lesson 6 |
| 10 | Website and database; UI at the right altitude | Lessons 4 and 5; the human: "build the website too" |
| 11 | Known pitfalls, including the judge who never gives a verdict | Lessons 6 and 8 |
| 12 | Shared prefix first; format at the start and the end | Lesson 5 (caching), lesson 7 (lost in the middle) |
| 13 | Tests before code; ruff and mypy; hooks; branch protection; human-only merge | Lesson 8 |
| 14 | FRAMING: stakeholders, problem without solution, user model, assumptions | Lesson 3 |

**Not yet verified:** OpenRouter's `usage.cost`, the `/generation` fallback and the key-status
field (SPEC Appendices D and F) are written from documentation. They are checked with one real call in Phase 3b.

**Review and approval.** The human delegated the open assumptions to the agent ("answer
yourself according to what the lecturer wants") and approved the commits. The agent decided
A1–A5 and A7 from the lessons, with each decision and its source written in FRAMING
(Assumptions) and SPEC Appendix K. A6 stays open until a real run. Then the agent committed
on `phase-1-spec`, pushed, and opened a pull request; the human merges it.
