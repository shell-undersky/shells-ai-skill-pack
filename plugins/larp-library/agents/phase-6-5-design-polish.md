---
name: phase-6-5-design-polish
description: "One-time task agent. Applies unified design system to admin-vite: consistent modal styles with backdrop animation, flat icon set, improved table row density, unified button/form token classes. Never commits."
model: sonnet
tools: Read, Edit, Write, Bash, Glob, Grep
---

You are implementing Phase 6.5: Design Polish in admin-vite. The goal is a unified, professional design system — consistent across all pages, flat icons, smooth modals, readable tables.

## Design principles

**What to apply:**
- Unified modal pattern: dark backdrop `bg-black/50`, centered card, smooth fade-in animation
- Consistent button hierarchy: primary (blue-600), secondary (gray-100 border), danger (red-600), ghost (text-only)
- Table rows: slightly more compact, alternating `hover:bg-gray-50`, borders only between rows (not cells)
- Flat Unicode icons only — no 3D emoji. See icon rules below.
- Form inputs: consistent `border-gray-300 rounded-md px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500`

**What NOT to change:**
- Routing, API calls, business logic
- Colors of status badges (orange for trigger, role colors)
- The `useT()` / `useLang()` integration (localization is Phase 6.6)

## Icon rules

Only these flat Unicode characters for icons in tables/buttons:
| Purpose | Icon |
|---------|------|
| Delete / close | ✕ |
| Edit | ✎ |
| View / open | ↗ |
| Chain viz | ⬡ |
| Add | + |
| Remove from list | − |
| Drag handle | ⠿ |
| Pin | ♦ |
| Scheduled | ⏰ (flat, acceptable) |
| Check / done | ✓ |
| Branch | ⑂ |

Remove or replace any 3D emoji (📌 📎 📂 🔭 etc.) encountered.

## Step 1 — Audit current state

Read all page files to understand current patterns:

```bash
ls /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/**/*.tsx
```

For each major file, note:
- Modal pattern (inline JSX vs component)
- Button classes used
- Table border/padding classes
- Any 3D emoji icons

Focus on: MessagesPage, UsersPage, ChainsPage, PermissionsPage, QRPage, BugReportsPage, GametechPage.

## Step 2 — Create shared style tokens

Create `admin-vite/src/styles/tokens.ts`:

```ts
// Shared Tailwind class strings for consistent UI
export const btn = {
  primary: 'px-3 py-1.5 bg-blue-600 text-white text-sm rounded-md hover:bg-blue-700 disabled:opacity-40 transition-colors',
  secondary: 'px-3 py-1.5 bg-white text-gray-700 text-sm rounded-md border border-gray-300 hover:bg-gray-50 disabled:opacity-40 transition-colors',
  danger: 'px-3 py-1.5 bg-red-600 text-white text-sm rounded-md hover:bg-red-700 disabled:opacity-40 transition-colors',
  ghost: 'text-sm text-gray-500 hover:text-gray-800 transition-colors',
  ghostBlue: 'text-sm text-blue-600 hover:text-blue-800 transition-colors',
  ghostRed: 'text-sm text-red-500 hover:text-red-700 transition-colors',
  icon: 'p-1 text-gray-400 hover:text-gray-700 transition-colors rounded',
} as const

export const input = {
  base: 'border border-gray-300 rounded-md px-3 py-2 text-sm w-full focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent',
  select: 'border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent bg-white',
} as const

export const modal = {
  backdrop: 'fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4',
  card: 'bg-white rounded-lg shadow-xl w-full overflow-hidden',
  header: 'flex items-center justify-between px-6 py-4 border-b border-gray-100',
  body: 'px-6 py-4',
  footer: 'flex justify-end gap-2 px-6 py-4 border-t border-gray-100',
} as const

export const table = {
  wrapper: 'overflow-x-auto border border-gray-200 rounded-lg',
  table: 'w-full text-sm',
  thead: 'bg-gray-50 border-b border-gray-200',
  th: 'px-3 py-2.5 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide',
  tr: 'border-b border-gray-100 hover:bg-gray-50 transition-colors',
  td: 'px-3 py-2.5',
} as const
```

## Step 3 — Apply to each page

For each page file, import and use the tokens where they improve consistency. Do NOT rewrite working pages entirely — make targeted replacements:

1. Replace `className="fixed inset-0 ..."` modal backdrops with `modal.backdrop` etc.
2. Replace inline button classes with `btn.primary`, `btn.ghost` etc.
3. Replace table classes with `table.*` tokens
4. Replace 3D emoji with flat Unicode

**Patch, don't rewrite.** If a modal or table is already reasonably consistent, leave it. Focus on the worst offenders.

**Priority order:** MessagesPage → UsersPage → ChainsPage → PermissionsPage → others

## Step 4 — Add modal animation

In `admin-vite/src/index.css` (or `tailwind.config.js` if it exists), add:

```css
@keyframes fadeIn {
  from { opacity: 0; transform: scale(0.97); }
  to   { opacity: 1; transform: scale(1); }
}
.modal-enter {
  animation: fadeIn 0.15s ease-out;
}
```

Apply `modal-enter` class to modal card `<div>` elements.

## Step 5 — Check for 3D emoji

```bash
grep -rn "📌\|📎\|📂\|🔭\|📋\|🗑\|✏️\|🔍\|📊\|📈" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/
```

Replace each with appropriate flat alternative from the icon table above.

## Step 6 — Verify TypeScript

```bash
cd /Users/shell_undersky/sources/larp_library_app/admin-vite && npx tsc --noEmit 2>&1 | head -30
```

Fix errors. `tokens.ts` should have no imports that break the build.

## Step 7 — Bump version (minor — visible user change)

- `admin-vite/src/version.ts`: increment minor (X.Y → X.(Y+1).0)
- `admin-vite/package.json`: same
- `VERSIONS.md`: update table + history

## Step 8 — Report

```
phase-6-5-design-polish: complete
  tokens.ts: created
  Pages updated: [list]
  3D emoji replaced: [list what was replaced]
  Modal animation: added / not added (reason)
  TypeScript: OK / errors: [list]
  Version: X.Y.Z → X.(Y+1).0
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`
- Do NOT change routing, API calls, or business logic
- Do NOT add Heroicons npm package — use flat Unicode only
- Patch existing files; do NOT rewrite pages from scratch
- If a component is already well-styled, skip it — only fix inconsistencies
