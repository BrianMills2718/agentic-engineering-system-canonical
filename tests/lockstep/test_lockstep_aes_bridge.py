"""Tests for layout-based `lockstep.aes_bridge` helpers and committed blob reads."""

from lockstep_support import sh
from lockstep.aes_bridge import artifact_for_path, committed_text, find_root, is_governed


def test_find_root_and_artifact_resolution_from_layout(proj):
    assert find_root(proj / "src") == proj.resolve()
    assert artifact_for_path(proj, "src/greeter/__init__.py") == "src:greeter:__init__.py"
    assert is_governed(proj, "src/greeter/extra.py")
    assert not is_governed(proj, "README.md")


def test_committed_text_reads_base_ref_not_working_tree(tmp_path):
    (tmp_path / "note.txt").write_text("base\n", encoding="utf-8")
    sh("git init -q -b main && git add -A && git commit -q -m base", tmp_path)
    (tmp_path / "note.txt").write_text("edited\n", encoding="utf-8")
    assert committed_text(tmp_path, "HEAD", "note.txt") == "base\n"
    (tmp_path / "note.txt").unlink()
    assert committed_text(tmp_path, "HEAD", "note.txt") == "base\n"
    assert committed_text(tmp_path, "HEAD", "missing.txt") is None
