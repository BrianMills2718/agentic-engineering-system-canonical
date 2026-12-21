"""Whole-tree plan check (`lockstep check --repo PATH [--base REF] [--json]`)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from lockstep_support import ENV, sh
from lockstep.checks_domain.check_layout import check


def run_cli(proj: Path) -> tuple[int, dict]:
    p = subprocess.run([sys.executable, "-m", "lockstep.checks_domain.check_layout", "--repo", str(proj), "--json"],
                       env=ENV, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_matching_planned_file_allows(proj):
    code = proj / "src/greeter/__init__.py"
    code.write_text(code.read_text().replace('f"Hello, {name}!"', 'f"Hello, {name}!"  # same greeting'))
    rc, out = run_cli(proj)
    assert (rc, out["decision"]) == (0, "allow")
    assert [(f["path"], f["kind"]) for f in out["files"]] == [("src/greeter/__init__.py", "planned")]
    assert "1 planned file checked, none stale" in out["summary"]


def test_new_unplanned_file_in_governed_folder_blocks(proj):
    (proj / "src/greeter/extra.py").write_text("X = 1\n")
    rc, out = run_cli(proj)
    assert (rc, out["decision"]) == (1, "block")
    assert out["files"] == [{"path": "src/greeter/extra.py", "kind": "unplanned", "blocks": True,
                             "reason": out["files"][0]["reason"]}]
    assert "is not in the plan" in out["files"][0]["reason"]


def test_file_outside_governed_folders_is_ignored(proj):
    (proj / "NOTES.md").write_text("a note\n")
    rc, out = run_cli(proj)
    assert (rc, out["decision"], out["files"], out["ignored"]) == (0, "allow", [], 1)


def test_deleted_planned_file_blocks(proj):
    (proj / "src/greeter/__init__.py").unlink()
    rc, out = run_cli(proj)
    assert (rc, out["decision"]) == (1, "block")
    assert out["files"][0]["kind"] == "deleted"


def test_not_adopted_allows(tmp_path):
    sh("git init -q -b main", tmp_path)
    (tmp_path / "a.py").write_text("x = 1\n")
    out = check(tmp_path)
    assert out["decision"] == "allow" and out["adopted"] is False


def test_text_output_ends_with_counts(proj):
    (proj / "src/greeter/extra.py").write_text("X = 1\n")
    p = subprocess.run([sys.executable, "-m", "lockstep.checks_domain.check_layout", "--repo", str(proj)], env=ENV, capture_output=True, text=True)
    assert p.returncode == 1
    assert p.stdout.splitlines()[-1].startswith("OUTCOME decision=block files=1 unplanned=1 stale=0")


def test_planned_test_edit_remains_allowed(proj):
    code = proj / "tests/test_greet.py"
    code.write_text(code.read_text() + "\n# changed test\n")
    assert check(proj)["decision"] == "allow"


def test_a_change_cannot_loosen_its_own_side_file_rules(proj):
    """The side file is read as it is at the base, so a change cannot loosen its own governed rules."""
    (proj / "src/greeter/off_plan.py").write_text("X = 1\n")
    data = yaml.safe_load((proj / "lockstep.yaml").read_text())
    data["governed"] = []
    (proj / "lockstep.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    rc, out = run_cli(proj)
    assert (rc, [(f["path"], f["kind"]) for f in out["files"]]) == (
        1, [("lockstep.yaml", "side_file"), ("src/greeter/off_plan.py", "unplanned")])
    assert "as it is at HEAD" in out["files"][0]["reason"]


def test_a_side_file_change_applies_once_it_is_committed(proj):
    """A layout row added to lockstep.yaml applies once committed."""
    (proj / "src/greeter/extra.py").write_text("X = 1\n")
    rc, out = run_cli(proj)
    assert (rc, [(f["path"], f["kind"]) for f in out["files"]]) == (
        1, [("src/greeter/extra.py", "unplanned")])
    data = yaml.safe_load((proj / "lockstep.yaml").read_text())
    data["layout"].append({"path": "src/greeter/extra.py", "purpose": "extra", "implements": [], "tests": []})
    (proj / "lockstep.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
    sh("git add lockstep.yaml && git commit -q -m 'plan extra.py'", proj)
    rc, out = run_cli(proj)
    assert (rc, out["decision"]) == (0, "allow")


@pytest.mark.req("check-layout/lockstep-help-lists-subcommands", existing=True)
def test_lockstep_help_lists_subcommands(monkeypatch, capsys):
    from lockstep.checks_domain.check_layout import cli
    monkeypatch.setattr(sys, "argv", ["lockstep", "--help"])
    assert cli() == 0
    out = capsys.readouterr().out
    for cmd in ("init", "check", "layout", "plan", "status", "show", "refresh"):
        assert cmd in out
    monkeypatch.setattr(sys, "argv", ["lockstep"])
    assert cli() == 2
    assert "init" in capsys.readouterr().err


def test_added_symbols_judges_only_what_the_change_adds(proj):
    from lockstep.checks_domain.check_layout import _added_symbols
    rel = "src/greeter/__init__.py"
    path = proj / rel
    path.write_text(path.read_text(encoding="utf-8") + '\n\ndef extra() -> int:\n    return 1  # "é"\n', encoding="utf-8")
    sh("git add -A && git commit -q -m extra", proj)
    assert _added_symbols(proj, "HEAD~1", rel)  # the base lacks `extra`: it is added
    assert _added_symbols(proj, "HEAD", rel) == []  # the base already has it: nothing added
    from lockstep.guard_domain.symbol_gate import added_symbol_problems
    gone = "def extra() -> int:\n    return 1\n"  # `greet` is declared but undefined: only `extra` is added
    path.write_text(gone, encoding="utf-8")
    whole = added_symbol_problems(proj, rel, gone, None)
    assert whole and _added_symbols(proj, "no-such-ref", rel) == whole  # unreadable at the base: a new file, judged whole
    assert _added_symbols(proj, "HEAD", rel) != whole  # a base that has the file also loses `greet`: a removal is reported


def test_added_symbols_reads_the_file_as_utf8_whatever_the_locale(proj, monkeypatch):
    from lockstep.checks_domain.check_layout import _added_symbols
    rel = "src/greeter/__init__.py"
    path = proj / rel
    path.write_text(path.read_text(encoding="utf-8") + '\n\ndef extra() -> int:\n    return 1  # \u00e9\n', encoding="utf-8")
    real = Path.read_text

    def ascii_locale(self, encoding=None, errors=None, *args, **kwargs):  # what an unset encoding means under LANG=C
        return real(self, encoding or "ascii", errors, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", ascii_locale)
    assert _added_symbols(proj, "HEAD", rel)  # `extra` is added; reading the accented file must not raise


def test_changed_files_lists_staged_renames_untracked_and_skips_ignored(proj):
    from lockstep.checks_domain.check_layout import changed_files
    sh("git mv src/greeter/__init__.py src/greeter/moved.py", proj)  # staged: only HEAD-based diffs see it
    (proj / "new.txt").write_text("n\n", encoding="utf-8")
    (proj / ".gitignore").write_text("ignored.txt\n.lockstep/\n__pycache__/\n", encoding="utf-8")
    (proj / "ignored.txt").write_text("i\n", encoding="utf-8")
    got = dict(changed_files(proj))  # default base is HEAD
    assert got["src/greeter/__init__.py"] is False  # renames are not collapsed: the old path is a deletion
    assert got["src/greeter/moved.py"] is True
    assert got["new.txt"] is True
    assert "ignored.txt" not in got
    sh("git add -A && git commit -q -m moved", proj)
    assert dict(changed_files(proj, "HEAD~1"))["src/greeter/moved.py"] is True  # a base other than HEAD is honored
    assert changed_files(proj) == []


def test_check_reports_side_file_problems_such_as_unknown_keys(proj):
    from lockstep.checks_domain.check_layout import check

    side = proj / "lockstep.yaml"
    side.write_text(side.read_text(encoding="utf-8") + "\nmaintanability:\n  max_prod_lines: 100\n", encoding="utf-8")
    res = check(proj)
    assert res["decision"] == "block"
    assert any("unknown key 'maintanability'" in f["reason"] for f in res["files"])
