---
name: bp-node-cleanup
description: Use this skill to find and remove loose ("hanging") Blueprint nodes in an open Unreal project - nodes no event ever reaches, disconnected debug prints, leftovers of old logic, empty compiled events. Use when asked to clean up Blueprints, "повисшие ноды", "почисти блюпринты", "orphan / unused / dead nodes", or after rebuilding a graph with BlueprintDslToolset.Write.
---

# Blueprint node cleanup

Finds nodes that never run, sorts leftovers from wires lost by accident, deletes only the leftovers and proves the rest of the graph did not change. Needs the open editor; calling conventions are in `unreal-mcp-core:unreal-mcp-editor`.

Helpers live in the project's `Content/Python/claude_bp.py` (`bp_list`, `loose_nodes`, `uncalled`, `clean_loose`). If they are missing, copy them from this plugin's `templates/claude_bp.py` (section "loose nodes", before "sync helpers").

## 1. Before

- `git status` clean for the Blueprints (git is the backup), PIE stopped, no unsaved assets of the user's (`EditorLoadingAndSavingUtils.get_dirty_content_packages()`).
- Read the project's `CLAUDE.md` / `docs/TODO.md` for known orphans and for other people's experiments: those are not yours to clean.

## 2. Scan (read only)

One script; write the full result to a file, return only counts, then print the interesting part with a small Python script:

```python
import json
import claude_bp as h
h.bind(call_tool)
ps = h.bp_list(exclude=('/Game/StarterContent', '/Game/SomePack/Demo'))
out, errs = {}, {}
for p in ps:
    try:
        x = await h.loose_nodes(p)
        if x: out[p] = x
    except Exception as e: errs[p] = str(e)[:200]
json.dump({'out': out, 'uncalled': await h.uncalled(ps)}, open('<Project>/Saved/loose_nodes.json', 'w', encoding='utf-8'), indent=1)
{'scanned': len(ps), 'hits': len(out), 'errs': errs}
```

Check that `scanned` covers all asset kinds: abilities are `GameplayAbilityBlueprint`, and a registry search for `Blueprint` without subclasses silently skips them (`bp_list` includes them).

What is reported per graph:

| Key | Meaning |
|---|---|
| `dead` | groups of nodes no event, function entry or macro input reaches and that feed no live node. `-> live:` lists live neighbours |
| `reads` | a live node takes data from an exec node that never runs: a **bug**, not a leftover |
| `empty` | events with nothing attached. `placeholder` = greyed-out default, free, leave it. `COMPILED` = really runs (an empty Tick) or mutes the parent's version |

## 3. Triage every group before deleting

| Looks like | Do |
|---|---|
| Print String chain, a lone Get/Make/literal, a second copy of logic that is live elsewhere, an old loop with no entry | delete |
| Event with **params but no body** next to a loose Set/Call that fits it; `reads` | lost wire: do not delete, report it, propose reconnecting |
| Loose guard (`IsValid`, `AND`) next to live logic | read the live graph first: is the check done another way now? |
| Loose anim players in a state | leftover, delete; check that no transition reads their time |
| Someone's experiment, third-party or engine template asset | leave and name it in the report |
| `COMPILED` empty event | delete via `also=` only if no parent class implements it (`unreal.find_object(None, '<Parent>_C:<Event>')`) |
| Timeline, Add Component | look for uses of the timeline/component variable first |

`uncalled` gives custom events and functions with no caller. These are **candidates**, not garbage: C++, notifies (`Received_*`), interfaces, level Blueprints and Sequencer are not searched. Report them and delete only on the user's word.

Level Blueprints: only the open level can be read, as `<World path>:PersistentLevel.<Map>.EventGraph`. Report, don't save the map for it.

## 4. Clean

```python
res, done = {}, []
for p in targets:
    r = await h.clean_loose(p, keep=('K2Node_X_3',), also=('EventGraph:K2Node_Event_2',))
    res[p] = r
    if r['deleted']: done.append(p)
res['saved'] = {p: h.save(p) for p in done}   # after ALL of them passed
```

`clean_loose` deletes, compiles, and compares every live node (pins, values, wires) with the state before. It raises if anything live changed or the compile got worse. Nothing is on disk at that point, but **a failed script does not roll node deletions back** (seen 2026-12-22: 11 Blueprints stayed changed in memory). The ones finished before the error are verified; reload the failing one from disk with `unreal.EditorLoadingAndSavingUtils.reload_packages([pkg])`, fix the cause, run again. Never save it as is.

Never use `BlueprintEditorLibrary.remove_unused_nodes`: it reports nothing, sees only nodes with no wires at all, and gives no chance to spot a lost wire.

## 5. After

- Run the scan again: `dead` must be gone apart from what was kept on purpose. A deletion can make a function `uncalled`.
- `git status`: only the intended `.uasset` files changed. A map is marked dirty when a Blueprint placed on it is recompiled; don't save it.
- Update the docs that mention the removed nodes (`ue-doc-sync:bp-doc-sync`).
- Report: deleted (Blueprint, count, what it was), kept and why, suspected lost wires and other bugs seen in the live graph.

## Traps

- `BlueprintDslToolset.Read` doesn't show loose nodes, so a clean-looking DSL proves nothing.
- A loose collapsed graph (`K2Node_Composite_*`) shows up as one node; open its inner graph before calling it a leftover and compare with the live graph: the same logic may have been inlined (leftover) or its wire lost (bug). Docs that promise the behaviour are a good hint.
- When filtering the scan output for reading, don't hide hits by a name prefix: count what you print against `hits`.
- Scanning **loads** every Blueprint. An unused broken one then blocks every PIE start with a modal "unresolved compiler errors" dialog (seen 2026-12-22 on an AnimBP nothing referenced); the dialog also blocks MCP calls until the user closes it. Unload the asset: `unreal.EditorLoadingAndSavingUtils.unload_packages([unreal.find_package(pkg)])`. Before a PIE check look for `Failed to compile` / `[Compiler]` errors in the log after the scan.
- A loose chain may hold tuning values of a feature that is switched off on purpose (slow motion of a disabled heavy attack). Write them into the docs before deleting.
- Comment boxes are not returned by `FindNodes`. Don't dump them all through `ObjectIterator`: Control Rig alone gives hundreds. Filter by the Blueprints you cleaned.
- Pose results of generated AnimBPs have custom names (`AnimGraphNode_Res`): the scanner treats any anim node with inputs and no outputs as live. If a whole anim state shows up as dead, the scanner is wrong, not the state.
