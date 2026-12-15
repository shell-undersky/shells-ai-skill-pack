---
name: gas-ability-audit
description: Use this skill when investigating a Gameplay Ability System (GAS) bug or auditing an ability/effect wiring in an Unreal project — e.g. "why doesn't this ability grant its tag", "trace what GA_X actually applies", "is this ability's effect wired correctly". Covers the MCP trace technique (unreal-mcp toolsets) and known blind spots.
---

# GAS Ability Audit

Technique for tracing a `UGameplayAbility` Blueprint end-to-end via the `unreal-mcp` server (`call_tool` with `BlueprintToolsets.*`, `GASToolsets.*`) to find where GameplayEffects/tags actually get applied, without misreporting false bugs.

## Procedure

1. **Pull the ability's graph** with `BlueprintDslToolset.Read` (whole graph as text) or `BlueprintToolset.GetGraph`/`GetConnectedSubgraph`/`GetNodeInfos` (node list + pin-level connections), starting from `ActivateAbility`. Don't infer wiring from node *position* — always read actual `connected_to` pin data.
2. **Follow the `execute`/`then` exec chain** node by node to the actual `ApplyGameplayEffectToSelf` / `ApplyGameplayEffectToOwner` / `TryActivateAbilitiesByTag` calls. Note any branches, delays, or loops along the way.
3. **Check for feedback loops**: an exec pin that loops back into an earlier node in the same chain (e.g. a `Delay` reroute feeding back into a `Sequence`'s own `execute` pin) means the ability re-triggers indefinitely — look for a missing `EndAbility` call.
4. **Check the `GameplayEffectClass` / ability-class pins** on each apply/activate node for a value.

5. **Class defaults** (Ability Tags, Activation Required/Blocked Tags, Instancing, Cost/Cooldown GE): `BlueprintToolset.GetDefaultObject` → `ObjectToolset.GetProperties`.
6. **Runtime check during PIE**: `AbilitySystemInspectorToolset.GetActiveTags/GetActiveEffects/GetGrantedAbilities` on the actor.

## Event sent but never handled (hits dropped, "no reaction")

If the sender clearly fires (e.g. a trace logs hits) but the ability's `WaitGameplayEvent` never reacts, first check that the ability is **still active** when the event arrives, before chasing tags or targets:
1. In PIE, `asc.are_ability_tags_blocked(<the ability's own tag>)` is true exactly while an ability that blocks its own tag is alive (`h.watch_montages(sec, blocked=('Input.X',))` logs it per frame). A drop to false right after some step = the ability ended there.
2. A print on `K2_OnEndAbility` (`bWasCancelled`) tells end vs cancel; prints on the montage task's `OnBlendOut`/`OnInterrupted` tell which pin.
3. List the exec **inputs** of the `EndAbility` chain with `h.nodes(graph, with_pins=True)`: an input fed from several nodes is shown once in DSL Read, so a stray link (here: a custom-event call's `then` → `EndAbility`) is invisible there.
Found 2026-12-15: `GA_Attack_1H_Melee` ended itself right after `Event.ChargeAttack`; every `Event.Melee.Hit` was dropped. Put all candidate prints in **one** write, not one probe per hypothesis.

## Tool notes (verified 2026-12-13 on unreal-mcp)

**Batch first:** run the trace as one `execute_python` script using `Content/Python/claude_bp.py` (setup: `unreal-mcp-core:unreal-mcp-editor` skill, §0) (`h.dsl`, `h.cdo`, `h.nodes`, `h.asc`) and return a short summary, instead of many separate tool calls. Header and helper list are in the module docstring.

The old UnrealClaude blind spots are **gone**: class defaults, GE modifiers, class-pin literals, local macro graphs and ExposeOnSpawn are all readable/settable, and any palette node (ASC calls, AbilityTasks, Break structs, SpawnActor) can be created. Full table, call format and helpers: the `unreal-mcp-core:unreal-mcp-editor` skill.

- `call_tool` takes `toolset_name` (e.g. `BlueprintToolsets.BlueprintToolset`) and a short `tool_name` (`GetNodeInfos`) separately.
- One call at a time — parallel calls are rejected while the editor is busy.
- `BlueprintDslToolset.Read` skips loose (unwired) nodes; use `FindNodes`/`GetNodeInfos` for those.
- **Still real (editor behaviour):** an existing `SpawnActorFromClass` node does not pick up a new ExposeOnSpawn pin, and can drop MCP-made links, after the spawned class is changed and recompiled. Re-check the spawn node's pins with `GetNodeInfos`; delete and recreate the node if the pin is missing.

## Reporting findings

State findings as "verified via tool read" vs. "inferred from graph layout." Class/object pin values and class defaults can now be read directly — no need to ask the user to check the editor panel for them.
