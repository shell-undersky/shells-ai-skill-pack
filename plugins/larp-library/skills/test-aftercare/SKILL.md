---
name: test-aftercare
description: "Spawn the test-aftercare Haiku agent to audit test coverage across backend endpoints and admin-vite E2E pages. Reports gaps; never writes code."
---

## When to use

After adding a new page, endpoint, or feature — or periodically to check the overall test coverage health.

## Steps

1. Spawn the `test-aftercare` agent in the **background**:

```
Agent({
  description: "test aftercare",
  subagent_type: "larp-library:test-aftercare",
  run_in_background: true,
  prompt: """
Audit test coverage:
1. Backend: cross-reference all @router endpoints in backend/app/routers/ against test files in backend/tests/
2. admin-vite: cross-reference all page routes in admin-vite/src/ against E2E tests in tests/e2e/admin-vite.spec.ts
3. Compare findings against docs/plans/testing-plan.md

Report gaps. Never write or commit anything.
  """
})
```

2. Continue with other work. The agent runs in the background — you will be notified when it finishes.

## Notes

- The agent never modifies files — it only reports.
- Use the report to decide which tests to add next.
- After writing new tests, run `/doc-aftercare` to update testing-plan.md counters.
