---
description: "Add a new backend API endpoint or feature to the FastAPI backend."
---

Add a new backend API endpoint or feature to the FastAPI backend.

$ARGUMENTS — brief description of what to add (e.g. "endpoint to list user sessions")

## Steps

### 1. Read context first

Read in parallel:
- `docs/arch/arch-api.md` — existing endpoints; confirm the feature doesn't already exist
- `docs/arch/arch-db.md` — existing tables and fields
- `docs/arch/arch-backend.md` — architectural rules, SQLAlchemy gotchas

If the feature involves chains: also read `docs/arch/arch-chains.md`.

### 2. Locate the right router file

| Feature area | Router file |
|---|---|
| Auth, login, tokens | `backend/app/routers/auth.py` |
| Player-facing messages, QR scan, read | `backend/app/routers/messages.py` |
| Admin: users, permissions, messages, import | `backend/app/routers/admin.py` |
| Chain management | `backend/app/routers/chains.py` |
| Bug reports | `backend/app/routers/bug_reports.py` |

### 3. Implement

Order matters for FK deps:

1. **Schema** (`backend/app/schemas.py`) — add Pydantic request/response models
2. **Model** (`backend/app/models.py`) — add new table or field only if needed
3. **Router function** — add the endpoint; follow patterns in the same file

### 4. Critical SQLAlchemy / FastAPI rules

- **FK flush order**: when creating multiple related objects, `await db.flush()` after each parent before inserting child. Batch flush doesn't guarantee FK order.
- **`HTTPBearer(auto_error=True)` returns 403**, not 401, when Authorization header is absent. Tests must assert 403 for missing-token cases.
- **`aliased()`** is required for correlated EXISTS subqueries (e.g. checking a related record exists for each row). Plain JOIN produces wrong results.
- **`ResponseValidationError`** causes FastAPI to return 422 on GET endpoints when the *response* doesn't match `response_model`. If you get unexpected 422s, the problem is the return value, not the request.
- **`text().bindparams()`** for raw SQL with parameters. Never f-string SQL.
- **Presigned S3 URLs** expire in 1 hour — never cache them in the response model.

### 5. Write tests — mandatory, run `/write-tests`

After the implementation compiles and works, invoke the `/write-tests` skill:

```
/write-tests <feature name or endpoint>
```

The skill will read conftest, follow existing patterns, and produce the test file.
Include tests in the **same commit** as the implementation code — never in a separate commit.

Always test at minimum:
- Happy path (200/201)
- Auth: non-admin gets 403; no token gets 403
- Edge cases specific to this feature

### 6. Update arch docs and version

Run `/arch-check` before committing. Required updates:
- New/changed endpoint → `docs/arch/arch-api.md`
- New/changed table or field → `docs/arch/arch-db.md`
- Business logic changes → `docs/arch/arch-backend.md`
- New tests added → `docs/plans/testing-plan.md` + `docs/plans/how-to-test.md`

Bump `backend/VERSION`:
- New feature → +0.1.0 (minor)
- Bug fix → +0.0.1 (patch)
- Tests only → +0.0.1 (patch)

Update `VERSIONS.md` history entry.
