---
description: "Generate release notes for a given date or date range."
---

Generate release notes for a given date or date range.

Argument: a date like `2026-07-08` or a range like `2026-07-07..2026-07-08`

$ARGUMENTS

## Steps

1. Run `git log --oneline --after="YYYY-MM-DD 00:00" --before="YYYY-MM-DD 23:59" --format="%h %s"` to get all commits for the date.

2. For commits with meaningful changes (skip pure `docs:` commits), read the corresponding bugfix file or commit body to understand context.

3. Determine the final versions reached:
   - Read `backend/VERSION` for Backend version
   - Read `admin-vite/package.json` for Web Admin version
   - Read `mobile/pubspec.yaml` for Mobile version

4. Write the release notes file at `docs/releases/release-notes-YYYY-MM-DD.md` following this structure:
   - Header: `# Release Notes — DD месяц YYYY` (Russian month name)
   - Subheader: versions covered
   - Sections: `## Новые функции`, `## Исправления — Web Admin`, `## Исправления — Backend`, `## Исправления — Mobile`, `## Технические изменения`
   - Each item: user-facing language, explain WHY it matters not WHAT changed in code
   - Skip internal refactors and pure doc commits unless they affect observable behavior

5. Match the style of existing notes in `docs/releases/release-notes-2026-06-24.md` — user-facing Russian prose, no code terms in descriptions unless necessary.

6. Commit as `docs: release notes YYYY-MM-DD (Backend X.Y.Z, Mobile X.Y.Z, Web Admin X.Y.Z)` — no confirmation needed for docs-only commits.
