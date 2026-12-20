---
name: notes-to-plugin
description: Move the current project's local auto-memory notes (~/.claude/projects/<project>/memory/) into that project's plugin in the shells-ai-skill-pack repo (notes/notes.md, injected at session start by a SessionStart hook), so notes are shared across workstations through git. Can create the notes setup in an existing plugin or, only when the user asks, a new plugin. Use when the user says "перенеси заметки в плагин", "синхронизируй заметки", "notes to plugin", or runs /notes-to-plugin.
---

# Notes → plugin

Local auto-memory lives in `~/.claude/projects/<project-slug>/memory/` and is per machine. A plugin in the skill-pack repo is shared through git. This skill moves the project's notes into its plugin's `notes/notes.md`, which the plugin's SessionStart hook prints into every session of that project.

**Ask, don't guess:** which plugin, a new plugin's name, and anything you would delete. Show the plan and get a yes before writing or deleting anything.

## 1. Find the three places

1. **Local memory folder** — the path named in the system prompt («persistent file-based memory at …»). Otherwise: `~/.claude/projects/` + the project's absolute path with every character that is not a letter or digit replaced by `-`. List its files; `MEMORY.md` is only the index.
2. **Skill-pack repo** (the source, not the plugin cache under `~/.claude/plugins/cache/`): try `~/shells-ai-skill-pack`; otherwise `find ~ -maxdepth 4 -path '*/.claude-plugin/marketplace.json' -not -path '*/.claude/plugins/*'` and pick the one whose `marketplace.json` `name` is `shells-ai-skill-pack`. Not found → ask the user for the path. Check `git status --short` there: unrelated uncommitted changes → tell the user and commit only your own paths.
3. **Project marker** — the first line of the project's `CLAUDE.md` (e.g. `# LARP Library — инструкция для Claude`). The marker is a distinctive part of it with no markup (e.g. `LARP Library`). No `CLAUDE.md` → stop and tell the user: the hook needs one with a recognisable first line.

## 2. Find the target plugin

`grep -l` each `plugins/*/notes/marker.txt`: the plugin whose marker occurs in the project's `CLAUDE.md` first line is the target. Then:

- **Found** → go to step 3.
- **Not found** → list the plugins (`plugins/*/.claude-plugin/plugin.json` name + description) and ask:
  - add notes to an existing plugin (it gets `notes/`, `marker.txt` and the hook), or
  - create a new plugin — **only if the user asks for it**; ask for its name (kebab-case) and a one-line description.

## 3. Plan the merge

Read every local note (frontmatter `name`, `description`, `type`, body) and the target's `notes/notes.md` (if any). For each local note decide:

| Decision | When |
|---|---|
| **add** | not in notes.md |
| **skip** | the same fact is already in notes.md |
| **update** | notes.md has it, the local one is newer or adds facts — merge into the existing section |
| **ask** | it contradicts notes.md, or looks machine-specific (paths, installed tools) — ask whether it applies to all workstations; if only to one, keep it but title the section with the machine (e.g. «(Mac)») |

Show the plan as a table (note → decision → target section) and wait for a yes.

## 4. Write

- **notes.md** — if new, start from `${CLAUDE_PLUGIN_ROOT}/skills/notes-to-plugin/templates/notes-header.md` (fill `<PROJECT>`, `<PLUGIN>`). Each note becomes `## <title> (<type>)` + the body as is. Replace `[[slug]]` links with «см. раздел «<title>»». Never paste content the repo already holds (code, CLAUDE.md, docs).
- **notes/marker.txt** — one line, the marker (if missing).
- **hooks/hooks.json** — if the plugin has none, copy `templates/hooks.json`. If it has one, add the `SessionStart` entry from the template to its existing array (don't replace other hooks). An older notes hook with a hard-coded marker → replace with the template's command. Validate: `python3 -c "import json;json.load(open('<file>'))"`.
- **Test the hook** by running its command (`CLAUDE_PLUGIN_ROOT=<plugin dir> bash -c '<command>'`) from the project directory (must print the notes) and from `/tmp` (must print nothing).
- **New plugin only:** `plugins/<name>/.claude-plugin/plugin.json` (`name`, `version` `0.1.0`, `description`, `author`, `repository` — copy the last two from a sibling plugin), an entry in `.claude-plugin/marketplace.json` `plugins[]`, a row in `README.md`'s plugin table and in its `enabledPlugins` example.
- **Version** — existing plugin: minor bump if the hook or notes setup is new, patch if only notes changed.

## 5. Commit, then clean up

1. Commit in the skill-pack repo by path only (`git add -- <paths> && git commit -m "<plugin> <version>: notes — …" -- <paths>`). Never push.
2. Only after the commit succeeded: delete the moved/skipped local note files (keep any the user chose to keep local), and replace `MEMORY.md` with one pointer line:
   `- Project notes live in the <plugin> plugin, not here: <repo>/plugins/<plugin>/notes/notes.md (injected at session start). Write new notes there (new ## section, bump plugin patch version, commit in the skill-pack repo; owner pushes) — never as files in this folder.`

## 6. Report

In a few lines: what was added / updated / skipped / kept local, the commit, and the user's steps:
- push the skill-pack repo;
- on every workstation: `/plugin marketplace update shells-ai-skill-pack`, then update (or for a new plugin install/enable) the plugin; a new plugin must also be enabled in the project's `.claude/settings.json` `enabledPlugins` — offer to add it there (that is a change in the project repo, ask first);
- check a new session starts with the `[Mandatory: project notes …]` line;
- on the other workstations, run this skill too: their local notes are not in the plugin yet.
