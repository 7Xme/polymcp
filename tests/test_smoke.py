"""Smoke tests for PolyMCP tools (call the plain functions directly)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server


def test_read_lines_clamps_and_bounds(tmp_path):
    p = tmp_path / "a.py"
    p.write_text("\n".join(f"line{i}" for i in range(1, 201)), encoding="utf-8")
    out = server.read_lines(str(p), 195, 500)
    assert '"total_lines":200' in out
    assert "195|" in out


def test_create_bounded_file_refuses_overwrite(tmp_path):
    p = tmp_path / "b.py"
    assert "created" in server.create_bounded_file(str(p), "x = 1\n")
    assert "file_exists" in server.create_bounded_file(str(p), "y = 2\n")
    assert "created" in server.create_bounded_file(str(p), "y = 2\n", overwrite=True)


def test_replace_line_range(tmp_path):
    p = tmp_path / "c.py"
    p.write_text("a\nb\nc\n", encoding="utf-8")
    out = server.replace_line_range(str(p), 2, 2, "B\n", expected_old_lines=1)
    assert '"old_lines":1' in out
    bad = server.replace_line_range(str(p), 2, 2, "B\n", expected_old_lines=5)
    assert "line_count_mismatch" in bad


def test_extract_outline(tmp_path):
    p = tmp_path / "d.py"
    p.write_text(
        "class Foo:\n    def bar(self):\n        pass\n\ndef baz():\n    pass\n",
        encoding="utf-8",
    )
    out = server.extract_outline(str(p))
    assert "class Foo: 1" in out
    assert "def bar: 2" in out
    assert "def baz: 5" in out


def test_extract_outline_c_family(tmp_path):
    p = tmp_path / "e.c"
    p.write_text("int add(int a, int b) {\n    return a + b;\n}\n", encoding="utf-8")
    out = server.extract_outline(str(p))
    assert "fn add: 1" in out


def test_log_skill_lesson_occurrences(tmp_path):
    r1 = server.log_skill_lesson(str(tmp_path), "patch-only", "boom", "check first")
    r2 = server.log_skill_lesson(str(tmp_path), "patch-only", "boom", "check first")
    r3 = server.log_skill_lesson(str(tmp_path), "patch-only", "boom", "check first")
    assert '"occurrences":1' in r1
    assert '"occurrences":2' in r2
    assert '"occurrences":3' in r3
    assert '"ready_for_skill_maintainer":true' in r3


def test_main_entrypoint_exists():
    assert callable(server.main)


def test_auto_bootstrap_creates_project_filler(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYMCP_PROJECT_DIR", str(tmp_path))
    monkeypatch.delenv("POLYMCP_AUTOINIT", raising=False)
    server._BOOTSTRAPPED_TARGETS.discard(str(tmp_path.resolve()))
    result = server._ensure_bootstrapped()
    assert (tmp_path / "AGENTS.md").exists()
    assert (tmp_path / ".opencode" / "skills" / "index-map" / "SKILL.md").exists()
    assert "init" in result
    # Second call in same process: no-op, user edits preserved.
    (tmp_path / "AGENTS.md").write_text("user edits\n", encoding="utf-8")
    again = server._ensure_bootstrapped()
    assert again.get("skipped") == "already_bootstrapped"
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "user edits\n"


def test_auto_bootstrap_respects_disable(tmp_path, monkeypatch):
    monkeypatch.setenv("POLYMCP_AUTOINIT", "0")
    result = server._ensure_bootstrapped(str(tmp_path))
    assert result.get("skipped") == "autoinit_disabled"
    assert not (tmp_path / "AGENTS.md").exists()
