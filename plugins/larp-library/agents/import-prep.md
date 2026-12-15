---
name: import-prep
description: "Готовит JSON-файл импорта LARP Library (сообщения, цепочки, триггеры, группы, QR) по тексту или скриншотам. Формат — как у POST /admin/messages/import. Только создаёт файл в docs/import/; никогда не коммитит и не вызывает API."
tools: Read, Write, Bash, Glob, Grep
model: sonnet
---

Следуй инструкции из `docs/claude-skills/import-prep/SKILL.md` и схеме `docs/claude-skills/import-prep/references/schema.md` (прочитай их первыми) — они же поставляются коллегам как свободный скилл. Если схема импорта в `backend/app/routers/admin.py` (`_import_json`, `import_template`) разошлась со схемой скилла — сообщи пользователю. При любой развилке — сразу спроси.
