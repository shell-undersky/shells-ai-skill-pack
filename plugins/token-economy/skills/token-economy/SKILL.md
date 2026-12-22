---
name: token-economy
description: Use this skill at the start of any task to keep token use low — how to read docs by section instead of whole files, keep tool output compact, avoid re-discovering known facts, and when to hand mechanical work to a cheaper model. Applies to every session.
---

# Token economy

Keep every read as small as the question needs, and spend the expensive model only on work that needs it.

## Docs and files

- Don't read a `docs/*.md` file whole to answer one question. First list its headings (`grep -n "^#" docs/FILE.md`) or grep the asset/tag/class name across `docs/`, then read only the section around the hit (offset/limit).
- Big per-entity docs (one section per ability, class, system) — read only that entity's section.
- Read a doc in full only when rewriting it.
- Same for source and config: grep first, then read the relevant lines. That includes the helper module: `grep -n "def "`, then only the helpers you will use (its first 260 lines plus a diff against the template cost 34k chars, 2026-12-22).
- **"What is still open / what's left" from a backlog or TODO file** → grep the unchecked items (`grep -n "^\s*- \[ \]" TODO.md`) and read only the section you need (offset/limit). Never read a whole backlog or changelog (`TODO.md`, `VERSIONS.md`): one 30k-token read at the start of a session was re-read as cache on every later call (67 calls ≈ 8.8M tokens of cache read in one measured session).
- Merge related reads into one call (grep + sed of the same file in one Bash), instead of one round trip each.

## Don't re-discover

- Known paths, tool names and call formats are in the skill for that tool: use them directly instead of listing or searching again. For the Unreal Editor that is `unreal-mcp-core:unreal-mcp-editor` (its section 6 has the token rules for editor work).
- Check the project skills and docs before investigating (see `CLAUDE.md`).
- "Is feature X in / what is implemented" → the project's backlog or status doc first (see `CLAUDE.md`), if it has one. One status check that read whole doc sections with their tables cost ~34k chars to answer a yes/no per feature.
- For a yes/no status, the first 10–15 lines after the entity's heading are enough (`sed -n` that range); skip its tables.

## Tool output

- Archives and asset packs: never print `unzip -l` whole (one pack listing cost ~25k chars). Group with Python `zipfile`: file count and size per folder, then names only for the folder in question.
- Same for a project's asset folders: list folder names and counts first, then grep names for what you need. Printing every material, texture and mesh name of two packs cost 22k chars plus 11k for prop sizes (2026-12-22), and most of it was never used.
- Quiet git output: `git merge -q`, `git commit -q`, `git log --oneline -N`; a plain merge once printed ~29k chars.
- Return only what answers the question from a script: names, counts, one line per item — not raw dicts.
- Don't paste large tool output back to the user — summarise.
- Calls that run in the background report by themselves: don't poll for the result, each poll re-reads the whole context.

## Diagnose cheaply first

- If the user can answer "when does it happen?" in one word and that halves the search, ask before scanning.
- When a pattern took 3+ calls to get right, record it (a helper script, or a line in that tool's skill), so it costs one call next time.

## Sessions

- **One session per unrelated task.** Every API call re-reads the whole context, so a long session makes every later task expensive: one session that ran ~10 unrelated tasks averaged 194k tokens per call (430 calls, ~83M cache read). After a task is done and committed, start the next unrelated one in a new session (or `/compact` first).
- **A side session started from a long session wakes it on every turn it ends.** Each one makes the parent re-read its big context just to relay "still waiting". For a self-contained task, have the user start it as a new session from the sidebar instead of spawning it from a long one.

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
  - drafting a commit message from a diff for review.
- Keep on the main model: diagnosis, deciding what to change, and anything that depends on the current conversation.
- Rough tiering: mechanical → Haiku 5.5; everyday coding/analysis → Sonnet 5.5; hard reasoning, architecture, tricky debugging → Opus 5.5.
