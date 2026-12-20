# LARP Library — заметки для Claude (синхронизируются между станциями)

> Подгружается хуком SessionStart плагина `larp-library` в каждую сессию в репозитории LARP Library.
> **Новые заметки пишутся сюда, а не в локальную авто-память** (`~/.claude/projects/.../memory/`): локальная папка не синхронизируется между станциями владельца.
> Перенос локальных заметок — скилл `universal-skills:notes-to-plugin`. Как добавить: новый раздел `## <название>` в этом файле (`~/shells-ai-skill-pack/plugins/larp-library/notes/notes.md`; на другой станции — тот же репозиторий, путь может отличаться), формат: факт / **Why:** / **How to apply:**. Затем поднять patch-версию в `plugins/larp-library/.claude-plugin/plugin.json` и закоммитить в `shells-ai-skill-pack` с префиксом `larp-library <версия>: notes — …`. Пуш делает владелец. Устаревшую заметку — исправить или удалить, не дублировать.
> Не записывать сюда то, что уже есть в репозитории приложения (код, arch-файлы, CLAUDE.md, git history).

## Не угадывать логику — спрашивать (feedback)

When uncertain about business logic, expected behavior, or why something happens — stop and ask the user directly. Do NOT form hypotheses in text, do NOT enumerate possible causes, do NOT trace code hoping to find the answer.

**Why:** User explicitly stated this as a hard rule: "Don't guess the logic - ask me! That hard rule" and reinforced it: "Mark as rule to ask me if you start guessing. Make it hardstone rule!"

**How to apply:** If you are about to write "maybe...", "possibly...", "one reason could be...", "this might be because..." — stop and ask one direct question instead. Reading code to verify a specific hypothesis is fine; reading code while fishing for a cause is guessing with extra steps.

## Живой список задач сессии и TODO.md (feedback)

When the user sends tasks in a message — keep a live session todo list from the very first task, and append every new task to the END of it.

**Why:** The user explicitly made this a strict rule: tasks from their messages go into the live list (visible to them), NOT into TODO.md. TODO.md is the global project backlog for features, bugfixes, and updates only. On 2026-10-14 the list was skipped for a whole Energy session and the user called it out.

**How to apply:**
- Use TodoWrite if the session has it. If it doesn't (some sessions don't), keep the list as a short numbered block in replies — but do NOT repeat it in every message (user, 2026-10-14). Show it only when it actually changes in a way that matters (new task added, something pending needs the user).
- Drop finished items once they're done and the user has answered — keep only open/pending ones.
- New task from user → add to end of the list
- Clarification/refinement of current work → handle immediately, no new item
- Mark each item completed immediately after finishing it
- Only ONE item in_progress at a time
- Never add session-tracking items or pending-answer reminders to TODO.md

## Отладка: проверять первую гипотезу сразу (feedback)

**Primary rule for all debugging in this project:** Test the first reasonable hypothesis with a code change or revert, then observe the result. Do NOT build long theory chains before touching anything.

**Why:** The nginx WARN bug took multiple sessions of deep analysis (token sanitization, DOMException types, WebKit source code, res.json vs fetch) when the actual fix was removing one `location ^~ /admin/` rule from nginx.conf. The suspect (a recently added nginx rule) was visible from the start. Reading one file and reverting one line would have found it immediately.

**How to apply:**
- **Suspect a recent change? Revert it first**, then test. If the error goes away — that was the cause. No theory needed.
- **User says "I think it's X"** — treat as strong signal. Try X before anything else.
- **Diagnostic commits are waste** when you could instead revert the suspect commit and see if the error disappears. Prefer revert-and-test over adding logging.
- **One hypothesis at a time.** Read one file → form one hypothesis → act on it. Do not queue up competing theories.
- **Tests before complex fixes.** If you're about to spend >2 commits on a fix, first write a test that reproduces the failure. If the test is hard to write, that's a sign the hypothesis is too vague.

**How to uncommit to test:** `git stash` or `git revert <commit>`, push, observe. If error is gone — root cause confirmed, undo the revert and apply the real fix. If error persists — stash/revert was wrong direction, restore.

## Непонятный текст в UI — сначала код и БД (feedback)

При непонятном тексте в UI — первым делом смотреть в БД/код, а не строить гипотезы.

**Why:** U2 из батча 2026-08-19: поле «Парама» в trigger-карточке под locked-сообщением. Вместо того чтобы прочитать ORM-запрос или схему, было предположено что это `character_name`. Оказалось — это название самого триггерного сообщения. Один `Read` кода запроса или `arch-db.md` дал бы ответ за 5 секунд.

**How to apply:** Когда в UI отображается непонятное значение (имя, строка, идентификатор) и неясно откуда оно берётся:
1. Найти в коде место где строится этот виджет/карточка
2. Прочитать какое поле туда подставляется
3. Если нужно — посмотреть `arch-db.md` чтобы понять природу поля
4. Только после этого — вывод

Запрещено: угадывать по названию поля или по контексту экрана без чтения кода/схемы.

## Тесты backend — на сервере, не локально (feedback)

Don't try to run backend pytest locally (don't start Docker Desktop, don't wait for local Postgres). Tests run in CI on the server after the user pushes.

**Why:** user said "tests should be run on the servers, do not spend time locally for it" (2026-10-02) — local runs waste time; Docker isn't normally running on their Mac.

**How to apply:** write the tests, do at most a cheap syntax check (e.g. `python -m py_compile`), commit, and tell the user CI will run them. Fix failures when the user pastes CI output. См. также «Отладка: проверять первую гипотезу сразу».

**Cheap local checks that do work (2026-12-20):** tests that don't touch the `db`/`client` fixtures (pure functions: parsers, text builders) run in a throwaway venv — `python3 -m venv <scratchpad>/venv && <venv>/bin/pip install -r backend/requirements.txt pytest pytest-asyncio`, then from `backend/`: `SECRET_KEY=<any 16+ chars> DATABASE_URL=postgresql+asyncpg://u:p@localhost/db <venv>/bin/python -m pytest tests/x.py -k <pure tests>`. Importing `app.main` without both env vars fails (`Settings`: SECRET_KEY required, ≥16 chars) — set them on the first try. Keep new pure logic in DB-free modules so it can be tested this way. Node/npm are not installed either: admin-vite cannot be built locally (`tsc`/`vite` run only in the Docker build).

## Дешёвые чтения в репозитории (feedback)

Держать чтения маленькими, особенно в LARPApplication.

- `grep -r` / `rg` по `backend/` цепляет `backend/.venv` (тысячи строк site-packages). Использовать `git grep` или `--glob '!backend/.venv'`.
- Конфликты слияния: сначала счётчики (`grep -c '^<<<<<<<'`), затем по одному куску; не печатать целиком конфликтный `VERSIONS.md` (один такой дамп ≈ 18k символов).
- Большие роутеры (`backend/app/routers/admin.py`, 1300+ строк): сначала `grep -n "@router\|^async def \|^def "`, затем только диапазон нужного обработчика. Формат импорта — в `docs/arch/arch-api.md` (`### POST /admin/messages/import`) и `docs/claude-skills/import-prep/references/schema.md`.
- Пути угадывать через `Glob` (например `BugReportButton.tsx` лежит в `components/layout/`).
- `AskUserQuestion` принимает не больше 4 вопросов; вызов с 5 падает и стоит лишнего круга.
- Backend-тесты локально: `SECRET_KEY` ≥ 16 символов (в CI `test-secret-key-for-testing-only`) и Postgres на :5432 (`TEST_DATABASE_URL`, по умолчанию `postgres:postgres@localhost/applarp_test`). Без Docker работают только `python -m pytest <file> --collect-only -q` и `from app.main import app`; сказать об этом в VERSIONS/ответе, тесты прогонит CI. Docker Desktop без спроса не запускать. Тесты считать `grep -c "^async def test_\|^def test_"` (параметризованные кейсы сверх).

**Why:** сессия 2026-12-10..15 (батч багфиксов + тесты + слияние Web→Energy): 166 вызовов при среднем контексте ~190k, ≈30M токенов cache read; доминировали число кругов и размер контекста.

**How to apply:** после завершённой и закоммиченной задачи начинать следующую несвязанную в новой сессии (или `/compact`). См. также «Тесты backend — на сервере, не локально».

## Особенности shell на Mac владельца (reference)

Checked 2026-12-15 on the owner's Mac (zsh, BSD tools).

- **zsh aborts the command on a glob with no match** (`ls a/*.x b/*.y`, `grep --include=*.dart`), and the rest of that command is lost. Quote the patterns or use `find` / `git grep -- '*.dart'`.
- **`git grep -E "\bword\b"` silently finds nothing.** Use `git grep -w word`.
- **A trailing `which X`, `ls X` or `grep` with no match makes the whole call look failed.** End probes with `|| true`.
- **Not installed:** `docker`, `gh`, `psql`, `node` / `npm` / `npx` (admin-vite can't be type-checked or built here, CI does it), Python `yaml` (parse YAML with `ruby -ryaml`).
- **Java is not in PATH:** `JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"`. Android build-tools: `~/Library/Android/sdk/build-tools/`.
- **Edit `mobile/lib/l10n/*.arb` as text** (append before the last `}`), then `flutter gen-l10n`. Rewriting them with Python `json.dumps` reformats the whole file.
- **`flutter analyze` without paths** also scans packages in `mobile/build/` and shows false errors. Run `flutter analyze lib test` in `mobile/`.
- **zsh does not split an unquoted `$var` into words:** `for a in "--flag 1"; do cmd $a` passes one argument. Use `${=a}`, or run the test in `bash`.
- **`git fetch` / `git pull` fail from Claude's shell** (2026-12-08: HTTPS remote, no credentials, "could not read Username"). Work from local refs and ask the owner to pull; never chain other commands after a fetch with `&&`.
- **Python HTTPS fails with CERTIFICATE_VERIFY_FAILED** (python.org build has no root certificates). Use the system `curl`.
- **TestFlight build number is the UTC archive time** `yyDDDHHMM`. Before investigating an Apple email about a build, get the build number and decode it: date + version show the branch.

См. также «Тесты backend — на сервере, не локально».

## Где живут скиллы и агенты проекта (reference)

С 2026-12-20 в обеих ветках LARP Library (Web и Energy) нет проектных скиллов/агентов/команд в `.claude/`. Они в репозитории `shells-ai-skill-pack` (GitHub `shell-undersky/shells-ai-skill-pack`; на Mac — `~/shells-ai-skill-pack`, marketplace `shells-ai-skill-pack`): `plugins/larp-library/` (проектные, плюс эти заметки в `notes/notes.md`) и `plugins/universal-skills/` (session-start и другие общие). Править там, поднимать версию в `plugins/larp-library/.claude-plugin/plugin.json`, коммитить в том репозитории. Внутри скиллов плагина агенты — `larp-library:<name>`, файлы — через `${CLAUDE_PLUGIN_ROOT}`.
