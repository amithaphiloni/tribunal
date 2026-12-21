<!--
Merge-Readiness Pack (course lesson 8, module 13).
Every claim below is backed by evidence: a command and its output, a file, a
screenshot or a link. A claim without evidence means the PR is not ready.
Only the human merges, with a merge commit (never squash), when CI is green.
-->

## Intent
<!-- What this change is for, in one or two sentences, and which phase it belongs to. -->

## 1. Functional completeness: the result matches the specification
<!-- List the SPEC / FRAMING items this PR satisfies. For each one, give the evidence. -->
| Spec item | Evidence |
|---|---|
|  |  |

## 2. Sound verification: the tests check the intended behaviour
<!-- Commands run and their output (paste it). Tests written from the spec, not copied
from the code. Name the deliberately broken case that turned at least one check red. -->
```
$ uv run pytest -q

```

## 3. Engineering hygiene
- [ ] `uv run ruff check .` passes (paste output if not trivial)
- [ ] `uv run mypy src` passes
- [ ] No secrets: the pre-commit secret check ran; `.env` is not in the diff
- [ ] Prompt files changed → versions bumped and changelogs updated
- [ ] CLAUDE.md still matches the repo (commands, structure, rules)

## 4. Rationale: why this change was made
<!-- The decision, the alternatives considered, and why this one. Link the WORKLOG entry. -->

## 5. Audit trail: from intent to build to checks
<!-- Link: the WORKLOG entry · the SPEC change (if any) · the commits · the CI run. -->
- WORKLOG:
- SPEC change:
- CI run:

## Open questions for the reviewer
