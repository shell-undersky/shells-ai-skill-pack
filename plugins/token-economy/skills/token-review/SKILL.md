---
name: token-review
description: Use this skill after finishing a task (or when the user asks "where did the tokens go", "what was expensive", "optimise token use") to measure what the task actually spent from the session transcript and turn the findings into lasting fixes — helpers in claude_bp.py, rules in the token-economy / unreal-mcp-editor skills. Complements token-economy (rules up front) with a measured review afterwards.
---

# Token review (after a task)

`token-economy` says how to work cheaply. This skill checks what a finished task **actually** cost and turns each big cost into a fix, so the next task doesn't pay it again.

## 1. Measure

From the project root (the script sits next to this SKILL.md, in the skill's base directory shown when the skill loads; `<dir>` below):

```
python <dir>/token_review.py            # since the last user prompt
python <dir>/token_review.py --turns 3  # if the task spanned several prompts
```

It reads the newest transcript in `~/.claude/projects/<project>/` and prints:
- **Totals**: API calls, output tokens, cache write/read, and the **average context per API call**.
- **Biggest tool payloads**: results that entered the context, including unreal-mcp async results. Each is labelled with the call or script line that produced it.
- **Per tool**: calls, result size, failures.
- **Failed calls**: every one is a wasted round trip.
- **Files read more than once**, and the **longest assistant turns**.

Sizes are in characters: about 4 per token for English or code, about 2–3 for Russian.

## 2. Read the report

How to read it, biggest lever first:

1. **Round trips × context size.** Cache read usually dwarfs everything else: every API call re-reads the whole context. 60 calls at 250k context is about 15M tokens read, while tool payloads are only tens of thousands.
   - The biggest saving is **fewer calls**: batch editor steps into one script and don't split work into tiny probes.
   - A **smaller context** also helps: suggest `/compact` or a fresh session once a long conversation moves to an unrelated task.
2. **Failed calls.** Each failure usually means a wrong property name, a wrong graph name or an API that isn't exposed. Fix: record the right way as a gotcha in `unreal-mcp-editor`, or wrap it in a `claude_bp.py` helper.
3. **Repeated patterns.** The same 3+ calls to reach one fact (walking material nodes, reading BP pins, PIE state) → add a helper.
4. **Big payloads.**
   - Unfiltered dumps (whole structs, logs, full DSL): request the exact field instead, filter in the script, or cap lines.
   - Full-file reads: grep by section instead.
5. **Long answers**: trim to found / changed / how to verify / what's left.

## 3. Fix what repeats

For each finding that will happen again, not one-offs:

| Finding | Where the fix goes |
|---|---|
| Multi-call pattern, or a workaround for a missing Python API | new helper in the project's helper module (e.g. `Content/Python/claude_bp.py`) + one line in the skill that uses it |
| Wrong name, failing call, tool quirk | gotcha in the skill for that tool (e.g. `unreal-mcp-editor` §4), or in `CLAUDE.md` if project-only |
| Habit (read whole file, guess before checking) | rule in `token-economy` |
| Fact re-discovered from the editor or code | the matching `docs/` file (`ue-doc-sync:bp-doc-sync`) |

Test any new helper with one `execute_python` call before relying on it.

## 4. Report

Tell the user in a few lines:
- where most of it went, with numbers from the report;
- what was fixed (helpers, rules);
- what is left as advice, e.g. "start a fresh session for the next unrelated task".

If the fixes changed shared files (skills, helper modules), say they need a commit to reach other users. A fix to a plugin skill goes to the plugin's marketplace repo, not the project.

## Notes

- The script only reads the transcript; it changes nothing.
- "Since the last user prompt" counts only real prompts. Task notifications and system notes are skipped.
- Usage totals are per API call (deduplicated by message id). One prompt can span many calls.
