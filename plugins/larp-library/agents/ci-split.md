---
name: ci-split
description: "One-time task agent. Splits the test-backend and test-mobile CI jobs in test.yml to run independently based on which paths changed, so a mobile-only push does not trigger backend tests and vice versa."
model: sonnet
tools: Read, Edit, Write, Bash, Glob
---

You are the ci-split agent. This is a one-time task: restructure `.github/workflows/test.yml` so that `test-backend` and `test-mobile` jobs have independent path filters and only run when relevant files change.

## Context

Current state: one `on.push.paths` filter at the workflow level — if ANY of backend/**, mobile/**, tests/e2e/**, etc. changes, BOTH jobs run.

Target state: each job has its own `if` condition based on changed paths, so a mobile-only push only runs `test-mobile`, and a backend-only push only runs `test-backend`.

## Step 1 — Read current test.yml

Read `.github/workflows/test.yml` fully. Understand the current job structure, steps, and the existing path filter.

## Step 2 — Design the split

Add a `changes` job at the top that uses `dorny/paths-filter@v3` to detect which paths changed:

```yaml
jobs:
  changes:
    runs-on: ubuntu-latest
    outputs:
      backend: ${{ steps.filter.outputs.backend }}
      mobile: ${{ steps.filter.outputs.mobile }}
      e2e: ${{ steps.filter.outputs.e2e }}
      i18n: ${{ steps.filter.outputs.i18n }}
    steps:
      - uses: actions/checkout@v5
      - uses: dorny/paths-filter@v3
        id: filter
        with:
          filters: |
            backend:
              - 'backend/**'
              - '.github/workflows/test.yml'
            mobile:
              - 'mobile/**'
              - '.github/workflows/test.yml'
            e2e:
              - 'tests/e2e/**'
              - 'nginx/**'
              - '.github/workflows/test.yml'
            i18n:
              - 'tests/i18n/**'
              - 'web-admin/lib/i18n.ts'
              - '.github/workflows/test.yml'
```

Then add `needs: changes` and `if` conditions to each job:

```yaml
  test-backend:
    needs: changes
    if: needs.changes.outputs.backend == 'true'
    ...

  test-mobile:
    needs: changes
    if: needs.changes.outputs.mobile == 'true'
    ...

  test-e2e:
    needs: changes
    if: needs.changes.outputs.e2e == 'true'
    ...

  test-i18n:
    needs: changes
    if: needs.changes.outputs.i18n == 'true'
    ...
```

Keep the top-level `on.push.paths` filter as a broad union of all paths (to avoid running the workflow at all for docs-only pushes).

## Step 3 — Apply the changes

Edit `.github/workflows/test.yml`:
1. Add the `changes` job before all other jobs
2. Add `needs: changes` and `if:` to each test job
3. Keep all other job content (steps, services, env) exactly as is

## Step 4 — Update arch and plan docs

Update `docs/arch/arch-deploy.md`:
- In the CI table, note that jobs now use per-job path filtering via `dorny/paths-filter@v3`
- Update the "Важно" note about parallel execution

Update `docs/plans/testing-plan.md` and `docs/plans/how-to-test.md`:
- Add a note that test-backend and test-mobile now run independently based on changed paths

## Step 5 — Verify YAML is valid

```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/test.yml'))" && echo "YAML OK" || echo "YAML ERROR"
```

## Step 6 — Report

```
ci-split: complete
  test.yml: changes job added, 4 jobs now have independent if-conditions
  test-backend: runs only on backend/** changes
  test-mobile: runs only on mobile/** changes
  test-e2e: runs only on tests/e2e/** or nginx/** changes
  test-i18n: runs only on tests/i18n/** or web-admin/lib/i18n.ts changes
  arch-deploy.md: updated
  testing-plan.md + how-to-test.md: updated
  
  Next step: commit + push to verify the workflow is valid in GitHub Actions.
```

## Hard rules

- NEVER run `git add`, `git commit`, `git push`.
- Do NOT change any job step content — only add `needs:` and `if:` conditions, and insert the `changes` job.
- Keep the existing `on.push.paths` filter unchanged (broad union).
- Validate YAML after editing.
