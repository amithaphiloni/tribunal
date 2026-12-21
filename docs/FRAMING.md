# Framing: Tribunal (case TRB-JS-001)

## Problem statement
A single LLM asked "was Jon Snow justified in killing Daenerys?" gives one blended
opinion and hides how it reached it. The Tribunal instead stages the question as a
hearing. Four advocates argue from fixed profiles, and three judges with distinct
philosophical frameworks (Kant, Mill, Arendt) each rule independently. The
three reasoned verdicts are shown side by side and never merged. Every run must be
reproducible and auditable: which prompts (by version) and which models produced
which output, and what each agent cost in tokens and money.

The engineering problem is to build that pipeline so that its rules (isolation,
no merging, the output formats, cost accounting) are **enforced by automated
gates**, not just hoped for, and to keep the specification honest as it evolves.

## Definition of done (testable)
Each item is checked by a command or by the existence of a file. Command names
assume the proposed stack (see WORKLOG Phase 0) and will be fixed in SPEC.md
once it is approved.

| # | Item | Check |
|---|------|-------|
| 1 | The official pack is kept unchanged and converted to Markdown | `docs/case_pack.md` exists; `git log --oneline -- docs/Tribunal_Jon_Snow_Case_Asset_Pack.docx` shows a single commit |
| 2 | The charge sheet is a machine-readable spec | `specs/charge_sheet.yaml` loads and validates against its schema (test passes) |
| 3 | The spec document is complete | `docs/SPEC.md` has sections: architecture, role schemas, protocol format, budget format, model config, error handling, cost cap |
| 4 | 7 versioned prompts exist | `prompts/advocates/*.md` = 4 files, `prompts/judges/*.md` = 3 files; each has a `version:` and a `## Changelog` (test passes) |
| 5 | One command runs a full case | `uv run tribunal run specs/charge_sheet.yaml` creates `runs/<timestamp>/` with `protocol.md`, `budget.json` and 7 raw agent outputs |
| 6 | Verdict format gate | every judge verdict is exactly `JUSTIFIED` or `NOT JUSTIFIED` (gate passes on a real run, fails on a broken fixture) |
| 7 | Sections gate | 5 required sections per advocate and 5 per judge (passes on a real run, fails on a broken fixture) |
| 8 | Closing length gate | each advocate closing is ≤ 120 words (passes on a real run, fails on a broken fixture) |
| 9 | Isolation gate | the recorded input of each judge contains no other judge's output (passes on a real run, fails on a broken fixture) |
| 10 | No-merge gate | `protocol.md` holds 3 separate verdicts and no combined, majority or average verdict (passes on a real run, fails on a broken fixture) |
| 11 | Budget gate | per-agent tokens and cost in `budget.json` sum exactly to the totals; values come from OpenRouter responses (passes on a real run, fails on a broken fixture) |
| 12 | Version gate | prompt versions recorded in the run match the prompt files (passes on a real run, fails on a broken fixture) |
| 13 | Tests run without a key | `uv run pytest` passes with `OPENROUTER_API_KEY` unset (mocked LLM) |
| 14 | CI blocks bad merges | `.github/workflows/` runs the gates on every PR; `gh api repos/amithaphiloni/tribunal/branches/main/protection` lists the check as required |
| 15 | Cost cap | a run that would exceed the configured cap stops with a clear error (test passes) |
| 16 | Models are configuration | per-role model map in config; no model ID string appears in `src/` (grep test passes) |
| 17 | Multi-model comparison | `docs/WORKLOG.md` has a Phase 5 table comparing 1 model against several models on cost and output |
| 18 | No secrets in the repo | `git check-ignore .env` succeeds; no API key pattern in `git log -p` |
| 19 | Process evidence | `CLAUDE.md` is current; `docs/WORKLOG.md` has one dated entry per phase (0 to 5) |

## Out of scope
- A web UI, user accounts, a database or hosting. The deliverable is a CLI plus files.
- Cases other than TRB-JS-001. The design reads any charge sheet, but only this one is tested.
- Any fact source beyond the pack and the HBO series (novels, interviews, fan theories, real criminal law).
- Merging, averaging, voting on or summarizing the 3 verdicts, in any form.
- Choosing the models. The human picks model IDs; the code only reads config.
- Fine-tuning, embeddings, retrieval or tool use by the agents.
- Judging the quality of the philosophy beyond the pack's required formats and rules.
- Translation or languages other than English for agent outputs.
