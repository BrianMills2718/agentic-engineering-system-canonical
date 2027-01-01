"""Exercise the map through the public command, authoring path and independent final check."""

import json
import os
from pathlib import Path

import pytest

from lockstep.checks_cli import run
from lockstep.plumbing.git_io import git
from lockstep_checks_support import repo, write  # noqa: F401

SPEC = "openspec/specs/sort/spec.md"
CODE = "src/sort.py"
TEST = "tests/test_sort.py"


def setup(root: Path) -> None:
    git(root, "init", "-q")
    write(root, "lockstep.yaml", "profile: lean\naddons:\n  system-map:\n    mode: warn\n")
    write(root, SPEC, "# Sort\n\n### Requirement: Sort records\n\nRecords SHALL sort by date.\n\n"
          "#### Scenario: Oldest first\n\n- **WHEN** dates differ\n- **THEN** show the oldest first\n")
    write(root, CODE, '"""Order reports.\n\nImplements: sort/sort-records\n"""\n')
    write(root, TEST, 'import pytest\n@pytest.mark.req("sort/oldest-first")\ndef test_order(): pass\n')
    write(root, "docs/GOAL.md", "# Reports\n\nHelp the reader find an old record.\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture")


@pytest.mark.req("system-map/a-reader-can-follow-a-rule-from-either-end")
def test_public_views_are_current(repo: Path, capsys, monkeypatch) -> None:
    from lockstep.cli import cli

    setup(repo)
    for target in (CODE, SPEC, TEST, "sort/sort-records", "sort/oldest-first"):
        monkeypatch.setattr("sys.argv", ["lockstep", "map", "--repo", str(repo), target])
        assert cli() == 0
        text = capsys.readouterr().out
        for fact in (SPEC, CODE, "test_order", "Records SHALL sort", "show the oldest first"):
            assert fact in text, (target, fact, text)
        assert "passing" not in text
    write(repo, SPEC, (repo / SPEC).read_text().replace("show the oldest first", "put older dates first"))
    assert cli() == 0
    assert "put older dates first" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["lockstep", "map", "--repo", str(repo), "--json"])
    assert cli() == 0
    data = json.loads(capsys.readouterr().out)
    assert data["edges"] and data["nodes"]
    assert run(["project", "--repo", str(repo)]) == 0
    artifact = json.loads((repo / "docs/links.json").read_text())
    assert artifact["version"] == 1 and artifact["nodes"] and artifact["map"] == data
    assert run(["project", "--repo", str(repo), "--check"]) == 0
    (repo / "docs/links.json").write_text("{}")
    assert run(["project", "--repo", str(repo), "--check"]) == 1


@pytest.mark.req("system-map/a-pilot-distinguishes-advice-from-refusal")
def test_pilot_warns_then_blocks(repo: Path, capsys) -> None:
    from aes_addons.system_map.system_map import gate, main

    setup(repo)
    write(repo, "operations/sample.json", '{"items":[]}')
    git(repo, "add", "operations/sample.json")
    assert gate(repo, "HEAD") == 0
    assert "operations/sample.json" in capsys.readouterr().out
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: block}\n")
    assert gate(repo, "HEAD") == 1
    assert "operations/sample.json" in capsys.readouterr().out
    assert main(["--repo", str(repo), "--changes", "--base", "HEAD"]) == 0
    assert "operations/sample.json" in capsys.readouterr().out
    assert gate(repo, "missing-base") == 2
    assert gate(repo, None) == 2
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: typo}\n")
    assert gate(repo, "HEAD") == 2
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: off}\n")
    assert gate(repo, "HEAD") == 0
    # A branch cannot excuse its own new file by relaxing the base policy.
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: block}\n")
    git(repo, "commit", "-qm", "enforce purpose", "--", "lockstep.yaml")
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: off}\n")
    assert gate(repo, "HEAD") == 1
    assert "operations/sample.json" in capsys.readouterr().out


@pytest.mark.req("project-docstrings/a-selected-example-follows-its-source")
def test_selected_docstring_example_is_derived(repo: Path) -> None:
    from lockstep.checks_domain.project_docstrings import project

    setup(repo)
    write(repo, "lockstep.yaml", "profile: lean\nproject:\n  docstring_examples: [sort/oldest-first]\n")
    project(repo)
    assert not project(repo, check=True)
    code = (repo / CODE).read_text()
    assert "Records SHALL sort" in code and "oldest first" in code and "test_order" in code
    write(repo, SPEC, (repo / SPEC).read_text().replace("show the oldest first", "put older dates first"))
    assert CODE in project(repo, check=True)
    project(repo)
    assert "put older dates first" in (repo / CODE).read_text()
    assert project(repo) == []
    write(repo, "lockstep.yaml", "profile: lean\nproject:\n  docstring_examples: [unknown/example]\n")
    with pytest.raises(ValueError, match="unknown/example"):
        project(repo)


@pytest.mark.req("system-map/a-person-sees-what-would-change-before-accepting-the-plan")
def test_projected_plan_change(repo: Path) -> None:
    from aes_addons.semantic_spectrum.plan_review import _evaluate

    setup(repo)
    write(repo, "lockstep.yaml", "addons:\n  plan-review: {mode: warn}\n  system-map: {mode: warn}\n")
    write(repo, "docs/GOAL.md", "# Reports\n\nFind the newest record.\n")
    write(repo, "docs/planning/open-questions.json", json.dumps({"questions": [
        {"id": "Q8", "status": "open", "short": "Which date wins?", "blocks_paths": [SPEC]}]}))
    write(repo, SPEC, (repo / SPEC).read_text().replace("show the oldest first", "show the newest first"))
    ev = _evaluate(repo, "HEAD")
    packet = ev["packet"]
    for detail in ("Before", "show the oldest first", "Proposed", "show the newest first", CODE, "test_order", "Which date wins?"):
        assert detail in packet
    write(repo, ev["output"], packet)
    assert not _evaluate(repo, "HEAD")["stale"]
    write(repo, SPEC, (repo / SPEC).read_text().replace("newest first", "latest first"))
    assert _evaluate(repo, "HEAD")["stale"]
    write(repo, "lockstep.yaml", "addons:\n  plan-review: {mode: warn}\n")
    assert "show the latest first" not in _evaluate(repo, "HEAD")["packet"]
    write(repo, "lockstep.yaml", "addons:\n  plan-review: {mode: warn}\n  system-map: {mode: block}\n")
    write(repo, SPEC, (repo / SPEC).read_text().replace("latest first", "oldest first").replace("by date", "by year"))
    packet = _evaluate(repo, "HEAD")["packet"]
    assert "by date" in packet and "by year" in packet and "show the oldest first" in packet


def test_export_overview_uses_the_outcome_and_distinguishes_git(tmp_path: Path, capsys) -> None:
    from aes_addons.system_map.system_map import main

    write(tmp_path, "docs/GOAL.md", "# Goal\n\nHow to fill in the template.\n\n## Outcome\n\nFind the oldest report.\n")
    args = ["--repo", str(tmp_path)]
    assert main(args) == 0
    page = capsys.readouterr().out
    assert "Find the oldest report." in page and "fill in" not in page
    assert "files in export" in page and "tracked files" not in page
    assert main([*args, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["inventory"] == "export"
    assert next(n for n in data["nodes"] if n["id"] == "docs/GOAL.md")["tracked"] is None


def _logs(repo: Path) -> list[dict]:
    return [json.loads(line) for path in (repo / ".logs").glob("hook-*.jsonl") for line in path.read_text().splitlines()]


@pytest.mark.req("system-map/feedback-preserves-each-independent-finding")
def test_feedback_preserves_each_finding(repo: Path, monkeypatch) -> None:
    from aes_addons.system_map.system_map import gate

    setup(repo)
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo / ".logs"))
    monkeypatch.setenv("LOCKSTEP_TASK_ID", "  issue-17  ")
    files = ["operations/a test.json", "operations/b.json"]
    if os.name != "nt":
        files.append("operations/c: report.json")
    for target in files:
        write(repo, target, '{"private":"do not log my data"}')
    git(repo, "add", "operations")
    assert gate(repo, "HEAD") == gate(repo, "HEAD") == 0
    monkeypatch.delenv("LOCKSTEP_TASK_ID")
    assert gate(repo, "missing") == 2
    a, b, error = _logs(repo)
    assert a["repository"] == str(repo.resolve())
    assert a["event"] == b["event"] == error["event"] == "check_run"
    assert a["findings"] == b["findings"]
    assert sorted(f["target"] for f in a["findings"]) == files
    assert {f["code"] for f in a["findings"]} == {"missing-purpose-consumer"}
    assert a["outcome"] == "warn" and a["effective_exit"] == 0 and a["exit_code"] == 1
    assert len({x["run_id"] for x in (a, b, error)}) == 3
    assert a["task_id"] == b["task_id"] == "issue-17" and not error.get("task_id")
    assert a["revision"] == a["base"] == git(repo, "rev-parse", "HEAD").strip()
    assert "do not log" not in json.dumps(a)
    assert error["outcome"] == "error" and error["effective_exit"] == 2 and not error["findings"]


@pytest.mark.req("system-map/an-experiment-ends-without-weakening-baseline-protections")
def test_trial_only_blocks_additions_until_expiry(repo: Path, monkeypatch) -> None:
    from aes_addons.system_map.system_map import gate

    setup(repo)
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo / ".logs"))
    config = "addons:\n  system-map:\n    mode: warn\n    trial: {id: pilot-7, until: 2999-01-01}\n"
    write(repo, "lockstep.yaml", config)
    write(repo, "docs/steps.md", "# Steps\n[Input](input.json)")
    write(repo, "docs/input.json", "{}")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "start trial")
    write(repo, "docs/steps.md", "# No inputs")
    assert gate(repo, "HEAD") == 0
    write(repo, "operations/x.json", "{}")
    git(repo, "add", "operations")
    assert gate(repo, "HEAD") == 1
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: off}\n")
    assert gate(repo, "HEAD") == 1
    write(repo, "lockstep.yaml", config.replace("2999", "2000"))
    git(repo, "commit", "-qm", "expired trial", "--", "lockstep.yaml")
    assert gate(repo, "HEAD") == 0
    warn, block, protected, expired = _logs(repo)
    assert warn["outcome"] == "warn" and block["outcome"] == protected["outcome"] == "block"
    assert block["trial_active"] and block["trial_id"] == protected["trial_id"] == expired["trial_id"] == "pilot-7"
    assert {f["target"]: f["outcome"] for f in block["findings"]} == {
        "operations/x.json": "block", "docs/input.json": "warn"}
    assert not expired["trial_active"] and expired["outcome"] == "warn"
    assert [(f["target"], f["code"]) for f in block["findings"]] == [
        (f["target"], f["code"]) for f in expired["findings"]]
    for invalid in ("until: never", "extra: true", "until: 29991231"):
        write(repo, "lockstep.yaml", config.replace("until: 2999-01-01", invalid))
        assert gate(repo, "HEAD") == 2
    assert all(row["outcome"] == "error" for row in _logs(repo)[-3:])


def test_missing_comparison_is_an_error_even_when_nonblocking(repo: Path, monkeypatch) -> None:
    from aes_addons.system_map.system_map import gate

    setup(repo)
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo / ".logs"))
    assert gate(repo, None) == 0
    write(repo, "lockstep.yaml", "addons:\n  system-map: {mode: warn, trial: {id: pilot, until: 2999-01-01}}\n")
    assert gate(repo, None) == 2
    warn, trial = _logs(repo)
    assert warn["outcome"] == trial["outcome"] == "error"
    assert warn["exit_code"] == trial["exit_code"] == 2
    assert warn["effective_exit"] == 0 and trial["effective_exit"] == 2
    assert warn["base"] is None and trial["base"] is None
    assert not warn["findings"] and not trial["findings"]
