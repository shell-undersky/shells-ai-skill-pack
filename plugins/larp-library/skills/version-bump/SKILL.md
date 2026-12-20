---
name: version-bump
description: Bump the version of the changed components (backend, mobile, web-admin) in all their version files and add the VERSIONS.md entry. Use when a code change needs a patch/minor/major bump before committing, or when the user asks to raise a version.
---

## Input

Arguments: `<type> <components> <description>`

Examples:
- `/version-bump patch backend "fix: archive-batch bulk update"`
- `/version-bump minor backend,mobile "feat: hidden step feature"`
- `/version-bump patch web-admin "fix: replace Tailwind CDN"`

Components: comma-separated list of `backend`, `mobile`, `web-admin` (or `all`)
Type: `patch`, `minor`, or `major`

## Steps

1. Get today's date:
```bash
date +%Y-%m-%d
```

2. Spawn the `version-bump` agent in the **foreground** (run_in_background: false):

```
Agent({
  description: "Version bump <type> <components>",
  subagent_type: "larp-library:version-bump",
  run_in_background: false,
  prompt: """
Change type: <patch|minor|major>
Affected components: <backend|mobile|web-admin|all>
Description: <description from argument>
Today: <date from step 1>

Update version files for the affected components only. Print a summary of old → new versions.
  """
})
```

3. After the agent completes, review its summary and include the version file changes in the next commit.

## Notes

- This skill is typically called BEFORE committing: bump versions → include version files in the same commit as the code change.
- For mobile: the agent always updates BOTH `pubspec.yaml` AND `constants.dart` to the same X.Y.Z value.
- For major bumps: only when the user says «стабилизируем и фиксируем версию»; follow `docs/process/versioning.md`.
- On `LARP-app-energy` versions have four parts and different rules: don't use this skill there, follow `docs/process/branching.md`, «Версии».
