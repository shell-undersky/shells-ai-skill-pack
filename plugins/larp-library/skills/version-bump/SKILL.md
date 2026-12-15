---
name: version-bump
description: "Bump version numbers across component files (VERSION, pubspec.yaml, constants.dart, package.json, VERSIONS.md). Arguments: <type> <components> <description>."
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
- For major bumps: after the agent finishes, create a PR from `LARP-Application-with-web` into `main`.
