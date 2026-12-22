---
name: unreal-mcp-editor
description: Use this skill before any work that reads or changes the open Unreal Editor through the unreal-mcp server (UE 5.9 native MCP) — Blueprints, GameplayAbilities/Effects, class defaults, assets, materials, the output log, PIE runtime state. Covers how to call the tools, batching several steps into one Python script with the claude_bp.py helper module, what the tools can and can't do (verified 2026-12-13), and the gotchas.
---

# Working with the editor through unreal-mcp

The editor is driven through UE5.9's native MCP server (`unreal-mcp`, `http://127.0.0.1:8000/mcp`, registered by this plugin). It only answers while the editor is open. Never rebuild or restart the editor yourself — ask the user.

Project-specific facts (asset folders, main Blueprints, the docs map) belong in the project's `CLAUDE.md`; read the paths from there instead of guessing.

## 0. Setup: the helper module

The batching below needs `claude_bp.py` in the project's `Content/Python/` (that folder is on the editor's Python `sys.path`). If `Content/Python/claude_bp.py` is missing, copy `templates/claude_bp.py` from this plugin (two folders up from this skill's base directory) into it, after asking the user. The project copy is the one the editor runs: add project helpers there, and port generic ones back to the plugin's template. After copying, fill in the **project settings** at the top of the file (character class, Input Actions folder, melee trace notify, log pattern) from the project's `CLAUDE.md` or assets; when updating a project copy from the template, keep that block and the project's own helpers.

## 1. Batch first: one script instead of many calls

Every separate tool call is a background round trip, calls can't run in parallel, and raw results are large JSON. Default to **one `execute_python` call** that does all the steps with the helper `Content/Python/claude_bp.py` and returns only a short summary. Use a single direct tool call only for one cheap step, or to debug a script that failed.

```
call_tool(toolset_name='editor_toolset.toolsets.python_scripting.PythonScriptingTools',
          tool_name='execute_python',
          arguments={'script': {'language': 'Python', 'content': SCRIPT}})
```

**The call almost always goes to the background ("moved to the background as task …"). Then stop: end the message, or do independent non-editor work. Do NOT call `ReadNotifications` to wait for it** — it returns "No queued notifications", and each such poll re-reads the whole context. The result arrives by itself as a task notification. Measured on one ability rework (2026-12-14): 50 polls out of 152 API calls at ≈ 200k context, ≈ 10M tokens of cache read wasted.

Script header — two lines; add `import importlib` + `importlib.reload(h)` before `bind` only after editing `claude_bp.py` in this editor session (imports only at top level; `unreal` and `call_tool` are pre-injected; the last expression is the return value; `print` goes to LogPython, not the result):

```python
import claude_bp as h      # Content/Python is on sys.path automatically
h.bind(call_tool)

ga = '/Game/Abilities/GA_Example.GA_Example'
{'cdo': await h.cdo(ga, ['instancingPolicy', 'activationBlockedTags']),
 'apply': await h.nodes(h.graph(ga), title='Apply')}
```

Helpers (all `await`; see the module docstring):
- write helpers for repeated steps: `add_vars(bp_obj, [(name, type, default, instance_editable), ...])` (AddVariable + SetVariableInstanceEditable, skips existing), `exec_links(bp_obj, ['WaitDelay', ...])` (exec in/out links of nodes whose ref contains any substring; check this after every DSL write that has latent nodes)
- read: `graphs`, `graph`, `dsl`, `cdo`, `props_of`, `list_props`, `nodes` (one line per pin: `idx:name=value <-> Node#idx`), `find_ref` (top N), `referencers` (asset registry; package or object path), `dsl_grep(bp, regex)` (only matching DSL lines + context — use instead of dumping a whole BP), `schemas(bp_pkg, [node types])` (DSL schemas of several nodes in one call — check unfamiliar nodes' pin names with it **before** the first DSL write), `log` (default: only Warning/Error/Failed lines; `pattern=''` for all), `asc` (PIE tags/effects of an actor)
- animation pipeline (sync except the last): `retarget(seqs, src_mesh, dst_mesh, rtg, dest_folder, prefix)` (IK batch retarget; 5.9 `duplicate_and_retarget` has a `target_path` param — call it with keywords); Paragon heroes use UE4 bone names, so `RTG_UE4Manny_UE5Manny` works with the hero mesh as source (check `IKRigController.get_controller(IK_UE4_Mannequin).is_skeletal_mesh_compatible(mesh)`; verify two-hand grips by comparing hand_r–hand_l distance before/after), `make_montage(seq)`, `swing_window(seq, side='r')` (start, duration of the fastest hand movement — where a melee trace goes), `await add_melee_trace(montage, start, dur)` (UAnimNotifyState_MeleeTrace with HitEventTag), `add_notify_state(anim, cls_or_bp_path, start, dur, track)`, `copy_notify(src, dst, name, t, track, props=('event_tag',))` (same class + copied props; `add_animation_notify_event_from_source` returns OK and adds nothing in 5.9). Named skeleton notifies (no notify object, handled as `AnimNotify_<Name>` in an AnimBP) can't be created from Python; make a Blueprint notify state doing the same instead. AnimNotifyEvent `duration` is protected: use `AnimationLibrary.get_anim_notify_event_trigger_time/duration`. AnimBP `AnimNotify_*` handler events break `BlueprintDslToolset.Read` (unresolved node type) — read that graph with `h.nodes`.
- sync, no MCP round trip: `cdo_obj(path)` (Python CDO of a Blueprint, package or object path — `EditorAssetLibrary.load_blueprint_class` returned None for a character BP; use it for BP variables with spaces, `get_editor_property('Gameplay Effect Class')`), `strip_root_rotation(seq_pkg, new_name)` (copy of an AnimSequence with a translation-only root, rotation baked into the root's children, plus a montage. For Mixamo retargets whose root tumbles, which makes root motion turn the character. Written from a script verified on a dash roll, 2026-12-14; the helper itself is not re-run yet), `find(name, cls)` (asset package paths), `mat_diagnose(path)` (failing material nodes with their named input tree, landscape layers — one call), `live_fx()` (active Niagara/Cascade/decal components in PIE)
- Before writing DSL, read `dsl-write.md` next to this skill (rules and traps of `BlueprintDslToolset.Write`). Don't call `BlueprintDslToolset.Docs`: it returns ~33k chars that then ride along in every later call of the session.
- write: `add_functions(bp_pkg, [names])` (empty function graphs, needed before writing `(fn ...)`), `dsl_write(bp_pkg, dsl_file, scope='EventGraph')` (BlueprintDslToolset.Write from a file, upserts per entry, then compile; saves only if the compile is clean; a failed Write changes nothing — the cheapest way to rebuild a graph), `create`, `connect` (by pin names), `set_pins`, `set_props` (any object/CDO property by dotted path), `delete`, `compile`, `save` — write helpers are not yet battle-tested; check the result of the first use.

If a pattern repeats, add a helper to `claude_bp.py` instead of re-writing it inline. The module has no top-level `import unreal`: sync helpers import it inside the function. `h.cdo` takes a package or object path. Keep each script short.

## 2. Direct tool calls (when not batching)

- `call_tool` takes `toolset_name` and a **short** `tool_name` separately: `toolset_name='BlueprintToolsets.BlueprintToolset', tool_name='GetNodeInfos'`. The full dotted name in `tool_name` fails with "not found". (Inside Python, `call_tool` takes the full dotted name.)
- **One call at a time.** Parallel calls are rejected with "editor is running a slow task". Retry after the previous one finishes.
- Results often arrive later as a task notification — don't poll.
- Paths: take asset folders from the project's `CLAUDE.md`; `/Game/` path matching is case-insensitive. Object paths: `/Game/.../GA_X.GA_X`; class default object: `/Game/.../GA_X.Default__GA_X_C`; graph: `/Game/.../GA_X.GA_X:EventGraph`.

Useful toolsets: `BlueprintToolsets.BlueprintToolset`, `BlueprintToolsets.BlueprintDslToolset`, `EditorToolset.ObjectToolset`, `EditorToolset.AssetToolset`, `GASToolsets.AbilitySystemInspectorToolset`, `Engine.LogSubsystem`, `LiveCodingToolset.LiveCodingToolset`, `InputToolset.InputToolset`, `AIModuleToolset.BehaviorTreeToolset`, `GameplayTagsToolset.GameplayTagsToolset`.

## 3. What works (verified 2026-12-13)

| Need | How |
|---|---|
| GA class defaults (Ability/Activation tags, Instancing, Cost/Cooldown) | `GetDefaultObject` → `ObjectToolset.GetProperties` (camelCase names: `abilityTags`, `activationBlockedTags`, `instancingPolicy`, `costGameplayEffectClass`) |
| Native C++ properties set on a BP (e.g. `EquipAbilityClass`) | same, on `Default__BP_X_C` |
| GE modifiers, duration, components | `GetProperties` on the GE CDO: `durationPolicy`, `modifiers[0]`, `gEComponents` |
| Graph logic incl. pin literals | `BlueprintDslToolset.Read` (prints literals inline) |
| Local macro graphs | `ListGraphs` |
| Any palette node (ASC calls, AbilityTasks, Break structs, SpawnActor) | `FindNodeReferences` → `CreateNode`. Refs: `AbilitySystemComponent.TryActivateAbilitiesByTag`, `AbilityTask_PlayMontageAndWait.CreatePlayMontageAndWaitProxy`, `break GameplayEventData`, `\|SpawnActorFromClass` |
| ExposeOnSpawn variable | `SetVariableFlags {bExposeOnSpawn: true}` + `SetVariableInstanceEditable`, then `CompileBlueprint` |

So: no need to move GAS logic to C++ because of tooling, and no need to ask the user to read class-default / GE / pin values from the editor panel.

## 4. Gotchas

- `BlueprintToolset.AddVariable` / `SetVariableInstanceEditable` take `blueprint=<object path>` (`/Game/.../GA_X.GA_X`), not `assetPath`. They return None on success. Use `h.add_vars`.
- `AnimSequence.notifies` is protected in Python: reading it throws. Read root/bone motion with `AnimationLibrary.get_bone_pose_for_time(seq, bone, t, False)`; `pose_b * pose_root` = component space.
- `BlueprintDslToolset.Read` fails on Blueprint **macro libraries** with local-variable nodes ("cannot resolve Local Vector"). Read them with `h.nodes(h.graph(lib, '<macro name>'))`.
- Engine C++ source for checking GAS internals (e.g. how a cue picks its spawn transform): `<Engine>/Plugins/Runtime/GameplayAbilities/Source/`. Take the engine path from the project's `CLAUDE.md`, or ask the user once and record it there. Don't search the drives for it; that search took 3 min.
- `h.cdo(cue, ['burstEffects'])` returns ≈ 10k chars (every placement/spawn-condition struct). Ask for the field you need: `burstEffects.burstParticles[0].niagaraSystem`, `defaultPlacementInfo.attachPolicy`.
- An **existing** `SpawnActorFromClass` node does not pick up a new ExposeOnSpawn pin (and can drop links made through MCP) after the spawned class is changed and recompiled. Check with `GetNodeInfos`; delete and recreate the node if the pin is missing. Re-check every MCP-made link on spawn nodes after the user recompiles the spawned class.
- Python `set_editor_property` refuses EditDefaultsOnly fields (e.g. a GameplayCueNotify's `burstEffects.burstParticles[0].niagaraSystem`): write them with `h.set_props(cdo_path, {'dotted.path[0].field': value})` (ObjectToolset.SetProperties).
- After such a write `EditorAssetLibrary.save_asset` returns False and writes nothing; save with `h.save(asset_path)` (`EditorLoadingAndSavingUtils.save_packages`).
- Broken material ("Failed to compile Material… Default Material will be used" in LogMaterial): `unreal.MaterialEditingLibrary.get_material_error_expressions(mat)` returns the failing nodes; walk inputs with `get_inputs_for_material_expression`, edit with `create_material_expression` / `connect_material_expressions`, then `recompile_material` and `h.save`. Typical 5.3 → 5.6+ breaks: mismatched vector widths into Power/arithmetic nodes; empty unnamed (`None`) layers in a `LandscapeLayerBlend` (edit its `layers` array).
- `SetPinValue` refuses `Name (by ref)` pins (e.g. Blackboard `KeyName`): feed them from a `KismetSystemLibrary.MakeLiteralName` node and set its `Value` instead.
- Ability graphs are named `Gameplay Ability Graph`, not `EventGraph`: `h.graph(ga, 'Gameplay Ability Graph')`.
- `h.nodes(title=...)` matches the node's display title, not its object name or ref. To find a node, list with `with_pins=False` and filter on `node`/`ref`.
- PIE runtime reads: `unreal.AIBlueprintHelperLibrary` isn't exposed to Python. Use `controller.get_component_by_class(unreal.BlackboardComponent)` / `unreal.AIPerceptionComponent`. Blackboard key names come from `h.props_of(bb_asset_path, ['keys'])`.
- `BlueprintDslToolset.Read` skips nodes not wired into an exec chain — use `FindNodes`/`GetNodeInfos` for loose nodes. An interface/custom event that shows in the DSL with **params but no body** is a red flag: list the graph's nodes and look for an orphaned Set/Call node that used to hang off it (found this way: an interface event whose Set node had come loose in a character Blueprint).
- Path forms: `h.dsl` takes the package path (`/Game/.../BP_X`; `scope=` only accepts graph names, not functions shown inline); `h.graph` needs the object path (`/Game/.../BP_X.BP_X`). Character graphs are `EventGraph`; ability graphs vary (`Gameplay Ability Graph` or `EventGraph`) — check with `h.graphs`.
- UE 5.9: `AbilitySystemComponent` IS usable from Python in PIE (`get_gameplay_tag_count`, `get_active_effects`, `get_all_attributes`/`get_gameplay_attribute_value`, `are_ability_tags_blocked` — true while an ability that blocks its own tag is active, `try_activate_ability_by_class`); `AbilitySystemBlueprintLibrary` (send event) is still missing. `h.watch_montages(sec, tags=, blocked=)` logs all of it on change. PIE can be started/stopped from a script: `LevelEditorSubsystem.editor_request_begin_play()` / `editor_request_end_play()` (stop from a slate tick callback after N s); an unfocused editor runs PIE at ~3 fps, so hits may not happen.
- Older note: GAS isn't exposed to Python (`AbilitySystemBlueprintLibrary`, `bp_apply_gameplay_effect_to_self`, `try_activate_ability_by_class` are missing) and `AbilitySystemInspectorToolset` is read-only — abilities can't be triggered from a script; ask the user to press the input and read the log/state afterwards.
- Retargeted Mixamo animations can carry the body's tumble on the **root** bone (check `AnimationLibrary.get_bone_pose_for_time(seq,'root',t,False).rotation`). With root motion on, that rotation turns the character, and translation is applied in the rotated frame, so the move goes sideways. Fix with `h.strip_root_rotation`. `EditorAssetLibrary.duplicate_asset` silently returns nothing on these assets; use `AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, obj)`.
- Animation montages: section names via `m.get_num_sections()` / `m.get_section_name(i)`; segments via `slot_anim_tracks[i].anim_track.anim_segments` (`anim_reference`, `start_pos`). `compositeSections` (section times) can't be read in the editor — in PIE use `anim_instance.montage_play(m, 0.0001)` + `montage_jump_to_section(name, m)` + `montage_get_position(m)`. Notify timing: untested.
- Input mapping edits: `unreal.Key('LeftMouseButton')` fails (Key takes no args). Take the key from the mapping itself: `imc.unmap_key(m.action, m.key)` for `m` in `imc.default_key_mappings.mappings`, then `EditorAssetLibrary.save_loaded_asset(imc, False)`.
- Facts in one call (2026-12-15): `await h.ge_summary([ge paths])` (duration, modifiers, granted tags; the tags sit on the TargetTags component, so a GE CDO dump doesn't show them), `h.attack_stats(seq)` (length, swing window, root travel, hand distance), `h.delete_folder('/Game/X')`.
- `EditorAssetLibrary.delete_directory` is all or nothing: one unloadable asset (legacy Rig `Paragon_Proto_Retarget` in Paragon packs) makes it return False and delete nothing. Use `h.delete_folder` for small folders. **Never load or delete a whole asset pack (1000+ assets) through the editor**: it loads every asset and rebuilds textures, and the editor went down doing it (2026-12-15). Check references through the asset registry, have the user close the editor, then delete on disk. The editor keeps the unloadable file locked, so delete that one on disk after the editor is closed.
- PIE at full speed while the editor is in the background: `unreal.EditorPerformanceSettings` is not exposed; use `s = unreal.load_object(None, '/Script/UnrealEd.Default__EditorPerformanceSettings')`, set `bThrottleCPUWhenNotForeground` to False for the test and restore the old value after it.
- Driving the player from a PIE script: abilities can be started with `asc.try_activate_ability_by_class(cls)` and BP functions with `pawn.call_method('Fn', (args,))`, but this skips the input handlers. Also call what the input would call (e.g. the auto-equip notify), or the weapon is sheathed mid-test. Un-possess or remove the other NPCs first, otherwise their hits interrupt every attack.
- **Scripted PIE test: use `h.pie_probe(seconds, steps=[(t, fn(ctx))], sample=fn, each=fn)`**, don't write a tick callback by hand (verified on three runs 2026-12-15; one session rewrote that boilerplate four times, 2026-12-15). `ctx.press('IA_X')`, `ctx.tags('Tag.Name')`, `ctx.apply_ge('/Game/.../GE_X')`, `ctx.others('ClassPart')`, `ctx.pawn/pc/asc/world/t/data`. It refuses to start while the user plays and aborts if the play session is replaced. Read it in one Bash call: loop until `[Probe] end` appears after the last `[PieTest] start` in `Saved/Logs/<Project>.log`, then print the `[Probe]` lines.
- **Melee test (hit, damage, hit VFX): `h.melee_probe('/Game/.../BP_Enemy.BP_Enemy_C', fx_prefix='NS_Slash', shots_dir=...)`**; `enemy_attacks=True` lets the enemy hit the player instead. One inline version of it was rewritten four times in one task (2026-12-21).
- **Gameplay cue registration in the editor** (2026-12-21, cost five PIE runs): a duplicated `GCN_*` registers under the **source's** tag at the moment of duplication; changing `gameplayCueTag` afterwards, or deleting a temporary copy, can leave the tag mapped to a missing asset until an editor restart (log: `Deferred gameplay cue ... GCN_X_tmp ... Late load ... failed`). Check with console `GameplayCue.PrintGameplayCueNotifyMap` in PIE. Fix in the session: duplicate to a temp name, delete the original, `EditorAssetLibrary.rename_asset(temp, original)`. Also: an enemy can have its **own copy** of the hit-react ability, so a change to the shared one doesn't reach it; grep the trigger tag across Content first.
- Niagara systems from an older engine (5.0 packs) compile on their first spawn (~1.5 s, inactive meanwhile): `h.save` each system once after loading. Copying a pack subset by scanning `/Game/...` strings in the files misses numbered names (`MI_X_10` is stored as `MI_X` + number): after copying, list `reg.get_dependencies` of every package and copy what `does_asset_exist` reports missing.
- More API names (2026-12-21): `h.add_functions` is sync (no `await`); `GameplayCueParameters` vector fields refuse `unreal.Vector`, build it with `gp.import_text('(Location=(X=..,Y=..,Z=..),Normal=(...))')`; `unreal.GameplayCueFunctionLibrary.execute_gameplay_cue_on_actor(actor, tag, params)` fires a cue from a PIE script. A shared Blueprint function library: `create_asset(name, folder, unreal.Blueprint, unreal.BlueprintFunctionLibraryFactory())` + `h.add_functions` + `h.dsl_write(scope='')`; nodes calling it: `h.find_ref(graph, 'FuncName')` → `/Game/.../BFL_X.FuncName`.
- In a probe use the ready methods instead of rewriting them (seven probes of one task repeated this, 2026-12-21): `ctx.attr('Health', actor)`, `ctx.montage(actor)`, `ctx.remove('ClassPart')` (other characters + controllers + weapons), `ctx.face(actor, side=80)`, `ctx.shot('D:/…/x.png')`. To check damage, log each health change in `each=` with `ctx.montage()` and compare with the hit log: a 0.4 s sample hides double hits.
- Spawning a character in PIE: `GameplayStatics` has no deferred spawn in Python. Use the console: `execute_console_command(ctx.world, 'summon /Game/…/BP_X.BP_X_C', ctx.pc)`, find it with `ctx.others('BP_X')` in the next step, then `spawn_default_controller()` if it has none. Test an enemy near its own place: one moved far away may walk home before it reacts.
- Removing one wire: `await h.disconnect([(node, 'OnInterrupted', target, 'execute')])`, not a DSL rewrite.
- A script that raises rolls back everything it changed, earlier successful writes included. After an error re-read the state; don't assume the write stayed.
- `h.exec_links` reads `EventGraph` by default: pass `graph_name='Gameplay Ability Graph'` for older abilities.
- Anim graphs (AnimGraph, state machines): `AnimBlueprintToolset.AnimBlueprintDslToolset` (`Read`, `Write`, `Schema`), called as `h._call('…Write', assetPath=<object path>, dsl=text)`. Create the AnimBP with `AnimBlueprintFactory`, add its variables, write the event graph with `h.dsl_write`, then the anim graph. Working example: `Read` any existing AnimBP; `Docs` is 22k chars, save it to a file and grep.
- `PlayMontageAndWait`: end an ability on `OnBlendOut` + `OnInterrupted` + `OnCancelled`. With `OnCompleted` alone, a montage interrupted while already blending out fires neither, and the ability never ends. Effects belong on `then` only: wired to the `On*` exits as well, they run again.
- **One PIE test = one message with three calls:** `powershell -NoProfile -ExecutionPolicy Bypass -File <skill>/scripts/unreal_front.ps1` (brings the editor forward; prints False when Windows refused, then don't test hits or animation; warn the user first), the `execute_python` that starts `h.pie_probe`, and `python <skill>/scripts/pie_wait.py <Project>/Saved/Logs/<Project>.log` (waits, prints the probe lines, groups repeated runtime errors). Don't hand-write the wait loop: it was rewritten 7 times in one session, and one raw version returned 11k chars of the same error.
- `ctx.shot` (HighResShot) freezes the game for 0.3 s or more, so anything timed after it in the same case is wrong: one shot per case, as its last step. When one probe runs several cases, clear the whole per-case state between them; stale values cost a repeat run (2026-12-22).
- Montage segments can be edited from Python (`slot_anim_tracks[0].anim_track.anim_segments[0]`: `anim_start_time`, `anim_end_time`, `anim_play_rate`, `looping_count`; write every level back), but the montage length is recalculated only when the asset is loaded again (after an editor restart).
- Procedural pose without touching the AnimBP event graph: C++ `UAnimInstance` subclass with the values, `BlueprintEditorLibrary.reparent_blueprint(abp, unreal.MyAnimInstance)`, then `LocalToComponentSpace` → `ModifyBone` / `TwoBoneIK` → `ComponentToLocalSpace` through `AnimBlueprintDslToolset.Write`, pins fed by `` (`self.Var`) `` (verified 2026-12-22).
- Is a dirty map really changed by the user? `await h._call('EditorToolset.UndoHistoryToolset.GetRecentTransactions', count=30)` lists the edits; a map is also marked dirty by recompiling a Blueprint placed on it.
- **Blueprint `and` / `or` don't short-circuit.** `(if (and (IsValid x) (Foo x)))` still evaluates `Foo x` and logs "Accessed None" every frame on Tick. Nest the ifs: validity outside, everything that reads the object inside.
- **Loosening an ability's required tags:** first look for callers that only failed because of the tag (`grep -rla` the ability tag and class in Content). Removing `Weapons.Drawn` from a lock ability woke up a dead auto-lock call in the equip ability.
- Verify a fix only from a run that really tested it: an unfocused editor gives ~3 fps (fine for tags, state and speeds; not for hits or animation), and destroyed UObjects stay visible to `ObjectIterator` until `unreal.SystemLibrary.collect_garbage()`, so count instances after a GC.
- A/B inside one PIE run proves a cause cheaply: switch the suspect setting at runtime between steps (camera collision on characters: ignore → block → ignore gave 344 / 84 / 344 cm).
- `ASC.apply_gameplay_effect_to_self(cls, level, asc.make_effect_context())` is the 5.9 Python name; `bp_apply_gameplay_effect_to_self` does not exist.
- Input mappings: `h.map_keys([(imc, 'IA_X', 'Gamepad_LeftShoulder'), ...])`, `h.imc_keys(imc, 'Gamepad')` (not re-run yet). A key is built with `k = unreal.Key(); k.import_text('Gamepad_LeftShoulder')`.
- DualSense/DualShock on Windows: UE reads only XInput pads by default. Enable the engine plugin `GameInputWindows`, disable `XInputDevice` (double presses), and set `bProcessGamepad=True` under `[GameInputPlatformSettings_Windows GameInputPlatformSettings]` in `DefaultInput.ini`. A DualSense reports the Gamepad kind, so no per-device button map is needed. Needs an editor restart; no need to read the plugin source again.
- PIE test in 3 round trips: `h.pie_test(sec, tags=..., blocked=...)` (watcher + start + auto-stop, logs `[PieTest] start`), a background Bash `sleep sec+8`, then `await h.pie_log(pattern)` (compact lines since that marker). `h.cdo` takes the Blueprint object path `/Game/.../GA_X.GA_X`, not `Default__GA_X_C`.
- Who interrupts whom in a fight: `h.watch_montages(seconds)` logs each character's active montage on change (`[MonWatch]`, read with `h.log(pattern='MonWatch')`); start it, let the user play.
- Tracking something that happens on a key press: register a temporary `unreal.register_slate_post_tick_callback` that logs only on change and unregisters itself after N seconds (keep the handle on `builtins`), then read `h.log(pattern=...)`.

- **Sockets:** `SkeletalMeshSocket.socket_name` / `bone_name` are read-only from Python and ObjectToolset, so a new skeleton/mesh socket can't be named by script (an unnamed one gets created — reload the package with `EditorLoadingAndSavingUtils.reload_packages` to drop it). Ask the user to add it in the Skeleton editor (30 s); moving/rotating an existing socket works (`set_editor_property('relative_location'/'relative_rotation')` on `mesh.find_socket(name)`, then `h.save` its outer — the skeleton if the socket lives there).
- **Static mesh build scale** set via `StaticMeshEditorSubsystem.set_lod_build_settings(build_scale3d=...)` is stored but the mesh is not rebuilt (bounds unchanged). Scale on the component instead.
- **Saving while PIE runs:** `EditorAssetLibrary.save_loaded_asset` returns False; `h.save` (`save_packages`) works.
- **BP components:** CDO `get_components_by_class` is empty for SCS components — use `SubobjectDataSubsystem.k2_gather_subobject_data_for_blueprint` + `SubobjectDataBlueprintFunctionLibrary.get_object(get_data(h))`; add one with `add_new_subobject(AddNewSubobjectParams(parent_handle, new_class, blueprint_context))` + `rename_subobject`. To check where things really end up, spawn the BP class far below the map with `EditorActorSubsystem.spawn_actor_from_class`, read socket/world positions, destroy it.
- **Copied GA keeps the source's tags:** a duplicated collect/grant ability inherited `ActivationBlockedTags = Weapons.Axe`, which the source's GE had already granted — it silently never activated. Check `activation_blocked_tags` and the GE class after any GA duplicate. Blueprint variables with spaces (`Gameplay Effect Class`) can't be read by `h.cdo` (camelCase); use `cdo.get_editor_property('Gameplay Effect Class')`.
- **New gameplay tag without restart:** `await h._call('GameplayTagsToolset.GameplayTagsToolset.AddTag', tagName=..., devComment=..., tagSource='DefaultGameplayTags.ini')` (keyword args; writes the ini).
- **Sketchfab/Fab glTF packs** arrive as one merged mesh. Split by connected components grouped along an axis, write one .gltf per part, import with `AssetImportTask` (Interchange, 1 glTF unit = 1 m → cm). Find the handle with a fine width profile along the length (guard = widest slice).

- **Compile after `h.set_props` on a Blueprint CDO** (2026-12-22): instances are built from a property list made at compile time, so values written later show up in `h.cdo` but not in the game (ability ran once, no owned tag, log `instanced ability is missing`). Order: `dsl_write` → `set_props` → `h.compile` → `h.save`.
- Python API gaps met 2026-12-15 (each cost a failed round trip): `AnimBlueprint` has no `parent_class`; `Blueprint` has no `implemented_interfaces` (check an interface by `h.dsl_grep(bp, 'FuncName')`); a `GameplayTag` has no `tag_name` attribute (`str(tag.export_text())` gives `(TagName="X")`); `h.log` takes `n=`, not `max_entries=`. Check unfamiliar attributes with `[p for p in dir(obj) if 'x' in p]` inside the same script instead of a separate probe call.
- Notify investigation shortcut: `AnimationLibrary.get_animation_notify_events_for_track(anim, track)` → per event `notify_name`, `notify` / `notify_state_class` (object or None = named skeleton notify), times via `get_anim_notify_event_trigger_time/duration`. Do this in one script for the old and new montage side by side before copying anything.

### Levels and asset packs (2026-12-21, building a town map)

- **Level screenshots:** `h.shots([(name, (x,y,z), (pitch,yaw)), ...], dir)` + `python <skill>/scripts/shots_sheet.py <dir> <count>` in the same message, then one Read of the sheet. Works without window focus; `take_high_res_screenshot` silently saves nothing then (3 lost rounds). A second `h.shots` call while one runs is queued. If this `scripts/` folder has no `shots_sheet.py`, the installed plugin is older than the repo: tell the user to update it, don't hand-write a wait loop (done 9 times in one task, 2026-12-22).
- **Textures from files:** `h.import_textures({'T_X_Color': (png, 'color'), 'T_X_ORM': (png, 'masks')}, folder, 1024)`. A mesh that looks like a grey/white checker while `mat_diagnose` is clean = texture stuck on its placeholder (`blueprint_get_size_x()` 32): `EditorLoadingAndSavingUtils.reload_packages`. Finding that took 6 rounds (2026-12-22).
- **Random branch in an ability (attack picked by `RandomInteger`):** to test one branch, `h.dsl` → replace the random node with a number in the text → `h.dsl_write(..., do_save=False)` → PIE → write the original text back and save. Don't repeat PIE runs hoping for the right roll.
- **Deleting many assets:** `delete_asset` in a loop takes about 1 s each (383 meshes: several minutes). Check `get_referencers` first, start it, end the message and wait for the notification; don't poll the disk.
- **A new prop's front side** is unknown until seen: take 4 shots around one instance before placing dozens.
- **Migrating part of a pack:** process a copy in a scratch project headlessly (`UnrealEditor-Cmd <uproject> -run=pythonscript -script=<abs> -nullrhi -unattended`), then copy the files in. `TextureAssetActionsBlueprintFns.resize_texture_source(tex, 2048)` cut 8.3 GB to 3.1 GB. Get dependencies from the asset registry (`get_dependencies`), not from strings in the .uasset: a name ending in `_<n>` (`Bush_1`) is stored as `Bush` + number and gets missed.
- Never resave a mesh while one of its materials is missing: the slot is saved as None. The open editor locks loaded .uasset files, so such a mesh can't be overwritten on disk; reassign with `mesh.set_material`.
- **Components added by script** (`add_new_subobject`, HISM included) get `BlockAllDynamic` = `WorldDynamic`. Code that accepts only `WorldStatic` ignores such walls: call `set_collision_profile_name('BlockAll')` (2026-12-22).
- **Copying actor transforms:** export quaternions at full precision and set `transform.rotation = quat`. Rounded to 4 digits and passed through `quat.rotator()`, pieces pitched by 90° turn the wrong way (roofs moved off their buildings).
- **Instanced foliage:** a wind material that uses `ObjectPositionWS` moves instances by their distance from the component's origin, so trees float. Set `evaluate_world_position_offset` to False on the HISM or split it into small components. Check at least two moments in time: the offset oscillates.
- Trees bare from ~150 m while near ones are fine: the leaf mask vanishes in lower mips. Neither Nanite nor `do_scale_mips_for_alpha_coverage` fixed it; `TMGS_NO_MIPMAPS` on a copy of the texture did.
- `MaterialEditingLibrary.get_used_textures` takes a Material, not a MaterialInstance. For an instance read `mi.get_editor_property('texture_parameter_values')`. Check the texture's name before using it: `MI_Concrete_Ground_Tiles_A` holds plain concrete, no tiles.

### Generated meshes, materials and level travel (2026-12-22, building a city from map data)

- **Many meshes from one .glb** (400 in one import): `InterchangeManager.import_asset(folder, source, ImportAssetParameters)` with an `InterchangeGenericAssetsPipeline` in `override_pipelines` (`mesh_pipeline.build_nanite`, `material_pipeline.import_materials=False`; slot names still come from the glb materials). Working example: BansheeScream `Content/Python/build_pancevo.py`.
- Re-importing such a .glb did **not** replace existing meshes, `replace_existing` included. Delete the mesh first with another level open. A .glb with a single mesh is imported under the **file name**, not the mesh name: rename it.
- PNG pixels with alpha 0 most likely get their RGB repainted on import (a mask was unreadable until alpha was raised; the cause was not isolated). In a packed RGBA mask keep alpha above 0 everywhere (e.g. 128..255) and remap it in the material.
- `connect_material_expressions` returns False on a wrong pin name: check it and print `get_material_expression_input_names(e)`. The Noise position pin is not called `Position`: pass `''` (first input).
- A Blueprint variable can't hold a World soft reference through `AddVariable`; use a `Name` with the full map path and `GameplayStatics.OpenLevel`.
- DSL: write members as `` `self.X` `` everywhere, also in `(set `self.X` true)`; a bare name fails. An `if` body takes several statements directly, no `(seq ...)`.
- `h.pie_probe` is for one world. To test level travel, use a slate tick that re-reads `UnrealEditorSubsystem.get_game_world()` every frame and logs world name + pawn position.

## 5. Safety

Ask the user before creating, changing or deleting project assets. Test risky writes on a scratch Blueprint in `/Game/__ClaudeScratch` and delete the folder afterwards. After any change, update the project docs (the `ue-doc-sync:bp-doc-sync` skill, if installed).

## 6. Token economy in the editor

The general rules are in `token-economy:token-economy`; these are the ones for editor work (moved here 2026-12-21). Batching (§1) saves the most. When a single direct call is enough:

- Graph logic → `BlueprintDslToolset.Read` with a `scope` (`'EventGraph'` or `'Graph/Entry'`). Use `GetNodeInfos` only for 1–3 nodes or for unwired nodes.
- `FindNodeReferences` with a specific query (exact function name), never a broad word like "SpawnActor" (that returned ~60 entries).
- `ObjectToolset.GetProperties` with an explicit property list; `ListProperties` always with `nameFilter`.
- `describe_tools` for the 1–3 tools you need, not `describe_toolsets` with schemas.
- Never call `list_toolsets` / `describe_toolsets` for orientation: one call returned ~48k chars. The common toolsets are listed in §2.
- `Engine.LogSubsystem.GetLogEntries` with `logCategory`/`pattern` and a small `maxEntries`. Search for problems (`Warning|Error|Failed`, the `h.log` default) — unfiltered categories like `LogTexture`/`LogShaderCompilers` are mostly build noise.
- Ask for the exact field, not the whole struct: `burstEffects.burstParticles` or a value pulled in Python, never all of `burstEffects` (one GameplayCue's struct dump was ~3 KB for one asset path).

Diagnose cheaply first:

- Runtime visual bug ("effect looks wrong / appears on characters"): first `h.live_fx()` in PIE to see what is actually active, then theorise. A guess built from asset scans cost two scripts and a wrong answer before one live check found the culprit.
- Runtime logic bug that needs several hypotheses tested: instrument **all** candidate points in one write and run PIE once (`h.pie_test()` → background `sleep` → `h.pie_log()`), instead of one probe per hypothesis. One "hits don't register" hunt took ~12 PIE cycles × 4 round trips at ~250k context ≈ 38M tokens of cache read; the answer was one stray exec link.
- Broken material: one `h.mat_diagnose(path)` instead of walking nodes step by step.
- "Is feature X in": after the backlog/status doc, re-check in the editor only the items in question, in one script (`h.referencers` + `h.dsl_grep`).
- Rebuilding lists in `docs/BLUEPRINT_MAP.md` from data you already fetched is a good job for a Haiku subagent (pass the data in). Keep Blueprint/GAS diagnosis and every editor call on the main model: editor calls run one at a time anyway.
- Async editor calls make a side session end many turns while it waits, and each one wakes the parent session: start editor work of its own as a separate session, not from a long one.
