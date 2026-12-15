---
name: i18n-aftercare
description: "Spawn the i18n-aftercare Haiku agent to check that all admin-vite pages use t() instead of hardcoded Russian strings, and that all t() keys exist in both EN and RU lang.ts blocks."
---

## When to use

After any commit that adds or modifies admin-vite pages, components, or lang.ts. Also useful before committing a new page.

## Steps

1. Spawn the `i18n-aftercare` agent in the **background**:

```
Agent({
  description: "i18n aftercare",
  subagent_type: "larp-library:i18n-aftercare",
  run_in_background: true,
  prompt: """
Audit admin-vite for missing i18n coverage:
1. Hardcoded Cyrillic strings in .tsx files under admin-vite/src/pages/ and admin-vite/src/components/
2. t() calls whose keys are missing from lang.ts (en or ru block)
3. Pages that have no useT() import at all

Report findings. Never write or commit anything.
  """
})
```

2. Continue with other work. The agent runs in the background — you will be notified when it finishes.

## Notes

- The agent never modifies files — it only reports.
- If it finds hardcoded strings: fix them manually by adding keys to lang.ts and replacing strings with `t('key')` calls.
- Run `node tests/i18n/check-strings.mjs` afterwards to confirm lang.ts parity.
