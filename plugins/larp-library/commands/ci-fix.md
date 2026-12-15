---
description: "Debug and fix a CI test failure. Paste the pytest output as the argument."
---

Debug and fix a CI test failure. Paste the pytest output as the argument.

$ARGUMENTS

## Algorithm — follow exactly, no skipping steps

### Step 1 — Read the failing test in full
Do NOT guess from the test name. Read the entire test function:
- all fixtures it uses
- all assert statements
- setup / teardown

### Step 2 — Read the endpoint + its full call chain
Trace every function called by the endpoint the test hits. Read each one.

### Step 3 — Find similar working code nearby
Look for a passing test that does something similar — same fixture pattern, same endpoint family.
The fix pattern almost always already exists in the codebase.

### Step 4 — Form ONE hypothesis based on what you read
Not from framework knowledge — from the code you just read.

## Error-type shortcuts

| Error | Where to look first |
|-------|-------------------|
| `422` on GET with no body | Endpoint response serialization error — read what the endpoint *returns*, not what it receives |
| `FK violation` in test helper | Find a similar fixture (e.g. `make_message`) — the `await db.flush()` pattern is already there |
| `TypeError` in httpx client | Check `requirements-test.txt` — httpx 0.27 removed `json=` from DELETE; use `client.request("DELETE", url, json=...)` |
| `401` where `403` expected | `HTTPBearer` returns 403 (not 401) when Authorization header is absent |
| `attached to a different loop` | Check `pytest.ini` — need both `asyncio_default_fixture_loop_scope = session` AND `asyncio_default_test_loop_scope = session` |

## After fixing

Run the arch-check table before committing:

| changed file | arch file | updated? |
|---|---|---|
| `backend/tests/...` | `docs/plans/testing-plan.md` + `docs/plans/how-to-test.md` | yes/no |

Every test-file commit = patch bump for Backend.
