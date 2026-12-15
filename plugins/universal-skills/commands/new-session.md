---
description: "Start a new work session: read the current project state and surface what needs attention."
---

Start a new work session: read the current project state and surface what needs attention.

$ARGUMENTS

## Steps

1. Read in parallel: `CLAUDE.md` (to learn where TODOs, versions and docs live), the TODO/backlog file it names (default `TODO.md`), the version table if one exists (`VERSIONS.md`, first ~15 lines).
2. `git log --oneline -8` and `git status`.
3. Report:
   - **Versions** — one line, if the project tracks them
   - **Open tasks** — all `[ ]` items, grouped by section/component
   - **Recent commits** — last 5–6, one line each
   - **Uncommitted changes**
4. If `$ARGUMENTS` names a topic: find the docs CLAUDE.md maps to it, read them, and summarize what is implemented vs missing.

Do not start implementing anything. Surface state and wait.
