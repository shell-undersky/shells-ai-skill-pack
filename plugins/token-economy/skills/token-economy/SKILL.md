---
name: token-economy
description: Use this skill at the start of any task to keep token use low — how to read docs by section instead of whole files, keep editor (unreal-mcp) reads compact, avoid re-discovering known facts, and when to hand mechanical work to a cheaper model. Applies to every session, not just editor work.
---

# Token economy

Keep every read as small as the question needs, and spend the expensive model only on work that needs it.

## Docs and files

- Don't read a `docs/*.md` file whole to answer one question. First list its headings (`grep -n "^#" docs/FILE.md`) or grep the asset/tag/class name across `docs/`, then read only the section around the hit (offset/limit).
- Big per-entity docs (one section per ability, class, system) — read only that entity's section.
- Read a doc in full only when rewriting it.
- Same for source and config: grep first, then read the relevant lines.
- **"What is still open / what's left" from a backlog or TODO file** → grep the unchecked items (`grep -n "^\s*- \[ \]" TODO.md`) and read only the section you need (offset/limit). Never read a whole backlog or changelog (`TODO.md`, `VERSIONS.md`): one 30k-token read at the start of a session was re-read as cache on every later call (67 calls ≈ 8.8M tokens of cache read in one measured session).
- Merge related reads into one call (grep + sed of the same file in one Bash), instead of one round trip each.

## Don't re-discover

- Known paths, toolset names, call format and node references are in the `unreal-mcp-core:unreal-mcp-editor` skill (if installed) — use them directly instead of listing toolsets or searching again.
- Check the project skills and docs before investigating (see `CLAUDE.md`).
- "Is feature X in / what is implemented" → the project's backlog or status doc first (see `CLAUDE.md`), if it has one. Re-check in the editor only the items in question, in one script (`referencers` + `dsl_grep`). One status check that read whole ability sections incl. a variable table cost ~34k chars of Bash output to answer a yes/no per mechanic.
- For a yes/no status, an ability section's path line and its first activation steps are enough — skip the Variables tables (`sed -n` a 10–15 line range after the heading, not the whole section).

## Editor (unreal-mcp) reads

Batch several steps into one script (`unreal-mcp-core:unreal-mcp-editor` skill, section 1). When a single direct call is enough:

- Graph logic → `BlueprintDslToolset.Read` with a `scope` (`'EventGraph'` or `'Graph/Entry'`). Use `GetNodeInfos` only for 1–3 nodes or for unwired nodes.
- `FindNodeReferences` with a specific query (exact function name), never a broad word like "SpawnActor" (that returned ~60 entries).
- `ObjectToolset.GetProperties` with an explicit property list; `ListProperties` always with `nameFilter`.
- `describe_tools` for the 1–3 tools you need, not `describe_toolsets` with schemas.
- Never call `list_toolsets` / `describe_toolsets` for orientation: one call returned ~48k chars. The common toolsets are listed in `unreal-mcp-editor` §2.
- Archives and asset packs: never print `unzip -l` whole (one pack listing cost ~25k chars). Group with Python `zipfile`: file count and size per folder, then names only for the folder in question.
- Quiet git output: `git merge -q`, `git commit -q`, `git log --oneline -N`; a plain merge once printed ~29k chars.
- `Engine.LogSubsystem.GetLogEntries` with `logCategory`/`pattern` and a small `maxEntries`. Search for problems (`Warning|Error|Failed`, the `h.log` default) — unfiltered categories like `LogTexture`/`LogShaderCompilers` are mostly build noise.
- Ask for the exact field, not the whole struct: `burstEffects.burstParticles` or a value pulled in Python, never all of `burstEffects` (one GameplayCue's struct dump was ~3 KB for one asset path).
- Return only what answers the question from a script: names, counts, one line per item — not raw dicts.
- Don't paste large tool output back to the user — summarise.

## Diagnose cheaply first

- Runtime visual bug ("effect looks wrong / appears on characters"): first `h.live_fx()` in PIE to see what is actually active, then theorise. A guess built from asset scans cost two scripts and a wrong answer before one live check found the culprit.
- Runtime logic bug that needs several hypotheses tested: instrument **all** candidate points in one write and run PIE once (`h.pie_test()` → background `sleep` → `h.pie_log()`), instead of one probe per hypothesis. One "hits don't register" hunt took ~12 PIE cycles × 4 round trips at ~250k context ≈ 38M tokens of cache read; the answer was one stray exec link.
- Broken material: one `h.mat_diagnose(path)` instead of walking nodes step by step.
- If the user can answer "when does it happen?" in one word and that halves the search, ask before scanning.
- When a pattern took 3+ calls to get right, add a helper to `claude_bp.py` and a line to the `unreal-mcp-editor` skill, so it costs one call next time.

- **Don't poll for async results.** An unreal-mcp call that goes to the background delivers its result as a notification on its own. Calling `ReadNotifications` right after it returns "No queued notifications" and costs a full round trip (measured: 33 such polls in one task, about a third of all API calls). Start the call and stop; continue when the notification arrives.

- **One session per unrelated task.** Every API call re-reads the whole context, so a long session makes every later task expensive: one session that ran ~10 unrelated tasks averaged 194k tokens per call (430 calls, ~83M cache read). After a task is done and committed, start the next unrelated one in a new session (or `/compact` first).
- **A side session started from a long session wakes it on every turn it ends.** With async editor calls a side session ends many turns while waiting, and each one makes the parent re-read its big context just to relay "still waiting". For a self-contained task, have the user start it as a new session from the sidebar instead of spawning it from a long one.

## Editing files (docs, versions, configs)

- Several text edits that must land together (version bump + changelog + TODO) → one call of `${CLAUDE_PLUGIN_ROOT}/skills/token-economy/safe_replace.py` (`python safe_replace.py edits.json`, JSON `[{file, old, new}]`). It ignores CRLF/LF differences, keeps each file's own line endings and BOM, and writes nothing unless every edit matches exactly once. A hand-rolled `open().read().replace()` with `\n` silently fails on CRLF files; one such failure left a commit half-done and cost a re-edit + amend.
- Never chain `git add && git commit` after an edit step you haven't seen succeed — chain it on the script's exit code (`python safe_replace.py e.json && git add -A && git commit …`).
- Don't guess a file name: `Glob`/`grep` for the entry point first (a guessed `App.tsx` was one wasted round trip).
- Version/changelog facts: one `grep -n` with the exact rows needed, not three exploratory greps.

## After the task

Run the `token-economy:token-review` skill to measure what the task actually cost and fix what repeats.

## Replies

- Keep the final answer to: what was found, what changed, how to verify, what's left. Don't retell what is now in the docs.

## Model choice and delegation

- The session's model is chosen by the user (model picker / `/model`); suggest Sonnet 5.5 for a whole session of routine work.
- Hand work to a Haiku 5.5 subagent (Agent tool, `model: "haiku"`) when it is self-contained, mechanical and its brief is short — the subagent starts with no context, so a brief that retells a lot costs more than it saves. Good fits:
  - bulk text edits across docs (rename a tool, replace a path everywhere);
  - searching the repo for every mention of a tag/asset/class and returning a file:line list;
  - rebuilding lists in `docs/BLUEPRINT_MAP.md` from data you already fetched (pass the data in);
  - drafting a commit message from a diff for review.
- Keep on the main model: GAS/Blueprint diagnosis, deciding what to change, anything that depends on the current conversation, and all editor (unreal-mcp) calls — they run one at a time anyway.
- Rough tiering: mechanical → Haiku 5.5; everyday coding/analysis → Sonnet 5.5; hard reasoning, architecture, tricky debugging → Opus 5.5.
