---
name: run-backend
description: "Run, smoke-test, or screenshot the LARP backend + admin panel. Use when asked to start the backend, verify the API is healthy, run smoke tests, check the admin panel, or confirm a fix works against the live stack."
---

The LARP backend is a FastAPI server + Postgres DB, orchestrated via Docker Compose. The admin panel (admin-vite, built into the backend image) is served by FastAPI at `/admin-ng/` (nginx maps `/admin/` to it). The smoke driver is `smoke.sh` — a curl script that checks health, login, messages, and the admin panel in sequence.

All paths below are relative to the repo root (`d:\Sources\LARPApplication\`).

## Prerequisites

- Docker Desktop running (Windows: start from taskbar or `Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"`)
- `.env` file at repo root with `LARP_DB_PASSWORD` and `LARP_JWT_SECRET` set
- `curl` and `python3` available in the shell (Git Bash / WSL for smoke.sh)

## Start (dev stack)

```bash
# From repo root — starts db + backend + web-admin + nginx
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
# Git Bash or WSL, from repo root:
bash .claude/skills/run-backend/smoke.sh http://localhost:8000
```

Checks: `/health` → login → `/admin/messages` → `/admin-ng/`. Exits 0 on all pass, 1 on first failure with error message.

Override admin password if changed from default:
```bash
ADMIN_PASS=yourpassword bash .claude/skills/run-backend/smoke.sh
```

Against stage server (port 8100 on EC2):
```bash
bash .claude/skills/run-backend/smoke.sh http://localhost:8100
```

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

Test files: `test_auth.py`, `test_permissions.py`, `test_chain.py`, `test_trigger.py`, `test_hidden_step.py`, `test_qr.py`, `test_import.py`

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
- **Admin password default is `admin123`** — must be changed before production. See `docs/plans/security-issues.md`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot connect to Docker daemon` | Start Docker Desktop, wait for engine to initialize (~30s) |
| `curl: (7) Failed to connect to localhost` | Stack not up yet — `docker compose up -d`, then wait for db healthcheck |
| `422 Unprocessable Entity` on GET | FastAPI `ResponseValidationError` — check what the endpoint returns, not the request |
| `test_import_requires_auth` fails with 403 vs 401 | Correct — `HTTPBearer` returns 403 when header absent. Assert 403. |
| smoke.sh: `no access_token in login response` | Admin user doesn't exist in DB, or wrong password. Run `init_db.py` to seed. |
