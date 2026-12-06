"""Whole-tree plan check (`lockstep check --repo PATH [--base REF] [--json]`)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from lockstep_support import ENV, sh
from lockstep.check import check


def run_cli(proj: Path) -> tuple[int, dict]:
    p = subprocess.run([sys.executable, "-m", "lockstep.check", "--repo", str(proj), "--json"],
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
    p = subprocess.run([sys.executable, "-m", "lockstep.check", "--repo", str(proj)], env=ENV, capture_output=True, text=True)
    assert p.returncode == 1
    assert p.stdout.splitlines()[-1].startswith("OUTCOME decision=block files=1 unplanned=1 stale=0")


def test_planned_test_edit_remains_allowed(proj):
    code = proj / "tests/test_greet.py"
    code.write_text(code.read_text() + "\n# changed test\n")
    assert check(proj)["decision"] == "allow"


def _side_file(proj: Path, *declared: str, include=("*.md",)):
    data = yaml.safe_load((proj / "lockstep.yaml").read_text())
    data["documents"] = {
        "include": list(include),
        "declared": [{"path": p, "purpose": "why it exists", "refs": ["src:greeter:__init__.py"]} for p in declared],
    }
    (proj / "lockstep.yaml").write_text(yaml.safe_dump(data, sort_keys=False))


def test_a_change_cannot_declare_its_own_files_in_the_side_file(proj):
    """The side file is read as it is at the base, so a change cannot admit its own files."""
    (proj / "src/greeter/off_plan.py").write_text("X = 1\n")
    _side_file(proj, "src/greeter/off_plan.py")
    rc, out = run_cli(proj)
    assert (rc, [(f["path"], f["kind"]) for f in out["files"]]) == (
        1, [("lockstep.yaml", "side_file"), ("src/greeter/off_plan.py", "unplanned")])
    assert "as it is at HEAD" in out["files"][0]["reason"]


def test_a_side_file_change_applies_once_it_is_committed(proj):
    """A document declared in the change is judged by the committed side file."""
    _side_file(proj)
    sh("git add lockstep.yaml && git commit -q -m 'side file: every .md is a document'", proj)
    (proj / "NOTES.md").write_text("a note\n")
    _side_file(proj, "NOTES.md")
    rc, out = run_cli(proj)
    assert (rc, [(f["path"], f["kind"]) for f in out["files"]]) == (
        1, [("NOTES.md", "unplanned"), ("lockstep.yaml", "side_file")])
    sh("git add lockstep.yaml && git commit -q -m 'declare NOTES.md'", proj)
    rc, out = run_cli(proj)
    assert (rc, out["decision"], out["files"]) == (0, "allow", [])


@pytest.mark.req("lockstep-checks/lockstep-help-lists-subcommands", existing=True)
def test_lockstep_help_lists_subcommands(monkeypatch, capsys):
    from lockstep.check import cli
    monkeypatch.setattr(sys, "argv", ["lockstep", "--help"])
    assert cli() == 0
    out = capsys.readouterr().out
    for cmd in ("init", "check", "layout", "plan", "status", "show", "refresh"):
        assert cmd in out
    monkeypatch.setattr(sys, "argv", ["lockstep"])
    assert cli() == 2
    assert "init" in capsys.readouterr().err
