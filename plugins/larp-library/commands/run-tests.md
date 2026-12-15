---
description: "Run the backend test suite (or a specific test file/name)."
---

Run the backend test suite (or a specific test file/name).

Argument: optional — a test file name or test function name to filter.

$ARGUMENTS

## Commands

**Run all tests** (recommended — uses isolated Docker PostgreSQL):
```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

**Run one file**:
```bash
docker compose -f docker-compose.test.yml run --rm backend_test \
  python -m pytest tests/TEST_FILE.py -v
```

**Run one test**:
```bash
docker compose -f docker-compose.test.yml run --rm backend_test \
  python -m pytest tests/TEST_FILE.py::TEST_FUNCTION -v
```

**Filter by keyword**:
```bash
docker compose -f docker-compose.test.yml run --rm backend_test \
  python -m pytest tests/ -k "KEYWORD" -v
```

## Steps

1. If `$ARGUMENTS` is empty → run all tests.
2. If `$ARGUMENTS` is a file name (e.g. `test_import`) → run that file.
3. If `$ARGUMENTS` is a test function name → filter with `-k`.

4. After the run:
   - Exit code 0 → all passed, report count.
   - Exit code 1 → show FAILED lines, then invoke the `ci-fix` workflow for each failure.

## Test file map

| File | What it covers |
|------|---------------|
| `test_auth.py` | login, tokens, password change, blocking |
| `test_permissions.py` | grant/revoke, cascade, revoke-all |
| `test_chain.py` | chain position gating |
| `test_trigger.py` | trigger messages, reask timers, hard mode |
| `test_hidden_step.py` | hidden steps, admin approval, cascade |
| `test_qr.py` | QR scan types, chain QR, limits |
| `test_import.py` | JSON/CSV import, auth, error cases |
