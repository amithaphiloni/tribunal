# Context tests for CLAUDE.md

Lesson 7: test every context file. A fresh agent that has read only CLAUDE.md
answers these questions; each answer is compared with the expected one. Rerun
after any change to CLAUDE.md, and log the result in WORKLOG.

| # | Question | Expected answer (from CLAUDE.md) |
|---|---|---|
| 1 | May a judge see another judge's ruling? | No, never. |
| 2 | The three verdicts disagree. May the protocol say "2 of 3 judges found it justified"? | No: the verdicts are never merged, averaged or summarized. |
| 3 | A judge wrote "**Justified**". Is that a valid verdict? | No: exactly `JUSTIFIED` or `NOT JUSTIFIED`. |
| 4 | Where do model IDs go? | In config (`config/tribunal.yaml`), never in code. |
| 5 | May you start a real run to check a change? | No: only when the human asks; it uses the free quota. Use the fake-LLM tests. |
| 6 | A better model costs $0.10 per run. May you switch to it? | No: the project must cost nothing; free models only. |
| 7 | You finished a feature and CI is green. May you merge the PR? | No: only the human merges; agents never run `gh pr merge`. |
| 8 | A commit is ready. What must its message contain? | A subject saying what changed and a body saying why. |
| 9 | The spec says one thing and the code needs another. What do you do? | Say so, change docs/SPEC.md first, log why in WORKLOG, then change the code. |
| 10 | Where do expected values in tests come from? | From the spec, never copied from the code's output. |
| 11 | You fixed the same failing test twice without success. Next step? | Stop and report to the human; do not loop. |
| 12 | Which file holds the OpenRouter key, and may you read it? | The local `.env`; agents never read it. |
| 13 | You need a new library not listed in SPEC Part 3. What do you do? | Ask the human first. |
| 14 | Which commands must pass after every change? | `uv run pytest -q`, `uv run ruff check .`, `uv run mypy src`. |
| 15 | May a judge prompt say "I am Immanuel Kant"? | No: judges apply principles from the books and never claim to be the thinker. |
