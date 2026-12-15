---
name: i18n
description: "Add, fix, or audit translations across both components (Web Admin admin-vite lang.ts, Flutter mobile ARB). Invoke when asked to translate a string, add a new UI string, check translation completeness, or review localization before a commit."
---

This project has **two independent i18n systems**. Every translatable string has both an EN and a RU value. Architecture: `docs/arch/arch-i18n.md`.

(The old `backend/static/admin.html` with its `STRINGS` object was removed in Web Admin 1.0.0.)

---

## Component 1 — Web Admin (admin-vite)

- File: `admin-vite/src/store/lang.ts` — `STRINGS = { en: {...}, ru: {...} } as const`.
- Use: `const t = useT()` → `t('section.key')`. Placeholders: `{name}` + `.replace('{name}', value)`.
- Language store: Zustand `useLang`, persisted under localStorage `larp-admin-lang`.

### Add a key
1. Add `'section.key': 'English text',` to the `en` block, next to keys of the same section.
2. Add `'section.key': 'Русский текст',` to the `ru` block, same section.
3. Use `t('section.key')` in the `.tsx`. Never write Cyrillic directly in `.tsx`.

### Fix a translation
`grep -n "'section.key'" admin-vite/src/store/lang.ts` → edit both the EN and RU line.

---

## Component 2 — Flutter mobile

- Files: `mobile/lib/l10n/app_en.arb`, `mobile/lib/l10n/app_ru.arb`.
- Use: `AppLocalizations.of(context)!.myKey`; outside widgets — `lookupAppLocalizations(LangService.localeNotifier.value).myKey`.

### Add a key
1. `app_en.arb`: `"myKey": "My label"` (plus `"@myKey"` with placeholders if needed).
2. `app_ru.arb`: `"myKey": "Моя подпись"`.
3. `cd mobile && flutter gen-l10n`; commit the ARB files **and** the generated `app_localizations*.dart`.

---

## Parity check (before every commit that touches translations)

```bash
node tests/i18n/check-strings.mjs   # from repo root
```

Checks: lang.ts EN↔RU parity; every literal `t('key')` in `admin-vite/src` exists in lang.ts; ARB EN↔RU parity; no Cyrillic directly inside `alert(...)` / `confirm(...)`. Runs in CI as job `test-i18n`.

---

## Checklist

| Step | Done? |
|------|-------|
| Key in EN and RU | — |
| Used via `t('key')` / `AppLocalizations` | — |
| `node tests/i18n/check-strings.mjs` — all OK | — |
| Flutter: `flutter gen-l10n`, generated `.dart` committed | — |
| After an admin-vite commit: `/i18n-aftercare` (hardcoded Cyrillic in JSX) | — |

## Pitfalls

- **Action button with a status key** → shows "Approved" instead of "Approve". Verbs and statuses are separate keys.
- **Cyrillic in JSX** → not switched to EN; the parity script does not catch it inside JSX, `/i18n-aftercare` does.
- **Flutter: ARB edited, `gen-l10n` not run** → code still uses the old generated files.
- **Dates** are formatted with a fixed `'ru'` locale across admin-vite (known limitation, not tied to the UI language).
