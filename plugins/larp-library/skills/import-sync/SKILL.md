---
name: import-sync
description: "One-time task: sync the messages import endpoint and template with fields added after v0.20.3."
---

## Input

No arguments needed. This is a one-time sync task.
Run `/import-sync` when ready to bring the JSON import endpoint up to date with current model fields.

## Steps

1. Spawn the `import-sync` agent in the **foreground**:

```
Agent({
  description: "Import endpoint sync",
  subagent_type: "larp-library:import-sync",
  run_in_background: false,
  prompt: """
Working directory: /Users/shell_undersky/sources/larp_library_app

Bring POST /admin/messages/import and the import template up to date with the current data model.

Read:
- backend/app/routers/admin.py (functions _import_json and import_template, from line 606)
- docs/arch/arch-api.md (section on /admin/messages/import)
- docs/arch/arch-db.md (full schema)

Identify fields present in the DB model but missing in the importer or template.
Fix each gap. Write tests. Bump Backend version. Report — do NOT commit.
  """
})
```

2. Review the agent's gap table and verify the fixes make sense.

3. Run tests to confirm nothing is broken:
```bash
cd backend && python -m pytest tests/test_import.py -v
```

4. Commit: `feat: sync import endpoint with current model fields (Backend X.Y.Z)`

## Notes

- The agent writes tests in `backend/tests/test_import.py` and updates how-to-test.md and testing-plan.md.
- After the agent completes but before committing, run the pre-commit skill (`/pre-commit`) to verify arch coverage.
- The import endpoint is used by the gamemaster to seed the game — regressions here are high-impact. Review tests carefully.
