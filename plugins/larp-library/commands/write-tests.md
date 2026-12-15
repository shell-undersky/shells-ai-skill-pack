---
description: "Write automated tests for a given feature, endpoint, or component."
---

Write automated tests for a given feature, endpoint, or component.

$ARGUMENTS — what to test (e.g. "test_gametech", "mobile message model", "E2E create plot")

## Step 0. Identify the test type

From `$ARGUMENTS` determine where tests go:

| Keyword | Type |
|---------|------|
| `test_*.py`, endpoint name, backend feature | **Backend (pytest)** |
| mobile, dart, flutter, model, screen | **Mobile (flutter test)** |
| e2e, playwright, admin ui, web | **Playwright E2E** |

If ambiguous — ask before writing.

---

## Backend tests (pytest)

### 1. Read context

Read in parallel:
- `backend/tests/conftest.py` — available fixtures (client, admin, player, gametech, make_message, grant_permission)
- The existing test file that covers the same domain, if one exists
- The endpoint(s) under test in `backend/app/routers/`

### 2. Fixtures available

| Fixture | Gives |
|---------|-------|
| `client` | `httpx.AsyncClient`, DB wired in, rate limiter reset |
| `admin` | `(User, token)` role=admin |
| `player` | `(User, token)` role=user |
| `gametech` | `(User, token)` role=gametech |
| `make_message` | `await make_message(title=..., is_trigger=True, is_hidden=True, ...)` |
| `grant_permission` | `await grant_permission(message_id, user_id)` |
| `db` | raw `AsyncSession` for direct DB manipulation |

### 3. Write the tests

- All tests must be `async def test_*`
- One assert per test (or tightly related set)
- Always test: happy path + auth (403 non-admin, 403 no-token) + edge cases
- Use `await make_message()` rather than creating models directly
- After `await db.commit()`, call `db.expire(obj)` before re-querying to avoid stale selectinload cache
- Use `client.request("DELETE", url, json=...)` not `client.delete(url, json=...)` (httpx 0.27)

### 4. Count tests

Before writing the testing-plan update, count the actual tests:
```bash
grep -c "^async def test_\|^def test_" backend/tests/test_FILE.py
```

Write only the count returned by grep — never estimate.

### 5. Update docs

- `docs/plans/testing-plan.md` — add table of tests under correct section; update "Итого Backend" count
- `docs/plans/how-to-test.md` — add row to structure table with exact count; update total in header

Include docs in the same commit as the tests.

---

## Mobile tests (flutter test)

### 1. Read context

Read in parallel:
- The Dart file under test in `mobile/lib/`
- An existing test file in `mobile/test/` that covers adjacent logic

### 2. Patterns

- Tests in `mobile/test/*.dart`
- `group('description', () { test('name', () { ... }); });`
- No Flutter widget setup needed for pure-logic tests (utils, models)
- For `Message` model: `Message.fromJson({...})` — pass all required fields

Critical Mobile rule: any new field in `Message` requires updates in **three** places:
`fromJson` + `toJson` + `copyWith`. Test all three.

### 3. Count tests

```bash
grep -c "^\s*test(" mobile/test/FILE_test.dart
```

### 4. Update docs

- `docs/plans/how-to-test.md` — update the Mobile structure table and total
- `docs/plans/testing-plan.md` — update total Mobile count

---

## Playwright E2E tests

### 1. Read context

Read in parallel:
- `tests/e2e/admin-vite.spec.ts` — existing tests and helpers (`apiLogin`, `loginViaStorage`)
- `docs/arch/arch-web-admin.md` — element IDs, function names, state variables

### 2. Patterns

```typescript
async function apiLogin(request: APIRequestContext): Promise<string> { ... }

test.describe('section', () => {
  test('scenario_name', async ({ page, request }) => {
    const ts = Date.now();                        // for unique names
    const adminToken = await apiLogin(request);   // API setup
    // ... create data via API ...
    await loginAndWait(page);
    await page.click('#tab-btn-SECTION');
    // ... interact ...
    await expect(page.locator('#TABLE')).toContainText(name, { timeout: 8000 });
  });
});
```

- Always use `{ timeout: 8000 }` for table assertions (data loads async)
- Always use `{ timeout: 5000 }` for modal close assertions
- Search dropdowns: fill → `await expect(dropdown).toBeVisible()` → `.filter({ hasText: ... }).first().click()`
- Isolate data with `timestamp` suffix in names — tests share a real DB

### 3. Count tests

```bash
grep -c "^\s*test(" tests/e2e/admin-vite.spec.ts
```

### 4. Update docs

- `docs/plans/how-to-test.md` — update "Web Admin (Playwright E2E)" count in header and table
- `docs/plans/testing-plan.md` — update Playwright scenarios table

---

## Before committing

Print the arch-check table:

| изменённый файл | arch-файл | обновлён? |
|-----------------|-----------|-----------|
| `backend/tests/test_X.py` | `docs/plans/testing-plan.md` | да/нет |
| `backend/tests/test_X.py` | `docs/plans/how-to-test.md` | да/нет |

Then bump version:
- Backend test file changed → `backend/VERSION` +0.0.1 (patch)
- Mobile test file changed → `mobile/pubspec.yaml` +0.0.1 + `mobile/lib/constants.dart` same value
- E2E test changed → `admin-vite/package.json` + `admin-vite/src/version.ts` +0.0.1

Update `VERSIONS.md` history entry.

Commit prefix: `test:` (not `docs:` — test files are code, not docs)
