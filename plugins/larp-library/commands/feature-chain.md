---
description: "Add or modify a chain-related feature (chain steps, branch points, position gating, hidden steps)."
---

Add or modify a chain-related feature (chain steps, branch points, position gating, hidden steps).

$ARGUMENTS — brief description of what to add or change

## Steps

### 1. Read arch-chains.md first — mandatory

```
docs/arch/arch-chains.md
```

Chains have non-obvious invariants. Never implement chain logic from intuition.

### 2. Core invariants — never violate these

**Source of truth:**
- `chain_steps` table = the authoritative list of steps and their order
- `messages.chain_id` + `messages.chain_position` = cache of the *primary* chain only, for mobile backward compatibility
- Never read step order or chain membership from `messages` columns. Always query `chain_steps`.

**Primary chain:**
- Each message can belong to multiple chains (via `chain_steps`)
- The "primary" chain is the one stored in `messages.chain_id` — it's whichever chain was attached first
- Mobile clients use `chain_id`/`chain_position` from `MessageOut` — this must always reflect the primary chain

### 3. Add / Delete / Reorder rules

**Adding a step to a chain:**
```
INSERT INTO chain_steps (chain_id, message_id, position)
IF messages.chain_id IS NULL:
    UPDATE messages SET chain_id=..., chain_position=...
```
Only set `messages.chain_id` if the message has no primary chain yet.

**Deleting a step:**
```
DELETE FROM chain_steps WHERE chain_id=... AND message_id=...
IF this was the primary chain:
    SELECT next chain_id from chain_steps for this message
    UPDATE messages SET chain_id=next (or NULL), chain_position=next_pos
```

**Reordering steps:**
```
UPDATE chain_steps SET position=... WHERE ...
IF reordering the primary chain:
    UPDATE messages SET chain_position=... to match new position
```

### 4. Permission cascade rules

- Granting permission to step 1 of a chain → cascades automatically to steps 2, 3, … (up to but not including any hidden step)
- Hidden step blocks cascade — cascade resumes only after admin approval of the hidden step
- Revoking step N revokes steps N+1, N+2, … (cascade revoke forward)
- QR access: cascade runs from step 1 only, not from a mid-chain QR scan

### 5. Position gating (what the player sees)

A step at position N is visible to a player if and only if:
- Player has permission for that step, AND
- Position = 1, OR position > 1 AND the previous step has been marked as read by this player

Never expose step N if step N-1 hasn't been read. This is enforced in `GET /messages` query.

### 6. Hidden steps

- A hidden step is never returned in `GET /messages` to the player
- When player reads the step before a hidden step (`POST /messages/{id}/read`), the backend automatically creates a pending admin approval request
- After admin approves → permission granted + cascade continues
- Reask mode: if configured, creates a new request after a timer if player re-reads the trigger

### 7. Branch points

- One branch point per chain (stored in `chain_branch_points` + `chain_branch_options`)
- Each option has a `subchain_id` pointing to a separate chain
- Player selects a branch → `user_chain_choices` records the choice → that subchain becomes visible

### 8. Update arch docs

Any behavioral change → update `docs/arch/arch-chains.md` in the same commit.
If the chain API contract changes → also update `docs/arch/arch-api.md`.
If new DB table/field → also update `docs/arch/arch-db.md`.

Run `/arch-check` before committing.

### 9. Write tests — mandatory, run `/write-tests`

After the feature works, invoke:

```
/write-tests <chain feature description>
```

Target file depends on what changed:
- Position gating → `backend/tests/test_chain.py`
- Permission cascade / revoke → `backend/tests/test_permissions.py`
- Hidden step flow → `backend/tests/test_hidden_step.py`
- New behaviour → create `backend/tests/test_<feature>.py`

Always test the full cascade chain: grant step 1 → verify steps 2+ visible → revoke → verify steps 2+ hidden.
Include tests in the **same commit** as the implementation.
