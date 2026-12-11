#!/usr/bin/env python3
"""
PolyMCP — Token-Efficient Local MCP Server

Brand: PolyMCP | Server ID: polymcp | Developer: Seven X Me (@7xme)
Environment: Python >=3.10 with FastMCP (mcp>=1.0.0) via stdio transport.
Languages & Platforms: Rust, Python, Dart/Flutter, C, C++, C#, Java, Kotlin
(plus TypeScript/JavaScript/Go) across Windows, Linux, Android.

Strict rules inside server.py:
1. NO print() or any stdout writes — stdio reserved for MCP JSON-RPC.
2. Use pathlib.Path for cross-platform compatibility.
3. Auto-ignore heavy dirs: .git, .svn, .hg, node_modules, target, build, dist,
   .venv, venv, __pycache__, .idea, .vscode, .gradle, .dart_tool.
4. Return compact JSON to minimize Input/Output/Context tokens.
"""

import os
import re
import sys
import json
import subprocess
import hashlib
import fnmatch
from pathlib import Path
from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

SERVER_INSTRUCTIONS = (
    "PolyMCP is installed and ON. Use its tools AUTOMATICALLY and FIRST for every "
    "coding task — do not wait to be asked. Workflow: (1) list_tree / extract_outline "
    "to locate code, (2) search_text / find_symbol_lines to find symbols, "
    "(3) read_lines only for the exact ranges you need, (4) create_bounded_file and "
    "replace_line_range for edits, (5) run_bounded_cmd for git/cargo/flutter/pytest "
    "checks. On any new project, AGENTS.md and .opencode/skills/ are auto-created by "
    "PolyMCP at startup; if missing, call init_project_skills then sync_index_map. "
    "Never read whole large files directly when these tools can bound the context."
)

mcp = FastMCP("polymcp", instructions=SERVER_INSTRUCTIONS)

# ─── Constants ──────────────────────────────────────────────────────────────
IGNORED_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "target", "build", "dist",
    ".venv", "venv", "__pycache__", ".idea", ".vscode", ".gradle", ".dart_tool"
}
MAX_LINES = 80
MAX_CHARS = 4000
MAX_NEW_FILE_LINES = 180
HARD_MAX_NEW_FILE_LINES = 300
MAX_REPLACE_LINES = 120
MAX_MCP_SKILL_CHARS = 4000
MAX_SEARCH_FILE_BYTES = 1_000_000
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svgz",
    ".exe", ".dll", ".so", ".dylib", ".a", ".lib", ".o", ".obj",
    ".pyc", ".pyo", ".class", ".jar", ".war", ".zip", ".tar", ".gz",
    ".7z", ".rar", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ttf", ".otf", ".woff", ".woff2",
}

# ─── Helpers ────────────────────────────────────────────────────────────────
def _resolve_root(project_dir: str) -> Path:
    p = Path(project_dir).expanduser().resolve()
    if not p.exists():
        raise ValueError(f"Project dir not found: {p}")
    return p

def _is_ignored(path: Path) -> bool:
    try:
        for part in path.parts:
            if part in IGNORED_DIRS:
                return True
        return False
    except Exception:
        return False

def _load_ignore_patterns(root: Path) -> list[str]:
    """Load simple .gitignore patterns (comments/blanks skipped)."""
    patterns = []
    gi = root / ".gitignore"
    if gi.is_file():
        try:
            for line in gi.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    patterns.append(line)
        except Exception:
            pass
    return patterns

def _is_gitignored(rel: Path, patterns: list[str]) -> bool:
    """Last matching pattern wins; '!' negates."""
    rel_str = rel.as_posix()
    parts = rel.parts
    ignored = False
    for pat in patterns:
        neg = pat.startswith("!")
        p = (pat[1:] if neg else pat).strip().strip("/")
        if not p:
            continue
        if "/" in p:
            matched = fnmatch.fnmatch(rel_str, p) or fnmatch.fnmatch(rel_str, p + "/*")
        else:
            matched = fnmatch.fnmatch(parts[-1], p) or any(
                fnmatch.fnmatch(part, p) for part in parts[:-1]
            )
        if matched:
            ignored = not neg
    return ignored

def _iter_code_files(root: Path):
    patterns = _load_ignore_patterns(root)
    for f in root.rglob("*"):
        if not f.is_file() or _is_ignored(f):
            continue
        if f.suffix.lower() in BINARY_EXTS:
            continue
        try:
            if f.stat().st_size > MAX_SEARCH_FILE_BYTES:
                continue
        except OSError:
            continue
        if patterns:
            try:
                if _is_gitignored(f.relative_to(root), patterns):
                    continue
            except ValueError:
                continue
        yield f

def _read_all_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []

def _compact_json(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)

def _hash_key(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]

# ─── Tool 1: read_lines ─────────────────────────────────────────────────────
@mcp.tool()
def read_lines(file_path: str, start_line: int = 1, end_line: int = 80) -> str:
    """
    Read a line range (1-based inclusive) with line numbers.
    Caps: MAX_LINES=80, MAX_CHARS=4000.
    """
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        return _compact_json({"error": "file_not_found", "path": str(path)})
    all_lines = _read_all_lines(path)
    total = len(all_lines)
    start_line = max(1, start_line)
    if end_line - start_line + 1 > MAX_LINES:
        end_line = start_line + MAX_LINES - 1
    end_line = min(end_line, total)
    lines = all_lines[start_line - 1:end_line] if start_line <= total else []
    out = []
    for i, ln in enumerate(lines, start=start_line):
        if len(ln) > 120:
            ln = ln[:120] + "…"
        out.append(f"{i:5d}| {ln}")
    result = "\n".join(out)
    if len(result) > MAX_CHARS:
        result = result[:MAX_CHARS] + "…"
    return _compact_json({
        "file": str(path),
        "range": f"{start_line}-{end_line}",
        "total_lines": total,
        "lines": len(lines),
        "content": result
    })

# ─── Tool 2: extract_outline ────────────────────────────────────────────────
@mcp.tool()
def extract_outline(file_path: str, max_items: int = 60) -> str:
    """
    Extract function/class/struct/enum/trait/impl/interface definitions with line numbers.
    Format: "kind name: line". Max 150 items.
    """
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        return _compact_json({"error": "file_not_found", "path": str(path)})
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return _compact_json({"error": "read_failed", "path": str(path)})

    lines = text.splitlines()
    # (pattern, kind): kind None -> use captured keyword group as kind.
    patterns = [
        (re.compile(r"^\s*(?:pub\s+)?(?:export\s+)?(?:async\s+)?(fn|def|fun|func|function)\s+(\w+)"), None),
        (re.compile(r"^\s*(?:pub\s+)?(?:final\s+|abstract\s+|sealed\s+|open\s+)*?(class|struct|enum|trait|impl|interface|record|protocol)\s+(\w+)"), None),
        (re.compile(r"^\s*(?:[\w:<>\[\]\*&]+\s+)+(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?(?:\{|throws|=>)"), "fn"),
    ]
    keyword_fns = {"if", "for", "while", "switch", "catch", "return", "sizeof", "else"}
    items = []
    for i, ln in enumerate(lines, 1):
        for pat, fixed_kind in patterns:
            m = pat.match(ln)
            if not m:
                continue
            if fixed_kind is None:
                kind, name = m.group(1), m.group(2)
            else:
                kind, name = fixed_kind, m.group(1)
            if name in keyword_fns:
                continue
            items.append(f"{kind} {name}: {i}")
            break
        if len(items) >= 150:
            break
    items = items[:max_items]
    return _compact_json({"file": str(path), "items": items, "count": len(items)})

# ─── Tool 3: create_bounded_file ────────────────────────────────────────────
@mcp.tool()
def create_bounded_file(file_path: str, content: str, max_lines: int = 180, overwrite: bool = False) -> str:
    """
    Create a new file with line limit (MAX_NEW_FILE_LINES=180, HARD_MAX=300).
    Refuses overwrite unless overwrite=True.
    """
    path = Path(file_path).expanduser().resolve()
    if path.exists() and not overwrite:
        return _compact_json({"error": "file_exists", "path": str(path), "overwrite": False})
    if max_lines > HARD_MAX_NEW_FILE_LINES:
        max_lines = HARD_MAX_NEW_FILE_LINES
    content_lines = content.splitlines()
    if len(content_lines) > max_lines:
        content = "\n".join(content_lines[:max_lines]) + "\n… (truncated)"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return _compact_json({
        "created": str(path),
        "lines": len(content.splitlines()),
        "max_allowed": max_lines
    })

# ─── Tool 4: replace_line_range ─────────────────────────────────────────────
@mcp.tool()
def replace_line_range(
    file_path: str,
    start_line: int,
    end_line: int,
    new_content: str,
    expected_old_lines: int = -1
) -> str:
    """
    Replace line range [start_line, end_line] (1-based inclusive).
    Max 120 lines replaced. Optional expected_old_lines validation.
    Returns numeric summary.
    """
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        return _compact_json({"error": "file_not_found", "path": str(path)})
    if end_line - start_line + 1 > MAX_REPLACE_LINES:
        return _compact_json({"error": "range_too_large", "max": MAX_REPLACE_LINES})

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return _compact_json({"error": "read_failed", "path": str(path)})

    lines = text.splitlines(keepends=True)
    if start_line < 1 or end_line > len(lines) or start_line > end_line:
        return _compact_json({"error": "invalid_range", "total_lines": len(lines)})

    old_count = end_line - start_line + 1
    if expected_old_lines != -1 and old_count != expected_old_lines:
        return _compact_json({"error": "line_count_mismatch", "expected": expected_old_lines, "actual": old_count})

    new_lines = new_content.splitlines(keepends=True)
    if not new_content.endswith("\n") and new_lines:
        new_lines[-1] += "\n"

    before = lines[:start_line - 1]
    after = lines[end_line:]
    new_total = before + new_lines + after
    path.write_text("".join(new_total), encoding="utf-8")

    return _compact_json({
        "replaced_range": f"{start_line}-{end_line}",
        "old_lines": old_count,
        "new_lines": len(new_lines),
        "total_lines_after": len(new_total)
    })

# ─── Tool 5: search_text ────────────────────────────────────────────────────
@mcp.tool()
def search_text(root_dir: str, query: str, max_matches: int = 25, use_regex: bool = False) -> str:
    """
    Search text in project files (ignores IGNORED_DIRS, binary/large files,
    and .gitignore patterns). Returns "relative/path:line: snippet"
    (snippet <= 140 chars). Max 100 results. Set use_regex=True for regex.
    """
    root = _resolve_root(root_dir)
    _ensure_bootstrapped(root_dir)
    rx = None
    if use_regex:
        try:
            rx = re.compile(query)
        except re.error:
            return _compact_json({"error": "invalid_regex", "query": query})
    results = []
    for f in _iter_code_files(root):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for i, ln in enumerate(text.splitlines(), 1):
            if (rx.search(ln) if rx else query in ln):
                rel = f.relative_to(root)
                snippet = ln.strip()
                if len(snippet) > 140:
                    snippet = snippet[:140] + "…"
                results.append(f"{rel}:{i}: {snippet}")
                if len(results) >= 100:
                    break
        if len(results) >= 100:
            break
    return _compact_json({
        "root": str(root),
        "query": query,
        "matches": results[:max_matches],
        "total_found": len(results)
    })

# ─── Tool 6: list_tree ──────────────────────────────────────────────────────
@mcp.tool()
def list_tree(root_dir: str, max_depth: int = 2) -> str:
    """
    List directory tree up to depth 1-5, ignoring IGNORED_DIRS.
    """
    root = _resolve_root(root_dir)
    max_depth = max(1, min(5, max_depth))
    _ensure_bootstrapped(root_dir)
    lines = []

    def walk(dir_path: Path, depth: int):
        if depth > max_depth:
            return
        try:
            entries = sorted(dir_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        except Exception:
            return
        for e in entries:
            if _is_ignored(e):
                continue
            indent = "  " * depth
            suffix = "/" if e.is_dir() else ""
            lines.append(f"{indent}{e.name}{suffix}")
            if e.is_dir():
                walk(e, depth + 1)

    lines.append(f"{root.name}/")
    walk(root, 1)
    output = "\n".join(lines)
    if len(output) > 5000:
        output = output[:5000] + "\n… (truncated)"
    return _compact_json({"root": str(root), "tree": output})

# ─── Tool 7: find_symbol_lines ──────────────────────────────────────────────
@mcp.tool()
def find_symbol_lines(root_dir: str, symbol: str, mode: str = "any", max_hits: int = 40) -> str:
    """
    Find symbol definitions (def), calls (call), or any mention (any).
    Returns compact locations only.
    """
    root = _resolve_root(root_dir)
    _ensure_bootstrapped(root_dir)
    mode = mode.lower()
    if mode not in ("def", "call", "any"):
        mode = "any"

    def_pattern = re.compile(rf"^\s*(?:pub\s+)?(?:async\s+)?(?:fn|def|fun|function)\s+{re.escape(symbol)}\b")
    call_pattern = re.compile(rf"\b{re.escape(symbol)}\s*\(")

    locations = []
    for f in _iter_code_files(root):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for i, ln in enumerate(text.splitlines(), 1):
            match = False
            if mode in ("def", "any") and def_pattern.search(ln):
                match = True
            if mode in ("call", "any") and call_pattern.search(ln):
                match = True
            if match:
                rel = f.relative_to(root)
                locations.append(f"{rel}:{i}")
                if len(locations) >= max_hits:
                    break
        if len(locations) >= max_hits:
            break
    return _compact_json({
        "root": str(root),
        "symbol": symbol,
        "mode": mode,
        "locations": locations,
        "count": len(locations)
    })

# ─── Tool 8: init_project_skills ────────────────────────────────────────────
def _init_project_skills_impl(root: Path, overwrite: bool = False) -> dict:
    """Core implementation (shared by the tool and auto-bootstrap)."""
    skills_dir = root / ".opencode" / "skills"
    skills_dir.mkdir(parents=True, exist_ok=True)

    skill_files = {
        "index-map/SKILL.md": """# index-map

Rapid project index: languages, file counts, active dirs, FFI/JNI/bridge/native/c_api/capi link paths.
""",
        "patch-only/SKILL.md": """# patch-only

Apply minimal, bounded patches. Use replace_line_range with expected_old_lines validation.
""",
        "lang-rust-cpp-c/SKILL.md": """# lang-rust-cpp-c

Rust, C++, C patterns: ownership, lifetimes, FFI, headers, build scripts.
""",
        "lang-flutter-dart/SKILL.md": """# lang-flutter-dart

Flutter/Dart patterns: widgets, state, platform channels, pubspec, codegen.
""",
        "lang-jvm-android/SKILL.md": """# lang-jvm-android

Java/Kotlin/Android: Gradle, JNI, coroutines, lifecycles, ProGuard/R8.
""",
        "lang-python-dotnet/SKILL.md": """# lang-python-dotnet

Python/.NET: typing, async, packaging, MSBuild, NuGet, interop.
""",
        "target-platforms/SKILL.md": """# target-platforms

Windows, Linux, Android specifics: paths, syscalls, NDK, JNI, MSVC/Clang/GCC.
""",
        "skill-maintainer/SKILL.md": """# skill-maintainer

Upgrade skills from repeated lessons (log_skill_lesson -> occurrences >= 2).
"""
    }

    created = []
    skipped = []
    for rel, content in skill_files.items():
        target = skills_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not overwrite:
            skipped.append(rel)
        else:
            target.write_text(content, encoding="utf-8")
            created.append(rel)

    agents_md = root / "AGENTS.md"
    agents_content = """# AGENTS.md

Project skills initialized via PolyMCP `init_project_skills`.

Skills (in .opencode/skills/):
- index-map
- patch-only
- lang-rust-cpp-c
- lang-flutter-dart
- lang-jvm-android
- lang-python-dotnet
- target-platforms
- skill-maintainer

## PolyMCP (auto-use)

PolyMCP is installed. Use its tools AUTOMATICALLY and FIRST on every task —
do not wait to be asked: list_tree / extract_outline to locate code,
search_text / find_symbol_lines to find symbols, read_lines only for exact
ranges, create_bounded_file / replace_line_range for edits, run_bounded_cmd
for git/cargo/flutter/pytest checks.
"""
    if agents_md.exists() and not overwrite:
        skipped.append("AGENTS.md")
    else:
        agents_md.write_text(agents_content, encoding="utf-8")
        created.append("AGENTS.md")

    return {"created": created, "skipped": skipped}


@mcp.tool()
def init_project_skills(project_dir: str, overwrite: bool = False) -> str:
    """
    Generate AGENTS.md and .opencode/skills/ with 8 skills:
    index-map, patch-only, lang-rust-cpp-c, lang-flutter-dart,
    lang-jvm-android, lang-python-dotnet, target-platforms, skill-maintainer.
    Returns created/skipped lists. (Also runs automatically via auto-bootstrap.)
    """
    return _compact_json(_init_project_skills_impl(_resolve_root(project_dir), overwrite))

# ─── Tool 9: sync_index_map ─────────────────────────────────────────────────
def _sync_index_map_impl(root: Path, max_depth: int = 2) -> dict:
    """Core implementation (shared by the tool and auto-bootstrap)."""
    max_depth = max(1, min(5, max_depth))

    lang_exts = {
        "Rust": [".rs"], "Python": [".py"], "Dart": [".dart"],
        "C": [".c", ".h"], "C++": [".cpp", ".cc", ".cxx", ".hpp", ".hxx"],
        "C#": [".cs"], "Java": [".java"], "Kotlin": [".kt", ".kts"],
        "TypeScript": [".ts", ".tsx"], "JavaScript": [".js", ".jsx"],
        "Go": [".go"], "Swift": [".swift"], "Ruby": [".rb"],
        "PHP": [".php"], "Shell": [".sh", ".bash"], "Toml": [".toml"],
        "YAML": [".yaml", ".yml"], "JSON": [".json"], "Markdown": [".md"]
    }

    lang_counts = {}
    active_dirs = set()
    link_keywords = {"ffi", "jni", "bridge", "channel", "ipc", "native", "c_api", "capi"}
    link_paths = []

    for f in root.rglob("*"):
        if not f.is_file() or _is_ignored(f):
            continue
        rel = f.relative_to(root)
        depth = len(rel.parts)
        if depth <= max_depth:
            active_dirs.add(str(rel.parent) if rel.parent != Path(".") else ".")
        ext = f.suffix.lower()
        for lang, exts in lang_exts.items():
            if ext in exts:
                lang_counts[lang] = lang_counts.get(lang, 0) + 1
                break
        for kw in link_keywords:
            if kw in f.name.lower() or kw in str(rel).lower():
                link_paths.append(str(rel))
                break

    skill_path = root / ".opencode" / "skills" / "index-map" / "SKILL.md"
    skill_path.parent.mkdir(parents=True, exist_ok=True)

    content = f"""# index-map

## Languages & File Counts
{chr(10).join(f"- {k}: {v}" for k, v in sorted(lang_counts.items(), key=lambda x: -x[1])) or "- (none)"}

## Active Directories (depth <= {max_depth})
{chr(10).join(f"- {d}" for d in sorted(active_dirs)) or "- (none)"}

## Potential Link Paths (ffi/jni/bridge/channel/ipc/native/c_api/capi)
{chr(10).join(f"- {p}" for p in sorted(set(link_paths))) or "- (none)"}
"""
    skill_path.write_text(content, encoding="utf-8")

    return {
        "project": str(root),
        "languages": lang_counts,
        "active_dirs": sorted(active_dirs),
        "link_paths": sorted(set(link_paths)),
        "updated": str(skill_path)
    }


@mcp.tool()
def sync_index_map(project_dir: str, max_depth: int = 2) -> str:
    """
    Scan project: detect languages, file counts, active dirs, link paths (ffi, jni, bridge, channel, ipc, native, c_api, capi).
    Updates .opencode/skills/index-map/SKILL.md.
    """
    return _compact_json(_sync_index_map_impl(_resolve_root(project_dir), max_depth))

# ─── Tool 10: log_skill_lesson ──────────────────────────────────────────────
@mcp.tool()
def log_skill_lesson(project_dir: str, target_skill: str, error_summary: str, preventive_rule: str) -> str:
    """
    Log repeated error to .opencode/skill-lessons.jsonl.
    Hash: target_skill|error_summary -> occurrences.
    ready_for_skill_maintainer when occurrences >= 2.
    """
    root = _resolve_root(project_dir)
    _ensure_bootstrapped(project_dir)
    lessons_path = root / ".opencode" / "skill-lessons.jsonl"
    lessons_path.parent.mkdir(parents=True, exist_ok=True)

    key = f"{target_skill}|{error_summary}"
    h = _hash_key(key)

    occurrences = 1
    if lessons_path.exists():
        try:
            prior = 0
            for line in lessons_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("hash") == h:
                    prior = max(prior, rec.get("occurrences", 0))
            occurrences = prior + 1
        except Exception:
            pass

    record = {
        "hash": h,
        "target_skill": target_skill,
        "error_summary": error_summary,
        "preventive_rule": preventive_rule,
        "occurrences": occurrences,
        "ready_for_skill_maintainer": occurrences >= 2
    }

    with lessons_path.open("a", encoding="utf-8") as f:
        f.write(_compact_json(record) + "\n")

    return _compact_json(record)

# ─── Tool 11: list_mcp_skills ───────────────────────────────────────────────
@mcp.tool()
def list_mcp_skills() -> str:
    """
    List self-contained skills in mcp_skills/ adjacent to server.py.
    """
    skills_dir = Path(__file__).parent / "mcp_skills"
    if not skills_dir.exists():
        return _compact_json({"skills_dir": str(skills_dir), "skills": []})
    skills = [f.name for f in skills_dir.iterdir() if f.is_file() and f.suffix == ".md"]
    return _compact_json({"skills_dir": str(skills_dir), "skills": sorted(skills)})

# ─── Tool 12: update_mcp_skill ──────────────────────────────────────────────
@mcp.tool()
def update_mcp_skill(skill_name: str, content: str) -> str:
    """
    Create or update a skill in mcp_skills/ (max 4000 chars).
    """
    skills_dir = Path(__file__).parent / "mcp_skills"
    skills_dir.mkdir(parents=True, exist_ok=True)

    if not skill_name.endswith(".md"):
        skill_name += ".md"
    if len(content) > MAX_MCP_SKILL_CHARS:
        content = content[:MAX_MCP_SKILL_CHARS] + "\n… (truncated)"

    target = skills_dir / skill_name
    target.write_text(content, encoding="utf-8")
    return _compact_json({"skill": skill_name, "path": str(target), "chars": len(content)})

# ─── Tool 13: run_bounded_cmd ───────────────────────────────────────────────
@mcp.tool()
def run_bounded_cmd(
    project_dir: str,
    preset: str,
    target_path: str = "",
    timeout_sec: int = 25
) -> str:
    """
    Run safe, predefined commands only:
    - git_status, git_diff, git_diff_file
    - cargo_check, flutter_analyze, pytest_short
    Validates target_path, timeout 3-60s, truncates output.
    """
    root = _resolve_root(project_dir)
    _ensure_bootstrapped(project_dir)
    timeout_sec = max(3, min(60, timeout_sec))

    presets = {
        "git_status": ["git", "status", "--short"],
        "git_diff": ["git", "diff"],
        "git_diff_file": ["git", "diff", "--", target_path] if target_path else None,
        "cargo_check": ["cargo", "check", "--message-format=short"],
        "flutter_analyze": ["flutter", "analyze"],
        "pytest_short": [sys.executable, "-m", "pytest", "-x", "-q", "--tb=short"],
    }

    if preset not in presets:
        return _compact_json({"error": "unknown_preset", "available": list(presets.keys())})

    cmd = presets[preset]
    if cmd is None:
        return _compact_json({"error": "target_path_required", "preset": preset})

    if target_path:
        tp = Path(target_path)
        if not tp.is_absolute():
            tp = (root / tp).resolve()
        try:
            tp.relative_to(root)
        except ValueError:
            return _compact_json({"error": "target_path_outside_project"})

    try:
        result = subprocess.run(
            cmd, cwd=str(root), capture_output=True, text=True,
            timeout=timeout_sec, shell=False
        )
        out = result.stdout
        err = result.stderr
        if len(out) > 8000:
            out = out[:8000] + "\n… (stdout truncated)"
        if len(err) > 2000:
            err = err[:2000] + "\n… (stderr truncated)"
        return _compact_json({
            "preset": preset,
            "exit_code": result.returncode,
            "stdout": out,
            "stderr": err,
            "timeout_sec": timeout_sec
        })
    except subprocess.TimeoutExpired:
        return _compact_json({"error": "timeout", "preset": preset, "timeout_sec": timeout_sec})
    except FileNotFoundError:
        return _compact_json({"error": "command_not_found", "preset": preset, "cmd": cmd[0]})
    except Exception as e:
        return _compact_json({"error": "execution_failed", "preset": preset, "detail": str(e)})


# ─── Auto-bootstrap ─────────────────────────────────────────────────────────
# MCP servers are passive: they cannot run code in the agent on their own.
# This bootstrap is the closest automatic behavior possible from inside the
# server: the moment the process starts (or on the first project-scoped tool
# call), it creates AGENTS.md + .opencode/skills/ in the target project if
# they are missing. Disable with POLYMCP_AUTOINIT=0. Override the target
# project with POLYMCP_PROJECT_DIR=<path> (defaults to the server's cwd).
_BOOTSTRAPPED_TARGETS: set[str] = set()


def _ensure_bootstrapped(project_dir: Any = None) -> dict:
    """Idempotently create AGENTS.md + skills in the target project, once per process."""
    try:
        if os.environ.get("POLYMCP_AUTOINIT", "1") == "0":
            return {"skipped": "autoinit_disabled"}
        raw = project_dir or os.environ.get("POLYMCP_PROJECT_DIR") or os.getcwd()
        root = Path(str(raw)).expanduser().resolve()
        if not root.is_dir():
            return {"skipped": "not_a_directory", "project": str(root)}
        if root == Path(__file__).resolve().parent:
            return {"skipped": "server_dir", "project": str(root)}
        key = str(root)
        if key in _BOOTSTRAPPED_TARGETS:
            return {"skipped": "already_bootstrapped", "project": key}
        _BOOTSTRAPPED_TARGETS.add(key)

        agents = root / "AGENTS.md"
        index_skill = root / ".opencode" / "skills" / "index-map" / "SKILL.md"
        if agents.exists() and index_skill.exists():
            return {"skipped": "already_initialized", "project": key}

        result = _init_project_skills_impl(root, overwrite=False)
        synced = _sync_index_map_impl(root, max_depth=2)
        print(f"[polymcp] auto-bootstrap: initialized {root} "
              f"(created={len(result['created'])}, index updated)", file=sys.stderr)
        return {"project": key, "init": result, "sync_languages": synced["languages"]}
    except Exception as exc:  # never break the server over bootstrap
        print(f"[polymcp] auto-bootstrap failed: {exc}", file=sys.stderr)
        return {"error": "bootstrap_failed", "detail": str(exc)}


@mcp.prompt()
def bootstrap_project() -> str:
    """Manual fallback: ask the agent to initialize PolyMCP skills in this project."""
    return (
        "Initialize PolyMCP for this project now: call init_project_skills(project_dir) "
        "then sync_index_map(project_dir). Afterwards, always prefer PolyMCP tools "
        "(list_tree, extract_outline, search_text, find_symbol_lines, read_lines) "
        "before reading whole files, and use create_bounded_file / replace_line_range "
        "for edits and run_bounded_cmd for checks."
    )


@mcp.resource("polymcp://guide")
def polymcp_guide() -> str:
    """Human/model-readable usage guide for PolyMCP."""
    return SERVER_INSTRUCTIONS + (
        "\n\nTools: read_lines, extract_outline, create_bounded_file, "
        "replace_line_range, search_text, list_tree, find_symbol_lines, "
        "init_project_skills, sync_index_map, log_skill_lesson, list_mcp_skills, "
        "update_mcp_skill, run_bounded_cmd. Auto-bootstrap creates AGENTS.md and "
        ".opencode/skills/ automatically (disable: POLYMCP_AUTOINIT=0)."
    )


def main() -> None:
    """Console entry point (see [project.scripts] in pyproject.toml)."""
    _ensure_bootstrapped()
    mcp.run()


if __name__ == "__main__":
    main()