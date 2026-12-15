---
name: tdd-writer
description: Use this skill when asked to write, rebuild or extend a technical design document (TDD) for an Unreal project's implemented mechanics — "сделай ТДД", "write a TDD for what's done", "add the new mechanic to the TDD". Finds the mechanics in the project (docs, backlog, input bindings, abilities, C++), builds an outline for the user to confirm, then writes one TDD section per mechanic from verified facts.
---

# TDD writer

A TDD here describes **implemented** mechanics only: what the player sees, what the mechanic is built from, how it flows, its parameters, its limits and how to check it. Reference docs (variable tables, full graphs) stay in their own files; the TDD links to them instead of copying.

Three stages. Don't skip stage 2: the outline is the cheap place for the user to correct scope.

## 0. Where things are

From the project's `CLAUDE.md` (grep, don't read whole):
- `## Docs map` — the TDD file (row mentioning `TDD`), default `docs/TDD.md`; the reference docs to link.
- backlog/status doc (e.g. `docs/MECHANICS_BACKLOG.md`) and open work (`docs/TODO.md`).
- asset folders, main character Blueprint, helper module (`Content/Python/claude_bp.py`).

Language: write in the language of the existing TDD; if there is none, in the language the user writes in.

If a TDD already exists, list its headings (`grep -n "^## " docs/TDD.md`) — the job is then to **add or update** sections, not rewrite the file.

## 1. Find the mechanics

Cheapest sources first; stop as soon as the list is clear.

1. **Backlog/status doc** — items marked done/implemented. Read only the status lines.
2. **Docs headings** — `grep -n "^## \|^### " docs/*.md` (GAMEPLAY_SYSTEMS, ABILITY_SYSTEM, CPP_API). One heading ≈ one candidate mechanic.
3. **Recent work** — `git log --oneline -30`: commit titles name finished features that docs may not have caught up with.
4. **Editor cross-check** (only if the editor is open and 1–3 leave gaps) — one `execute_python` script, short output:

```python
import claude_bp as h; h.bind(call_tool)
import unreal
ar = unreal.AssetRegistryHelpers.get_asset_registry()
def names(path, prefix):
    return sorted(str(a.asset_name) for a in ar.get_assets_by_path(path, recursive=True)
                  if str(a.asset_name).startswith(prefix))
{'abilities': names('/Game/Blueprints/Abilities', 'GA_'),   # folders from CLAUDE.md
 'inputs':    names('/Game', 'IA_'),
 'bind':      await h.dsl_grep('/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter',
                               r'EnhancedInputAction|TryActivateAbilit')}
```

   Input action → ability pairs are the player-facing mechanics; an ability with no input/AI/notify caller is likely dead (check `h.referencers`) — leave it out and mention it.
5. **C++** — `grep -n "UCLASS\|UFUNCTION(Blueprint" Source/**/*.h` for gameplay classes.

Group into mechanics the way a designer would name them ("combo", "dash", "lock-on"), not one per asset. Several assets often make one mechanic (ability + notify + character function).

## 2. Build the structure — confirm with the user

Show a numbered outline, one line per mechanic: name, main parts, status (`done` / `done, untested` / `partial`). Mark what you'd leave out (partial, legacy, dead) and why. Ask once: "Пишу по этой структуре?" / "Write it with this outline?" — adjust and go.

Each mechanic section uses this skeleton (drop a block only if it is truly empty):

```markdown
## N. <Mechanic> (`<main asset or class>`)

**Для игрока / Player view.** bullets: input, what happens on screen, timings the player feels.

**Состав / Parts.** table `What | Where`: assets, functions, variables, tags, sockets.

**Поток / Flow.** numbered steps from input to result; name the function/ability at each step.

**Параметры / Parameters.** table `Parameter | Value | Effect` — tunable values with their current numbers.

**Правила / Rules.** non-obvious requirements that silently break the mechanic if missed (required notify, tag on a copied ability, socket naming).

**Ограничения / Limits.** known gaps, temporary solutions, untested parts.

**Проверка / Verification.** concrete PIE steps (and log lines/helpers) that show it works.
```

File header (new TDD only): title, one paragraph on what the TDD covers, links to the reference docs, link to the status doc, `Updated: <date>`. Sections separated by `---`.

## 3. Write

For each section:
- **Facts from the source of truth, not memory.** Numbers (durations, distances, defaults) come from docs written at change time or from one editor script per batch of mechanics (`h.cdo`, `h.dsl_grep`, `h.props_of`). If a value couldn't be checked, write it as unverified in **Limits**, don't guess.
- Gather all facts for all sections in as few scripts as possible (one per 3–5 mechanics), then write.
- Link, don't copy: "variables — see `BP_CHARACTER_SNAPSHOT.md`". Keep each section ≲ 60 lines.
- Short sentences, one fact per bullet; asset/function names in backticks.

Then:
- Register the TDD in `CLAUDE.md` `## Docs map` if it isn't there (row: finished feature → TDD).
- Link it from the backlog/status doc.
- Report: sections written/updated, what was left out and why, values marked unverified.

## Updating later

When a mechanic is finished in a later task, `ue-doc-sync:bp-doc-sync` routes the change here: add or update only that section, bump `Updated:`. Re-run the full stage 1 only when asked to rebuild the TDD.
