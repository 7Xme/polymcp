# --- PolyMCP Install (PowerShell / Windows) ---
# Clones (or updates) PolyMCP, creates a venv, installs deps, and registers
# the `polymcp` MCP server in every existing MCP client config it finds
# (Claude Code, Claude Desktop, OpenCode, Codex, Hermes).
#
# NOTE: keep this file pure ASCII. Windows PowerShell 5.1 reads BOM-less
# .ps1 files as ANSI, so non-ASCII characters (emoji, em-dashes) break it.
#
# Override the install dir:  $env:POLYMCP_DEST = "D:\tools\polymcp"
$ErrorActionPreference = 'Stop'

$REPO = "https://github.com/7xme/polymcp.git"
$DEST = if ($env:POLYMCP_DEST) { $env:POLYMCP_DEST } else { "$env:USERPROFILE\.mcp-servers\polymcp" }

function Test-Python([string[]]$Prefix) {
    # Bare `python`/`python3` on Windows is often the Microsoft Store stub,
    # which writes to stderr. In PS 5.1, $ErrorActionPreference='Stop' would
    # turn that redirected stderr into a terminating NativeCommandError
    # before we can fall through to the next candidate - so scope it locally.
    $ErrorActionPreference = 'Continue'
    & @Prefix -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
    return ($LASTEXITCODE -eq 0)
}

$PY_CMD = $null
foreach ($cand in @(@('python3'), @('python'), @('py', '-3'))) {
    if (Test-Python $cand) { $PY_CMD = $cand; break }
}
if (-not $PY_CMD) { throw "No Python >= 3.10 found. Install Python from python.org and re-run." }
Write-Host "[py] Using python: $($PY_CMD -join ' ')"

Write-Host "[pkg] Installing PolyMCP to $DEST ..."
if (Test-Path "$DEST\.git") {
    git -C $DEST pull --ff-only
    if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: git pull failed - keeping existing checkout." }
} elseif ((Test-Path $DEST) -and (Get-ChildItem $DEST -Force | Select-Object -First 1)) {
    throw "$DEST exists and is not a git checkout. Set POLYMCP_DEST to a free path."
} else {
    git clone --depth 1 $REPO $DEST
    if ($LASTEXITCODE -ne 0) { throw "git clone failed (see above)." }
}

Write-Host "[py] Creating venv & installing..."
& @PY_CMD -m venv "$DEST\.venv"
if ($LASTEXITCODE -ne 0) { throw "venv creation failed." }
$PYTHON = "$DEST\.venv\Scripts\python.exe"
$SERVER = "$DEST\server.py"
& $PYTHON -m pip install -U pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $PYTHON -m pip install -e $DEST
if ($LASTEXITCODE -ne 0) { throw "pip install -e failed." }

$CONFIG_CANDIDATES = @(
    "$env:USERPROFILE\.claude.json",                                  # Claude Code
    "$env:APPDATA\Claude\claude_desktop_config.json",                 # Claude Desktop
    "$env:APPDATA\opencode\mcp.json",                                 # OpenCode
    "$env:USERPROFILE\.codex\mcp.json",                               # Codex
    "$env:USERPROFILE\.hermes\mcp.json"                               # Hermes
)

function Register-Polymcp([string]$Path) {
    $raw = Get-Content $Path -Raw
    $json = if ([string]::IsNullOrWhiteSpace($raw)) { [pscustomobject]@{} }
            else { $raw | ConvertFrom-Json }
    if (-not $json.mcpServers) {
        $json | Add-Member -NotePropertyName mcpServers `
            -NotePropertyValue ([pscustomobject]@{}) -Force
    }
    $entry = [pscustomobject]@{ command = $PYTHON; args = @($SERVER) }
    $json.mcpServers | Add-Member -NotePropertyName polymcp `
        -NotePropertyValue $entry -Force
    $text = $json | ConvertTo-Json -Depth 10
    # Write UTF-8 *without* BOM: PS 5.1's `Out-File -Encoding utf8` emits a
    # BOM that strict JSON parsers (Python json.load) reject.
    [System.IO.File]::WriteAllText($Path, $text + "`n",
        (New-Object System.Text.UTF8Encoding $false))
    Write-Host "OK: Registered in $Path"
}

$existing = @($CONFIG_CANDIDATES | Where-Object { Test-Path $_ })
if ($existing.Count -eq 0) {
    $fallback = "$env:APPDATA\Claude\claude_desktop_config.json"
    Write-Host "NOTE: No existing MCP client config found - creating $fallback"
    New-Item -ItemType Directory -Force (Split-Path $fallback) | Out-Null
    [System.IO.File]::WriteAllText($fallback, '{"mcpServers":{}}' + "`n",
        (New-Object System.Text.UTF8Encoding $false))
    $existing = @($fallback)
}
$existing | ForEach-Object { Register-Polymcp $_ }

# Verify by import - NOT `python server.py --help`: the server has no --help
# and would block forever on stdio waiting for JSON-RPC.
Write-Host "VERIFY: import check..."
$env:PYTHONPATH = $DEST
& $PYTHON -c "import server; print('OK: polymcp imports OK')"
if ($LASTEXITCODE -ne 0) { throw "Verification failed - server.py does not import in the new venv." }

Write-Host "DONE: Restart your agent / MCP client to load polymcp."
