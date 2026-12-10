#!/usr/bin/env bash
# ─── PolyMCP Install (bash: Linux / macOS / Windows Git Bash) ───
# Clones (or updates) PolyMCP, creates a venv, installs deps, and registers
# the `polymcp` MCP server in every existing MCP client config it finds
# (Claude Code, Claude Desktop, OpenCode, Codex, Hermes).
#
# Override the install dir with POLYMCP_DEST=/path/to/dir
set -euo pipefail

REPO="https://github.com/7xme/polymcp.git"
DEST="${POLYMCP_DEST:-${HOME}/.mcp-servers/polymcp}"

fail() { echo "❌ $*" >&2; exit 1; }

# ─── OS / venv layout ───────────────────────────────────────────────────────
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) OS="windows" ;;
  Darwin*)              OS="macos" ;;
  *)                    OS="linux" ;;
esac

if [[ "$OS" == "windows" ]]; then
  VENV_BIN="Scripts"   # .venv\Scripts\python.exe (not .venv/bin/python)
  to_native() { command -v cygpath >/dev/null 2>&1 && cygpath -m "$1" || printf '%s' "$1"; }
else
  VENV_BIN="bin"
  to_native() { printf '%s' "$1"; }
fi

# ─── Find a working Python 3.10+ ────────────────────────────────────────────
# NOTE: bare `python3` on Windows is often the Microsoft Store stub that
# exits non-zero ("Python was not found") — verify by actually running it.
pick_python() {
  local cand
  for cand in python3 python; do
    command -v "$cand" >/dev/null 2>&1 || continue
    "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>/dev/null || continue
    printf '%s' "$cand"; return 0
  done
  if command -v py >/dev/null 2>&1; then
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>/dev/null \
      && { printf 'py -3'; return 0; }
  fi
  return 1
}
PY_WITH_ARGS="$(pick_python)" || fail "No Python >= 3.10 found. Install Python from python.org / your package manager and re-run."
read -ra PY_CMD <<< "$PY_WITH_ARGS"
echo "🐍 Using python: $PY_WITH_ARGS ($OS)"

# ─── Clone or update ────────────────────────────────────────────────────────
echo "📦 Installing PolyMCP to $DEST ..."
if [[ -d "$DEST/.git" ]]; then
  git -C "$DEST" pull --ff-only || echo "⚠️  git pull failed — keeping existing checkout."
elif [[ -e "$DEST" && -n "$(ls -A "$DEST" 2>/dev/null)" ]]; then
  fail "$DEST exists and is not a git checkout. Set POLYMCP_DEST to a free path."
else
  git clone --depth 1 "$REPO" "$DEST" || fail "git clone failed (see above)."
fi

# ─── Venv & deps ────────────────────────────────────────────────────────────
echo "🐍 Creating venv & installing..."
"${PY_CMD[@]}" -m venv "$DEST/.venv"              || fail "venv creation failed."
VENV_PY="$DEST/.venv/$VENV_BIN/python"
[[ "$OS" == "windows" ]] && VENV_PY="${VENV_PY}.exe"
"$VENV_PY" -m pip install -U pip                  || fail "pip upgrade failed."
"$VENV_PY" -m pip install -e "$DEST"              || fail "pip install -e failed."

# Paths written into client JSON must be native Windows paths (C:/...) on
# Windows, not MSYS paths (/c/...) — Claude Desktop / Claude Code are native.
PY_JSON="$(to_native "$VENV_PY")"
SERVER_JSON="$(to_native "$DEST/server.py")"

# ─── MCP client configs ─────────────────────────────────────────────────────
# ${APPDATA:-...} — APPDATA is unset on macOS/Linux; with `set -u` a bare
# "$APPDATA" there aborts the script.
APPDATA_NORM="${APPDATA:-${HOME}/AppData/Roaming}"
[[ "$OS" == "windows" && -n "${APPDATA:-}" ]] && APPDATA_NORM="$(to_native "$APPDATA")"

CONFIG_CANDIDATES=(
  "${HOME}/.claude.json"                                                    # Claude Code
  "${APPDATA_NORM}/Claude/claude_desktop_config.json"                       # Claude Desktop (Windows)
  "${HOME}/Library/Application Support/Claude/claude_desktop_config.json"   # Claude Desktop (macOS)
  "${HOME}/.config/opencode/mcp.json"                                       # OpenCode
  "${HOME}/.codex/mcp.json"                                                 # Codex
  "${HOME}/.hermes/mcp.json"                                                # Hermes
  "${APPDATA_NORM}/opencode/mcp.json"                                       # OpenCode (Windows)
)

register() {  # $1 = config path (native form for display)
  "$VENV_PY" - "$1" "$PY_JSON" "$SERVER_JSON" <<'PYEOF'
import json, sys
# Native Windows python on a cp1252 console/pipe cannot encode emoji etc.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
path, py, srv = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    with open(path, encoding="utf-8-sig") as f:   # tolerate BOM from PS 5.1
        cfg = json.load(f)
except json.JSONDecodeError:
    print(f"ERROR: {path} is not valid JSON - fix it, then re-run this installer.", file=sys.stderr)
    sys.exit(1)
if not isinstance(cfg, dict):
    print(f"ERROR: {path} does not contain a JSON object - fix it, then re-run.", file=sys.stderr)
    sys.exit(1)
cfg.setdefault("mcpServers", {})["polymcp"] = {"command": py, "args": [srv]}
with open(path, "w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=2)
    f.write("\n")
print(f"OK: Registered in {path}")
PYEOF
}

REGISTERED=0
for cfg in "${CONFIG_CANDIDATES[@]}"; do
  cfg_native="$(to_native "$cfg")"
  if [[ -f "$cfg_native" ]]; then
    register "$cfg_native"
    REGISTERED=$((REGISTERED + 1))
  fi
done

if [[ "$REGISTERED" -eq 0 ]]; then
  case "$OS" in
    windows) DEFAULT_CONFIG="${APPDATA_NORM}/Claude/claude_desktop_config.json" ;;
    macos)   DEFAULT_CONFIG="${HOME}/Library/Application Support/Claude/claude_desktop_config.json" ;;
    *)       DEFAULT_CONFIG="${HOME}/.config/opencode/mcp.json" ;;
  esac
  echo "ℹ️  No existing MCP client config found — creating $DEFAULT_CONFIG"
  mkdir -p "$(dirname "$DEFAULT_CONFIG")"
  printf '{"mcpServers": {}}\n' > "$DEFAULT_CONFIG"
  register "$DEFAULT_CONFIG"
fi

# ─── Verify (must NOT run `python server.py --help`: the server has no --help
# and would block forever on stdio waiting for JSON-RPC) ─────────────────────
echo "🔍 Verifying (import check)..."
PYTHONPATH="$DEST" "$VENV_PY" -c "import server; print('OK: polymcp imports OK')" \
  || fail "Verification failed — server.py does not import in the new venv."

echo "🚀 Done! Restart your agent / MCP client to load polymcp."
