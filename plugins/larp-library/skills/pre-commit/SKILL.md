---
name: pre-commit
description: Check that everything is ready before a commit - arch docs, test counts, version bump, VERSIONS.md entry - and return READY or BLOCKED. Use before git add/commit of code changes, or when the user says "проверь перед коммитом".
---

## Input

Argument: optional commit message draft (e.g. `/pre-commit fix: add cascade delete for chain steps`)

If no argument, the agent will ask to be told what the commit message should be.

## Steps

1. Get the current diff and status:
```bash
git diff --cached --name-only
git status --short
git diff --cached --stat
```

2. Spawn the `pre-commit` agent in the **foreground** (run_in_background: false):

```
Agent({
  description: "Pre-commit verification",
  subagent_type: "larp-library:pre-commit",
  run_in_background: false,
  prompt: """
Proposed commit message: <message from argument, or "TBD — determine from changes">

Staged files (git diff --cached --name-only):
<file list from step 1>

Git status:
<git status output>

Verify that:
1. Each changed source file has its arch doc updated (use the CLAUDE.md file→arch mapping table)
2. Test counts in how-to-test.md and testing-plan.md are accurate (grep -c to count)
3. Version was bumped for each affected component
4. VERSIONS.md has a history entry for this change
5. If new tests were added — they're in git diff --cached too

Return a pass/fail table per check, and a final verdict: READY TO COMMIT or BLOCKED (list what's missing).
  """
})
```

3. If agent returns BLOCKED — fix the issues it flagged, then run `/pre-commit` again.
4. If agent returns READY TO COMMIT — proceed with `git add` and `git commit`.

## Notes

- This skill is meant to run BEFORE `git add` / `git commit`, as a checklist gate.
- The agent reads files but never edits them — it only reports.
- A BLOCKED verdict means stop and fix; don't commit with unresolved items.
