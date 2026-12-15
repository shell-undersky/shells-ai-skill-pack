---
name: test-coverage
description: "Run a backend test coverage audit — which endpoints have no tests, partial coverage, or are well covered. Trigger with /test-coverage."
---

## When to use

When the user says `/test-coverage`, "проверь покрытие тестами", "что не покрыто тестами", or after adding new endpoints.

## Steps

Spawn the `test-coverage` agent in the **foreground** (result needed immediately):

```
Agent({
  description: "Test coverage audit",
  subagent_type: "larp-library:test-coverage",
  run_in_background: false,
  prompt: "Audit backend test coverage. Read backend/app/routers/*.py for all endpoints, backend/tests/test_*.py for all tests, and docs/plans/testing-plan.md for stated coverage. Return the structured gap report."
})
```

Present the agent's report to the user as-is.

## Notes

- The agent uses Haiku — cheap and fast.
- Never modifies any files.
- After the report, the user may ask to add tests for specific gaps — that's a separate task.
