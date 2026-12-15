---
description: "Add a new feature or UI element to the Web Admin panel (admin-vite: Vite + React + TypeScript)."
---

Add a new feature or UI element to the Web Admin panel (admin-vite: Vite + React + TypeScript).

$ARGUMENTS — brief description of what to add (e.g. "button to export users as CSV")

## Steps

### 1. Read context first

- `docs/arch/arch-web-admin.md` — pages, components, query keys, patterns
- Find the most similar existing page/component in `admin-vite/src/pages/` and follow its exact pattern

### 2. Where things live

| What to add | Where |
|---|---|
| New page | `admin-vite/src/pages/<area>/<Name>Page.tsx` + route in `src/main.tsx` + nav entry in `src/components/layout/TabNav.tsx` (admin) or `GametechLayout.tsx` (gametech) |
| Modal / reusable block | `src/components/ui/` or next to the page that owns it |
| API types | `src/api/types.ts` |
| UI strings | `src/store/lang.ts` — EN **and** RU (see the `i18n` skill) |
| Icons | `src/styles/icons.tsx` (flat inline SVG only) |
| Classes for buttons/inputs/tables/modals | `src/styles/tokens.ts` (`btn.*`, `input.*`, `table.*`, `modal.*`) |

### 3. Patterns and gotchas

- **Data:** TanStack Query — `useQuery({ queryKey, queryFn: () => apiFetch('GET', '/admin/...') })`; changes via `useMutation`, then `invalidateQueries` / `setQueryData` for the affected keys. Reuse an existing query key when the data is the same (e.g. `['users']`, `['open-requests']`).
- **Errors:** show `err.message` from `apiFetch` in a red line near the action.
- **Text:** every visible string through `t('key')`; no Cyrillic in `.tsx`.
- **Icons:** only flat SVG from `icons.tsx`; no Unicode glyphs or 3D emoji for icons. Row actions — icon button with a `title`.
- **Tabs inside a page:** same markup as `GametechPage` / `EnergyPage` / `RequestsPage` (`border-b-2`, active `border-blue-600 text-blue-600`).
- **Dates:** `parseServerDate()` from `src/utils/date.ts` — the backend returns naive UTC.
- **Images in message view:** lightbox, never `window.open()`.

### 4. New backend endpoint → wire it up

Call it with `apiFetch` from the page and add its request/response types to `src/api/types.ts`.

### 5. Write tests — mandatory, run `/write-tests` for each affected layer

**If a backend endpoint was added or changed:**
```
/write-tests <endpoint or feature name>
```
pytest: happy path, auth (403 non-admin / no token), edge cases. Same commit as the backend code.

**For the UI interaction itself:**
```
/write-tests E2E <feature description>
```
Adds a scenario to `tests/e2e/admin-vite.spec.ts`: API setup → `loginViaStorage` → UI interaction → assertion.

Skip E2E only for: CSS-only changes, text-only label edits, version bumps.

### 6. Update arch docs and version

Run `/arch-check` before committing:
- New page / component / state / pattern → `docs/arch/arch-web-admin.md`
- New UI strings → `node tests/i18n/check-strings.mjs` passes

Bump `admin-vite/package.json` **and** `admin-vite/src/version.ts` (same X.Y.Z):
- New feature → minor (+0.1.0)
- Bug fix / visual tweak → patch (+0.0.1)

Update `VERSIONS.md`. After the commit: `/i18n-aftercare`.
