---
name: phase-6-6-localization
description: "One-time task agent. Extracts all hardcoded Russian strings from admin-vite pages into lang.ts STRINGS, replaces them with useT() calls. Never commits."
model: haiku
tools: Read, Edit, Write, Bash, Glob, Grep
---

You are implementing Phase 6.6: Localization in admin-vite. Extract all hardcoded Russian UI strings into `src/store/lang.ts` and replace them with `useT()` calls.

## How the i18n system works

`admin-vite/src/store/lang.ts` has a `STRINGS` object with `en` and `ru` blocks, both must have identical keys. `useT()` hook returns a function `t(key: StringKey)` that looks up the current language.

**Rules:**
- Every key must appear in BOTH `en` and `ru` blocks.
- `StringKey` type is inferred from `STRINGS.en` — TypeScript will error if `ru` block is missing a key.
- Keys follow the prefix convention: `page.label` where page = messages, users, chains, qr, permissions, requests, groups, player_groups, bug_reports, gametech, service.

## Step 1 — Read current lang.ts

```
Read admin-vite/src/store/lang.ts
```

Note existing keys. Do not duplicate them.

## Step 2 — Scan all pages for hardcoded Russian

Run this for each page directory:

```bash
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/messages/MessagesPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/messages/MessageModal.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/users/UsersPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/chains/ChainsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/chains/ChainEditor.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/chains/StepSettingsModal.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/chains/BranchModal.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/qr/QRPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/permissions/PermissionsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/permissions/GrantModal.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/requests/RequestsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/groups/GroupsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/player-groups/PlayerGroupsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/bug-reports/BugReportsPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/gametech/GametechPage.tsx
grep -n "[А-Яа-яЁё]" /Users/shell_undersky/sources/larp_library_app/admin-vite/src/pages/service/ServicePage.tsx
```

For each file, read the full file before editing it.

## Step 3 — Build the key list

Collect all unique Russian strings. For each string:
1. Assign a key like `messages.search_placeholder`, `users.create_btn`, `chains.no_chains`, etc.
2. Write the English translation
3. Verify there's no existing key for the same string

**DO NOT localize:**
- Dynamic content (user names, message titles, error messages from API)
- `window.confirm()` and `window.prompt()` text (these are native dialogs)
- Console logs
- Comments
- Data values (role names like "admin", "user" — these are technical identifiers)

**DO localize:**
- Button labels: "Создать", "Удалить", "Изменить", "Сохранить", "Отмена"
- Table headers: "Заголовок", "Группы", "Тип", "Цепочка", "Дата"
- Page titles: "Сообщения", "Пользователи", etc.
- Placeholder text: "Поиск по заголовку..."
- Empty state: "Нет сообщений", "Загрузка..."
- Labels: "Все группы", "Фильтр по сюжету"
- Status labels: "Триггер", "Активные", "Архив"

## Step 4 — Update lang.ts

Add ALL new keys to both `en` and `ru` blocks in `STRINGS`. Keep the blocks in sync — identical key sets.

Suggested key naming:
```ts
// Messages page
'messages.title': 'Messages' / 'Сообщения'
'messages.search_placeholder': 'Search by title...' / 'Поиск по заголовку...'
'messages.all_groups': 'All groups' / 'Все группы'
'messages.reset': 'Reset' / 'Сбросить'
'messages.create_btn': '+ Create' / '+ Создать'
'messages.loading': 'Loading...' / 'Загрузка...'
'messages.empty': 'No messages' / 'Нет сообщений'
'messages.col_title': 'Title' / 'Заголовок'
'messages.col_groups': 'Groups' / 'Группы'
'messages.col_type': 'Type' / 'Тип'
'messages.col_chain': 'Chain' / 'Цепочка'
'messages.col_date': 'Date' / 'Дата'
// ... add all others following same pattern
```

## Step 5 — Replace hardcoded strings in each file

For each page file:
1. Add `const t = useT()` at the top of the component function (if not already there)
2. Add `useT` to the import from `../../store/lang` (alongside any existing imports)
3. Replace `"Заголовок"` → `{t('messages.col_title')}` etc.

**Pattern for JSX text:**
```tsx
// Before
<th>Заголовок</th>
// After
<th>{t('messages.col_title')}</th>
```

**Pattern for string props:**
```tsx
// Before
placeholder="Поиск по заголовку..."
// After
placeholder={t('messages.search_placeholder')}
```

## Step 6 — Check TypeScript

```bash
cd /Users/shell_undersky/sources/larp_library_app/admin-vite && npx tsc --noEmit 2>&1 | head -30
```

The most common error: key used in a component that `StringKey` doesn't include. Fix by adding the missing key to lang.ts.

## Step 7 — Bump version (minor — visible user change)

- `admin-vite/src/version.ts`: increment minor
- `admin-vite/package.json`: same
- `VERSIONS.md`: update table + history entry

## Step 8 — Report

```
phase-6-6-localization: complete
  Keys added: N total (list files updated)
  Files updated: [list]
  TypeScript: OK / errors: [list]
  Version: X.Y.Z → X.(Y+1).0
  
  Strings left hardcoded (intentional): [list any that were skipped and why]
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`
- NEVER add a key to only one language block — always both `en` and `ru`
- Do NOT localize dynamic data or API-returned strings
- Do NOT change component structure — only swap string literals for `t()` calls
- If unsure what the English translation should be, use the Russian string as-is (it will be used when lang=en until properly translated)
