"""criteria_coverage: each listed ask has a written requirement or a quoted, dated cut."""
import json
import subprocess
from pathlib import Path

import pytest


from lockstep.ship_domain import criteria_coverage as cc

CUT = {"quote": "drop that one", "date": "2026-11-28"}


def row(ident, covered=("wiki/pages-are-edited",), **over):
    base = {"id": ident, "criterion": f"ask {ident}", "source": "chat, 2026-11-27"}
    if covered is not None:
        base["covered_by"] = list(covered)
    return {**base, **over}


def spec(root, rel, text):
    path = root / "openspec" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write(root, rows, name="docs/asks.json"):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"entries": rows}))


def declare(root, **decl):
    (root / "criteria-list.json").write_text(json.dumps(decl))


def project(root, rows, coverage=True):
    spec(root, "specs/wiki/spec.md", "## Requirements\n\n### Requirement: Pages are edited\n\nText.\n")
    write(root, rows)
    declare(root, lists=[{"source": "chat", "files": ["docs/asks.json"], "coverage": coverage}])
    return root


def run(root, capsys, *extra):
    code = cc.main(["--repo", str(root), *extra])
    got = capsys.readouterr()
    return code, got.out + got.err


def commit(root):
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null",
                  "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(root), *args], check=True, env=cc.git_env())


@pytest.mark.req("criteria-coverage/no-opted-in-list-is-silent", existing=True)
def test_no_opted_in_list_is_silent(tmp_path, capsys):
    assert run(tmp_path, capsys) == (0, "")
    project(tmp_path, [row("R1", covered=None)], coverage=False)
    assert run(tmp_path, capsys) == (0, "")


@pytest.mark.req("criteria-coverage/a-second-list-is-checked-beside-an-unchecked-one", existing=True)
def test_second_list_checked_beside_unchecked_one(tmp_path, capsys):
    project(tmp_path, [row("R1", covered=None)])
    write(tmp_path, [row("W1", covered=None)], "docs/walk.json")
    declare(tmp_path, source="walk", files=["docs/walk.json"], checker="x",
            lists=[{"source": "chat", "files": ["docs/asks.json"], "coverage": True}])
    code, text = run(tmp_path, capsys)
    assert code == 1 and "R1" in text and "W1" not in text


@pytest.mark.req("criteria-coverage/a-named-list-file-is-tried-by-hand", existing=True)
def test_named_list_file(tmp_path, capsys):
    write(tmp_path, [row("R9", covered=None)], "walk.json")
    code, text = run(tmp_path, capsys, "--list", "walk.json")
    assert code == 1 and "R9" in text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["walk.json"]
    assert run(tmp_path, capsys, "--list", "absent.json")[0] == 2


@pytest.mark.req("criteria-coverage/a-covered-row-passes", existing=True)
def test_covered_rows_pass(tmp_path, capsys):
    project(tmp_path, [row("R1"), row("R2", covered=["wiki/small-edits-after-a-meeting"])])
    spec(tmp_path, "changes/edits/specs/wiki/spec.md",
         "## ADDED Requirements\n\n### Requirement: Small edits after a meeting\n\nText.\n")
    code, text = run(tmp_path, capsys)
    assert code == 0 and "2 covered" in text


@pytest.mark.req("criteria-coverage/a-requirement-that-does-not-exist-is-refused", existing=True)
def test_missing_requirement_refused(tmp_path, capsys):
    project(tmp_path, [row("R1", covered=None), row("R2", covered=["wiki/nope"]),
                       row("R3", covered=["wiki/old", "wiki/fenced"]), row("R4")])
    spec(tmp_path, "changes/archive/2026-01-01-x/specs/wiki/spec.md", "## ADDED Requirements\n\n### Requirement: Old\n")
    spec(tmp_path, "specs/other/spec.md", "```\n### Requirement: Fenced\n```\n")
    spec(tmp_path, "changes/drop/specs/wiki/spec.md", "## REMOVED Requirements\n\n### Requirement: Pages are edited\n")
    code, text = run(tmp_path, capsys)
    assert code == 1
    for ident in ("R1", "R2", "R3", "R4"):
        assert ident in text


@pytest.mark.req("criteria-coverage/a-cut-needs-a-quote-and-a-date", existing=True)
def test_cut_needs_quote_and_date(tmp_path, capsys):
    project(tmp_path, [row("GOOD", covered=None, cut=CUT),
                       row("R2", covered=None, cut={"quote": "  ", "date": "2026-11-28"}),
                       row("R3", covered=None, cut={"quote": "ok", "date": "yesterday"}),
                       row("R4", covered=None, cut={"quote": "ok"})])
    code, text = run(tmp_path, capsys)
    assert code == 1 and "GOOD" not in text and "R2" in text and "R3" in text and "R4" in text


@pytest.mark.req("criteria-coverage/a-row-without-its-words-or-its-place-is-refused", existing=True)
def test_row_fields(tmp_path, capsys):
    project(tmp_path, [row("R1", source=""), row("R2", criterion=""), row("R3"), row("R3")])
    code, text = run(tmp_path, capsys)
    assert code == 1 and "R1" in text and "R2" in text and "R3: id used twice" in text
    write(tmp_path, [])
    assert run(tmp_path, capsys)[0] == 1
    (tmp_path / "docs/asks.json").write_text("{nope")
    assert run(tmp_path, capsys)[0] == 1


@pytest.mark.req("criteria-coverage/a-deleted-or-reworded-row-is-refused", existing=True)
def test_deleted_or_reworded_refused(tmp_path, capsys):
    project(tmp_path, [row("R1"), row("R2")])
    commit(tmp_path)
    assert run(tmp_path, capsys)[0] == 0
    write(tmp_path, [row("R2", criterion="something easier")])
    code, text = run(tmp_path, capsys)
    assert code == 1 and "R1" in text and "R2" in text
    assert run(tmp_path, capsys, "--base", "no-such-ref")[0] == 2


@pytest.mark.req("criteria-coverage/a-reworded-row-with-a-new-quote-passes", existing=True)
def test_reworded_with_quote_passes(tmp_path, capsys):
    project(tmp_path, [row("R1")])
    commit(tmp_path)
    write(tmp_path, [row("R1", criterion="the new words", changed={"quote": "make it this", "date": "2026-11-29"})])
    assert run(tmp_path, capsys)[0] == 0


@pytest.mark.req("criteria-coverage/turning-coverage-off-is-refused", existing=True)
def test_turning_coverage_off_refused(tmp_path, capsys):
    project(tmp_path, [row("R1")])
    commit(tmp_path)
    declare(tmp_path, lists=[{"source": "chat", "files": ["docs/asks.json"]}])
    code, text = run(tmp_path, capsys)
    assert code == 1 and "R1" in text
    (tmp_path / "criteria-list.json").unlink()
    assert run(tmp_path, capsys)[0] == 1


@pytest.mark.req("criteria-coverage/a-list-whose-rows-were-all-cut-may-be-removed", existing=True)
def test_all_cut_list_may_be_removed(tmp_path, capsys):
    project(tmp_path, [row("R1", covered=None, cut=CUT)])
    commit(tmp_path)
    (tmp_path / "criteria-list.json").unlink()
    (tmp_path / "docs/asks.json").unlink()
    assert run(tmp_path, capsys)[0] == 0


@pytest.mark.req("criteria-coverage/a-base-that-is-not-a-commit-cannot-pass-criteria-coverage", existing=True)
def test_a_base_that_is_not_a_commit_cannot_pass(tmp_path, capsys):
    """An empty --base used to fall back to HEAD and compare HEAD with itself."""
    commit(project(tmp_path, [row("a")]))
    for base in ("", "no-such-ref"):
        assert run(tmp_path, capsys, "--base", base)[0] == 2
    assert run(tmp_path, capsys, "--base", "HEAD")[0] == 0
