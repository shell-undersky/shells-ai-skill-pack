---
name: phase-6-4-plots-userstats
description: "One-time task agent. Adds inline plot creation to ChainEditor and a user details/stats modal to UsersPage. Never commits."
model: haiku
tools: Read, Edit, Write, Bash, Glob, Grep
---

You are implementing Phase 6.4: Plots management + User stats in admin-vite.

Two independent tasks:
1. Inline plot creation in ChainEditor (when no plot exists, offer to create one)
2. User details modal in UsersPage (shows last_seen_at, platform, app version, character info)

## Task A: Inline plot creation in ChainEditor

### Step A1 — Read current ChainsPage and ChainEditor

```
Read admin-vite/src/pages/chains/ChainsPage.tsx
```

Find the plot dropdown (where `plot_id` is selected when creating/editing a chain). It loads plots from the query.

```
Read admin-vite/src/pages/chains/ChainEditor.tsx (or check if plot_id is in ChainsPage modal)
```

Find where plots are fetched and rendered in a `<select>`.

### Step A2 — Add inline create

In the component that has the plot `<select>`, add a "+" button next to it. When clicked:
1. Show a small inline text input (or use `window.prompt('Название сюжета:')`)
2. On confirm: POST /admin/plots with `{ name }` → PlotCreate type is `{ name: string }`
3. Invalidate the plots query so the new plot appears in the dropdown
4. Auto-select the new plot

Pattern (using prompt — simple, no new modal needed):
```tsx
const createPlotMutation = useMutation({
  mutationFn: (name: string) => apiFetch<PlotOut>('POST', '/admin/plots', { name }),
  onSuccess: (newPlot) => {
    queryClient.invalidateQueries({ queryKey: ['plots'] })
    setPlotId(newPlot.id)  // auto-select
  },
})

function handleCreatePlot() {
  const name = window.prompt('Название нового сюжета:')
  if (name?.trim()) createPlotMutation.mutate(name.trim())
}
```

Add button:
```tsx
<div className="flex gap-1 items-center">
  <select value={plotId ?? ''} onChange={(e) => setPlotId(e.target.value || null)} ...>
    <option value="">— без сюжета —</option>
    {plots.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
  </select>
  <button type="button" onClick={handleCreatePlot} className="text-xs px-2 py-1 border border-gray-300 rounded hover:bg-gray-50" title="Создать сюжет">+</button>
</div>
```

Check if `PlotOut` and `PlotCreate` are in `admin-vite/src/api/types.ts`. They should be: `PlotOut { id, name, created_at }`, `PlotCreate { name }`.

## Task B: User details/stats modal

### Step B1 — Read UsersPage

```
Read admin-vite/src/pages/users/UsersPage.tsx (lines 180-260 where user rows are rendered)
```

Find the action buttons column. Add a "Детали" button that opens a modal.

### Step B2 — Add details modal

The modal shows info already available in UserOut (no new endpoint needed):
- Username + role
- last_seen_at (formatted)
- last_platform + last_app_version
- character_name + player_name + character_status

Add state to UsersPage:
```tsx
const [detailsUser, setDetailsUser] = useState<UserOut | null>(null)
```

Add "Детали" button in the actions column (before "Изменить"):
```tsx
<button
  onClick={() => setDetailsUser(user)}
  className="text-gray-500 hover:underline text-xs"
>
  Детали
</button>
```

Add modal JSX at the bottom of the return (after the existing modals):
```tsx
{detailsUser && (
  <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={() => setDetailsUser(null)}>
    <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-sm" onClick={(e) => e.stopPropagation()}>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-lg font-semibold">{detailsUser.username}</h2>
        <button onClick={() => setDetailsUser(null)} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
      </div>
      <dl className="space-y-2 text-sm">
        <Row label="Роль" value={detailsUser.role} />
        <Row label="Последний вход" value={detailsUser.last_seen_at ? new Date(detailsUser.last_seen_at).toLocaleString('ru') : '—'} />
        <Row label="Платформа" value={detailsUser.last_platform ?? '—'} />
        <Row label="Версия приложения" value={detailsUser.last_app_version ?? '—'} />
        <Row label="Персонаж" value={detailsUser.character_name ?? '—'} />
        <Row label="Игрок" value={detailsUser.player_name ?? '—'} />
        <Row label="Статус" value={detailsUser.character_status ?? '—'} />
      </dl>
    </div>
  </div>
)}
```

Define `Row` as a local function component inside UsersPage:
```tsx
function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <dt className="text-gray-500">{label}</dt>
      <dd className="font-medium text-right">{value}</dd>
    </div>
  )
}
```

### Step B3 — Verify TypeScript

```bash
cd /Users/shell_undersky/sources/larp_library_app/admin-vite && npx tsc --noEmit 2>&1 | head -20
```

Fix type errors.

## Step 5 — Bump version

Patch bump for both changes:
- `admin-vite/src/version.ts`: +0.0.1 (or whatever current version + 1 patch)
- `admin-vite/package.json`: same
- `VERSIONS.md`: update table row + add history entry

## Step 6 — Report

```
phase-6-4-plots-userstats: complete
  Task A (Plots inline create): [done/partial — describe]
  Task B (User details modal): [done/partial — describe]
  TypeScript: OK / errors remaining: [list]
  Version: X.Y.Z → X.Y.(Z+1)
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`
- Do NOT modify backend code
- Icons: flat Unicode only (no 3D emoji)
- Confirm dialog is acceptable for inline plot creation (no need for a dedicated modal)
