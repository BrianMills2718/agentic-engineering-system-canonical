"""Tests for layout-based `lockstep.plumbing.layout_io` helpers and committed blob reads."""

from lockstep_support import sh
from lockstep.plumbing.layout_io import artifact_for_path, committed_text, find_root, is_governed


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


def _commit_yaml(root, text):
    (root / "lockstep.yaml").write_text(text, encoding="utf-8")
    sh("git add -A && git commit -q -m yaml", root)


def test_governed_folders_are_read_at_the_base_not_the_working_tree(proj):
    from lockstep.plumbing.layout_io import _governed_at
    _commit_yaml(proj, "governed: [' docs/ ', 5, '', 'notes/']\n")
    (proj / "lockstep.yaml").write_text("governed: [src/]\n", encoding="utf-8")
    assert _governed_at(proj, "HEAD") == ["docs/", "notes/"]  # stripped; non-strings and blanks dropped
    assert _governed_at(proj, None) == ["src/"]
    assert is_governed(proj, "docs/a.md", "HEAD")
    assert not is_governed(proj, "src/a.py", "HEAD")
    assert is_governed(proj, "src/a.py")
    assert not is_governed(proj, "docs/a.md")


def test_governed_at_base_falls_back_when_the_committed_file_has_no_governed_list(proj):
    from lockstep.plumbing.layout_io import _governed_at
    for committed in ("- a\n- b\n", "other: 1\n", "governed: docs/\n", ""):
        _commit_yaml(proj, committed)
        (proj / "lockstep.yaml").write_text("governed: [src/]\n", encoding="utf-8")
        assert _governed_at(proj, "HEAD") == ["src/"], committed


def test_a_dot_slash_entry_covers_the_whole_repository():
    from lockstep.plumbing.layout_io import under_governed
    assert under_governed("a/b.py", "./")
    assert under_governed("a/b.py", ".")
