# CLAUDE.md: Tribunal

Context file for coding agents working in this repo. Keep it short and current:
update it in the same commit as any change to structure, commands or rules.

## Purpose
Course project for Agentic Software Engineering (HIT). A multi-agent "tribunal"
judges case TRB-JS-001: *was Jon Snow justified in killing Daenerys Targaryen?*
The repo is graded as evidence of disciplined agent direction, not only as an app.

## Source of truth
- `docs/Tribunal_Jon_Snow_Case_Asset_Pack.docx`: official case pack. Never edit.
- `docs/case_pack.md`: Markdown conversion of the pack (planned, Phase 1).
- Facts allowed: the pack's agreed facts and the HBO series only. No novels,
  interviews, fan theories or modern criminal law.

## Fixed rules (set by the course, do not change)
- 7 agents: advocates Jon Snow and Tyrion (defense), Daenerys and Grey Worm
  (prosecution); judges A Duty and Right (Kant), B Harm and Liberty (Mill),
  C Power and Responsibility (Arendt).
- Each advocate runs separately with the same charge sheet.
- Each judge runs separately with the charge sheet, all 4 arguments and the
  verdict format. A judge NEVER sees another judge's ruling.
- The 3 verdicts are NEVER merged, averaged or summarized into one answer.
- Verdict is exactly `JUSTIFIED` or `NOT JUSTIFIED`.
- Each run writes a protocol (3 reasoned verdicts side by side) and a budget
  (tokens in and out and cost per agent and in total, taken from OpenRouter, never estimated).
- Models are reached through OpenRouter. Model IDs live in config, never in code.
- Judges apply principles from the books; they never claim to be the thinker.

## Repo map
```
CLAUDE.md            this file
.env.example         required environment variables (copy to .env, never commit .env)
docs/                case pack, FRAMING.md, WORKLOG.md, (planned) SPEC.md, case_pack.md
specs/               (planned) charge_sheet.yaml
prompts/             (planned) advocates/*.md, judges/*.md (versioned)
src/                 (planned) pipeline code
tests/               (planned) gates and tests with a mocked LLM
runs/<timestamp>/    (planned) protocol.md, budget.json, raw agent outputs
```

## How to run and test
Stack not yet approved (see docs/WORKLOG.md, Phase 0). Commands are added here
once it is.

## Conventions
- Work in phases; stop for human review after each phase.
- The human commits before every agent run. Commits are small, atomic and honest.
  Never squash, rewrite or backdate history.
- docs/WORKLOG.md gets one dated entry per phase, written as the work happens.
  Never log work that did not happen.
- Spec changes go to docs/SPEC.md and are explained in docs/WORKLOG.md.
- Every prompt file has a semantic version and a changelog; any change bumps it.
- Ask instead of guessing on anything the pack or the human has not decided.
- Secrets only in local `.env`. Never print, log or commit keys.
