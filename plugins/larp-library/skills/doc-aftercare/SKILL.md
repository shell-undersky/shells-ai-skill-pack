---
name: doc-aftercare
description: "Spawn the doc-aftercare Haiku agent to verify and patch documentation after a commit. Invoke after every git commit that changes source code."
---

## When to use

After every `git commit` that touches source code (backend, mobile, web admin). Not needed for pure `docs:` commits.

## Steps

1. Run `git log -1 --stat` to get the commit hash, message, and changed file list.

2. Spawn the `doc-aftercare` agent in the **background** with a self-contained prompt:

```
Agent({
  description: "Doc aftercare <hash>",
  subagent_type: "larp-library:doc-aftercare",
  run_in_background: true,
  prompt: """
Commit: <hash> — <message>

Changed files:
<paste git log -1 --stat output here>

Check and fix: test counters in how-to-test.md + testing-plan.md, arch doc accuracy for each changed source file, VERSIONS.md history entry, TODO.md completion marks.
  """
})
```

3. Continue with other work. The agent runs in the background — you will be notified when it finishes.

## Notes

- The agent has write access only to `docs/`, `VERSIONS.md`, and `TODO.md`. It never commits.
- If the agent reports a discrepancy it could not resolve (ambiguous arch change), address it manually.
- For very large commits (10+ files), the agent may miss some items — treat its output as a best-effort pass, not a guarantee.
