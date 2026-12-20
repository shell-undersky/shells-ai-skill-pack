---
name: run-backend
description: Run, smoke-test, or screenshot the LARP backend + admin panel. Use when asked to start the backend, verify the API is healthy, run smoke tests, check the admin panel, or confirm a fix works against the live stack.
---

The LARP backend is a FastAPI server + Postgres DB, orchestrated via Docker Compose. The admin panel (admin-vite, built into the backend image) is served by FastAPI at `/admin-ng/` (nginx maps `/admin/` to it). The smoke driver is `smoke.sh` — a curl script that checks health, login, messages, and the admin panel in sequence.

All commands run from the repo root.

## What works on the owner's Mac

Docker is not installed there (checked 2026-12-15), so `docker compose` commands below won't run. Don't install anything without asking. Use instead:
- **A server check** — smoke test against Stage, see below.
- **Backend tests** — write them, run `python3 -m py_compile` on changed files, and let CI run them.

Run `command -v docker` first: if it is there, the whole skill applies.

## Prerequisites (local stack)

- Docker running (Docker Desktop on a Mac: `open -a Docker`)
- `.env` file at repo root with `LARP_DB_PASSWORD` and `LARP_JWT_SECRET` set
- `curl` and `python3`

## Start (dev stack)

```bash
# db + backend (with the admin panel built in) + nginx
docker compose up --build -d

# Confirm healthy (wait ~20s for db healthcheck)
curl -sf http://localhost:8000/health
```

Ports after `up`:
| Service | URL |
|---|---|
| Backend (direct) | http://localhost:8000 |
| Full stack via nginx | http://localhost:8081 |
| Admin panel | http://localhost:8000/admin-ng/ (via nginx: `/admin/`) |

## Smoke test (agent path)

```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/run-backend/smoke.sh" http://localhost:8000
```

Checks: `/health` → login → `/admin/messages` → `/admin-ng/`. Exits 0 on all pass, 1 on first failure with error message.

Against Stage, from any machine:
```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/run-backend/smoke.sh" https://stage.larp-library.com/api
```
Without a password it checks only `/health` and the admin panel and says so. For the full check the user runs it in their own terminal, so that the password stays out of the chat and shell history:
```bash
read -rs ADMIN_PASS && export ADMIN_PASS
bash "${CLAUDE_PLUGIN_ROOT}/skills/run-backend/smoke.sh" https://stage.larp-library.com/api; unset ADMIN_PASS
```
The full check logs in as `admin`, so it adds a row to the login history. Don't run it against Prod unless the user asks.

## Run tests

```bash
# Full test suite in isolated Docker Postgres (no env vars needed):
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit

# Single test file:
docker compose -f docker-compose.test.yml run --rm backend_test \
  python -m pytest tests/test_auth.py -v

# Single test function:
docker compose -f docker-compose.test.yml run --rm backend_test \
  python -m pytest tests/test_auth.py::test_login_success -v
```

Test files: `ls backend/tests/test_*.py`; what each covers — `docs/plans/how-to-test.md`.

## Stop

```bash
docker compose down
```

## Gotchas

- **`LARP_DB_PASSWORD` not set → container exits immediately.** The backend container fails at startup with a Postgres connection error, not a helpful env var error. Check `.env` exists.
- **`docker-compose.stable.yml` build context.** The stable (stage) compose file uses `context: .` + `dockerfile: backend/Dockerfile` — not `build: ./backend`. If you see `COPY docs/ not found`, you're using an old version of the stage file.
- **`api()` JS helper always calls `res.json()`.** The `/admin/docs/regression` endpoint returns `text/plain` — use `fetch()` directly, not the `api()` helper, or you'll get a JSON parse error.
- **`HTTPBearer` returns 403, not 401,** when the `Authorization` header is absent entirely. Tests asserting 401 for missing-token cases will fail — assert 403 instead.
- **Test database is in-memory tmpfs** (`docker-compose.test.yml`). It is wiped on container stop — no leftover state between runs.
- **`admin123` is the admin password only locally** (empty dev database) and in E2E. Servers take it from `ADMIN_INITIAL_PASSWORD`. See `docs/plans/security-issues.md`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot connect to Docker daemon` | Start Docker, wait for the engine to initialize (~30s) |
| `curl: (7) Failed to connect to localhost` | Stack not up yet — `docker compose up -d`, then wait for db healthcheck |
| `422 Unprocessable Entity` on GET | FastAPI `ResponseValidationError` — check what the endpoint returns, not the request |
| `test_import_requires_auth` fails with 403 vs 401 | Correct — `HTTPBearer` returns 403 when header absent. Assert 403. |
| smoke.sh: `no access_token in login response` | Admin user doesn't exist in DB, or wrong password. Run `init_db.py` to seed. |
