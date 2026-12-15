---
name: bug-batch
description: "Process a batch of bug reports from a JSON export file: decode, classify, cross-check bugfix files and TODO, write a bugfix plan. Argument: path to the JSON file."
---

## Input

Argument: path to the JSON bug report file on disk (e.g. `/bug-batch /tmp/bug-reports-2026-08-15.json`)

If no path is given, ask the user: "Укажи путь к JSON-файлу с баг-репортами (например /tmp/bug-reports-2026-08-15.json)"

## Steps

1. Get today's date and recent git log:
```bash
date +%Y-%m-%d
git log --oneline -5
```

2. Get the list of existing bugfix files:
```bash
ls docs/bugfix/bugfix-*.md 2>/dev/null | sort
```

3. Spawn the `bug-batch` agent in the **foreground** (run_in_background: false) with a self-contained prompt:

```
Agent({
  description: "Bug batch analysis",
  subagent_type: "larp-library:bug-batch",
  run_in_background: false,
  prompt: """
File path: <path from argument>
Today: <date from step 1>

Existing bugfix files:
<list from step 2>

Recent commits:
<git log from step 1>

Analyze the bug reports in the file above. Read it directly from disk — do NOT re-save via Write tool. Classify each report as B (bug), U (UX improvement), or N (new feature). Cross-check with existing bugfix files and TODO.md for duplicates. Read relevant arch files before classifying. Create docs/bugfix/bugfix-<today>.md with the full plan.
  """
})
```

4. When the agent completes, show the user a summary of what was created (path to the new bugfix file, count of B/U/N items).

## Notes

- The agent reads the JSON file directly from the path — it will NOT re-save it through Write tool, since that can corrupt mojibake bytes.
- The agent never implements fixes, never commits. Its output is only the bugfix plan file.
- After the agent completes, the user will tell you which items to implement (wave 1, wave 2, etc.).

## After the plan is confirmed

Show the plan and **wait for user confirmation** before implementing anything. Full reference: `docs/bugfix/bug-report-workflow.md`.

Classification: **B** broken, **U** UX improvement, **N** new feature (only add to TODO.md as `[ ]`, never implement in this session).

Implement in waves:
- Wave 1: critical bugs (data loss, 500s, whole feature broken)
- Wave 2: remaining bugs + incidental U-fixes in the same component
- Wave 3: remaining U improvements, grouped by component

After each fix: bump version, update arch files, mark `[x]` in TODO.md, commit.

After each wave run `/larp-library:write-tests` for every B-fix that touched business logic:

| Fixed component | Test type | Command |
|-----------------|-----------|---------|
| Backend endpoint / DB logic | pytest | `/larp-library:write-tests <endpoint or feature>` |
| Mobile logic / model / service | flutter test | `/larp-library:write-tests mobile <feature>` |
| Web Admin UI (JS/modal) | Playwright E2E | `/larp-library:write-tests E2E <feature>` |
| Web Admin + backend endpoint | both | run both |

Skip only for pure visual/CSS, text-only and doc-only changes. Tests go in the same commit as the fix or right after, never "next session".
