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
