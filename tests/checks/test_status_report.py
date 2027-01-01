"""Tests for the status report."""

import json
from pathlib import Path
import subprocess

import pytest

from lockstep.checks_domain import status_report as status
from lockstep.checks_domain.status_report import report
from lockstep_checks_support import write, repo  # noqa: F401  # re-exported as pytest fixture

IMPL = '''
    """Core module."""


    def run():
        """Run the thing.

        Implements: core/do-the-thing
        """
'''
TEST = '''
    import pytest

    @pytest.mark.req("core/it-works")
    def test_works():
        assert True
'''


def junit(outcome: str = "pass") -> str:
    """A JUnit file in which tests/test_mod.py::test_works has the given outcome."""
    child = {"pass": "", "fail": '<failure message="boom"/>', "skip": '<skipped message="later"/>'}[outcome]
    return (
        '<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest">'
        f'<testcase classname="tests.test_mod" name="test_works" time="0.01">{child}</testcase>'
        "</testsuite></testsuites>"
    )


def git(root: Path, *args: str) -> str:
    """Run git in root and return its output."""
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit_all(root: Path) -> str:
    """Commit everything in root and return the new commit sha."""
    if not (root / ".git").exists():
        git(root, "init", "-q")
        git(root, "config", "user.email", "t@example.com")
        git(root, "config", "user.name", "t")
        write(root, ".gitignore", ".code2check/\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "x")
    return git(root, "rev-parse", "HEAD")


def record(root: Path, commit: str, outcome: str = "pass", clean: bool = True) -> None:
    """Write the run record and then the test results, in the order `make check` leaves them."""
    write(root, ".code2check/run.json", json.dumps({"commit": commit, "clean": clean}))
    write(root, ".code2check/junit.xml", junit(outcome))


@pytest.fixture
def linked(repo: Path) -> Path:
    """The example repository with an implementer and a test, committed."""
    write(repo, "src/pkg/mod.py", IMPL)
    write(repo, "tests/test_mod.py", TEST)
    return repo


@pytest.mark.req("status-report/status-lists-implementers-and-tests", existing=True)
def test_status_lists_implementers_and_tests(linked):
    commit_all(linked)
    result = report(linked)
    req = result.requirements["core/do-the-thing"]
    assert req.links == ["pkg.mod.run"]
    assert result.scenarios["core/it-works"].links == ["tests/test_mod.py::test_works"]
    assert result.scenarios["core/it-works"].requirement == "core/do-the-thing"


@pytest.mark.req("status-report/status-lists-implementers-and-tests", existing=True)
def test_unlinked_items_say_so(repo):
    commit_all(repo)
    result = report(repo)
    assert result.requirements["core/do-the-thing"].state == "unimplemented"
    assert result.scenarios["core/it-works"].state == "untested"


@pytest.mark.req("status-report/results-from-this-revision-set-pass-and-fail", existing=True)
def test_results_from_this_revision_set_pass_and_fail(linked):
    sha = commit_all(linked)
    record(linked, sha, "pass")
    result = report(linked)
    assert result.results_valid
    assert result.scenarios["core/it-works"].state == "passing"
    assert result.requirements["core/do-the-thing"].state == "passing"
    record(linked, sha, "fail")
    result = report(linked)
    assert result.scenarios["core/it-works"].state == "failing"
    assert result.requirements["core/do-the-thing"].state == "failing"


@pytest.mark.req("status-report/results-from-this-revision-set-pass-and-fail", existing=True)
def test_a_test_method_in_a_class_gets_its_own_outcome():
    outcomes = {("tests.test_mod.TestA", "test_works"): "failing", ("tests.test_mod.TestB", "test_works"): "passing"}
    assert status._test_state("tests/test_mod.py::TestB::test_works", outcomes) == "passing"
    assert status._test_state("tests/test_mod.py::TestA::test_works", outcomes) == "failing"


@pytest.mark.req("status-report/results-from-this-revision-set-pass-and-fail", existing=True)
def test_a_nested_test_does_not_supply_results_for_its_parent_or_module():
    outcomes = {("tests.test_mod.TestA.TestNested", "test_works"): "failing",
                ("tests.test_mod.TestA", "test_works"): "passing"}
    assert status._test_state("tests/test_mod.py::test_works", outcomes) == status.NOT_RUN
    assert status._test_state("tests/test_mod.py::TestA::test_works", outcomes) == "passing"
    assert status._test_state("tests/test_mod.py::TestA::TestNested::test_works", outcomes) == "failing"


@pytest.mark.req("status-report/results-from-this-revision-set-pass-and-fail", existing=True)
def test_skipped_test_is_not_passing(linked):
    sha = commit_all(linked)
    record(linked, sha, "skip")
    assert report(linked).scenarios["core/it-works"].state == "skipped"


@pytest.mark.req("status-report/results-from-this-revision-set-pass-and-fail", existing=True)
def test_a_failing_case_after_a_skipped_one_is_failing(linked):
    sha = commit_all(linked)
    record(linked, sha)
    cases = ('<testcase classname="tests.test_mod" name="test_works[a]"><skipped message="later"/></testcase>'
             '<testcase classname="tests.test_mod" name="test_works[b]"><failure message="boom"/></testcase>')
    write(linked, ".code2check/junit.xml", f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
    assert report(linked).scenarios["core/it-works"].state == "failing"


@pytest.mark.req("status-report/results-from-another-revision-are-not-used", existing=True)
def test_results_from_another_revision_are_not_used(linked):
    old = commit_all(linked)
    write(linked, "README.md", "changed\n")
    commit_all(linked)
    record(linked, old, "pass")
    result = report(linked)
    assert not result.results_valid
    assert result.scenarios["core/it-works"].state == "not run at this revision"
    assert result.counts()["not_run"] == 1


@pytest.mark.req("status-report/results-from-another-revision-are-not-used", existing=True)
def test_results_from_a_dirty_tree_are_not_used(linked):
    sha = commit_all(linked)
    record(linked, sha, "pass", clean=False)
    assert report(linked).scenarios["core/it-works"].state == "not run at this revision"


@pytest.mark.req("status-report/results-from-another-revision-are-not-used", existing=True)
def test_uncommitted_edit_after_the_run_voids_results(linked):
    sha = commit_all(linked)
    record(linked, sha, "pass")
    write(linked, "src/pkg/other.py", "X = 1\n")
    assert report(linked).scenarios["core/it-works"].state == "not run at this revision"


@pytest.mark.req("status-report/results-tested-on-the-files-that-were-then-committed-are-used", existing=True)
def test_results_tested_on_the_files_that_were_then_committed_are_used(linked):
    old = commit_all(linked)
    write(linked, "src/pkg/new.py", "X = 1\n")  # an untracked file, as an agent's new file is before its commit
    write(linked, "README.md", "edited\n")
    record(linked, old, "pass", clean=False)
    assert status.record_tree_cli(["--repo", str(linked)]) == 0
    new = commit_all(linked)
    result = report(linked)
    assert result.results_valid and new[:12] in result.results_note
    assert "tested tree matches the commit" in result.results_note
    assert result.scenarios["core/it-works"].state == "passing"
    write(linked, "README.md", "edited again\n")
    assert report(linked).scenarios["core/it-works"].state == "not run at this revision"


@pytest.mark.req("status-report/results-tested-on-the-files-that-were-then-committed-are-used", existing=True)
def test_a_tested_tree_that_differs_from_the_commit_is_not_used(linked):
    old = commit_all(linked)
    write(linked, "README.md", "tested\n")
    record(linked, old, "pass", clean=False)
    assert status.record_tree_cli(["--repo", str(linked)]) == 0
    write(linked, "README.md", "changed after the run\n")
    commit_all(linked)
    assert report(linked).scenarios["core/it-works"].state == "not run at this revision"


@pytest.mark.req("status-report/recording-the-tested-tree-leaves-the-index-alone", existing=True)
def test_recording_a_tree_without_a_run_from_make_check_is_refused(linked):
    import os

    commit_all(linked)
    assert status.record_tree_cli(["--repo", str(linked)]) == 1          # no run record at all
    record(linked, "abc", "pass", clean=False)
    run = linked / ".code2check/run.json"
    later = (linked / ".code2check/junit.xml").stat().st_mtime + 10
    os.utime(run, (later, later))                                      # results older than the run: left over
    assert status.record_tree_cli(["--repo", str(linked)]) == 1
    assert "tree" not in json.loads(run.read_text())


def test_record_tree_succeeds_when_run_twice_on_the_same_make_check(linked):
    """Issue #1123 (#4): re-running record-tree preserves run.json mtime so the second run still succeeds."""
    old = commit_all(linked)
    record(linked, old, "pass", clean=False)
    assert status.record_tree_cli(["--repo", str(linked)]) == 0
    assert status.record_tree_cli(["--repo", str(linked)]) == 0


@pytest.mark.req("status-report/recording-the-tested-tree-leaves-the-index-alone", existing=True)
def test_recording_the_tested_tree_leaves_the_index_alone(linked):
    old = commit_all(linked)
    write(linked, "README.md", "staged\n")
    git(linked, "add", "README.md")
    write(linked, "src/pkg/mod.py", IMPL + "\n# unstaged\n")
    write(linked, "src/pkg/untracked.py", "Y = 2\n")
    cached = git(linked, "diff", "--cached")
    record(linked, old, "pass", clean=False)
    assert status.record_tree_cli(["--repo", str(linked)]) == 0
    assert git(linked, "diff", "--cached") == cached
    assert "untracked.py" in git(linked, "status", "--porcelain")
    run = json.loads((linked / ".code2check/run.json").read_text())
    assert run["commit"] == old and run["clean"] is False
    commit_all(linked)
    assert run["tree"] == git(linked, "rev-parse", "HEAD^{tree}")


@pytest.mark.req("status-report/open-ids-of-a-plan-are-listed", existing=True)
def test_open_ids_of_a_plan_are_listed(linked):
    write(linked, "docs/plans/0001-x.md", "# Plan\n\nCloses: core/do-the-thing,\n    core/no-such-id\n\nText.\n")
    sha = commit_all(linked)
    record(linked, sha, "fail")
    plans = report(linked).plans
    assert [p.path for p in plans] == ["docs/plans/0001-x.md"]
    assert plans[0].closes == ["core/do-the-thing", "core/no-such-id"]
    assert plans[0].open == {"core/do-the-thing": "failing", "core/no-such-id": "unknown"}


@pytest.mark.req("status-report/open-ids-of-a-plan-are-listed", existing=True)
def test_a_plan_with_passing_ids_has_none_open(linked):
    write(linked, "openspec/changes/next/proposal.md", "## Why\n\nCloses: core/do-the-thing, core/it-works\n")
    sha = commit_all(linked)
    record(linked, sha, "pass")
    plans = report(linked).plans
    assert [p.path for p in plans] == ["openspec/changes/next/proposal.md"]
    assert plans[0].open == {}


@pytest.mark.req("status-report/open-ids-of-a-plan-are-listed", existing=True)
def test_an_archived_change_drops_out_and_its_ids_still_resolve(linked):
    write(linked, "openspec/changes/archive/2026-10-01-old/proposal.md", "Closes: core/do-the-thing\n")
    write(linked, "docs/plans/0002-y.md", "Closes: core/do-the-thing\n")
    sha = commit_all(linked)
    record(linked, sha, "pass")
    plans = report(linked).plans
    assert [p.path for p in plans] == ["docs/plans/0002-y.md"]
    assert plans[0].open == {}


@pytest.mark.req("status-report/status-lists-implementers-and-tests", existing=True)
def test_requirements_of_a_change_in_progress_are_listed(linked):
    write(linked, "openspec/changes/next/specs/extra/spec.md", "## ADDED Requirements\n### Requirement: New one\nThe tool SHALL.\n\n#### Scenario: New works\n- **THEN** ok\n")
    commit_all(linked)
    result = report(linked)
    assert result.requirements["extra/new-one"].where == "openspec/changes/next/specs/extra/spec.md"
    assert result.scenarios["extra/new-works"].requirement == "extra/new-one"


@pytest.mark.req("status-report/status-lists-implementers-and-tests", existing=True)
def test_cli_prints_table_json_and_result_line(linked, capsys):
    from lockstep.checks_cli import run_status

    write(linked, "docs/plans/0001-x.md", "Closes: core/do-the-thing\n")
    sha = commit_all(linked)
    record(linked, sha, "pass")
    assert run_status(["--repo", str(linked)]) == 0
    out = capsys.readouterr().out
    assert "core/do-the-thing" in out and "pkg.mod.run" in out and "tests/test_mod.py::test_works" in out
    assert "RESULT status requirements=1 passing=1 scenarios=1 scenarios_passing=1 not_run=0 plans=1 open=0 exit=0" in out
    assert run_status(["--repo", str(linked), "--json"]) == 0
    data = json.loads(capsys.readouterr().out.split("\nRESULT")[0])
    assert data["requirements"]["core/do-the-thing"]["state"] == "passing"
    assert data["results"]["valid"] is True
    assert data["plans"][0]["open"] == {}


@pytest.mark.req("status-report/a-requirement-reworded-in-an-active-change-is-open-not-passing", existing=True)
def test_a_requirement_reworded_in_an_active_change_is_open_not_passing(linked):
    write(linked, "openspec/changes/reword/specs/core/spec.md",
          "## MODIFIED Requirements\n### Requirement: Do the thing\nThe tool SHALL do the thing better.\n\n"
          "#### Scenario: It works\n- **WHEN** called\n- **THEN** it works\n")
    write(linked, "openspec/changes/reword/proposal.md", "## Why\n\nCloses: core/do-the-thing\n")
    sha = commit_all(linked)
    record(linked, sha, "pass")
    result = report(linked)
    assert result.scenarios["core/it-works"].state == "passing"
    assert result.requirements["core/do-the-thing"].state == "changed, not archived"
    [plan] = result.plans
    assert plan.open == {"core/do-the-thing": "changed, not archived"}


def test_plan_files_ignores_fenced_closes_examples(linked):
    write(linked, "docs/plans/0003-example.md", "# Example\n\n```md\nCloses: core/do-the-thing\n```\n")
    commit_all(linked)
    assert report(linked).plans == []


@pytest.mark.req("status-report/missing-scenarios-or-example-evidence-keep-plans-open")
def test_missing_scenario_keeps_linked_requirement_open(linked):
    write(linked, "openspec/specs/core/spec.md", "### Requirement: Do the thing\nKeep every row.\n")
    write(linked, "docs/plans/active.md", "Closes: core/do-the-thing\n")
    commit_all(linked)
    result = report(linked)
    assert result.counts()["passing"] == 0
    assert result.plans[0].open == {"core/do-the-thing": "unverified"}


@pytest.mark.req("status-report/missing-scenarios-or-example-evidence-keep-plans-open")
def test_example_coverage_requires_real_matching_results(linked, monkeypatch):
    from lockstep.checks_domain.pytest_plugin import record_example_result

    spec = linked / "openspec/specs/core/spec.md"
    spec.write_text(spec.read_text() + "\n| Case | Input | Expected |\n| --- | --- | --- |\n| Empty | 0 | 0 |\n| Paged | 3 | 3 |\n")
    write(linked, "docs/plans/export.md", "Closes: core/do-the-thing, core/it-works\n")
    record(linked, commit_all(linked))
    from lockstep.checks_domain import pytest_plugin
    xml = linked / ".code2check/junit.xml"
    tagged = junit().replace("</testcase>", f'<properties><property name="lockstep-run" value="{pytest_plugin._RUN_ID}"/></properties></testcase>')
    xml.write_text(tagged)
    assert report(linked).plans[0].open == {"core/do-the-thing": "unverified", "core/it-works": "unverified"}
    record_example_result("core/it-works", "Empty", 0, repo=linked)
    assert report(linked).scenarios["core/it-works"].state == "unverified"
    record_example_result("core/it-works", "Paged", 3, repo=linked)
    assert not report(linked).plans[0].open
    record_example_result("core/it-works", "Paged", 2, repo=linked)
    assert report(linked).requirements["core/do-the-thing"].state == "failing"
    # An unrelated later test run on the same tree cannot overwrite this JUnit session.
    monkeypatch.setattr(pytest_plugin, "_RUN_ID", "standalone")
    record_example_result("core/it-works", "Empty", 0, repo=linked)
    record_example_result("core/it-works", "Paged", 3, repo=linked)
    assert report(linked).requirements["core/do-the-thing"].state == "failing"
    xml.write_text(junit())
    assert report(linked).requirements["core/do-the-thing"].state == "unverified"


@pytest.mark.req("status-report/status-follows-the-current-branch-task-plan")
@pytest.mark.parametrize("path", ["docs/planning/task-plan.md", "plans/custom.md", "docs/plans/branch.md"])
def test_task_plan_discovery(linked, path):
    if path != "docs/planning/task-plan.md":
        write(linked, "lockstep.yaml", f"schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    plan_file: {path}\n")
    write(linked, path, "Closes: old/from-main\n")
    commit_all(linked)
    git(linked, "branch", "-M", "main")
    git(linked, "checkout", "-qb", "feature")
    assert report(linked).plans == []
    write(linked, path, "Closes: core/do-the-thing\n")
    record(linked, commit_all(linked), "fail")
    result = report(linked)
    assert [(p.path, p.open) for p in result.plans] == [(path, {"core/do-the-thing": "failing"})]
    nodes = {n["id"]: n for n in status.links(result, linked)["nodes"]}
    assert nodes[path]["links"] == ["core/do-the-thing"]
    proposal = "openspec/changes/export/proposal.md"
    write(linked, proposal, "Closes: core/it-works\n")
    assert [p.path for p in report(linked).plans] == [proposal]


@pytest.mark.req("status-report/status-lists-implementers-and-tests", existing=True)
def test_class_method_uses_its_own_junit_result(linked):
    write(linked, "tests/test_mod.py", """
        import pytest
        class TestExport:
            @pytest.mark.req("core/it-works")
            def test_works(self):
                assert True
    """)
    record(linked, commit_all(linked))
    # A same-named module-level test is not this method.
    assert report(linked).scenarios["core/it-works"].state == status.NOT_RUN
    write(linked, ".code2check/junit.xml", junit("fail").replace("tests.test_mod", "tests.test_mod.TestExport"))
    assert report(linked).scenarios["core/it-works"].state == "failing"
