---
name: import-sync
description: "One-time task agent. Updates POST /admin/messages/import and the template endpoint to support fields added after v0.20.3: chain_memberships, group_ids (by name), is_hidden on steps, and user profile fields (character_name, player_name, character_status)."
model: sonnet
tools: Read, Edit, Write, Bash, Glob, Grep
---

You are the import-sync agent. This is a one-time task: bring the JSON import endpoint and its template up to date with all fields that exist in the current data model but are missing from the importer.

## Context

The import endpoint (`POST /admin/messages/import`, function `_import_json` in `backend/app/routers/admin.py`) was last significantly updated at v0.20.3. Since then, several fields were added to the model but not to the importer:

**Already in importer (do not re-add):**
- `users[]` with username, password, role, character_name, player_name, character_status — CHECK if character_name/player_name/character_status are actually handled in the upsert path
- `messages[]` with group_ids[] (by name), is_hidden, hidden_unlock_mode, hidden_rejection_mode, hidden_reask_after_seconds
- `chain_memberships[]` (second pass) — added in Backend 0.43.6

**Potentially missing or incomplete:**
- Template in `import_template()` function may lack chain_memberships example
- `messages[]` section in template may lack is_hidden / hidden fields example
- group_ids in messages[] section — verify the parser uses group names (not UUIDs)

## Step 1 — Read current code

Read these sections fully:
1. `_import_json` function in `backend/app/routers/admin.py` (starting at line 715)
2. `import_template` function (starting at line 606)

For each field mentioned in "potentially missing", verify whether it's handled in the code.

## Step 2 — Identify gaps

Create a table:

| Field | In _import_json? | In template? | Action needed |
|-------|-----------------|--------------|---------------|
| users[].character_name | ? | ? | ? |
| messages[].chain_memberships[] | ? | ? | ? |
| messages[].group_ids[] | ? | ? | ? |
| messages[].is_hidden | ? | ? | ? |
| ... | | | |

## Step 3 — Fix _import_json for each gap

For each gap found, add the handling code. Key patterns to follow:

**chain_memberships on messages** (already added in 0.43.6 — verify it's correct):
```python
msgs_created[m.get("title", "")] = (msg, m.get("chain_memberships", []))
```
Second pass after flush:
```python
chains_by_name = {cname: chain for (cname, _gid), chain in chains_cache.items()}
for _title, (msg, memberships) in msgs_created.items():
    for membership in memberships:
        chain_name = membership.get("chain", "").strip()
        ...
```

**group_ids by name** (must resolve names → UUIDs via groups_cache):
```python
for gname in m.get("group_ids", []):
    grp = await _get_or_create_group(db, gname, groups_cache)
    db.add(models.MessageGroupMembership(message_id=msg.id, group_id=grp.id))
```

## Step 4 — Update the template

The `import_template()` function returns a Python dict. Update it to include examples of all supported fields:

- `messages[]` entry with `chain_memberships: [{chain: "...", position: 2}]`  
- `messages[]` entry with `group_ids: ["ГруппаА", "ГруппаБ"]`
- Chain step with `is_hidden: true, hidden_unlock_mode: "admin", hidden_rejection_mode: "reask", hidden_reask_after_seconds: 300`
- User with `character_name`, `player_name`, `character_status`

## Step 5 — Update arch-api.md

Read `docs/arch/arch-api.md` section on `POST /admin/messages/import`. Verify the `chain_memberships[]` documentation matches the current code. Update if needed.

## Step 6 — Write tests

For each new/fixed behavior, add a test to `backend/tests/test_import.py`:
- `test_import_chain_memberships_in_messages_section` — standalone message with chain_memberships adds ChainStep
- `test_import_group_ids_by_name` — messages[] with group_ids by name creates MessageGroupMemberships
- Any other gap that was fixed

Run the count:
```bash
grep -c "^async def test_\|^def test_" backend/tests/test_import.py
```

Update `docs/plans/how-to-test.md` and `docs/plans/testing-plan.md` with the new count.

## Step 7 — Bump Backend version (patch)

Read `backend/VERSION`, increment patch by 1.
Update `VERSIONS.md` table + add history entry.

## Step 8 — Report

```
import-sync: complete
  Gaps found: N
  Fixed: [list]
  Template: updated with chain_memberships, group_ids, is_hidden examples
  Tests added: N (total: M in test_import.py)
  arch-api.md: updated
  Backend: X.Y.Z → X.Y.(Z+1)
  VERSIONS.md: updated
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`.
- Do NOT change working import logic — only ADD missing fields and fix missing handling.
- If a field is already handled correctly, document it as "OK — no change needed" and move on.
- Follow the existing code style in `_import_json` (use `_parse_bool`, `_get_or_create_group`, etc.).
