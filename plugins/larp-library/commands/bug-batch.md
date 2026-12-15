---
description: "Process a batch of bug reports from a JSON export file."
---

Process a batch of bug reports from a JSON export file.

Argument: path to the JSON file (or nothing — ask the user to provide it).

$ARGUMENTS

## Steps to follow exactly

1. **Save the file to disk first** (Write tool → `/tmp/bug-reports.json`). Control chars are lost in terminal rendering.

2. **Decode** with this exact Python snippet:
```python
import sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
with open('/tmp/bug-reports.json', 'rb') as f:
    data = json.loads(f.read().decode('utf-8-sig'))

def fix(s):
    try:
        return s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s
```

3. **Load screenshots** (if `has_screenshot: true`) — do all WebFetch calls in parallel immediately. Presigned S3 URLs expire in 1 hour.

4. **Read arch files** for each affected component BEFORE classifying:
   - Web Admin issues → `docs/arch/arch-web-admin.md`
   - Mobile issues → `docs/arch/arch-mobile.md`
   - Backend issues → `docs/arch/arch-api.md` + `docs/arch/arch-backend.md`
   - Chain/permission issues → `docs/arch/arch-chains.md` + `docs/arch/arch-db.md`

5. **Classify every sentence** — one report can contain 2–4 independent items:
   - **B** — broken (crashes, 500s, buttons not responding, data not saved)
   - **U** — UX improvement (works but awkward)
   - **N** — new feature (doesn't exist yet → add to TODO.md, don't implement)

6. **Cross-check** against existing `docs/bugfix/bugfix-*.md` files — don't re-fix what's already fixed.

7. **Create** `docs/bugfix/bugfix-YYYY-MM-DD.md` with all classified items. Show the plan and **wait for user confirmation** before implementing anything.

8. **Implement in waves**:
   - Wave 1: Critical bugs (data loss, 500s, full feature broken)
   - Wave 2: Remaining bugs + incidental U-fixes in same component
   - Wave 3: Remaining U improvements, grouped by component

9. **After each fix**: bump version, update arch files, mark `[x]` in TODO.md, commit.

10. **After each wave — run `/write-tests`** for every B-fix that touched business logic. Match the test type to the component fixed:

    | Fixed component | Test type | Command |
    |-----------------|-----------|---------|
    | Backend endpoint / DB logic | pytest | `/write-tests <endpoint or feature>` |
    | Mobile logic / model / service | flutter test | `/write-tests mobile <feature>` |
    | Web Admin UI (JS/modal) | Playwright E2E | `/write-tests E2E <feature>` |
    | Web Admin + backend endpoint | **both** | run both commands above |

    - Skip only for: pure visual/CSS changes, text-only fixes, doc-only changes.
    - Write the tests in the same commit as the fix or immediately after. Never defer to "next session".

11. **N-items**: add to TODO.md as `[ ]` only, never implement in this session.

Follow `docs/bugfix/bug-report-workflow.md` for the full reference.
