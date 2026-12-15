---
name: session-start
description: "Start a work session with a read-only \"where we are\" briefing — branch, unpushed commits, uncommitted changes, open TODO items, unresolved bug notes, recent commits. Use at the start of a session or when the user asks \"where are we\", \"what's open\", \"с чего начнём\"."
---

## Input

Optional: a topic. No other arguments.

## Steps

1. Spawn the `universal-skills:session-start` agent in the **foreground**:

```
Agent({
  description: "Session start briefing",
  subagent_type: "universal-skills:session-start",
  run_in_background: false,
  prompt: "Produce a session start briefing for the project in the current working directory. Follow your instructions. Topic (may be empty): <topic>"
})
```

2. Show the briefing to the user, then ask what to start with.
3. If a topic was given, additionally read the docs the project's `CLAUDE.md` maps to that topic and say what is already implemented vs missing.

## Notes

- Read-only: never edits, never commits.
- Project specifics (which TODO/bug/version files exist) are discovered by the agent from `CLAUDE.md` and the repo, not hardcoded.
