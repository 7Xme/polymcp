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

Copy-paste this into **any agent or CLI that supports MCP** (OpenCode, Codex, Hermes, Claude Desktop, etc.) — it auto-clones, sets up venv, installs deps, and registers the server.

```bash
# ─── PolyMCP One-Prompt Install ───
set -euo pipefail
REPO="https://github.com/7xme/polymcp.git"
DEST="${HOME}/.mcp-servers/polymcp"
# Windows: DEST="${USERPROFILE}/.mcp-servers/polymcp"

echo "📦 Cloning PolyMCP..."
git clone --depth 1 "$REPO" "$DEST" 2>/dev/null || (cd "$DEST" && git pull)

echo "🐍 Creating venv & installing..."
python3 -m venv "$DEST/.venv"
"$DEST/.venv/bin/pip" install -U pip
"$DEST/.venv/bin/pip" install -e "$DEST"

# Detect MCP config location
CONFIG_PATHS=(
  "$HOME/.config/opencode/mcp.json"           # OpenCode
  "$HOME/.codex/mcp.json"                     # Codex
  "$HOME/.hermes/mcp.json"                    # Hermes
  "$HOME/Library/Application Support/Claude/claude_desktop_config.json"  # Claude Desktop macOS
  "$APPDATA/Claude/claude_desktop_config.json" # Claude Desktop Windows
)
CONFIG=""
for p in "${CONFIG_PATHS[@]}"; do
  if [[ -f "$p" ]]; then CONFIG="$p"; break; fi
done
if [[ -z "$CONFIG" ]]; then
  CONFIG="${HOME}/.config/opencode/mcp.json"
  mkdir -p "$(dirname "$CONFIG")"
  echo '{"mcpServers":{}}' > "$CONFIG"
fi

PYTHON="$DEST/.venv/bin/python"
SERVER="$DEST/server.py"

# Use jq if available, else Python
if command -v jq >/dev/null 2>&1; then
  jq --arg py "$PYTHON" --arg srv "$SERVER" \
    '.mcpServers.polymcp = {"command": $py, "args": [$srv], "transport": "stdio"}' \
    "$CONFIG" > "$CONFIG.tmp" && mv "$CONFIG.tmp" "$CONFIG"
else
  python3 -c "
import json, sys
cfg = json.load(open(sys.argv[1]))
cfg.setdefault('mcpServers', {})['polymcp'] = {
  'command': sys.argv[2], 'args': [sys.argv[3]], 'transport': 'stdio'
}
json.dump(cfg, open(sys.argv[1], 'w'), indent=2)
" "$CONFIG" "$PYTHON" "$SERVER"
fi

echo "✅ PolyMCP registered in $CONFIG"
echo "🔍 Verifying..."
"$PYTHON" "$SERVER" --help 2>&1 | head -3 || true
echo "🚀 Done! Restart your agent to load polymcp."
```

**Windows PowerShell version:**

```powershell
# ─── PolyMCP One-Prompt Install (PowerShell) ───
$REPO = "https://github.com/7xme/polymcp.git"
$DEST = "$env:USERPROFILE\.mcp-servers\polymcp"

Write-Host "📦 Cloning PolyMCP..."
if (-not (Test-Path $DEST)) { git clone --depth 1 $REPO $DEST } else { cd $DEST; git pull }

Write-Host "🐍 Creating venv & installing..."
python -m venv "$DEST\.venv"
& "$DEST\.venv\Scripts\pip" install -U pip
& "$DEST\.venv\Scripts\pip" install -e $DEST

$CONFIG_PATHS = @(
  "$env:APPDATA\opencode\mcp.json",
  "$env:APPDATA\codex\mcp.json",
  "$env:APPDATA\hermes\mcp.json",
  "$env:APPDATA\Claude\claude_desktop_config.json"
)
$CONFIG = $CONFIG_PATHS | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $CONFIG) {
  $CONFIG = "$env:APPDATA\opencode\mcp.json"
  New-Item -ItemType Directory -Force (Split-Path $CONFIG) | Out-Null
  '{"mcpServers":{}}' | Out-File -Encoding utf8 $CONFIG
}

$PYTHON = "$DEST\.venv\Scripts\python.exe"
$SERVER = "$DEST\server.py"

$json = Get-Content $CONFIG -Raw | ConvertFrom-Json
$json.mcpServers.polymcp = @{ command = $PYTHON; args = @($SERVER); transport = "stdio" }
$json | ConvertTo-Json -Depth 5 | Out-File -Encoding utf8 $CONFIG

Write-Host "✅ PolyMCP registered in $CONFIG"
Write-Host "🔍 Verifying..."
& $PYTHON $SERVER --help 2>&1 | Select-Object -First 3
Write-Host "🚀 Done! Restart your agent to load polymcp."
```

---

## Manual Install (if you prefer)

```bash
git clone https://github.com/7xme/polymcp.git ~/.mcp-servers/polymcp
cd ~/.mcp-servers/polymcp
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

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