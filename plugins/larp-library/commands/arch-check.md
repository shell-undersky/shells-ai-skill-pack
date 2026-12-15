---
description: "Run the mandatory pre-commit architecture documentation check."
---

Run the mandatory pre-commit architecture documentation check.

This must be done before every `git add` / `git commit`. No exceptions, including "intermediate" debug commits.

## Instructions

1. List every file changed in this task (not just the current edit — all files touched since last commit).

2. For each file, identify the corresponding arch doc(s) using this map:

| Changed file | Arch doc to update |
|---|---|
| `backend/app/routers/*.py` | `docs/arch/arch-api.md` |
| `backend/app/models.py` / migrations | `docs/arch/arch-db.md` |
| `backend/app/permissions.py` / business logic | `docs/arch/arch-backend.md` |
| `backend/app/routers/admin.py` (chains) | `docs/arch/arch-chains.md` |
| `admin-vite/src/**` | `docs/arch/arch-web-admin.md` |
| `mobile/lib/screens/messages_screen.dart` | `docs/arch/arch-messages-screen.md` + `docs/arch/arch-mobile.md` |
| `mobile/lib/**` (other Flutter files) | `docs/arch/arch-mobile.md` |
| `docker-compose*.yml` / `Dockerfile*` | `docs/arch/arch-deploy.md` |
| `.github/workflows/` | `docs/arch/arch-deploy.md` + `docs/plans/testing-plan.md` + `docs/plans/how-to-test.md` |
| `backend/tests/` | `docs/plans/testing-plan.md` + `docs/plans/how-to-test.md` |

3. Print the table in this exact format:

| changed file | arch file | updated? |
|---|---|---|
| `path/to/file.py` | `docs/arch/arch-api.md` | yes |
| `path/to/other.py` | `docs/arch/arch-db.md` | **no → update now** |

4. Rules:
   - **yes** = arch doc updated in this response, before committing
   - **no → update now** = STOP, update the arch doc, then change to "yes"
   - **not affected** = change is version number / formatting only, no documented behavior changed (write the reason explicitly)

5. Only after every row says "yes" or "not affected" → proceed to `git add` and commit.

Also verify:
- Version bumped in the right files (backend/VERSION, admin-vite/package.json + src/version.ts, mobile/pubspec.yaml + constants.dart)
- VERSIONS.md history entry added
- TODO.md items marked `[x]` if this task completed them
