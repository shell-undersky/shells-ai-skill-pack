---
name: bp-doc-sync
description: Use this skill after completing any task in a project that keeps docs in docs/ (new ability, GameplayEffect, C++ member, input wiring, Blueprint change, bug fix) to update the matching docs file before reporting done. Also use when asked to "update documentation" or "refresh the maps". The topic → file map comes from the project's CLAUDE.md.
---

# Blueprint/Docs Sync

Standing rule: documentation in `docs/` must stay current with implementation. Check docs first when starting unclear work, and update them before reporting any task complete.

## Topic → file map

The map lives in the project's `CLAUDE.md`, in a section headed `## Docs map` (find it with `grep -n "^## Docs map" CLAUDE.md` and read that section only). It is a table: change type → file to update.

If the project has no such section, list `docs/`, propose a map to the user from the files there, and add it to `CLAUDE.md` once they agree. A starting point for an Unreal GAS project:

| Change type | File to update |
|---|---|
| Ability wiring, GA_*/GE_* logic, activation flow | `docs/ABILITY_SYSTEM.md` |
| New/changed C++ class members, methods, functions | `docs/CPP_API.md` |
| Main character Blueprint variables, functions, event graph chains | `docs/BP_CHARACTER_SNAPSHOT.md` |
| Input actions, mapping contexts, input→ability bindings | `docs/ABILITY_SYSTEM.md` (input wiring) + the character snapshot (input table) |
| Gameplay tags added/changed/repurposed | `docs/GAMEPLAY_TAGS.md` |
| High-level system behavior (lock-on, combat, AI) | `docs/GAMEPLAY_SYSTEMS.md` |
| New/removed/reorganized Blueprint assets | `docs/BLUEPRINT_MAP.md` |
| Content folder additions/removals | `docs/CONTENT.md` |
| Module structure, class hierarchy, dependencies | `docs/ARCHITECTURE.md` |
| Unused/legacy/demo-only asset findings | `docs/ASSET_AUDIT.md` |
| New recipe (add ability/weapon/enemy AI/GE/cue/notifier) | `docs/HOW_TO_EXTEND.md` |
| Open bugs and cleanup | `docs/TODO.md` (delete the item when done, record the outcome in the matching doc) |

A single task often touches 2–3 of these — e.g. a new ability needs the ability doc for the wiring, the character snapshot if it changes the character's event graph, and the tags doc if it adds a tag. If no doc exists yet for a genuinely new feature, create one (and add a row to the map) rather than skipping the update.

## Workflow

1. **Before starting unclear work**: check the relevant doc(s) from the map first, then the live editor/Blueprint state — docs may be stale, but they're the fastest way to recover prior context. If a doc turns out to be wrong or missing something during this check, fix it while you're there. Read docs by section (grep the headings), not whole.
2. **After finishing the task**: update every doc row that applies, using verified details from the actual implementation (not from the plan or the request).
   If a mechanic is now finished and the project keeps a TDD (Docs map row), add or update its section following `ue-doc-sync:tdd-writer` (section skeleton in its stage 2).
3. **At the end of a work session, or whenever asked**: regenerate the Blueprint map doc from live data via unreal-mcp (`AssetToolset.FindAssets`, `BlueprintToolset.GetParent`/`ListGraphs`; see the `unreal-mcp-core:unreal-mcp-editor` skill), keeping any hand-written notes sections intact. This is a separate, heavier refresh from the per-task doc updates above and only needs to happen once per session, not per task.
