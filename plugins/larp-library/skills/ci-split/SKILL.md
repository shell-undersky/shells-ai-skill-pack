---
name: ci-split
description: "One-time task: split test-backend and test-mobile CI jobs in test.yml to run independently by changed paths."
---

## Input

No arguments needed. This is a one-time CI restructuring task.
Run `/ci-split` when ready to split test-backend and test-mobile into independent jobs.

## Steps

1. Spawn the `ci-split` agent in the **foreground**:

```
Agent({
  description: "CI jobs split",
  subagent_type: "larp-library:ci-split",
  run_in_background: false,
  prompt: """
Working directory: /Users/shell_undersky/sources/larp_library_app

Split test-backend and test-mobile CI jobs so they run independently based on which paths changed.

Read .github/workflows/test.yml fully, then:
1. Add a 'changes' job using dorny/paths-filter@v3
2. Add 'needs: changes' and 'if:' conditions to each test job
3. Validate the resulting YAML
4. Update arch-deploy.md, testing-plan.md, how-to-test.md
5. Report what was done — do NOT commit
  """
})
```

2. After the agent completes, review the updated `test.yml` manually (it's a critical file — a bad YAML breaks all CI).

3. Commit: `ci: split test jobs with per-job path filters (dorny/paths-filter@v3)`

4. After pushing, verify in GitHub Actions that:
   - A backend-only commit triggers only `test-backend`
   - A mobile-only commit triggers only `test-mobile`

## Notes

- The `changes` job uses `dorny/paths-filter@v3` — a widely used, stable GitHub Action.
- The agent validates YAML with Python before reporting — but also do a manual visual check.
- On first run after merge, all 4 test jobs will run (all paths are "changed" relative to main).
