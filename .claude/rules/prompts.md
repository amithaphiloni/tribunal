---
paths:
  - "prompts/**"
---

# Rules for agent prompt files

- Any change to a prompt file bumps its `version:` (semver) in the same edit:
  wording or emphasis → patch, new instruction or section → minor, a change to the
  output format or role → major.
- Add a dated `## Changelog` line that says what changed and why.
- Release it in the same commit: copy the finished file, byte for byte, to
  `prompts/released/<role>/<version>.md`. Never change or delete a kept copy: older runs
  are checked against it.
- Build each prompt only from its profile in docs/case_pack.md; add no facts beyond
  the pack and the HBO series.
- Put the required output format at the start and again at the end of the prompt
  (attention is weakest in the middle). Demand the fixed form twice.
- Judge prompts state that they apply principles from the books and do not claim to
  be Kant, Mill or Arendt.
- After editing, run `uv run tribunal check` on every committed run in `runs/` (gate G7).
