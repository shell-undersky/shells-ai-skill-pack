---
name: bug-batch
description: Process a JSON export of bug reports - decode it, load screenshots, classify into bugs / UX / new features, write the docs/bugfix plan, then fix in waves after the user approves. Use when the user gives a bug report JSON file or says "разбери баг-репорты".
---

## Input

Argument: path to the JSON bug report file on disk (e.g. `/bug-batch /tmp/bug-reports-2026-08-15.json`)

If the user attached the file in the chat and there is no path, save its content with the Write tool to `/tmp/bug-reports-<date>.json` at once and use that path.

If there is neither a path nor an attachment, ask the user: "Укажи путь к JSON-файлу с баг-репортами (например /tmp/bug-reports-2026-08-15.json)"

Screenshot links in the export expire after 1 hour, so start right away.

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

4. When the agent completes, show the user a summary of what was created (path to the new bugfix file, count of B/U/N items) and the plan by waves. **Wait for confirmation** before fixing anything.

5. After confirmation, fix in waves:
   - Wave 1: critical bugs (data loss, 500s, a whole feature broken)
   - Wave 2: remaining bugs + small U-fixes in the same components
   - Wave 3: remaining U items, grouped by component
   - N items go to `TODO.md` as `[ ]` only, never implemented in this session.

6. After each fix: version bump, arch files, tests, ✅ in the bugfix file, `[x]` in `TODO.md`, commit — all in the same commit (`CLAUDE.md`).

7. Tests for every B-fix that touched logic, with `/larp-library:write-tests`:

   | Fixed component | Test type |
   |---|---|
   | Backend endpoint / DB logic | pytest |
   | Mobile logic / model / service | flutter test |
   | Web Admin UI | Playwright E2E |
   | Web Admin + backend endpoint | both |

   Skip only pure visual, text-only and doc-only changes.

## Notes

- A file that is already on disk is read directly from its path, not re-saved: that can corrupt mojibake bytes.
- The agent never implements fixes, never commits. Its output is only the bugfix plan file.
- Full process: `docs/bugfix/bug-report-workflow.md`.
