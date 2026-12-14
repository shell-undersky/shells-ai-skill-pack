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
