# Rebuilding a graph with `BlueprintDslToolset.Write` (verified 2026-12-13)

Faster than `CreateNode`/`connect` for anything beyond a few nodes. Keep the DSL in a scratch file, `open()` it inside one `execute_python` and use the helper:

- `await h.dsl_write(pkg, dsl_file)` = Write + compile + save-if-clean in one call (returns `{'error'}` or `{'warnings','compile','saved'}`). A failed Write changes nothing and names the failing line.
- `await h.schemas(pkg, [types])` = Schema of several node types at once. Check every unfamiliar node with it **before** the first Write: on one ability rework three Writes failed on things a schema check would have shown, each a full editor round trip.

Rules and traps:

- `Schema` needs `assetPath` + `nodeType` (e.g. `'KismetSystemLibrary.CapsuleTraceSingle'`).
- HitResult has no struct `break` — use `` `GameplayStatics.BreakHitResult` `` and bind outputs in order (bBlockingHit, bInitialOverlap, Time, Distance, Location, ImpactPoint, …).
- When a call's target is itself a nested call, write ``:`self` (...)`` explicitly — positionally the value lands on the next pin (seen on `GetAttachedActors`, `SetMovementMode`).
- New member variables: `BlueprintToolset.AddVariable` (`typeName` worded like the editor: `"Array of Actor Object Reference"`; `options.defaultValue`), then `SetVariableInstanceEditable` (`h.add_vars` does both). They appear on the CDO only after compile.
- **A statement after a latent node that has handlers (`(:`OnFinish` ...)`) is NOT wired to its `then`** — the writer chains it after the last exec of the handlers (a montage ended up after the movement-finish handler). To run something right after the node starts, put it in an explicit ``(:`then` ...)`` handler, then verify with `h.nodes` (`then <-> ...`) or `h.exec_links`.
- `h.compile` on a character Blueprint placed in levels can raise `Accessed None ... (in BP_X_C_N.ExecuteUbergraph...)` even when the compile is clean. It is a script error from level instances during reinstancing, not a compile error. Check with `unreal.BlueprintEditorLibrary.compile_blueprint(bp)` + `bp.get_editor_property('status')` (`BS_UP_TO_DATE`), then `h.save`.
- `ACharacter::SetAnimRootMotionTranslationScale` is not a UFUNCTION, so the DSL can't call it. Control root-motion distance with `Montage_SetPosition` / play rate, or add a BlueprintCallable wrapper in the project's character class.
- GameplayCueNotify (Burst/Looping) placement `AttachToTarget` on a Character attaches to the **Mesh**, not the capsule (`CueParameters.TargetAttachComponent` overrides). Hiding the mesh with `propagate` hides the cue's effects too. Use `DoNotAttach` + the cue `Location` for effects that must outlive a hidden body.
- `K2_OnEndAbility` is an override entry (`(event `self.K2_OnEndAbility` (params (bWasCancelled)) ...)`), not a callable node.

- **Writes upsert per entry** (verified 2026-12-14): only the events/functions present in the text are replaced; every other entry is kept (each one yields a "kept (writes upsert)" warning, which `h.dsl_write` filters out). So adding one input event or replacing one event body is safe on a big character graph — no need to round-trip the whole EventGraph. Delete an entry with `(event X :!delete)`.
- `(fn X ...)` fails with `fn-graph-missing` unless graph `X` exists: create it with `h.add_functions(pkg, [names])`, then write with `scope=''` (whole Blueprint).
- Defaulted params are omitted on read-back (`(self.ArrangeWeapons false)` = `false false`), not lost.
- Prefer shared functions over repeated node chains: one `AttachWeapon(Weapon, Socket)` + one `ArrangeWeapons(...)` replaced attach chains in four events (user preference: reuse code, avoid duplicated nodes/functions).
- Call another Blueprint's function by its package path: `` (`/Game/.../BP_X.FuncName` (cast `/Game/.../BP_X` obj) args...) `` (verified from a GA calling the character, 2026-12-15). Math operators are `` `Utilities|Operators|Greater(>)` ``, `` `Utilities|Operators|Subtract` ``, `` `Utilities|Operators|Add` `` (the `KismetMathLibrary.Greater_DoubleDouble` names resolve to these); read-back shows them as `>`, `-`, `+`, `mod`.
- **Read hides extra exec links.** An exec input fed from several places is printed once; a second link (e.g. a custom-event call's `then` also wired into an `EndAbility` chain) does not show up, and re-writing such an event can create one. After writing an event with latent nodes, list the exec links of the nodes in its tail (`h.nodes(graph, with_pins=True)`, look at `in` lists with several sources). Found 2026-12-15: an ability ended itself right after `Reaction`, silently dropping every hit event.
- To change one expression inside a big event: read the event, cut the balanced `(...)` after a known prefix in Python, wrap it, write only that event back; keep the original text in a file for rollback and compare handler counts after.
- Text from `Read` does not always write back: a `(select … :!type "AnimMontage Object Reference")` was refused (`type-meta-not-applicable`) on one ability and accepted on its copy (2026-12-21). For a small change edit pins or links instead.
- Bind names are unique per event, nested handlers included: `_asynctaskproxy` twice gives `duplicate-bind-name`.
- Comparing an enum returned by a node with `==` takes its **number**, not its name: `"ECR_Block"` was refused (`pin-value-rejected`), `2` works. An enum name as a node's own argument (`"ECC_Pawn"`) is fine.
- When a PIE test follows the write in the same script, call `h.dsl_write(..., strict=True)`: without it a refused write only returns an error and the test runs on the old graph (one lost run, 2026-12-22).
