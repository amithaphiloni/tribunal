# CLAUDE.md: Tribunal

Standing rules for any agent working in this repo. Hand-curated; keep it under 200
lines; update it in the same commit as any change to structure, commands or rules.
A file advises; the hooks in `.claude/` enforce.

## Purpose
Course project for Agentic Software Engineering (HIT). A multi-agent "tribunal"
judges case TRB-JS-001: *was Jon Snow justified in killing Daenerys Targaryen?*
The repo is graded as evidence of disciplined agent direction, not only as an app.

## Fixed rules (set by the course, never change)
- 7 agents: advocates Jon Snow and Tyrion (defense), Daenerys and Grey Worm
  (prosecution); judges A Duty and Right (Kant), B Harm and Liberty (Mill),
  C Power and Responsibility (Arendt).
- Each advocate runs separately with the same charge sheet. Each judge runs
  separately with the charge sheet, all 4 arguments and the verdict format.
- A judge NEVER sees another judge's ruling. The 3 verdicts are NEVER merged,
  averaged or summarized into one answer.
- A verdict is exactly `JUSTIFIED` or `NOT JUSTIFIED`.
- Each run writes a protocol (3 reasoned verdicts side by side) and a budget
  (tokens and cost per agent and in total, from OpenRouter, never estimated).
- Models are reached through OpenRouter; model IDs live in config, never in code.
- Judges apply principles from the books; they never claim to be the thinker.
- Facts: the pack's agreed facts and the HBO series only.

## Project decisions (by the human)
- **The project must cost nothing.** Free OpenRouter models only; the cost cap is 0.00.
  The free quota is about 50 requests a day, and a run uses 7–21. Never start a real
  run without the human asking for one.
- Two front doors on one core: a CLI and a **public website** (FastAPI, SQLite) on Render's
  free plan, live at https://tribunal-mmv5.onrender.com. It binds to 127.0.0.1 locally, and to
  Render's address only when hosted.
- **Public mode** (only on Render): anyone can start the official case, without an account
  or code; the charge sheet is read-only. One trial at a time, and only with at least 21
  free requests left today; otherwise say why and show past cases.
- **Local mode** keeps the form that edits the case, and the limit of 7 free requests.
- Render erases local files on restart: the database is rebuilt at startup from the runs
  committed in `runs/`. Visitors are told that new trials are temporary and downloadable.
- Each role can have a backup model from another provider, for when the first is
  rate-limited, unavailable, slow or down; never for a bad key or a used-up daily quota.
  Always record the model that really answered.
- The key and the OpenRouter account ID never reach a page, a log or a file.
- **Deadline: 18 January 2027, 23:59**: the repository and the public address, with at
  least one complete run (protocol and budget) committed.

## Sources of truth
- `docs/Tribunal_Jon_Snow_Case_Asset_Pack.docx`: the official pack. Never edit.
- `docs/case_pack.md`: its pandoc conversion (lists renumbered only). Never edit.
- `specs/charge_sheet.yaml`, `specs/output_formats.yaml`: the pack in machine-readable form, verbatim.
- `docs/SPEC.md`: the design (five parts plus appendices). It is the primary work product.
- `docs/SECURITY.md`: what is protected, from whom, each defence with its test, the remaining risk.
  A change to an entry point or a defence updates it in the same commit.
- `docs/FRAMING.md`: purpose, stakeholders, definition of done, out of scope, assumptions.

## Repo map
```
CLAUDE.md                 this file
.claude/settings.json     hooks: guard.py (PreToolUse), stop_checks.py (Stop)
.claude/rules/prompts.md  loads when prompts/** is touched: version bumps
.githooks/                pre-commit secret check (enable: git config core.hooksPath .githooks);
                          search_history.py: the same search in the whole Git history;
                          check_released.py: no kept prompt version ever changes
.github/                  PR template = Merge-Readiness Pack; workflows/checks.yml: CI, fake LLM, no secrets;
                          tests, history search, `uv audit`, gates on every committed run
docs/                     pack, case_pack.md, FRAMING.md, SPEC.md, SECURITY.md, WORKLOG.md, screenshots/
specs/                    charge_sheet.yaml, output_formats.yaml
config/tribunal.yaml      model per role, params, cost cap; the only place for model IDs
prompts/                  advocates/*.md, judges/*.md: front matter, body, changelog (SPEC App. M)
  released/<role>/        every released version, byte for byte; never changed (gate G7)
render.yaml               how Render hosts the public site; the key is never in it
pyproject.toml  uv.lock   Python project (uv): libraries, ruff, mypy, pytest settings
src/tribunal/             the code; public names = SPEC App. N
  web.py templates/       the website: pages, limits, downloads, public and local mode
  setup.py                reads and checks config, prompts, charge sheet, before anything is sent
  openrouter.py           the only network code: limits, retries, quota, cost
  core.py                 one run: 4 advocates, 3 judges, repairs, files, database
  database.py history.py  the SQLite index; rebuilding it from the run folders at startup
  protocol.py gates.py    the protocol (plain code, no model); G1-G9 on a finished run
tests/                    from the SPEC, fake LLM (tests/fakes.py); TRACEABILITY.md maps spec → tests
runs/<run_id>/            protocol.md/.html, budget.json, run.json, raw/ (chosen runs committed)
data/tribunal.db          local SQLite, git-ignored
```

## Commands
- `uv run tribunal run`: one full case → `runs/<run_id>/` (uses the free quota)
- `uv run tribunal serve`: the website at http://127.0.0.1:8000 (public mode only on Render)
- `uv run tribunal check runs/<run_id>`: gates G1–G9
- `uv run pytest -q`: tests with a fake LLM, no key or network
- `uv run ruff check .` and `uv run mypy src`: lint and types
Run tests, ruff and mypy after every change; the Stop hook runs them too.

## How work is approached
- Work in phases. Stop after each phase for human review: summarize, list open
  questions, propose commit messages.
- For a task that touches several files, state the plan first (or use plan mode) and
  let the human check the direction before editing.
- Spec first: if the spec is wrong or incomplete, say so, change docs/SPEC.md, log why
  in docs/WORKLOG.md, then change the code. Never let code silently diverge.
- Tests come from the spec, before the code. Never copy expected values from the code's
  output; never weaken a failing test without stating why in the PR.
- A test module for code not yet built carries `xfail(strict=True, raises=NotImplementedError)`
  (SPEC N.7). Remove the mark when that code is built; never add it to hide a failure.
- Ask instead of guessing on anything the pack or the human has not decided, and add the
  question and its answer to SPEC Appendix K.
- After 2 failed attempts at the same fix, stop and report; do not loop.

## What good work looks like
- Every claim of "done" comes with evidence: the command run and its output.
- Small, honest diffs; no unrequested libraries, files or features.
- Failures look like failures: never a default verdict, a blank, or an invented number.
- Documents are readable by a non-programmer: plain words, short sentences.
- Each WORKLOG entry follows the 7 parts of a workflow: intent, spec, context, plan,
  execution, verification, audit trail.

## Git and commits
- Branch per phase: `phase-<n>-<topic>`. Never commit to `main` directly.
- One commit per logical change. The subject says what changed; the body says **why**.
- Commit before any non-trivial task (several files, a new dependency, or changing
  something that works) and after a task the human has checked.
- Never squash, rebase, amend, force-push, or skip hooks. Never backdate.
- The PR description fills every part of `.github/pull_request_template.md` with evidence.
- **Only the human merges**, with a merge commit, when CI is green. Agents never run `gh pr merge`.
- Never commit secrets: keys live only in the local `.env` and in Render's settings, where
  the human types them. Agents never read `.env`.

## When to stop and ask the human
- Before any real model run (it uses the free quota), any build, release or publishing.
- Before adding a dependency not in SPEC Part 3, or changing a fixed rule.
- Before anything that costs money (the answer is no: the project is free).
- When a check fails twice for the same reason, or the spec and the pack disagree.
- Never ask for passwords, keys or tokens; the human puts the key in `.env` themselves.
