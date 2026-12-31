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

**After the pull request was opened.** The agent changed one repository setting: only merge
commits are now allowed, and squash and rebase merges are switched off. Why: the course says
"never squash or rewrite history", and the setting makes that rule enforced rather than only
advised. Checked with `gh api repos/amithaphiloni/tribunal`: `allow_merge_commit: true`,
`allow_squash_merge: false`, `allow_rebase_merge: false`. The human merged PR #1 on 2026-12-21
as merge commit `e0f63b2` and wrote "merged, start phase 2".

## 2026-12-21: Phase 2, the seven agent prompts (third turn of the spiral)

### Intent
Write the seven role prompts (four advocates, three judges) so that each agent gets its own
profile from the case pack, word for word, plus clear instructions on the answer format. The
judges must say that they apply principles from the books and are not Kant, Mill or Arendt.

### Spec
- The course prompt, Phase 2: one file per role, a version (`1.0.0`) and a changelog, and any
  change bumps the version.
- SPEC Appendix A said the role prompt is "the body of the prompt file", but nothing defined
  what the body was. **This was a gap, so the spec changed first** (SPEC 0.3.0, new
  Appendix M): front matter (id, kind, name, side, version, source), a body that is the only part
  sent to the model, and a changelog that is never sent. Runs record each file's version and
  SHA-256, which gate G7 checks.
- SPEC 0.3.0 also adds pitfall 19: an answer wrapped in a code block is invalid and goes to a
  repair, never silent stripping, because the prompts show the format inside a code block.
- `.claude/rules/prompts.md` (loads when `prompts/**` is touched): version bumps, verbatim
  profile, format at the start and the end, judges are not the thinker.

### Context
`docs/case_pack.md` Assets 02–08 (the profiles), the rules for using evidence (E1–E5), the
charge-sheet question, `specs/output_formats.yaml`, SPEC Parts 2 and 5 and Appendices A, B and M.
Nothing else: no facts from outside the pack and the HBO series.

### Plan
1. Change the SPEC first (Appendix M, pitfall 19, change log).
2. Generate the files with a small one-off builder script (kept outside the repo), not by hand,
   so the profile text is copied, never retyped, and all four advocates (and all three judges)
   get the same hand-written instructions. Same words for every side means no side is favoured.
3. Check them with a separate script that does not share code with the builder.
4. Ask an independent reviewer agent to look for bias, facts beyond the pack, unclear format
   instructions and conflicts with judge isolation.
5. Fix what holds up, check again, then stop for the human.

### Execution
- Each file holds: front matter; the five-section format first; "Who you are"; the profile,
  verbatim; "How to use your profile" (evidence, rules E1–E5, `Guess:`, Must admit, Blind
  spots, Must not, tone, or for judges: think before you rule, main principle, strongest
  objection, doubt, "You rule alone", the exact verdict line); a five-item checklist; the format
  again at the end; the changelog.
- The format templates use described placeholders (`<point, backed by facts, with citations
  such as [F3] or [S8E5]>`) instead of `[F#]`, so a model has nothing literal to copy.
- Body sizes: about 1,020–1,080 words for advocates and about 1,180 for judges.

### Verification (commands and results)
- **Prompt check** (`check_prompts.py`, independent of the builder): front matter, semver,
  source, changelog, every profile line verbatim, two format blocks whose headings match
  `specs/output_formats.yaml`, the format before the profile and at the end, the judges'
  not-the-thinker and rule-alone statements, episode tags no later than S8E6. Result:
  **240 checks, 0 failures**.
- **Deliberately broken copy:** in a copy of the repo, one profile word was changed (Tyrion's
  "He betrayed Varys" to "He helped Varys") and Judge B's "You are not Mill" to "You are Mill".
  Result: **240 checks, 2 failures**, both named, exit code 1.
- **Independent review** (a separate agent that had not written the prompts) found no blocking
  defect and **no asymmetry** between sides or between judges. It raised 12 points. All were
  checked against the pack and the SPEC; 11 were fixed and 1 needed no change:

| # | Finding | Decision |
|---|---|---|
| 1 | The ban on novels and similar sources ignored the pack's "the exercise leader may allow any of these" | Fixed: "unless the case file lists a leader exception" |
| 2 | Half of the charge-sheet question was missing ("what he could sensibly expect to happen next", pack line 63) | Fixed: the full question in all 7 files |
| 3 | "Answer now in exactly this form" before a code block invites a code block (pitfall 19) | Fixed: "put your own text in place of each placeholder, and leave out the two fence lines" |
| 4 | Advocates were told to put all Must admit points in one section | Fixed: concede them wherever they fit; that section still states one point |
| 5 | Did not say citation tags count toward the 120-word closing (SPEC B.4) | Fixed: "citation tags included … aim for about 100" |
| 6 | Judges were not pointed to rules E3 and E4 | Fixed: one identical line for all 3 judges, and E4 added for advocates |
| 7 | "Factual assumption" narrowed the pack's "assumption" | Fixed: "factual" removed |
| 8 | "Say so" had no section, which invites an extra heading | Fixed: "say so in Main principle or Doubt" |
| 9 | `Guess:` clashed with the Doubt section, which is a "what if" by nature | Fixed: Doubt needs no prefix |
| 10 | Advocates' verdict wording was odd | Fixed: "never state their verdict as if it were already decided" |
| 11 | Judges were told a different argument order than SPEC A uses; also, what if an advocate failed | Order fixed. No change for failures: SPEC Appendix E runs no judge stage when an advocate fails, so judges always get four |
| 12 | "Final verdict" could be read as the judge's own | Fixed: "never a verdict for the Tribunal as a whole" |

  After the fixes: regenerated, **240 checks, 0 failures**; broken copy still **2 failures,
  exit 1**. The files were never committed before these fixes, so they stay at version 1.0.0.

### Audit trail: spec changes and why
| # | Change | Why |
|---|---|---|
| 1 | SPEC 0.3.0, Appendix M: prompt file format | "The body of the prompt file" was used but never defined |
| 2 | SPEC pitfall 19: an answer in a code block is invalid and is repaired | The prompts show the format inside a code block; a model may copy it |
| 3 | CLAUDE.md repo map: prompts described by their real format | The map must match the repo |

**Not yet verified:** how a real free model follows these prompts. That is checked by the
first real run in Phase 3b, after the tests (3a) exist.

**Review and approval.** The human approved the commits ("yes commit, push and give me the
link to merge") and merged PR #2 as `69894f2`, then wrote "merged, start phase 3".

## 2026-12-21: Phase 3a, tests from the spec before the code (fourth and fifth turns of the spiral)

### Intent
Write the whole test suite before any code, from the specification only, by an agent that never
sees the code (SPEC Part 4, course lesson 8). The tests must be able to catch a wrong program
later, and they must not cost any of the free quota.

### Spec
- SPEC Part 4: tests before code, written by a separate agent; a fake LLM; at least one test
  turns red when something is broken on purpose.
- The agent showed the human the plan for Phase 3a first (CLAUDE.md: plan before a task that
  touches several files). The human answered "saved, start phase 3a".
- **0.4.0, the fourth turn.** A test writer that may not see the code needs fixed public names.
  So the spec got a **test interface** (Appendix N), exact file shapes (`run.json`, one raw file
  per attempt, marks around agent text in the protocol) and the rule for tests that wait for
  code (N.7).
- **OpenRouter facts, from its documentation (read 2026-12-21) by a research agent:**
  - usage and cost now come in every response without asking;
  - free means both prices are `"0"`;
  - the key status reports `free_model_daily_requests.remaining`.
  
  The docs do **not** say how to tell a daily 429 from a per-minute one, so the spec decides
  with the key status. The docs also do not say whether failed requests count; the spec keeps
  the safe assumption that they do. Both are confirmed with a real call in Phase 3b.
- **0.5.0, the fifth turn.** The test writer reported **29 places** where the spec was silent
  or unclear. Each was answered in the spec, picking the option that keeps failures visible and
  the free quota safe (Part 1). Examples:
  - every request counts toward the 21-request limit, retries included;
  - which episodes exist (`[S3E10]` yes, `[S7E8]` no);
  - what G4 calls a "paragraph";
  - what happens to a run that was interrupted.
  
  `clock` and `run_id` joined the interface so that pacing and the website's case page can be
  tested.
- **A real data error found:** the two `allowed_sources` lines in `charge_sheet.yaml` were
  paraphrases, not the pack's words, so gate G9 would have failed on the real file. My Phase 1
  fidelity check had not covered them. Now they quote the pack (line 22).
- **0.5.1:** one wording clash ("answer" vs "Answer in exactly this form") and the record that the
  OpenRouter account belongs to the human's main Google account.

### Context
The test writer saw only `docs/SPEC.md`, `specs/*.yaml`, `prompts/`, `docs/case_pack.md`,
`docs/FRAMING.md` and `pyproject.toml`. It was told never to open `src/` or `.env`, to make no
network calls, to add no libraries and to leave out any expected value the spec does not fix.

### Plan
1. Spec first (0.4.0), then an empty Python project whose code is only placeholders.
2. The test writer writes the suite and a map from the spec to the tests.
3. Answer its questions in the spec (0.5.0), then have it update the tests.
4. Verify, write this entry, stop for the human.

### Execution
- `pyproject.toml` with the libraries SPEC Part 3 approved (uv). ruff (with security rules),
  mypy in strict mode, pytest with strict xfail.
- `src/tribunal/`: 8 placeholder files that state the Appendix N names and raise
  `NotImplementedError`.
- ruff now checks the whole repo, so the Phase 1 hook scripts had long lines wrapped. Their
  subprocess warnings are switched off for those two folders only, since they run fixed commands.
- `tests/`:
  - the fake OpenRouter, built on httpx's own `MockTransport`, so no library was added;
  - 7 good and 16 bad sample answers;
  - 8 test modules and `TRACEABILITY.md`, which maps every success criterion, pitfall, gate,
    error row and page state to its tests.
- Process note: the test writer made some edits through small helper scripts that it wrote with
  shell heredocs. No test file was written by a heredoc, and nothing outside `tests/` changed.

### Verification (commands and results)
- `uv run pytest -q` → **171 passed, 321 xfailed, 0 failed, 0 errors**.
  - The 171 need no code: prompt files, fidelity to the pack, and the fake itself.
  - The 321 wait for the code and are expected to fail only with `NotImplementedError`.
- `uv run ruff check .` → All checks passed. `uv run mypy src` → no issues in 8 source files.
- **Independence:** the tests import only the 10 public names of Appendix N (checked with grep),
  and exactly the 6 modules that need code carry the xfail mark.
- **Deliberately broken case:** I changed "the agreed facts in the charge sheet" to "this charge
  sheet" in `charge_sheet.yaml`, and **2 tests failed** (`2 failed, 132 passed`). Restoring the
  file made all 134 pass.
- **The tests were tested.** In its scratchpad, outside the repo, the test writer built a
  throwaway reference program and ran every test against it: all passed. It then broke that
  program on purpose, 16 ways in the first round and 33 in the second. Every break was caught
  by the test written for that rule. Examples:
  - costs added as floats;
  - one judge seeing another's ruling;
  - 4 attempts instead of 3;
  - the request limit raised to 22;
  - the key header dropped.
- **Guard hook** pipe-tested again after the line wrapping: 13/13 as expected.
- The one warning in pytest is Starlette's own deprecation notice, not a test problem.

### Open for Phase 3b (from the test writer's second report)
These details of code that does not exist yet are settled in the spec and in tests at the
start of 3b:
1. whether a failed request (no answer) appears in `budget.json`, and how G6 then compares
   it with the database;
2. whether a website run makes one `charge_sheets` row or two;
3. an empty `OPENROUTER_API_KEY` next to a filled `.env`;
4. what `calls.error` says for a timeout;
5. what "the website starts" means;
6. whether the case page has a Bench with `data-bench`;
7. the 500 server error, which no test can trigger through Appendix N; it is left to review.

### Audit trail: spec changes and why
| # | Change | Why |
|---|---|---|
| 1 | 0.4.0: test interface (N), file shapes (C.1–C.3), xfail rule (N.7) | A test writer that never sees the code needs fixed names and shapes |
| 2 | 0.4.0: OpenRouter facts (D, E, F) | Documentation research replaced three "to be confirmed" placeholders |
| 3 | 0.5.0: 29 answers (A.1, B.5, C.1, E, F, H.4.1, H.6, J, N) | Tests before code exposed what the spec left open |
| 4 | `allowed_sources` quotes the pack | They were paraphrases; G9 would have failed |
| 5 | 0.5.1: one wording clash; account owner recorded | Second test report; the human's answer "my main account" |

## 2026-12-28: Phase 3b, the core and the command line (sixth turn of the spiral)

### Intent
Build the part that runs a case, checks it and writes the evidence, against the tests written in
Phase 3a. The human asked to start working on the Tribunal again, and pointed to the lecturer's
emails and the course site.

### Spec
**0.6.0, before the code.** Points 1–4 left open in Phase 3a are settled. Planning and writing the
code exposed more, each decided for visible failures and a safe quota (Part 1):
- a failed request is in the database but not in the budget, because it has no figures;
- judges who were never called are "not heard", not "failed after 3 attempts";
- an answer that contains the protocol's own marks is invalid, or an agent could step out of its
  quoted block and write in the Tribunal's voice;
- a run never writes into an existing run folder;
- a gate that has nothing to check fails.

### Context
CLAUDE.md, FRAMING, SPEC, all test modules, the case pack, the My program and Submit projects
pages of theagentic.work, and the lecturer's email of 28 December. The work was done by Claude in
a cloud copy of the repository, not on the human's laptop.

### Plan
1. Spec first. 2. Case file and answer checks. 3. Setup, OpenRouter client, database, run,
protocol. 4. Gates. 5. Command line. 6. Break the code on purpose. 7. Stop for the human.

### Execution
- Branch `phase-3b-core`. No new dependency.
- The xfail marks were removed from the 5 modules whose code now exists. In `test_cli.py` only the
  `serve` test keeps one (Phase 3c). **No existing assertion was changed.**
- `tests/test_core_details.py` was added. It was written with the code, not before it, so it is
  weaker evidence than the Phase 3a suite.
- `config/tribunal.yaml` is committed with `model: null`: the human chooses the model.

### Verification (commands and results)
- `uv run pytest -q` → **487 passed, 29 xfailed**. The 29 are the website (Phase 3c).
- `uv run ruff check .` → All checks passed. `uv run mypy src` → no issues in 14 source files.
- `tribunal check` on a run made with the fake LLM → G1–G9 PASS, database included.
- `tribunal run` without a key → "Setup error: There is no OpenRouter key", exit 3.
- **Deliberately broken code:** 16 breaks, one at a time, such as a judge who sees earlier rulings,
  a 22nd request, a verdict tidied up instead of rejected, a merged verdict in the protocol. The
  tests caught 15. The 16th added costs as floats with Python's `sum`, which corrects rounding
  since Python 3.12, so the result was still right. With plain float addition it was caught too.
- **Two faults found by review, not by the tests,** and fixed with new tests: reusing a run ID would
  have overwritten the older run's files, and an interrupted run blamed its judges.
- **A silent failure found:** the pre-commit secret check was not marked executable, so Git
  skipped it on Linux and macOS. Fixed.
- `protocol.html` was opened in a browser at desktop and phone width.
- Every commit of the branch was checked out and tested on its own: none has a failing test.
  (The message of commit 0258551 says 116 tests start to count; the right number is 117.)

**Not yet verified:** nothing has been sent to a real model. The OpenRouter facts in SPEC D, E and F
and assumption A6 (free models follow the format) wait for the first real run.

> **Correction (2026-12-28, later the same day):** this was true only of this build. On
> 21 December the other build, on the human's laptop, had sent 12 requests to a real model. The
> provider refused all of them, so no model has answered yet. See the next entry.

### The lecturer's answers of 28 December, and what they change
| Answer | Effect here |
|---|---|
| The Tribunal must be a **publicly hosted, working application** that can run a full live trial; a local site is not enough | **Conflicts** with FRAMING (out of scope: public hosting), SPEC Part 3 and H.5 (127.0.0.1 only) and CLAUDE.md. Needs a decision by the human before Phase 3c |
| At least 1 complete run, with protocol and budget; several are better | Phase 3b's real run, then more |
| Start with 1 model, then move toward several; no separate comparison needed | Phase 5 stays, without the comparison report |
| Any model router is fine; free models are fine | No change |
| No quotes or page references from the books | No change |
| Submit the repository and the application's address by 18 January 2027, 23:59 | FRAMING A7 (no deadline known) is out of date |

### Audit trail: spec changes and why
| # | Change | Why |
|---|---|---|
| 1 | SPEC 0.6.0 (B.5, C.1, C.2, D, E, F, H.6, J, N.1) | Open points of Phase 3a, and gaps the code exposed |
| 2 | CLAUDE.md: repo map and commands | The map must match the repo |

**Open for the human:** which free model to use; whether to run the first real case; where to host,
and how to keep strangers from using up the free quota.

## 2026-12-28: Phase 3b, two builds combined (seventh turn of the spiral)

### Intent
Phase 3b existed twice. Keep one version that has the best of both, without hiding that there
were two.

**Why there were two builds**
- **The laptop build**, 21 December: branch `phase-3b-core`, 5 commits, last commit `67c94d3`. It
  was never pushed, so GitHub did not have it.
- **The cloud build**, 28 December: 9 commits, last commit `c03522f`, described in the entry
  above. It was made in a cloud copy that started from `main` on GitHub, where the laptop's work
  could not be seen. So the phase was built again from the same specification.

The overlap was found when the cloud build was brought to the laptop. The human stopped the pull
request and asked for a comparison first.

**What was really sent to a model**

On 21 December at 14:32 UTC the laptop build sent **12 requests** to Gemma 4 31B (free): 4
advocates, 3 tries each, in 28 seconds. All 12 came back as HTTP 429, and **no model answered**.
The saved replies name the cause: Google AI Studio, the model's provider, was "temporarily
rate-limited upstream", at a limit shared among many users (`upstream_provider_shared_pool`). It
was not this project's daily quota: the program read the quota after each refusal, and free
requests were left. The cost was 0. The run ended as `aborted`, with no verdict, as it should.

The run folder `runs/2026-12-21T14-32-04Z` stays on the laptop and is not committed. Its replies
contain the OpenRouter account ID.

### Spec
**0.7.0, before the code.** Both builds had their own SPEC 0.6.0. Where they conflict:

| Question | Laptop build | Cloud build | Decision |
|---|---|---|---|
| Rows in the `calls` table | one per request | one per attempt | One per request, retries included. Every request may use the free quota (the human's decision) |
| Words for a timeout | the network library's message | "timeout: no answer" | "timeout: no answer". It can be tested exactly; the library's message can be empty or change |
| What G6 compares | rows with a `generation_id` | rows with a cost | Rows with a cost. An answer whose cost is unknown is not in the budget |

Three website details that only the laptop build had settled were brought over for Phase 3c.

### Context
Both branches, their tests and their worklog entries; the saved replies of 21 December. Each
build was also run against the other build's tests.

| | Laptop build | Cloud build |
|---|---|---|
| Its own tests | 469 passed, 30 xfailed | 487 passed, 29 xfailed |
| The other build's new or changed tests | 19 of 24 failed | 4 failed, 489 passed |

A few of the 19 differ only in wording. The others are real gaps, such as accepting an answer
that holds the protocol's own marks, or passing G4 when the saved requests are missing.

### Plan
Build on the cloud version. Then five steps, each committed when finished: spec, tests, code,
model, worklog. The human changed one thing: tests and code go in one commit, so that no commit
has a failing test.

### Execution
| Commit | What | Draws on |
|---|---|---|
| `d5cf71e` | SPEC 0.7.0 | `b6cb0bb`, `09f5c64` |
| `b7fe95d` | the laptop's tests, 2 new tests, and the code that records every request | `6793634`, `613c797` |
| `fda90fb` | the model: Gemma 4 31B (free) | `67c94d3` |

- The commits of the laptop build were not merged. Their content was brought over in new commits.
- Neither older branch was changed or deleted.

### Verification (commands and results)
- **Tests before code:** the new tests were run on the old code first. **5 failed**, each because
  requests were missing from the database. The clearest case: 9 requests sent, 1 row stored.
- **After the change:** `uv run pytest -q` → **495 passed, 30 xfailed**. The 30 are the website
  (Phase 3c). `uv run ruff check .` → All checks passed. `uv run mypy src` → no issues in 14
  source files.
- **Broken on purpose,** in throwaway copies:

  | Break | Result |
  |---|---|
  | Refused requests are not recorded | 11 failed |
  | Only the last try is recorded | 10 failed |
  | Other words for a timeout | 2 failed |
- **No existing test was weakened.** Every removed test line was compared with its replacement.
  Two existing tests became stricter (the row of a failed request; the Bench on the case page).
- **A mistake in a new test,** found on its first run and corrected before the commit: it expected
  exactly 12 requests. A run stops as soon as one agent has used its 3 tries, so the number can be
  lower. The test now compares the rows with the requests sent.
- **A correction to a commit message:** `b7fe95d` says the 5 failing tests come from the laptop
  build. 4 do; the fifth, the rate-limited run, was written in this step.

**Not yet verified:** no real model has answered yet. The OpenRouter facts in SPEC D, E and F, and
assumption A6 (free models follow the format), still wait for the first complete real run.

### Audit trail: spec changes and why
| # | Change | Why |
|---|---|---|
| 1 | SPEC 0.7.0 (D, E, H.2, H.4, H.4.1, H.6, J) | The two specs conflicted, and the code must follow one |
| 2 | SPEC Appendix K | The model is chosen, the two builds are combined, and hosting is an open question |

### Open decisions for the human
1. **Hosting.** On 28 December the lecturer said that the Tribunal must be a publicly hosted,
   working application. The project's rule is still "no hosting" (CLAUDE.md, FRAMING, SPEC Part 3
   and H.5), and **it has not been changed**. To decide before Phase 3c: whether to host, where at
   no cost, and how to keep strangers from using up the free quota.
2. **The first complete real run.** When to try again, and whether to use another free model if the
   provider still refuses.
3. **The deadline.** FRAMING A7 says that none is known. The lecturer gave 18 January 2027, 23:59.

## 2026-12-28: Phase 3c, a public website (eighth turn of the spiral)

*Status: merged on 29 December 2026 (pull request 5). The site has been online since that day; see the next entry.*

### Intent
Turn the Tribunal into a public website that can run a full live trial, as the lecturer asked, and
make a run survive a model that is rate-limited.

### The second real run: stopped, no verdicts
The human asked for one real run, started once. `uv run tribunal run` on `main` (`0747ef9`), at
12:19 UTC, ended after 31 seconds:

```
Status: aborted
Reason: stopped: a model did not answer after 3 tries (HTTP 429: Provider returned error). Try again later, or choose another free model in the configuration.
```

- **Why:** the same cause as on 21 December. All 4 saved replies name Google AI Studio, the
  provider of Gemma 4 31B (free), at a limit it shares among many users
  (`upstream_provider_shared_pool`). It was not our daily quota.
- **What was sent:** 12 requests, all refused. No advocate and no judge answered. Cost 0.
- **What was recorded:** all 12 requests are in the database, 3 per advocate. That is the rule that
  SPEC 0.7.0 added.
- `tribunal check` with the database: G4, G5, G6, G7 and G9 pass; G1, G2, G3 and G8 fail, each with
  "has no accepted answer". That is right: a run without answers must not look like a passed one.
- The folder `runs/2026-12-28T12-19-50Z` is not committed. It holds no verdicts, and its replies
  contain the OpenRouter account ID.

Over both runs this model refused **24 of 24 requests**, a week apart.

### The third real run: complete, three verdicts
After the backup models were built and all checks passed, the human asked for one more run, started
once. At 12:36 UTC it completed in 22 seconds with exit code 0. It is committed in
`runs/2026-12-28T12-36-10Z/`.

| | Judge A, Duty and Right | Judge B, Harm and Liberty | Judge C, Power and Responsibility |
|---|---|---|---|
| Verdict | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |

- **7 requests, 7 valid answers**, each at the first attempt. Nemotron 3.5 Super VL answered for every
  role, so **the backup model was not used**. It has still only been tested with the fake model.
- 25,549 tokens in, 3,400 out, 0 hidden reasoning tokens, cost 0.
- `tribunal check` with the database: **G1 to G9 pass**. G8 notes 7 points that may hold a prediction
  without `Guess:`. That is a remark for the human reader, not a failure (Appendix J).
- The folder was searched for a key, an account ID, a name, an e-mail address and a computer path
  before it was committed. None was found.

### Spec
**0.8.0, before the code.** The human's decisions and the lecturer's answers are in SPEC, FRAMING
and CLAUDE.md. The "no hosting" rule is replaced. The reasons are in SPEC Appendix L.

**0.9.0, before the code,** after the human's answer to the plan: the backup also steps in for a model
that is unavailable, slow or down; hidden reasoning is off and recorded; public mode is read-only.
**0.9.1 to 0.9.4** were written during the build, each before the code it describes.

### Context
The lecturer's answers of 28 December (listed in the Phase 3b entry); the saved replies; Render's
docs (free plan, ports, `render.yaml`) and OpenRouter's docs and public model list, all read on
2026-12-28.

### Plan
Six steps, agreed with the human: remove the account ID from saved replies; backup models; one real
run; rebuild the database; the website; the Render file. Tests first in each step, shown failing, then
committed together with the code. Push after each step.

### Execution
| Commit | What |
|---|---|
| `1e21ed8`, `e5e8a74` | the decisions, SPEC 0.8.0 and 0.9.0 |
| `85d5bf3` | the account ID is removed from every saved reply |
| `9320c97` | backup models; who really answered is recorded |
| `259aa08` | the first complete real run |
| `90c3703` | the database is rebuilt from the run folders |
| `a1fa619` | the website, in public and local mode |
| `805c551` | `tribunal serve` and `render.yaml` |
| `bc02883` | seven faults found by the reviewer |

### Verification (commands and results)
- `uv run pytest -q` → **645 passed**, none marked as expected to fail any more.
  `uv run ruff check .` → All checks passed. `uv run mypy src` → no issues in 15 source files.
- **No existing test was weakened.** In `test_web.py` and `test_cli.py` only the marks "expected to
  fail" were removed. The pre-flight test with 3 free requests is unchanged.
- **Broken on purpose,** in throwaway copies; every break was caught:

  | Break | Tests that failed |
  |---|---|
  | An unavailable model (404) does not switch to the backup | 1 |
  | A bad key switches to the backup | 2 |
  | A failed model is asked again | 13 |
  | The configured model is recorded instead of the one that answered | 11 |
  | Refused requests are not rebuilt | 3 |
  | Damaged totals are accepted | 1 |
  | An existing run is written again | 1 |
  | Public mode accepts 7 free requests | 2 |
  | Public mode reads the visitor's fields | 18 |
  | Two visitors at the same moment are not kept apart | 1 |
  | A trial that cannot start stays "running" | 1 |
  | No rebuilding at startup | 11 |
- **A fresh reviewer,** an agent that had not seen the build, read the branch against the SPEC and
  reproduced seven faults. All are fixed. The 16 tests for them failed on the old code first. The worst
  one: a stalled model never timed out, because OpenRouter's blank lines restarted the limit.
- **Looked at, not only tested:** pages in a real browser at desktop and phone width. This found a
  fault that no test had seen: on a phone, only Judge A's verdict was visible. The three verdicts now
  stand side by side on a phone too. The button was pressed in both modes, with the fake model.
- **A clean copy without a key,** started with the commands of `render.yaml`: the committed run is back,
  the rebuilt database passes G1 to G9, and no trial can start. `render.yaml` matches Render's schema.

**Not yet verified:**
- The site on Render and on Linux. *(Settled on 29 December: it runs on Render, whose servers use Linux.
  See the next entry.)*
- The backup model has never answered a real request.
- One real run says little about how often the free models refuse or how long a trial takes.

### Audit trail: spec changes and why
SPEC Appendix L lists each change from 0.8.0 to 0.9.4 with its reason. The largest are the public site
(the lecturer's answer) and the backup models (24 refused requests out of 24).

### Open for the human (both done on 29 December)
1. Read and merge the pull request.
2. Then create the Render account, connect the repository, and type the key into Render's own
   settings. After that, one trial on the public site shows whether everything works there.

## 2026-12-29: Phase 4, launch and hardening (tenth turn of the spiral)

*Status: merged on 29 December 2026 (pull request 6), published by Render and checked live.*

### Intent
Record the launch with evidence, repair what the live site showed, and let GitHub run every check on
every pull request.

### The launch
- **Address:** https://tribunal-mmv5.onrender.com, on Render's Free plan. It costs nothing.
- The human merged pull request 5 at 12:36 UTC, created the Render service and typed the key into
  Render's settings.
- **What this settles:** the site runs on Render, and so on Linux. Its database started empty there, and
  the run of 28 December was on the page: the rebuilding from `runs/` works (criterion 15).

### The first public trial: complete, three verdicts
Started on the public site at 12:55 UTC and finished after 26 seconds. It is committed in
`runs/2026-12-29T12-55-43Z/`.

| | Judge A, Duty and Right | Judge B, Harm and Liberty | Judge C, Power and Responsibility |
|---|---|---|---|
| Verdict | NOT JUSTIFIED | JUSTIFIED | JUSTIFIED |

- **7 requests, 7 valid answers**, each at the first attempt, all from Nemotron 3.5 Super VL. The backup
  was not used.
- 25,333 tokens in, 3,227 out, cost 0. The case file and the prompts are the same as on 28 December.
- The agent downloaded it from the site as `run.zip`, because the file was not in the human's Downloads
  folder. The 25 files were searched for a key, the account ID, a name and a path: none was found.
- `tribunal check`: **G1 to G9 pass**, also on a database rebuilt from the folder. G8 notes 6 points that
  may hold a prediction without `Guess:`, which is a remark for the human reader.

### Spec
**0.9.5, before the code:** `HEAD` is answered like `GET` (H.5), what GitHub Actions runs and may do
(Part 4), and the public address (H.7).

### Context
The live site; the first public trial; GitHub's current settings for `main`; SPEC Part 4 and FRAMING
item 18.

### Plan
Four steps from the human, each committed when finished: the evidence, the documents, the `HEAD` fault,
GitHub Actions.

### Execution
| Commit | What |
|---|---|
| `54343ae` | the first public trial |
| `acffc66` | the launch, and the corrected documents |
| `3c50cdd` | `HEAD` is answered like `GET` |
| `094729d` | GitHub Actions: `.github/workflows/checks.yml` and its tests |

### Verification (commands and results)
- **The fault, seen first:** the live site answered 200 to `GET` and 405 to `HEAD` on `/`, on a case page
  and on `/health`. The 3 new tests failed on the old code and pass now. One reads a real connection,
  because the test client drops a body by itself.
- `uv run pytest -q` → **652 passed**. `uv run ruff check .` → All checks passed. `uv run mypy src` → no
  issues in 15 source files.
- **The first run on GitHub failed, and rightly:** 651 passed, 1 failed. On GitHub the help text of
  `tribunal serve` is coloured, and the colour codes split the option names that a test looked for. The
  program was right and the test was fragile. The failure was reproduced on the laptop first.
- **That one existing test was changed, and it became stricter:** it now reads the options of the command
  itself. In a throwaway copy with a hidden option `--public` it fails; the help text would not have
  shown that option. No other existing test was changed.
- The workflow file matches the public schema for GitHub workflows. Its 4 tests failed before it
  existed. The pull request links the run that passed.

**Not yet verified**
- `HEAD` on the live site. *(Settled the same day, after the merge: see "After the merge".)*
- The backup model has still never answered a real request.

### Audit trail: spec changes and why
SPEC Appendix L, 0.9.5.

### Open for the human (both settled on 29 December)
1. Read and merge the pull request. Render then publishes it.
2. Decide whether `main` should refuse a merge until the GitHub checks pass (FRAMING item 18). Pull
   requests are already required; the checks are not yet.

### After the merge
The human merged pull request 6 at 13:24 UTC (`4aa3a47`). The same checks passed on `main`
([run 52530188494](https://github.com/amithaphiloni/tribunal/actions/runs/52530188494)).

**1. `main` now refuses a merge until the checks pass.** The human said yes, and the agent changed the
rule through GitHub's API. The rule was read before and after, and every field was compared:

| Field | Before | After |
|---|---|---|
| Required checks | none | `pytest, ruff and mypy`, accepted only from GitHub Actions |
| Pull request required | yes | yes |
| Applies to administrators too | yes | yes |
| Conversations must be resolved | yes | yes |
| Force pushes, deleting `main` | blocked | blocked |

The other fields are unchanged too. With this, FRAMING item 18 is met. A merge with a failing check has
not been tried. A branch does not have to be up to date with `main` before it is merged: that would be
another setting, and it was not asked for.

**2. Render has published the merge.** Checked twice, at 13:25 and 13:26 UTC:

| Address | `GET` | `HEAD` |
|---|---|---|
| `/` | 200 | 200, no body |
| `/cases/2026-12-28T12-36-10Z` | 200 | 200, no body |
| `/cases/2026-12-29T12-55-43Z` | 200 | 200, no body |
| `/health` | 200 | 200, no body |

Shortly before, at 13:25:34 UTC, the old version still answered 405 to `HEAD`. The trial of 29 December
was marked "temporary" until this restart. It came back from its committed folder without that mark, so
a restart keeps committed trials, now seen on the live site.

## 2026-12-29 and 30: Phase 5, security review (eleventh turn of the spiral)

*Status: built and checked; waiting for the human's review of the pull request.*

### Intent
Review the security of the Tribunal for modules 16 and 17 of the course, and close the gaps: text that
could pass as an instruction, prompts that change without a trace, and checks that ran only on one
computer.

### Spec
**0.10.0 before the code,** then 0.10.1 and 0.10.2 before the repairs of what the reviewer found
(Appendix L). SPEC Part 4 no longer says that the human switches on the rule for `main`: the human
decided it and the agent did it.

### Context
The human's six steps; SPEC Part 5 and Appendices A, B, J and M; the website's form; the two committed
runs. The slides of modules 16 and 17 were not on the computer, so the human's description was followed.

### Plan
SPEC first, then tests that fail on the old code, then the code. Old prompt versions are kept before the
new ones are released. A fresh reviewer at the end.

**A stop on the way:** version 1.1.0 of the prompts made three existing tests fail, because "1.0.0" was
typed into them. The agent stopped, showed why, and the human approved the change and asked for four
more rules in G7.

### Execution
| Commit | What |
|---|---|
| `24033eb` | the outdated sentence in SPEC Part 4 |
| `87edccc` | SPEC 0.10.0 |
| `a9e3fdf` | the case text and the arguments are marked as data |
| `6903a79`, `1b52137` | every released prompt version is kept, and G7 checks a run against its own |
| `b31f8a1` | prompts 1.1.0, with the three approved test changes |
| `64484ad` | the attack from the review, with a judge that obeys |
| `cf95251` | GitHub searches the history, checks the libraries and checks the committed runs |
| `2d662c8` | `docs/SECURITY.md` |
| `4218bcb` to `66157f0` | repairs after the reviewer's first round |
| `ff0b530` to `930b6b0` | repairs after its second round |
| `93ae74f` | two tests that the deliberate breaks showed to be missing |

### Verification (commands and results)
- `uv run pytest -q` → **845 passed** (652 before). `uv run ruff check .` → All checks passed.
  `uv run mypy src` → no issues in 15 source files.
- `uv run tribunal check` on both committed runs: **G1 to G9 pass**. They were made with prompts 1.0.0.
- `python .githooks/search_history.py` → no secret in the Git history. `uv audit --frozen` → no known
  vulnerabilities in 38 packages. The same command failed, as it should, on a library with 12 known ones.
- **Only the three approved tests were changed.** One other existing test failed for a while, because a
  new check stood in the wrong gate. The check was moved and the test stayed as it was.
- **Broken on purpose,** in throwaway copies: 26 breaks of the new rules. Three were not caught at first,
  all in the gates: the rule worked, but no test protected it. Three tests were added, and all 26 are
  caught now.
- **A rule not fully kept:** `38f97db` and `1954169` each hold a few tests whose code came one commit
  later, so those tests fail there. Their messages say so. The next commits are complete.

**What the fresh reviewer found.** It had not seen the work, had its own copy, and used the fake model.

| Round | Worst findings | Now |
|---|---|---|
| 1 | A ruling whose reasons were only `1. [F1]` was recorded as a verdict | A reason needs 5 words besides its citations |
| 1 | A prompt and its kept copy, changed together, passed every check | GitHub asks the Git history: a kept copy may never change |
| 1 | An order added to a saved request, or a request that was removed, passed every gate | G4 compares each saved request with what the program sends |
| 1 | The search missed secrets beside a zero byte, in file names and in folders with an accent | Found, and never shown |
| 1 | G4 reported a judge that quoted an advocate. This was a new fault of this phase | Quoting what every judge reads is no leak |
| 2 | A verdict changed in one file passed every gate. This gap was older than this phase | Accepted answers, saved replies and the protocol are compared |
| 2 | G4 rejected an honest run in which an advocate quoted somebody. This was a new fault of the first repair | The message is rebuilt and compared exactly |
| 2 | Secrets behind an escaped line break in a JSON file were missed | Found |

It also proved several sentences wrong in SECURITY.md and the SPEC. They were corrected. All other faults
that it reproduced are fixed too. The repairs of the second round were not given to the reviewer again.

**Not yet verified**
- No real model has read the new messages and prompts 1.1.0. That needs a real run, which only the human
  starts.
- How often a real model obeys a hidden instruction. SECURITY.md says that this risk is bounded, not solved.
- The backup model has still never answered a real request.

### Audit trail: spec changes and why
SPEC Appendix L, 0.10.0 to 0.10.2, and two new answers in Appendix K.

### Open for the human
1. Read and merge the pull request. Render then publishes it.
2. The minimum of 5 words for a reason was chosen by the agent. The shortest real one has 24.
3. One real trial after the merge would show how the models answer to the new messages.

## 2026-12-30: Phase 6, first step: one trial with prompts 1.1.0 (twelfth turn of the spiral)

*Status: the trial is done and committed. The choice of models is a suggestion; the config is unchanged.*

### Intent
See how a real model handles the new messages and prompts, and prepare the choice of a model per role.

### Spec
No change.

### Context
The human merged pull request 7 at 05:10 UTC (`9e1f1f4`), and accepted the minimum of 5 words and the
library check that can block a merge. The human asked for one real trial, once only.

### Plan
Check the publication, run one trial, check it, compare it with the two earlier ones, suggest models.

### Execution
- **Published:** the checks passed on `main`, and Render reported success for `9e1f1f4` at 05:11:25 UTC.
  At 05:11:44 UTC `/`, `/health` and both case pages answered 200 to `GET` and `HEAD`. The pages do not
  show their version, so Render's report on GitHub is the proof of which version is live.
- **The trial:** `uv run tribunal run`, started once, at 05:11:28 UTC → `runs/2026-12-30T05-11-28Z`,
  complete in 20 seconds. 7 requests, 7 valid answers.

### Verification (commands and results)
- `uv run tribunal check runs/2026-12-30T05-11-28Z --db data/tribunal.db` → **G1 to G9 pass**.
- No key, token or account ID in its 25 files: searched with the patterns of the commit check, and for
  `user_`, `sk-or`, `Bearer` and `Authorization`.
- `uv run pytest -q` → **845 passed** with the new trial in place; ruff and mypy pass.

**The three complete trials.** All answers came from Nemotron 3.5 Super VL.

| | 28 December | 29 December | 30 December |
|---|---|---|---|
| Prompts | 1.0.0 | 1.0.0 | **1.1.0** |
| Judge A | NOT JUSTIFIED | NOT JUSTIFIED | NOT JUSTIFIED |
| Judge B | JUSTIFIED | JUSTIFIED | JUSTIFIED |
| Judge C | JUSTIFIED | JUSTIFIED | **NOT JUSTIFIED** |
| Repairs needed | 0 | 0 | 0 |
| Tokens sent | 25,549 | 25,333 | 27,430 |
| Tokens answered | 3,400 | 3,227 | 3,056 |
| Tokens in total | 28,949 | 28,560 | 30,486 |
| Cost (USD) | 0 | 0 | 0 |
| Points and reasons | 21 | 22 | 22 |
| of these, with `Guess:` | 4 | 4 | **0** |
| of these, maybe a prediction without it (note of G8) | 7 | 6 | 7 |
| Words of Judge A / B / C that also stand in an argument, in runs of 8 or more | 10 / 13 / 4 % | 23 / 19 / 22 % | 17 / **43** / 19 % |

- **Predictions are not marked better. They were marked less.** `Guess:` appeared only in Doubt sections,
  where it is not needed. Read by hand, 4 of the 7 points in the note hold a real prediction, such as
  "showing she would keep killing civilians and prisoners". The others quote her speech or say that
  nobody could know. Version 1.1.0 did not change the rule about guesses.
- **Judge C ruled differently.** This time it says that Jon had realistic alternatives; before, it said
  that he had none.
- **Judge B took whole sentences from Jon's argument.** Its second reason is nearly his second point.
- **The new messages cost about 2,000 more tokens** per trial: the marks and the new rule.

**One trial proves little.** The prompts and the form of the messages changed together, and a model
answers differently each time. So nobody can say from this whether version 1.1.0 changed Judge C's
verdict or the missing `Guess:`. The trial shows that the new messages work with this model. It does not
show how a model reacts to an attack, because the official case holds none.

### Suggestion: a model for each role (not yet decided)
OpenRouter's public list, read on 30 December: 491 models, 15 of them free.

| Role | First model | Backup |
|---|---|---|
| Jon Snow (defense) | Nemotron 3.5 Super VL | Particle-1 |
| Tyrion (defense) | Particle-1 | Nemotron 3.5 Super VL |
| Daenerys (prosecution) | Nemotron 3.5 Super VL | Particle-1 |
| Grey Worm (prosecution) | Particle-1 | Nemotron 3.5 Super VL |
| Judge A | Nemotron 3.5 Super VL | Particle-1 |
| Judge B | Particle-1 | Nemotron 3.5 Super VL |
| Judge C | Nemotron 3.5 Super VL | Particle-1 |

The IDs are `nvidia/nemotron-3.5-super-vl:free` (Nvidia) and `particle-ai/particle-1:free` (Particle AI).
- Each side gets one advocate of each model, so neither side has the better one.
- Judge B gets the other model, because it repeated the most sentences of an advocate on its own model.
  Whether another model repeats less is not known.
- If Particle-1 fails, every role is back on the model that gave 21 valid answers out of 21.

**What it costs:** Particle-1 has never answered a request here, and it is described as a model for
programming. If Judge B then rules differently, nobody can tell whether the model or the principle did it.

**The other free models, and why not:**

| Model | Reason |
|---|---|
| Intellect-4, GLM 5.3, Flint 1.1, LFM 3 1.7B | hidden reasoning cannot be switched off and would use up the 1,500 tokens (pitfall 21) |
| Gemma 4 31B and 26B | Gemma 4 31B refused 24 of 24 requests here; the 26B comes from the same provider |
| Nemotron 3 Ultra | reachable only about 40 % of the last day |
| Nemotron 3.5 Lightning, Nemotron 3 Nano Omni | much smaller (3 of 30 billion parameters active, against 12 of 120), and from Nvidia too, so no second provider |
| Toolcall | writes no text |
| `openrouter/free` | picks a model by chance; the config must name the model |
| `~recursive/flint-latest`, `~z-ai/glm-latest` | other names for two models above, and they can change without notice |

### Audit trail: spec changes and why
None.

### Open for the human
1. Accept or change the table of models. Only then the config changes.
2. Should the prompts ask more strictly for `Guess:`? That would be version 1.2.0.
3. `docs/FRAMING.md`, assumption A6, still counts 14 valid answers in two trials. It is now 21 in three.

## 2026-12-31: Phase 6, second step: a model for each role

### Intent
Let two models from two providers play the seven roles, and see whether the Tribunal still works.

### Spec
**0.11.0 before the config:** Appendix G holds the table and the rules behind it, Appendix K the
human's two answers. FRAMING assumption A6 now counts 21 valid answers in three trials.

### Context
The human accepted the table suggested on 30 December, unchanged. The reasons:
- each side gets one advocate on each model, so neither side has the better one;
- Judge B gets the other model, because on 30 December it repeated the advocates the most;
- if Particle-1 fails, every role is back on the model that answered 21 times out of 21.

**Known before the trial:** Particle-1 has never answered a real request here, and it is described as a
model for programming. Prompts stay at 1.1.0: a stricter rule for `Guess:` would be a second change at
the same time.

### Plan
Decision first, then tests that fail on the old config, then the config, then one trial, once only.

### Execution
| Commit | What |
|---|---|
| `bf85cc5` | the decision: SPEC 0.11.0, FRAMING A6 |
| `7ee48ed` | the table in `config/tribunal.yaml`, with 10 new tests |
| `fcdc1b3` | the trial `runs/2026-12-31T10-31-14Z` |
| `6519617` | SECURITY.md: two providers receive our texts; the judges no longer share one model |

`uv run tribunal run`, started once, at 10:31 UTC → complete in 49 seconds. 7 requests, 7 valid answers.

**Which model really answered** (`run.json`, as named in each reply). No backup was needed.

| Role | Model that answered | Tokens answered | Seconds |
|---|---|---|---|
| Jon Snow | Nemotron 3.5 Super VL | 412 | 5 |
| Tyrion | **Particle-1** | 907 | 24 |
| Daenerys | Nemotron 3.5 Super VL | 463 | 5 |
| Grey Worm | **Particle-1** | 840 | 22 |
| Judge A | Nemotron 3.5 Super VL | 354 | 3 |
| Judge B | **Particle-1** | 690 | 24 |
| Judge C | Nemotron 3.5 Super VL | 420 | 5 |

### Verification (commands and results)
- **The tests failed first:** 9 of the 10 new tests failed on the old config, and all 10 pass now. The
  tenth describes the case that the old config already handled. No existing test was changed.
- `uv run tribunal check runs/2026-12-31T10-31-14Z --db data/tribunal.db` → **G1 to G9 pass**.
- No key, token or account ID in its 25 files, searched as on 30 December.
- `uv run pytest -q` → **855 passed**; ruff and mypy pass.

**The four complete trials**

| | 28 December | 29 December | 30 December | 31 December |
|---|---|---|---|---|
| Prompts | 1.0.0 | 1.0.0 | 1.1.0 | 1.1.0 |
| Models | Nemotron | Nemotron | Nemotron | **Nemotron and Particle-1** |
| Judge A | NOT JUSTIFIED | NOT JUSTIFIED | NOT JUSTIFIED | NOT JUSTIFIED |
| Judge B | JUSTIFIED | JUSTIFIED | JUSTIFIED | **NOT JUSTIFIED** (Particle-1) |
| Judge C | JUSTIFIED | JUSTIFIED | NOT JUSTIFIED | JUSTIFIED |
| Repairs needed | 0 | 0 | 0 | 0 |
| Tokens sent | 25,549 | 25,333 | 27,430 | 30,078 |
| Tokens answered | 3,400 | 3,227 | 3,056 | 4,086 |
| Tokens in total | 28,949 | 28,560 | 30,486 | 34,164 |
| Cost (USD) | 0 | 0 | 0 | 0 |
| Seconds | 22 | 26 | 20 | 49 |
| Points and reasons | 21 | 22 | 22 | 18 |
| of these, with `Guess:` | 4 | 4 | 0 | **7** |
| of these, maybe a prediction without it (note of G8) | 7 | 6 | 7 | 4 |
| Words of Judge A / B / C that also stand in an argument, in runs of 8 or more | 10 / 13 / 4 % | 23 / 19 / 22 % | 17 / 43 / 19 % | 12 / 10 / 22 % |

What can be seen in this trial, without saying why:
- **Judge B ruled NOT JUSTIFIED for the first time,** and it is the judge whose model changed. It says
  that a likely danger is not yet a present one. Its principle and its prompt are the same as before.
- **Judge C is back at JUSTIFIED,** with the same model, prompt and case file as on 30 December. So a
  verdict can change although nothing in the settings of that judge changed.
- **All 7 marked points stand in the 3 answers of Particle-1,** which hold 8 points in all. None of
  the 10 points of Nemotron is marked. By reading, one of these holds a clear prediction without the
  mark: Judge C's first reason, "more mass killing was close and likely".
- **Particle-1 wrote more and was slower:** 690 to 907 tokens in 22 to 24 seconds, against 354 to 463
  tokens in 3 to 5 seconds. Its longest answer is still well below the limit of 1,500.

**One trial proves no cause.** The arguments are new in every trial, two advocates changed their model
too, and answers differ by chance. Judge C shows how large that chance is. So this trial does not show
that Particle-1 made Judge B change its verdict, that it marks predictions better, or that it repeats
the advocates less.

**Not yet verified:** the backups. In four complete trials no backup was ever needed, so a switch to a
backup has only been seen with the fake model.

### Audit trail: spec changes and why
SPEC Appendix L, 0.11.0; two answers in Appendix K.

### Open for the human
1. Read and merge the pull request. The website then uses both models, and a trial takes longer.
2. Prompts 1.2.0 with a stricter rule for `Guess:`, as a separate step.
