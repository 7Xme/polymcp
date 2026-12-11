# PolyMCP

**Token-Efficient Local MCP Server** — Minimize token usage while maximizing code navigation power.

**Brand:** PolyMCP | **Server ID:** `polymcp` | **Developer:** [Seven X Me](https://github.com/7xme) (`@7xme`)

---

## Why PolyMCP?

Standard MCP servers return entire files — wasting thousands of tokens on context you don't need. PolyMCP is built different:

| Feature | Benefit |
|---------|---------|
| **Bounded reads** | `read_lines` caps at 80 lines / 4KB |
| **Outlines first** | `extract_outline` finds symbols before you read |
| **Bounded writes** | `create_bounded_file` enforces 180-line modules |
| **Surgical edits** | `replace_line_range` validates line counts |
| **Compact search** | `search_text` returns 140-char snippets, max 100 hits |
| **Tree views** | `list_tree` shows structure, ignores heavy dirs |
| **Symbol lookup** | `find_symbol_lines` locates defs/calls across project |
| **Project skills** | `init_project_skills` + `sync_index_map` auto-detects stack |
| **Lesson learning** | `log_skill_lesson` tracks repeated errors → skill upgrades |
| **Self-skills** | `mcp_skills/` folder for server-internal knowledge |
| **Safe commands** | `run_bounded_cmd` runs only whitelisted presets |
| **Zero stdout noise** | Pure JSON-RPC over stdio — no print pollution |

**Result:** Up to **90% fewer tokens** for equivalent code intelligence.

---

## Supported Languages & Platforms

| Languages | Platforms |
|-----------|-----------|
| Rust, Python, Dart/Flutter | Windows, Linux, Android |
| C, C++, C#, Java, Kotlin | |
| TypeScript/JavaScript, Go | |

---

## The 13 Tools

| # | Tool | Purpose |
|---|------|---------|
| 1 | `read_lines` | Read line range with numbers (max 80 lines / 4KB) |
| 2 | `extract_outline` | Extract fn/class/struct/enum/trait/impl/interface + line numbers |
| 3 | `create_bounded_file` | Create file with 180-line cap (hard 300) |
| 4 | `replace_line_range` | Replace line range with validation (max 120 lines) |
| 5 | `search_text` | Search code, return `path:line: snippet` (140 chars, 100 max) |
| 6 | `list_tree` | Directory tree (depth 1–5, ignores heavy dirs) |
| 7 | `find_symbol_lines` | Find symbol defs/calls/any mention across project |
| 8 | `init_project_skills` | Generate AGENTS.md + 8 skills in `.opencode/skills/` |
| 9 | `sync_index_map` | Scan project → languages, active dirs, FFI/JNI/bridge paths |
| 10 | `log_skill_lesson` | Log errors to JSONL, track occurrences, flag for skill upgrade |
| 11 | `list_mcp_skills` | List skills in `mcp_skills/` next to server.py |
| 12 | `update_mcp_skill` | Create/update skill in `mcp_skills/` (max 4KB) |
| 13 | `run_bounded_cmd` | Run safe presets: git, cargo, flutter, pytest (3–60s timeout) |

---

## One-Prompt Install for Any Agent / CLI

Copy-paste this into **any agent or CLI that supports shell commands** (OpenCode, Codex, Hermes, Claude Code, …). It clones PolyMCP to `~/.mcp-servers/polymcp`, sets up a venv, installs dependencies, registers the `polymcp` server in every MCP client config it finds (`~/.claude.json`, Claude Desktop, OpenCode, Codex, Hermes), and verifies the server imports — cross-platform (Windows venvs use `Scripts\python.exe`, a bare `python3` Microsoft Store stub is skipped, verification never blocks on stdio).

**Linux / macOS / Windows (Git Bash):**

```bash
git clone --depth 1 https://github.com/7xme/polymcp.git ~/.mcp-servers/polymcp
bash ~/.mcp-servers/polymcp/install.sh
```

**Windows (PowerShell):**

```powershell
git clone --depth 1 https://github.com/7xme/polymcp.git "$env:USERPROFILE\.mcp-servers\polymcp"
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.mcp-servers\polymcp\install.ps1"
```

Already cloned? Re-running the installer updates the checkout (`git pull --ff-only`) and re-registers. Override the location with `POLYMCP_DEST` (bash) or `$env:POLYMCP_DEST` (PowerShell). Afterwards, restart your agent / MCP client to load `polymcp` — note Claude Desktop only reads its config at startup, so restart it too (and don't edit its config while it's running; it may overwrite the file on exit).

---

## Make Agents Use PolyMCP Automatically

MCP servers are passive by design — no server can force an agent to call a
tool. PolyMCP gets as close to automatic as the protocol allows, in three
layers:

1. **Server instructions (built in).** PolyMCP registers instructions telling
   the agent to use its tools first on every task. Clients that surface
   server instructions to the model (Claude Desktop, OpenCode, etc.) pick
   this up automatically at connect time.
2. **Auto-bootstrap (built in).** The moment the server starts — or on the
   first project-scoped tool call — PolyMCP creates `AGENTS.md` and
   `.opencode/skills/` (all 8 skills) plus a synced `index-map` in the
   project, **without anyone asking**. It never overwrites existing files.
   - Disable it: set env `POLYMCP_AUTOINIT=0` in your MCP config.
   - Point it at a project regardless of server cwd: `POLYMCP_PROJECT_DIR=<path>`.
   - The generated `AGENTS.md` also instructs agents (OpenCode/Codex/Claude
     Code read it on project open) to prefer PolyMCP tools automatically.
3. **Global rules snippet (one-time, most reliable).** Paste this into your
   global agent rules (`~/.claude/CLAUDE.md`, a global `AGENTS.md`, or your
   CLI's global instructions) so every project inherits it:

   ```markdown
   ## PolyMCP (auto-use)
   PolyMCP MCP server is installed. On EVERY coding task, use its tools
   FIRST automatically — do not wait to be asked: list_tree/extract_outline
   to locate code, search_text/find_symbol_lines to find symbols, read_lines
   only for exact ranges, create_bounded_file/replace_line_range for edits,
   run_bounded_cmd for git/cargo/flutter/pytest checks. If AGENTS.md or
   .opencode/skills/ is missing in a project, call init_project_skills +
   sync_index_map once.
   ```

If your agent still doesn't reach for PolyMCP on its own, the global snippet
(layer 3) is the fix — server instructions vary in how faithfully each
client surfaces them.

---

## Manual Install (if you prefer)

```bash
git clone https://github.com/7xme/polymcp.git ~/.mcp-servers/polymcp
cd ~/.mcp-servers/polymcp
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e .
```

(On Windows the venv interpreter is `.venv\Scripts\python.exe`, not `.venv/bin/python` — or just use `install.ps1` above, which handles all of this.)

Then add to your MCP config:

```json
{
  "mcpServers": {
    "polymcp": {
      "command": "~/.mcp-servers/polymcp/.venv/bin/python",
      "args": ["~/.mcp-servers/polymcp/server.py"],
      "transport": "stdio"
    }
  }
}
```

---

## Development

```bash
# Run directly (for testing)
python server.py

# Install in editable mode
pip install -e .
```

---

## License

MIT — Built by [Seven X Me](https://github.com/7xme) for the MCP ecosystem.