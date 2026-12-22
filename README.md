# shells-ai-skill-pack

Claude Code plugin marketplace **`shells-ai-skill-pack`**: project-agnostic skills, skills for Unreal Engine 5 projects driven through the editor's native MCP server (`unreal-mcp`, UE 5.9), and project workflow plugins.

| Plugin | Contents |
|---|---|
| `unreal-mcp-core` | skill `unreal-mcp-editor` (call format, batching, verified capabilities, gotchas, `dsl-write.md`), skill `bp-node-cleanup` (find and remove loose Blueprint nodes), the `unreal-mcp` server (`http://127.0.0.1:8000/mcp`), `templates/claude_bp.py` helper module |
| `unreal-gas` | skill `gas-ability-audit` — trace GameplayAbilities/Effects through unreal-mcp |
| `ue-doc-sync` | skills `bp-doc-sync` — keep `docs/` current; the topic → file map comes from the project's `CLAUDE.md`; `tdd-writer` — find implemented mechanics, confirm an outline, write a TDD section per mechanic |
| `universal-skills` | project-agnostic: skill `session-start` (+ agent), command `/new-session`, skill `session-release-notes` (+ `collect_sessions.py`) — release notes from the work of all sessions for today, yesterday or a period; skill `notes-to-plugin` — move a project's local auto-memory notes into its plugin's `notes/notes.md` (SessionStart hook, marker = text from the project's `CLAUDE.md` first line in `notes/marker.txt`), or set that up in a new plugin |
| `larp-library` | LARP Library app workflow: skills/agents/commands `pre-commit`, `version-bump`, `doc-aftercare`, `i18n`, `i18n-aftercare`, `test-aftercare`, `test-coverage`, `bug-batch`, `postman-sync`, `run-backend`, feature scaffolds etc.; `notes/notes.md` — project notes for Claude, injected by a SessionStart hook only in the LARP Library repo (replaces per-machine auto-memory, synced across workstations) |
| `token-economy` | skills `token-economy` (injected at every session start by a SessionStart hook) and `token-review` (+ `token_review.py`, measures a task's tokens from the transcript) |

## Install

```
/plugin marketplace add shell-undersky/shells-ai-skill-pack
/plugin install unreal-mcp-core@shells-ai-skill-pack
```

Or per project, in `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "shells-ai-skill-pack": {
      "source": { "source": "github", "repo": "shell-undersky/shells-ai-skill-pack" }
    }
  },
  "enabledPlugins": {
    "unreal-mcp-core@shells-ai-skill-pack": true,
    "unreal-gas@shells-ai-skill-pack": true,
    "ue-doc-sync@shells-ai-skill-pack": true,
    "token-economy@shells-ai-skill-pack": true,
    "universal-skills@shells-ai-skill-pack": true,
    "larp-library@shells-ai-skill-pack": true
  }
}
```

Skills are namespaced by plugin: `unreal-gas:gas-ability-audit`, `unreal-mcp-core:unreal-mcp-editor`, `ue-doc-sync:bp-doc-sync`, `ue-doc-sync:tdd-writer`, `token-economy:token-review`, `universal-skills:session-release-notes`.

## Project setup

- **`claude_bp.py`**: the editor runs the copy in the project's `Content/Python/`. Copy `plugins/unreal-mcp-core/templates/claude_bp.py` there once (the skill offers to), then fill in the project settings at the top of the copy. Port generic helpers back to the template.
- **MCP server**: `unreal-mcp-core` registers `unreal-mcp`. If the project's own `.mcp.json` declares the same server, remove it there to avoid a duplicate.
- **Docs map**: add a `## Docs map` section to the project's `CLAUDE.md` (change type → `docs/` file); `bp-doc-sync` has a starter table.
- **Project facts** (asset folders, engine path, main Blueprints) go in the project's `CLAUDE.md`; the skills read them from there.

## Develop

```
claude plugin validate .
claude plugin validate plugins/<name>
```
