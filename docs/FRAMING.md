# Framing: Tribunal (case TRB-JS-001)

Written in pencil: each part is revised as the work teaches us more, and every
revision is logged in docs/WORKLOG.md. Structure follows course lesson 3 (module 6):
problem statement, stakeholder list, definition of done, out-of-scope list, plus the
purpose, user model, constraints and assumptions behind them.

## What it is for
To let someone put one hard moral question to several independent, reasoned
judgments and see exactly where and why they disagree. The disagreement is the
product, so a single answer would defeat the purpose. *Should it exist?* Yes, as a
course exercise: its real value is as evidence of disciplined agent-directed engineering.

## Problem statement
A person who asks an AI whether Jon Snow was justified in killing Daenerys gets one
confident, blended answer. That answer hides that serious moral frameworks disagree.
It gives no way to see which facts, which instructions or which model produced it,
or what it cost. And no one can tell whether a system that claims to compare
viewpoints really keeps them independent, or quietly lets one shape another.

*Test (lesson 3):* this admits several solutions: a panel discussion, a written
comparison, a single prompt that asks for three views, or a multi-agent system. The
course fixes the last one; the problem statement does not.

## User model (who it is for)
A course participant (student, lecturer or grader), or any visitor, in their own browser. They want to
submit the case, wait a minute, read three verdicts side by side with their reasons,
and check the evidence trail behind them. They are comfortable with a browser, not
necessarily with code. The site is open to everyone, but it runs one trial at a time and is not
built for many users at once. It is not built for lawyers. *Stated so it can be wrong:* if many
strangers use up the daily free quota, a grader may find no new trial possible that day, so
complete past cases must always be there to read.

## Stakeholders
| Who | Stake | Where it shows up |
|---|---|---|
| The student (repo owner) | Runs it, reviews every phase, merges, is graded on it | Review stops, merge rights, WORKLOG |
| Visitors of the public site | Read past cases and start the official case | One trial at a time, honest states, a read-only charge sheet |
| Render | Hosts the site on its free plan; erases local files on every restart | SPEC H.7, rebuilding from committed runs |
| The lecturer and graders | Judge the discipline: context files, commits, spec spiral, gates, merge readiness | CLAUDE.md, WORKLOG, SPEC change log, CI, PR descriptions |
| The coding agent (Claude Code) | Builds under the rules; must be stoppable and auditable | CLAUDE.md, hooks in `.claude/`, PR template |
| OpenRouter | Provides the free models; sets the quota (about 50 requests a day) and the data policy for free models | SPEC Part 5 (pitfalls), Appendix F |
| Free-model providers | May log the prompts sent to free models | Only fictional case text is ever sent from the public site: visitors cannot type anything |
| Readers of the public repo | See everything committed | No secrets (pre-commit check), no personal data in runs |

## Constraints
- **Fixed by the course:** 7 agents, the isolation and no-merge rules, the output
  formats, OpenRouter, a protocol and a budget per run (see CLAUDE.md).
- **Money: zero.** Free OpenRouter models only. The free quota is about 50 requests a
  day, and one run uses 7 to 21 requests. Hosting is free too: Render's free plan, with no
  payment method.
- **Deadline:** the repository and the address of the application are submitted by
  **18 January 2027, 23:59**.
- **From the lecturer's answers of 28 December 2026:**
  - the Tribunal is a publicly hosted, working application that can run a full live trial; a local
    site is not enough;
  - at least 1 complete run, with its protocol and budget; several are better;
  - start with 1 model, then move toward several; no separate comparison is needed;
  - any model router and free models are fine;
  - no quotes or page references from the books are needed.
- **People and machine:** one person, a Windows laptop, working alongside the course.
  The owner reviews in plain language, so documents must be readable by a non-programmer.
- **Questioned:** *Must it be a website?* The course prompt says "UI or CLI is our
  design", but lesson 4 builds the Tribunal as a web app. Decided: both. A public website
  for people, and a command line for scripts and CI, over the same core.

## Definition of done (testable)
Each item is checked by a command or a file, and two readers cannot disagree on it.

| # | Item | Check |
|---|------|-------|
| 1 | The official pack is kept unchanged and converted | `docs/case_pack.md` exists; `git log --oneline -- docs/Tribunal_Jon_Snow_Case_Asset_Pack.docx` shows one commit |
| 2 | The charge sheet is a machine-readable spec | `specs/charge_sheet.yaml` loads and validates (test passes) |
| 3 | The spec follows the five parts | `docs/SPEC.md` has Parts 1–5 (goal and reason, success criteria, architectural guidance, validation approach, known pitfalls) plus appendices |
| 4 | 7 versioned prompts | `prompts/advocates/*.md` = 4 files, `prompts/judges/*.md` = 3 files; each has `version:` and `## Changelog` (test passes) |
| 5 | One command runs a case | `uv run tribunal run` creates `runs/<run_id>/` with `protocol.md`, `protocol.html`, `budget.json`, `run.json` and the raw agent outputs |
| 6 | Verdict gate (G1) | each verdict is exactly `JUSTIFIED` or `NOT JUSTIFIED`; passes on a real run, fails on a broken fixture |
| 7 | Sections gate (G2) | 5 sections per advocate and 5 per judge; passes on a real run, fails on a broken fixture |
| 8 | Closing gate (G3) | each advocate closing is ≤ 120 words; passes on a real run, fails on a broken fixture |
| 9 | Isolation gate (G4) | no judge's recorded input contains another judge's output; passes on a real run, fails on a broken fixture |
| 10 | No-merge gate (G5) | `protocol.md`, `protocol.html` and the case page hold 3 separate verdicts and no combined one; fails on a broken fixture |
| 11 | Budget gate (G6) | per-agent figures sum exactly to the totals, from OpenRouter responses; the database matches `budget.json`; fails on a broken fixture |
| 12 | Version gate (G7) | prompt versions recorded in a run match the prompt files; fails on a broken fixture |
| 13 | Citations gate (G8) | each argument point and reason cites a valid `[F#]` or `[S#E#]`; fails on a fixture that cites nothing |
| 14 | Fidelity gate (G9) | every text in `specs/*.yaml` appears verbatim in `docs/case_pack.md` |
| 15 | Bad answers are survived | tests with a fake LLM cover prose instead of sections, missing sections, an empty answer, a timeout, and a judge who never gives a verdict. Each is rejected or retried and then recorded as a failure, never stored as a verdict |
| 16 | Tests need no key | `uv run pytest` passes with `OPENROUTER_API_KEY` unset |
| 17 | Static checks | `uv run ruff check .` and `uv run mypy src` pass |
| 18 | CI blocks bad merges | `.github/workflows/` runs items 14–17 on every PR; `gh api repos/amithaphiloni/tribunal/branches/main/protection` shows the checks required and PRs required |
| 19 | Merge readiness | every PR description fills the 5 parts of `.github/pull_request_template.md` with evidence; the human merges it |
| 20 | Website: submit a case | `uv run tribunal serve` serves `http://127.0.0.1:8000`; a test (fake LLM) submits the form and gets a case page with 3 verdicts side by side |
| 21 | Website: bad input | submitting a charge sheet without a question shows an error next to the field and stores nothing (test) |
| 22 | Website: honest states | the case page shows "deliberating" while the run is in progress, "no valid ruling" for a failed judge, and "stopped: free quota used up" when that happens; never a verdict in their place (tests) |
| 23 | Database | `data/tribunal.db` (SQLite) stores every charge sheet, run and model call: role, model, prompt version, verdict, tokens, cost and time (test) |
| 24 | Key stays on the server | no HTML page or static file served contains the key or reads it (test) |
| 25 | Free only | with `cost_cap_usd: 0`, a paid model in the config stops the run before any call (test); every real run's `budget.json` shows total cost 0 |
| 26 | Models are configuration | per-role model map in `config/tribunal.yaml`; no model ID appears in `src/` (test) |
| 27 | Several models | the committed runs name at least 2 different models that really answered, in `run.json` (the lecturer: start with 1, move toward several; no comparison report) |
| 28 | No secrets | `git check-ignore .env` succeeds; the pre-commit check refuses a staged fake key (shown in WORKLOG) |
| 29 | Process evidence | CLAUDE.md is current and under 200 lines; WORKLOG has one dated entry per phase; commits explain *why* in their body |
| 30 | Public website | the site's public address, https://tribunal-mmv5.onrender.com, written in the submission, answers without a login; a trial started there reaches a case page |
| 31 | A complete real run | at least 1 run folder in `runs/` has status `complete`, 3 verdicts, a protocol and a budget, and passes `tribunal check` |
| 32 | Trials are limited | a second trial while one is running, and a trial with fewer than 21 free requests left, are refused with a reason and store nothing (tests, public mode) |
| 36 | Read-only in public | in public mode, a trial judges the official charge sheet even if other text is sent (test) |
| 33 | Nothing is lost that matters | after a start with an empty database, the site shows every committed run, and G6 passes on it (test) |
| 34 | Backup models | a first model that is rate-limited, unavailable, slow or down leads to an answer from the backup, and the evidence names the backup (tests) |
| 35 | No account ID | no saved reply, page or log holds the OpenRouter account ID (test); none is in the Git history |

## Out of scope
Each entry is something a reasonable person might have expected.
- **Keeping visitors' trials.** The free host erases them when the site restarts. Visitors can
  download them; only runs committed to the repository last.
- **Paid hosting, a custom domain, or many trials at once.** They cost money or free quota.
- **Accounts and login.** Anyone can use the site without one. (The personal project, not this
  one, adds auth.)
- **Editing the agreed facts or the evidence rules through the site.** The form edits
  the defendant, the act and the question, and only in the local version; the facts and rules come
  from the pack. The public site is read-only.
- **Cases other than TRB-JS-001.** The design reads any charge sheet, but only this one is tested.
- **Any fact source beyond the pack and the HBO series:** novels, interviews, fan theories, real criminal law.
- **Merging, averaging, voting on or summarizing the 3 verdicts**, in any form.
- **Choosing the models.** The human picks model IDs; the code only reads config.
- **Any spending.** No paid models, no paid plans, no purchased OpenRouter credit.
- **Evaluating the quality of the philosophy.** Gates check that the code follows the spec
  (format, isolation, cost). Whether a judge reasons *well* is model evaluation, a separate
  question (lesson 8), and it is answered only by human reading.
- **Languages other than English** for agent outputs and the site.

## Assumptions (where nobody had decided)
Each one is a decision made on purpose. On 2026-12-21 the human delegated A1–A5 and A7 to the
agent: "answer yourself according to what the lecturer wants". Each decision below cites the
lesson it rests on. A6 could only be settled by running the system.
| # | Assumption | Status and basis |
|---|---|---|
| A1 | The protocol writer is plain code, not an LLM | **Decided.** Lesson 5 (module 9): "Plain code carries, stores, and arranges better… The model appears only where reasoning is required." |
| A2 | Judges read the arguments in fixed alternating order: Jon, Daenerys, Tyrion, Grey Worm | **Decided.** The lessons are silent; a fixed order makes runs comparable (lesson 5: same input can vary, so remove avoidable variation). Recorded in every run. |
| A3 | Default temperature 0.7 and max 1,500 output tokens per call | **Decided, provisional.** Lesson 6: "lock what use confirmed, not what argument confirmed", so this is re-checked after the first real run in Phase 3b. |
| A4 | The site and agent outputs are in English | **Decided.** The pack, the lessons and the required formats are in English. |
| A5 | The form edits only the defendant, the act and the question; the pack's facts and rules stay, and an edited sheet is labelled "modified" | **Decided.** Lesson 4: "the three-part charge sheet: the defendant, the act, the exact question". |
| A6 | Free models follow the fixed format often enough; if not, the repair retry and the prompts must carry it | **Holds so far.** In the three complete runs (28, 29 and 30 December) all 21 answers of Nemotron 3.5 Super VL were valid at the first attempt. Particle-1, which three roles use from 31 December, has not answered a real request yet. Two earlier runs got no answer at all, because the provider of another model was at its shared limit |
| A7 | ~~No hard deadline is known inside the phases~~ | **Replaced on 2026-12-28.** The deadline is 18 January 2027, 23:59 (the lecturer's answer). |
| A8 | Anyone may start a trial, and the free quota is enough for that | **Decided by the human on 2026-12-28.** The risk is accepted: visitors can use up a day's quota (about 5 trials at best), and past cases stay readable. |
