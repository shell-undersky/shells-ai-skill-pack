---
name: postman-sync
description: "Sync the Postman collection with arch-api.md — adds missing endpoints, keeps existing ones. Trigger with /postman-sync."
---

## When to use

When the user says `/postman-sync`, "обнови постман", "синк постмана", or after a commit that added new endpoints to arch-api.md.

## Steps

Spawn the `postman-sync` agent in the background:

```
Agent({
  description: "Postman collection sync",
  subagent_type: "larp-library:postman-sync",
  run_in_background: true,
  prompt: "Sync postman/ApplicationLARP.postman_collection.json with docs/arch/arch-api.md. Add all endpoints missing from the collection. Print a summary of what was added."
})
```

Wait for the notification, then:
1. Run `git status` — check if postman/ has changes.
2. If yes, commit: `git add postman/ && git commit -m "chore: sync Postman collection with arch-api.md"` (no confirmation needed — chore commit).
3. Report how many endpoints were added.

## Notes

- The agent uses Haiku — cheap and fast for JSON manipulation.
- Never remove existing requests — only add missing ones.
- If the agent reports "nothing to add", the collection is up to date.
