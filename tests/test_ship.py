"""Tests for scripts/ship.py against a throwaway repository, a bare remote and a fake gh."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))  # AES tests import src/; ship lives in scripts/
import ship  # noqa: E402
from aes_addons.company_planning import gates  # noqa: E402  # the Company Planning add-on, beside src/
from lockstep import privacy_gate  # noqa: E402  # imported after the scripts path is set
from lockstep import ship_gates  # noqa: E402  # the prior-art and planning gates moved out of ship.py
from lockstep.checks import config as _config  # noqa: E402  # imported after the scripts path is set

REAL_PLANNING_DEFAULT = _config.PLANNING_DEFAULT  # read before the autouse fixture below patches it

PLAN_LIST = "apps/plan-repos.conf"   # the plan list's path inside its checkout, in these tests

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_GH_LOG"]
open(log, "a").write(" ".join(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if args[:2] == ["pr", "view"] and "--json" in args and "state,mergeCommit" in args:
    print(json.dumps({"state": os.environ.get("FAKE_GH_STATE", "MERGED"), "mergeCommit": {"oid": "abc123"}}))
elif args[:2] == ["pr", "view"]:
    sys.exit(1)
elif args[:2] == ["pr", "list"]:
    # Only an open pull request is ever listed: the fake keeps no merged ones to return.
    print(os.environ.get("FAKE_GH_OPEN_PR", ""))
elif args[:2] == ["pr", "create"]:
    print("https://github.com/o/r/pull/7")
elif args[:2] == ["pr", "merge"]:
    # GitHub refuses a method the repository disables, and `merge` where main requires linear history.
    method = next(a[2:] for a in args if a in ("--merge", "--rebase", "--squash"))
    if method in os.environ.get("FAKE_GH_DISALLOW", "").split(",") or (
            method == "merge" and os.environ.get("FAKE_GH_LINEAR")):
        sys.stderr.write("GraphQL: Merge commits are not allowed on this repository. (mergePullRequest)\\n")
        sys.exit(1)
elif args[:2] == ["repo", "view"] and "visibility" in args:
    if os.environ.get("FAKE_GH_VISIBILITY") == "unreadable":
        sys.exit(1)
    public = args[2] == os.environ.get("FAKE_GH_PUBLIC_REPO")
    print(json.dumps({"visibility": "PUBLIC" if public else os.environ.get("FAKE_GH_VISIBILITY", "PRIVATE")}))
elif args[:2] == ["repo", "view"]:
    if os.environ.get("FAKE_GH_REPO_FAIL"):
        sys.exit(1)
    off = os.environ.get("FAKE_GH_DISALLOW", "").split(",")
    print(json.dumps({"mergeCommitAllowed": "merge" not in off, "rebaseMergeAllowed": "rebase" not in off,
                      "squashMergeAllowed": "squash" not in off,
                      "viewerDefaultMergeMethod": os.environ.get("FAKE_GH_DEFAULT", "MERGE"),
                      "defaultBranchRef": {"name": "main"}}))
elif args[:1] == ["api"] and "/statuses/" in args[1]:
    sys.exit(1 if os.environ.get("FAKE_GH_STATUS_FAIL") else 0)
elif args[:1] == ["api"] and args[1].endswith("/branches/main/protection"):
    if os.environ.get("FAKE_GH_LINEAR") == "protection":
        print(json.dumps({"required_linear_history": {"enabled": True}}))
    else:
        sys.stderr.write("Branch not protected (HTTP 404)\\n")
        sys.exit(1)
elif args[:1] == ["api"] and args[1].endswith("/rules/branches/main"):
    print(json.dumps([{"type": "required_linear_history"}] if os.environ.get("FAKE_GH_LINEAR") == "ruleset" else []))
"""

FAKE_PRIOR_ART = """import os, sys
open(os.environ["FAKE_PRIOR_ART_LOG"], "a").write(" ".join(sys.argv[1:]) + "\\n")
code = int(os.environ.get("FAKE_PRIOR_ART_EXIT", "0"))
if code == 1:
    print("add-x: no prior-art record; create openspec/changes/add-x/prior-art.json")
print(f"prior-art: 1 changes looked at, 1 need a record, {int(code == 0)} passes, {int(code == 1)} fails")
sys.exit(code)
"""


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def make_repo(tmp_path: Path, monkeypatch, first_commit: str, *, package: bool) -> tuple[Path, Path, Path]:
    """A clone on a feature branch whose first commit has this date, with a bare remote and a fake gh.

    With package, the first commit holds a planning package that a fake validator passes.
    """
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "config", "user.email", "t@example.com")
    git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n")
    if package:
        (work / gates.PACKAGE).parent.mkdir(parents=True)
        (work / gates.PACKAGE).write_text("{}\n")
        fake_validator(tmp_path, monkeypatch, 0)
    git(work, "add", "-A")
    dated = {**os.environ, "GIT_AUTHOR_DATE": first_commit, "GIT_COMMITTER_DATE": first_commit}
    subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "base"], check=True, env=dated)
    git(work, "remote", "add", "origin", str(remote))
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-b", "feature")
    (work / "a.txt").write_text("b\n")
    git(work, "commit", "-q", "-am", "change")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_LOG", str(tmp_path / "gh.log"))
    monkeypatch.setenv("SHIP_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("LANE_SWEEP_LOG_DIR", str(tmp_path / "sweep-logs"))
    # The sweep is this checkout's add-on, never whatever is installed on the machine's PATH.
    monkeypatch.setenv("SHIP_LANE_SWEEP", str(Path(__file__).resolve().parents[1] / "src" / "aes_addons" / "worktree_cleanup" / "__main__.py"))
    monkeypatch.setenv("AES_CONFIG", str(tmp_path / "no-config" / "config.yaml"))
    monkeypatch.setenv("SHIP_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("SHIP_MIN_MEM_GIB", "0")
    monkeypatch.setenv("SHIP_MAX_MEM_STALL", "0")
    # No test reads the person's own settings; the plan list path is a test value.
    import lockstep.checks.project_graph as project_graph
    monkeypatch.delenv("PROJECT_GRAPH", raising=False)
    monkeypatch.setattr(project_graph, "DEFAULT", tmp_path / "no-config" / "PROJECT_GRAPH.json")
    monkeypatch.setenv("SHIP_PLAN_LIST", PLAN_LIST)
    # The fake validators need no packages; tests of the interpreter choice unset this.
    monkeypatch.setenv("SHIP_VALIDATOR_PYTHON", sys.executable)
    # A fake prior-art check in place of the bundled one; it logs its arguments and exits with FAKE_PRIOR_ART_EXIT (default 0).
    script = tmp_path / "fake-lockstep" / "prior_art.py"
    script.parent.mkdir(parents=True)
    script.write_text(FAKE_PRIOR_ART)
    monkeypatch.setattr(ship_gates, "PRIOR_ART_CHECK", script)
    monkeypatch.setenv("SHIP_PRIOR_ART_PYTHON", sys.executable)
    monkeypatch.setenv("FAKE_PRIOR_ART_LOG", str(tmp_path / "prior-art.log"))
    return work, remote, tmp_path / "gh.log"


@pytest.fixture(autouse=True)
def gates_block_when_absent(monkeypatch):
    """Most tests here are about what a blocking gate does, so an absent setting means `block` in them; the default
    (`warn`, since 2026-11-25) has its own tests, which undo this."""
    import lockstep.checks.config as config
    monkeypatch.setattr(config, "PLANNING_DEFAULT", "block")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An older repository with a passing planning package: its first commit is one second before a repository counts as new."""
    return make_repo(tmp_path, monkeypatch, "2026-11-04T23:59:59+00:00", package=True)


@pytest.fixture
def unplanned_repo(tmp_path, monkeypatch):
    """An older repository with no planning package."""
    return make_repo(tmp_path, monkeypatch, "2026-11-04T23:59:59+00:00", package=False)


@pytest.fixture
def new_repo(tmp_path, monkeypatch):
    """A new repository with no planning package: its first commit is the first second that counts."""
    return make_repo(tmp_path, monkeypatch, "2026-11-05T00:00:00+00:00", package=False)


def on_remote(remote: Path, branch: str) -> bool:
    out = subprocess.run(["git", "-C", str(remote), "branch", "--list", branch], capture_output=True, text=True).stdout
    return bool(out.strip())


@pytest.mark.req("ship/a-failing-check-pushes-nothing")
def test_a_failing_check_pushes_nothing(repo):
    work, remote, _ = repo
    assert ship.main(["--repo", str(work), "--check", "exit 1"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-failing-check-pushes-nothing")
def test_a_check_that_fails_inside_a_pipe_pushes_nothing(repo):
    """`cmd | tail -1` used to pass when cmd failed, because only tail's exit status was read."""
    work, remote, _ = repo
    assert ship.main(["--repo", str(work), "--check", "false | cat"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-dirty-tree-is-refused-before-the-check")
def test_a_dirty_tree_is_refused_before_the_check(repo, tmp_path):
    work, remote, _ = repo
    (work / "a.txt").write_text("dirty\n")
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists()
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-passing-check-merges-the-checked-commit")
def test_a_passing_check_merges_the_checked_commit(repo):
    work, remote, gh_log = repo
    head = git(work, "rev-parse", "HEAD")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    calls = gh_log.read_text()
    assert "pr create" in calls
    assert f"pr merge 7 --merge --match-head-commit {head}" in calls
    assert list((Path(os.environ["SHIP_LOG_DIR"])).glob("*.log")), "the run is appended to the day's log"


@pytest.mark.req("ship/a-branch-whose-earlier-pull-request-merged-gets-a-new-pull-request")
def test_a_branch_whose_earlier_pull_request_merged_gets_a_new_pull_request(repo):
    work, _, gh_log = repo
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    calls = gh_log.read_text()
    assert "pr list --head feature --state open" in calls
    assert "pr view feature" not in calls, "pr view returns a merged pull request too"
    assert "pr create" in calls and "pr merge 7 " in calls


def advance_main(work: Path, path: str, text: str, *, prepend: bool = False) -> None:
    """Commit to main on the remote after the feature branch was cut, then return to the branch."""
    git(work, "checkout", "-q", "main")
    target = work / path
    old = target.read_text() if target.exists() else ""
    target.write_text(text + old if prepend else text)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "main moved")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")


@pytest.mark.req("ship/a-branch-behind-the-default-branch-is-rebased-and-merged")
def test_a_branch_behind_the_default_branch_is_rebased_and_merged(repo):
    work, remote, gh_log = repo
    advance_main(work, "other.txt", "other\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    head = git(work, "rev-parse", "HEAD")
    assert git(work, "merge-base", "--is-ancestor", "origin/main", "HEAD") == ""
    assert f"--match-head-commit {head}" in gh_log.read_text()
    assert (work / "other.txt").exists()


@pytest.mark.req("ship/two-top-entries-in-a-union-log-both-survive")
def test_two_top_entries_in_a_union_log_both_survive(repo):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    (work / ".gitattributes").write_text("log.md merge=union\n")
    (work / "log.md").write_text("# Log\n\n## old entry\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "log")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    (work / "log.md").write_text("# Log\n\n## mine\n\n## old entry\n")
    git(work, "commit", "-q", "-am", "my entry")
    git(work, "checkout", "-q", "main")
    (work / "log.md").write_text("# Log\n\n## theirs\n\n## old entry\n")
    git(work, "commit", "-q", "-am", "their entry")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    log = (work / "log.md").read_text()
    assert "## mine" in log and "## theirs" in log and "## old entry" in log


@pytest.mark.req("ship/a-conflicting-rebase-pushes-nothing")
def test_a_conflicting_rebase_pushes_nothing(repo, capsys):
    work, remote, _ = repo
    before = git(work, "rev-parse", "HEAD")
    advance_main(work, "a.txt", "c\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "a.txt" in capsys.readouterr().out
    assert git(work, "rev-parse", "HEAD") == before
    assert git(work, "status", "--porcelain") == ""
    assert not (work / ".git" / "rebase-merge").exists() and not (work / ".git" / "rebase-apply").exists()
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-branch-already-on-the-remote-is-not-rebased")
def test_a_branch_already_on_the_remote_is_not_rebased(repo, capsys):
    work, remote, gh_log = repo
    git(work, "push", "-q", "origin", "feature")
    before = git(work, "rev-parse", "HEAD")
    advance_main(work, "other.txt", "other\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert git(work, "rev-parse", "HEAD") == before
    assert "on the remote" in capsys.readouterr().out


@pytest.mark.req("ship/a-merge-that-does-not-read-back-as-merged-fails")
def test_a_merge_that_does_not_read_back_as_merged_fails(repo, monkeypatch):
    work, _, _ = repo
    monkeypatch.setenv("FAKE_GH_STATE", "OPEN")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1


def merge_call(gh_log: Path) -> str:
    """The `gh pr merge` line the fake gh logged, or an empty string."""
    return next((line for line in gh_log.read_text().splitlines() if line.startswith("pr merge")), "")


@pytest.mark.req("ship/a-repository-that-requires-linear-history-is-merged-by-rebase")
@pytest.mark.parametrize("how", ["protection", "ruleset"])
def test_a_repository_that_requires_linear_history_is_merged_by_rebase(repo, monkeypatch, how):
    """llm_client#321: the default method was merge, main required linear history, and GitHub refused the merge."""
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_LINEAR", how)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "--rebase" in merge_call(gh_log) and "--merge" not in merge_call(gh_log)


@pytest.mark.req("ship/a-merge-method-that-the-repository-does-not-allow-is-replaced-before-the-check")
def test_a_merge_method_that_the_repository_does_not_allow_is_replaced(repo, monkeypatch, capsys):
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_LINEAR", "protection")
    assert ship.main(["--repo", str(work), "--check", "true", "--method", "merge"]) == 0
    assert "--rebase" in merge_call(gh_log)
    out = capsys.readouterr().out
    assert "merge is not allowed" in out and "using rebase" in out


@pytest.mark.req("ship/an-allowed-method-that-was-asked-for-is-used", existing=True)   # old ship honored --method too
def test_an_allowed_method_that_was_asked_for_is_used(repo, monkeypatch):
    work, _, gh_log = repo
    assert ship.main(["--repo", str(work), "--check", "true", "--method", "squash"]) == 0
    assert "--squash" in merge_call(gh_log)


@pytest.mark.req("ship/a-ruleset-that-requires-linear-history-is-honored-too")
def test_a_ruleset_that_requires_linear_history_is_honored_too(repo, monkeypatch):
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_LINEAR", "ruleset")
    assert ship.main(["--repo", str(work), "--check", "true", "--method", "merge"]) == 0
    assert "--rebase" in merge_call(gh_log)


@pytest.mark.req("ship/a-repository-that-disables-a-method-falls-back-to-the-allowed-ones")
def test_a_repository_that_disables_a_method_falls_back_to_the_allowed_ones(repo, monkeypatch):
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_DISALLOW", "merge")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "--rebase" in merge_call(gh_log)


@pytest.mark.req("ship/a-repository-that-disables-a-method-falls-back-to-the-allowed-ones")
def test_the_repository_default_is_used_when_it_is_allowed(repo, monkeypatch):
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_LINEAR", "protection")
    monkeypatch.setenv("FAKE_GH_DEFAULT", "SQUASH")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "--squash" in merge_call(gh_log)


@pytest.mark.req("ship/a-repository-that-allows-no-merge-method-stops-before-the-check")
def test_a_repository_that_allows_no_merge_method_stops_before_the_check(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    ran = tmp_path / "check-ran"
    monkeypatch.setenv("FAKE_GH_LINEAR", "protection")
    monkeypatch.setenv("FAKE_GH_DISALLOW", "rebase,squash")
    assert ship.main(["--repo", str(work), "--check", f"touch {ran}"]) == 1
    assert not ran.exists(), "the check must not run when no method could merge its result"
    assert not on_remote(remote, "feature")
    assert "no merge method is allowed" in capsys.readouterr().out


@pytest.mark.req("ship/the-merge-settings-are-read-before-the-check")
def test_the_merge_settings_are_read_before_the_check(repo):
    work, _, _ = repo
    # Exits 0 only when the fake gh already logged `repo view`, i.e. the settings were read first.
    assert ship.main(["--repo", str(work), "--check", 'grep -q "repo view" "$FAKE_GH_LOG"']) == 0


@pytest.mark.req("ship/settings-that-cannot-be-read-leave-the-method-unchanged")
def test_settings_that_cannot_be_read_leave_the_method_unchanged(repo, monkeypatch, capsys):
    work, _, gh_log = repo
    monkeypatch.setenv("FAKE_GH_REPO_FAIL", "1")
    assert ship.main(["--repo", str(work), "--check", "true", "--method", "squash"]) == 0
    assert "--squash" in merge_call(gh_log)
    assert "unreadable" in capsys.readouterr().out


FAKE_VALIDATOR = """import os, sys
print("fake validator", " ".join(sys.argv[1:]))
if "--no-freshness" in sys.argv and os.environ.get("FAKE_VALIDATOR_AGE_ONLY") == "1":
    sys.exit(0)
sys.exit(int(os.environ.get("FAKE_VALIDATOR_EXIT", "0")))
"""


def fake_validator(tmp_path: Path, monkeypatch, exit_status: int) -> None:
    validator = tmp_path / "validate_planning_package.py"
    validator.write_text(FAKE_VALIDATOR)
    monkeypatch.setenv("SHIP_PLANNING_VALIDATOR", str(validator))
    monkeypatch.setenv("FAKE_VALIDATOR_EXIT", str(exit_status))


def with_package(work: Path, tmp_path: Path, monkeypatch, exit_status: int) -> None:
    """Commit a planning package if there is none, and make the fake validator exit with this status."""
    if not (work / gates.PACKAGE).is_file():
        (work / gates.PACKAGE).parent.mkdir(parents=True)
        (work / gates.PACKAGE).write_text("{}\n")
        git(work, "add", "-A")
        git(work, "commit", "-q", "-m", "package")
    fake_validator(tmp_path, monkeypatch, exit_status)


@pytest.mark.req("ship/a-failing-planning-package-pushes-nothing")
def test_a_failing_planning_package_pushes_nothing(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 1)
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists(), "the check does not run after the package fails"
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-package-that-is-only-out-of-date-warns-and-proceeds")
def test_a_package_that_is_only_out_of_date_warns_and_proceeds(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 1)
    monkeypatch.setenv("FAKE_VALIDATOR_AGE_ONLY", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "is out of date" in capsys.readouterr().out


@pytest.mark.req("ship/a-compliant-planning-package-lets-the-merge-proceed")
def test_a_compliant_planning_package_lets_the_merge_proceed(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "planning package" in capsys.readouterr().out


def plan_list(tmp_path: Path, monkeypatch, text: str) -> None:
    """A personal-vps clone whose origin/main is behind its remote until fetched, as after a merge on GitHub."""
    remote = tmp_path / "vps.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    clone, author = tmp_path / "vps", tmp_path / "vps-author"
    for path in (clone, author):
        subprocess.run(["git", "clone", "-q", str(remote), str(path)], check=True, capture_output=True)
    conf = author / PLAN_LIST
    conf.parent.mkdir(parents=True)
    conf.write_text(text)
    git(author, "add", "-A")
    git(author, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "plan list")
    git(author, "push", "-q", "origin", "HEAD:main")
    monkeypatch.setenv("SHIP_PERSONAL_VPS", str(clone))


@pytest.mark.req("ship/an-older-repository-with-no-package-merges-with-a-warning")
def test_an_older_repository_with_no_package_merges_with_a_warning(unplanned_repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = unplanned_repo
    started = tmp_path / "agent-started"
    claude = tmp_path / "bin" / "claude"
    claude.write_text(f"#!/bin/sh\ntouch {started}\n")
    claude.chmod(claude.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("SHIP_PERSONAL_VPS", str(tmp_path / "no-such-repo"))   # the plan list is not consulted
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 0
    assert marker.exists(), "the check runs"
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "warning" in out and "no planning package" in out and "company-planning:planning-compliance" in out
    assert not started.exists(), "no detached agent is started"


@pytest.mark.req("ship/an-older-repository-with-a-passing-package-merges")
def test_an_older_repository_with_a_passing_package_merges(unplanned_repo, tmp_path, monkeypatch):
    work, remote, _ = unplanned_repo
    with_package(work, tmp_path, monkeypatch, 0)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-new-repository-with-no-package-is-refused")
def test_a_new_repository_with_no_package_is_refused(new_repo, tmp_path, capsys):
    work, remote, _ = new_repo
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists()
    assert not on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "new repository" in out and "company-planning:planning-compliance" in out


@pytest.mark.req("ship/a-new-repository-whose-package-is-not-on-the-plan-list-is-refused")
def test_a_new_repository_whose_package_is_not_on_the_plan_list_is_refused(new_repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = new_repo
    with_package(work, tmp_path, monkeypatch, 0)
    plan_list(tmp_path, monkeypatch, "# name visibility URL\nother  private  github-plans-other:o/other.git\n"
                                     "# remote  private  github-plans-remote:o/remote.git\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "new-repository rule" in out and PLAN_LIST in out
    assert "private     github-plans-remote:" in out and "/remote.git" in out, "names the exact line to add"


@pytest.mark.req("ship/a-new-repository-with-a-package-on-the-plan-list-proceeds")
def test_a_new_repository_with_a_package_on_the_plan_list_proceeds(new_repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = new_repo
    with_package(work, tmp_path, monkeypatch, 0)
    plan_list(tmp_path, monkeypatch, "remote  private  github-plans-remote:BrianMills2718/remote.git\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "is on the plan list" in capsys.readouterr().out


@pytest.mark.req("ship/a-new-repository-with-a-package-on-the-plan-list-proceeds")
def test_a_new_repository_on_the_plan_list_must_still_pass_the_validator(new_repo, tmp_path, monkeypatch):
    work, remote, _ = new_repo
    with_package(work, tmp_path, monkeypatch, 1)
    plan_list(tmp_path, monkeypatch, "remote  private  github-plans-remote:BrianMills2718/remote.git\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/an-unreadable-plan-list-refuses")
def test_an_unreadable_plan_list_refuses(new_repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = new_repo
    with_package(work, tmp_path, monkeypatch, 0)
    monkeypatch.setenv("SHIP_PERSONAL_VPS", str(tmp_path / "no-such-repo"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "new-repository rule" in out and "could not read" in out


@pytest.mark.req("ship/a-compliant-planning-package-lets-the-merge-proceed")
def test_an_older_repository_with_a_package_needs_no_plan_list(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    monkeypatch.setenv("SHIP_PERSONAL_VPS", str(tmp_path / "no-such-repo"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-validator-that-cannot-run-stops-the-merge")
def test_a_validator_that_cannot_run_stops_the_merge(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    monkeypatch.setenv("SHIP_PLANNING_VALIDATOR", str(tmp_path / "missing.py"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-validator-that-cannot-run-stops-the-merge")
def test_an_unreachable_company_planning_stops_the_merge(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    monkeypatch.delenv("SHIP_PLANNING_VALIDATOR")
    monkeypatch.setenv("SHIP_COMPANY_PLANNING", str(tmp_path / "no-such-repo"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


IMPORTING_VALIDATOR = """import sys
import a_module_that_is_not_installed
sys.exit(0)
"""

PROBED_PYTHON = """#!{python}
import os, sys
if sys.argv[1] == "-c":
    sys.exit(0)             # the probe: this interpreter has the validator's packages
open(os.environ["PROBED_PYTHON_LOG"], "a").write("ran\\n")
os.execv({python!r}, [{python!r}, *sys.argv[1:]])
"""


def probed_python(tmp_path: Path, name: str) -> Path:
    """An interpreter stand-in that passes the import probe and logs each validator run to PROBED_PYTHON_LOG."""
    script = tmp_path / name
    script.write_text(PROBED_PYTHON.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


@pytest.mark.req("ship/the-validator-runs-under-an-interpreter-that-has-its-packages")
def test_the_validator_runs_under_a_fixed_interpreter_not_the_callers(repo, tmp_path, monkeypatch):
    """ship called from a project venv (uv run) used that venv's python, which lacked jsonschema."""
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    log = tmp_path / "interpreter.log"
    monkeypatch.setenv("PROBED_PYTHON_LOG", str(log))
    monkeypatch.delenv("SHIP_VALIDATOR_PYTHON")
    monkeypatch.setattr(gates, "VALIDATOR_PYTHONS", ([str(tmp_path / "not-installed")], [str(probed_python(tmp_path, "good"))]))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert log.read_text() == "ran\n", "the first candidate that has the packages ran the validator, once"
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/the-validator-runs-under-an-interpreter-that-has-its-packages")
def test_an_interpreter_named_by_the_environment_runs_the_validator(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    log = tmp_path / "interpreter.log"
    monkeypatch.setenv("PROBED_PYTHON_LOG", str(log))
    monkeypatch.setenv("SHIP_VALIDATOR_PYTHON", str(probed_python(tmp_path, "named")))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert log.read_text() == "ran\n"


@pytest.mark.req("ship/a-validator-that-cannot-run-is-not-reported-as-a-failing-package")
def test_no_interpreter_with_the_packages_stops_the_merge_as_could_not_run(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    monkeypatch.delenv("SHIP_VALIDATOR_PYTHON")
    monkeypatch.setattr(gates, "VALIDATOR_PYTHONS", ([str(tmp_path / "not-installed")], [sys.executable]))
    monkeypatch.setattr(gates, "VALIDATOR_IMPORTS", "import a_module_that_is_not_installed")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "could not run" in out and "not compliant" not in out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-validator-that-cannot-run-is-not-reported-as-a-failing-package")
def test_a_validator_that_fails_to_import_is_not_reported_as_a_failing_package(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    with_package(work, tmp_path, monkeypatch, 0)
    validator = tmp_path / "validate_planning_package.py"
    validator.write_text(IMPORTING_VALIDATOR)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "could not run" in out and "a_module_that_is_not_installed" in out
    assert "not compliant" not in out
    assert "without the freshness check" not in out, "an import error is not retried as a freshness-only failure"
    assert not on_remote(remote, "feature")


def test_a_shipped_lane_is_removed_right_after_merge(repo, tmp_path):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    lane = tmp_path / "lane"
    git(work, "worktree", "add", "-q", "-b", "shipped", str(lane))
    (lane / "a.txt").write_text("shipped\n")
    git(lane, "commit", "-q", "-am", "shipped change")
    # The fake gh merges nothing, so put the lane's commit on the remote main as the real merge would.
    git(lane, "push", "-q", "origin", "HEAD:main")
    assert ship.main(["--repo", str(lane), "--check", "true"]) == 0
    assert not lane.exists()
    assert not git(work, "branch", "--list", "shipped")


def shipped_lane(work: Path, tmp_path: Path, name: str) -> Path:
    """A lane with one commit, put on the remote main as the real merge would (the fake gh merges nothing)."""
    lane = tmp_path / name
    git(work, "worktree", "add", "-q", "-b", name, str(lane), "main")
    (lane / f"{name}.txt").write_text(name + "\n")
    git(lane, "add", f"{name}.txt")
    git(lane, "commit", "-q", "-m", f"{name} change")
    git(lane, "push", "-q", "origin", "HEAD:main")
    return lane


def make_idle(lane: Path) -> None:
    """Age the lane's HEAD, index and reflog past the sweep's idle wait."""
    gitdir = Path(git(lane, "rev-parse", "--absolute-git-dir"))
    old = os.path.getmtime(gitdir / "HEAD") - 3 * 86400
    for f in (gitdir / "HEAD", gitdir / "index", gitdir / "logs" / "HEAD"):
        if f.exists():
            os.utime(f, (old, old))


@pytest.mark.req("ship/keep-lane-leaves-this-lane-and-sweeps-the-others")
def test_keep_lane_leaves_this_lane_and_sweeps_the_others(repo, tmp_path, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    other = shipped_lane(work, tmp_path, "other")
    git(work, "pull", "-q", "--ff-only", "origin", "main")
    lane = shipped_lane(work, tmp_path, "kept")
    make_idle(other)
    assert ship.main(["--repo", str(lane), "--check", "true", "--keep-lane"]) == 0
    assert "ship: kept this lane (--keep-lane); the periodic sweep removes it once idle" in capsys.readouterr().out
    assert lane.exists()
    assert git(work, "branch", "--list", "kept")
    assert not other.exists()
    assert not git(work, "branch", "--list", "other")


@pytest.mark.req("ship/the-environment-variable-keeps-the-lane-too")
def test_the_environment_variable_keeps_the_lane_too(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    lane = shipped_lane(work, tmp_path, "kept")
    monkeypatch.setenv("SHIP_KEEP_LANE", "1")
    assert ship.main(["--repo", str(lane), "--check", "true"]) == 0
    assert lane.exists()
    assert git(work, "branch", "--list", "kept")


@pytest.mark.req("ship/the-lane-sweep-is-resolved-from-path-or-skips-cleanly-when-absent")
def test_the_lane_sweep_is_resolved_from_path_or_skips_cleanly_when_absent(tmp_path, monkeypatch):
    """The worktree-cleanup add-on: ship resolves it via SHIP_LANE_SWEEP/PATH or skips cleanly."""
    real_sweep = tmp_path / "aes" / "src" / "aes_addons" / "worktree_cleanup" / "__main__.py"
    real_sweep.parent.mkdir(parents=True)
    real_sweep.write_text("#!/usr/bin/env python3\n")
    real_sweep.chmod(0o755)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "lane-sweep").symlink_to(real_sweep)  # the old name no longer counts
    monkeypatch.delenv("SHIP_LANE_SWEEP", raising=False)
    monkeypatch.setenv("PATH", str(bin_dir))
    assert ship.sweep_script() is None
    link = bin_dir / "aes-worktree-cleanup"
    link.symlink_to(real_sweep)
    monkeypatch.delenv("SHIP_LANE_SWEEP", raising=False)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("HOME", str(tmp_path / "empty-home"))
    assert ship.sweep_script() == real_sweep.resolve()

    monkeypatch.setenv("PATH", str(tmp_path / "no-bin"))
    stray = tmp_path / "empty-home" / "code2" / "workspace" / "scripts" / "lane_sweep.py"
    stray.parent.mkdir(parents=True)
    stray.write_text("#!/usr/bin/env python3\n")
    assert ship.sweep_script() is None

    monkeypatch.setenv("SHIP_LANE_SWEEP", str(real_sweep))
    assert ship.sweep_script() == real_sweep.resolve()


FAKE_TOOL = """#!/usr/bin/env python3
import os, sys
name = os.path.basename(sys.argv[0])
open(os.environ["FAKE_TOOL_LOG"], "a").write(name + " " + " ".join(sys.argv[1:]) + "\\n")
code = int(os.environ.get(f"FAKE_{name.upper()}_EXIT", "0"))
if code == 0 or os.environ.get("FAKE_TOOL_LEAVE"):   # a failed uv sync can leave an empty .venv
    os.makedirs({"uv": ".venv", "npm": "node_modules"}[name], exist_ok=True)
sys.exit(code)
"""


def fake_env_tools(work: Path, tmp_path: Path, monkeypatch, *, node: bool = True, make_check: str | None = None) -> Path:
    """Commit a Python (and Node) project and put a fake uv and npm first on PATH; return their call log.

    With make_check, the project also has a Makefile whose `check` target runs that command.
    """
    (work / "pyproject.toml").write_text("[project]\nname = 'x'\n")
    if make_check is not None:
        (work / "Makefile").write_text(f"check:\n\t{make_check}\n")
    (work / ".gitignore").write_text(".venv/\nnode_modules/\n")
    if node:
        (work / "package-lock.json").write_text("{}\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "project files")
    for name in ("uv", "npm"):
        tool = tmp_path / "bin" / name
        tool.write_text(FAKE_TOOL)
        tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "tools.log"
    monkeypatch.setenv("FAKE_TOOL_LOG", str(log))
    return log


@pytest.mark.req("ship/a-fresh-worktree-gets-its-environment-before-the-check")
def test_a_fresh_worktree_gets_its_environment_before_the_check(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    log = fake_env_tools(work, tmp_path, monkeypatch, make_check="test -d .venv && test -d node_modules")
    assert ship.main(["--repo", str(work)]) == 0   # the default check is the Makefile's `make check`
    assert log.read_text().splitlines() == ["uv sync --all-extras", "npm ci"]
    assert on_remote(remote, "feature")
    (work / "a.txt").write_text("c\n")
    git(work, "commit", "-q", "-am", "another change")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert log.read_text().splitlines() == ["uv sync --all-extras", "npm ci"], "non-Makefile check skips uv sync and present node_modules is left alone"
    (work / "a.txt").write_text("d\n")
    git(work, "commit", "-q", "-am", "makefile re-check")
    assert ship.main(["--repo", str(work)]) == 0
    assert log.read_text().splitlines() == ["uv sync --all-extras", "npm ci", "uv sync --all-extras"], "Makefile check resyncs .venv and leaves node_modules alone"


@pytest.mark.req("ship/a-failing-environment-setup-pushes-nothing")
def test_a_failing_environment_setup_pushes_nothing(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    log = fake_env_tools(work, tmp_path, monkeypatch, node=False, make_check=f"touch {marker}")
    monkeypatch.setenv("FAKE_UV_EXIT", "1")
    assert ship.main(["--repo", str(work), "--check", "make check"]) == 1
    assert log.read_text().splitlines() == ["uv sync --all-extras"]
    assert not marker.exists()
    assert not on_remote(remote, "feature")
    assert "nothing was pushed" in capsys.readouterr().out


@pytest.mark.req("ship/a-failing-environment-setup-leaves-no-empty-folder")
def test_a_failing_environment_setup_leaves_no_empty_folder(repo, tmp_path, monkeypatch):
    work, _, _ = repo
    fake_env_tools(work, tmp_path, monkeypatch, make_check="true")
    monkeypatch.setenv("FAKE_UV_EXIT", "1")
    monkeypatch.setenv("FAKE_TOOL_LEAVE", "1")   # the failing uv leaves an empty .venv, as the real one can
    assert ship.main(["--repo", str(work)]) == 1
    assert not (work / ".venv").exists(), "an empty .venv would read as a present environment on the next run"
    assert (work / "node_modules").exists() is False


@pytest.mark.req("ship/a-makefile-check-resyncs-an-existing-virtual-environment-and-keeps-it-on-failure", existing=True)
def test_makefile_check_resyncs_existing_venv_and_preserves_it_on_failure(repo, tmp_path, monkeypatch):
    """Issues #1018 and #1084: an empty or partial .venv still gets `uv sync --all-extras` before `make check`."""
    work, _, _ = repo
    log = fake_env_tools(work, tmp_path, monkeypatch, node=False, make_check="true")
    (work / ".venv").mkdir()
    (work / ".venv" / "keep").write_text("existing\n")
    assert ship.main(["--repo", str(work)]) == 0
    assert log.read_text().splitlines() == ["uv sync --all-extras"]
    # On a failed sync, a pre-existing .venv must not be deleted.
    (work / "a.txt").write_text("d\n")
    git(work, "commit", "-q", "-am", "trigger re-check")
    monkeypatch.setenv("FAKE_UV_EXIT", "1")
    assert ship.main(["--repo", str(work)]) == 1
    assert (work / ".venv" / "keep").is_file()


@pytest.mark.req("ship/a-custom-check-does-not-sync-the-python-environment")
def test_a_custom_check_does_not_sync_the_python_environment(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    log = fake_env_tools(work, tmp_path, monkeypatch, node=False, make_check="false")
    monkeypatch.setenv("FAKE_UV_EXIT", "1")   # a sync would fail, as it does for a project with an unbuildable extra
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 0
    assert not log.exists(), "uv was not called"
    assert marker.exists()
    assert on_remote(remote, "feature")
    assert "skipped: the check" in capsys.readouterr().out


@pytest.mark.req("ship/a-custom-check-does-not-sync-the-python-environment")
@pytest.mark.parametrize("check,makefile", [("make check", True), ("make -s check", True), ("CI=1 make check", True),
                                            ("bash hooks/test.sh", False), ("uv run pytest", False), ("", False),
                                            ("echo 'unclosed", False)])
def test_only_a_make_command_is_a_makefile_check(check, makefile):
    assert ship.is_makefile_check(check) is makefile


def counting_check(tmp_path: Path) -> tuple[str, Path]:
    """A check that appends a line outside the repository each time it runs."""
    count = tmp_path / "check-runs"
    return f"echo run >> {count}", count


def runs(count: Path) -> int:
    return len(count.read_text().splitlines()) if count.exists() else 0


@pytest.mark.req("ship/a-tree-that-already-passed-skips-the-check")
def test_a_tree_that_already_passed_skips_the_check(repo, tmp_path, capsys):
    work, _, gh_log = repo
    check, count = counting_check(tmp_path)
    tree = git(work, "rev-parse", "HEAD^{tree}")
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert runs(count) == 1
    record = [json.loads(line) for line in (tmp_path / "state" / "passed.jsonl").read_text().splitlines()]
    assert record[0]["tree"] == tree and record[0]["check"] == check
    assert {"repo", "head", "time"} <= set(record[0])
    git(work, "checkout", "-q", "-b", "feature-again")
    git(work, "commit", "-q", "--amend", "-m", "same tree, new head")
    head = git(work, "rev-parse", "HEAD")
    capsys.readouterr()
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert runs(count) == 1, "the check did not run again"
    out = capsys.readouterr().out
    assert f"ship: check skipped: tree {tree[:12]} already passed `{check}` at" in out
    assert f"--match-head-commit {head}" in gh_log.read_text()
    logged = "".join(p.read_text() for p in Path(os.environ["SHIP_LOG_DIR"]).glob("*.log"))
    assert "check skipped" in logged


@pytest.mark.req("ship/recheck-runs-the-check-again")
def test_recheck_runs_the_check_again(repo, tmp_path):
    work, _, _ = repo
    check, count = counting_check(tmp_path)
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert ship.main(["--repo", str(work), "--check", check, "--recheck"]) == 0
    assert runs(count) == 2


@pytest.mark.req("ship/a-different-check-command-or-a-failed-check-is-not-skipped")
def test_a_different_check_command_or_a_failed_check_is_not_skipped(repo, tmp_path):
    work, _, _ = repo
    check, count = counting_check(tmp_path)
    assert ship.main(["--repo", str(work), "--check", f"{check}; exit 1"]) == 1
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert runs(count) == 2, "a failed check recorded nothing"
    assert ship.main(["--repo", str(work), "--check", f"{check} # other"]) == 0
    assert runs(count) == 3, "another check command is not skipped"
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert runs(count) == 3, "the first command is now skipped"


@pytest.mark.req("ship/a-plan-repair-merges-while-the-package-fails")
def test_a_branch_that_only_repairs_the_plan_merges_while_the_package_fails(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "reset", "-q", "--hard", "main")          # drop the fixture's code change on the branch
    (work / "docs" / "planning" / "open-questions.json").write_text("[]\n")
    (work / "NOTES.md").write_text("plan notes\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "repair the plan")
    with_package(work, tmp_path, monkeypatch, 1)        # the package still fails
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "changes only planning and documentation files (2)" in capsys.readouterr().out


@pytest.mark.req("ship/a-plan-repair-never-breaks-a-passing-package")
def test_a_docs_branch_cannot_make_a_passing_package_fail(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    git(work, "reset", "-q", "--hard", "main")
    with_package(work, tmp_path, monkeypatch, 0)        # the package passes on the base ...
    git(work, "push", "-q", "origin", "HEAD:main")
    git(work, "fetch", "-q", "origin")
    (work / "docs" / "plan.md").write_text("a docs-only change\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "docs")
    # ... and fails once the branch is applied: the fake validator keys off the docs file
    validator = tmp_path / "v.py"
    validator.write_text("import sys, pathlib\n"
                         "repo = sys.argv[sys.argv.index('--repo') + 1]\n"
                         "sys.exit(1 if (pathlib.Path(repo) / 'docs' / 'plan.md').exists() else 0)\n")
    monkeypatch.setenv("SHIP_PLANNING_VALIDATOR", str(validator))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-failing-planning-package-pushes-nothing")
def test_a_code_change_beside_a_plan_repair_is_still_refused(repo, tmp_path, monkeypatch):
    work, remote, _ = repo                              # the fixture's branch changes a.txt
    (work / "docs" / "planning" / "open-questions.json").write_text("[]\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "plan and code")
    with_package(work, tmp_path, monkeypatch, 1)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


# A validator with the freshness entry point: plan content here is docs/planning/plan.md and docs/GOAL.md. It logs
# the revision freshness() was given, and when run as a script behaves like FAKE_VALIDATOR.
FRESH_VALIDATOR = """#!/usr/bin/env python3
import os, subprocess, sys
PLAN = ("docs/planning/plan.md", "docs/GOAL.md")
def freshness(repo, manifest_path, manifest):
    rev = ((manifest.get("parts") or {}).get("cold_review") or {}).get("reviewed_revision") or manifest.get("subject_revision")
    with open(os.environ["FAKE_FRESH_LOG"], "a") as fh:
        fh.write(str(rev) + "\\n")
    out = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", rev, "HEAD", "--", *PLAN],
                         capture_output=True, text=True).stdout.split()
    return {"ok": not out, "changed": out, "problems": ["changed: " + ", ".join(out)] if out else []}
if __name__ == "__main__":
    print("fake validator", " ".join(sys.argv[1:]))
    sys.exit(int(os.environ.get("FAKE_VALIDATOR_EXIT", "0")))
"""


def fresh_validator(work: Path, tmp_path: Path, monkeypatch, exit_status: int) -> Path:
    """Use FRESH_VALIDATOR with this exit status; return the log of revisions freshness() was given."""
    with_package(work, tmp_path, monkeypatch, exit_status)
    validator = tmp_path / "fresh_validator.py"
    validator.write_text(FRESH_VALIDATOR)
    monkeypatch.setenv("SHIP_PLANNING_VALIDATOR", str(validator))
    log = tmp_path / "fresh.log"
    monkeypatch.setenv("FAKE_FRESH_LOG", str(log))
    return log


@pytest.mark.req("ship/a-code-only-merge-skips-the-validator")
def test_a_code_only_merge_skips_the_validator(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo                              # the fixture's branch changes only a.txt
    log = fresh_validator(work, tmp_path, monkeypatch, 1)   # the validator would reject the package
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "skipped the planning validator" in out and "no plan content" in out
    assert "fake validator" not in out, "the validator does not run"
    assert on_remote(remote, "feature")
    assert log.read_text().split() == [git(work, "merge-base", "HEAD", "origin/main")], "asked from the merge base"


@pytest.mark.req("ship/a-plan-change-is-validated", existing=True)   # validation already ran on every merge; this guards it
def test_a_plan_change_is_validated(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    (work / "docs" / "planning" / "plan.md").write_text("a new plan\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "plan and code")
    fresh_validator(work, tmp_path, monkeypatch, 1)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "fake validator" in out and "skipped the planning validator" not in out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-plan-change-is-validated", existing=True)   # validation already ran on every merge; this guards it
def test_a_plan_change_that_passes_merges(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    (work / "docs" / "GOAL.md").write_text("goal\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "goal")
    fresh_validator(work, tmp_path, monkeypatch, 0)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "fake validator" in capsys.readouterr().out
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-plan-change-is-validated", existing=True)   # validation already ran on every merge; this guards it
def test_a_change_to_the_package_itself_is_validated(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    (work / gates.PACKAGE).write_text('{"initiative": "x"}\n')
    git(work, "commit", "-q", "-am", "package")
    fresh_validator(work, tmp_path, monkeypatch, 1)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "fake validator" in capsys.readouterr().out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-validator-without-the-freshness-entry-point-validates-every-merge", existing=True)   # validation already ran on every merge; this guards it
def test_a_validator_without_the_freshness_entry_point_validates_every_merge(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo                              # code only, but FAKE_VALIDATOR has no freshness()
    with_package(work, tmp_path, monkeypatch, 1)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "fake validator" in capsys.readouterr().out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-plan-repair-merges-while-the-package-fails")
def test_a_plan_repair_still_validates_the_merge_base(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "reset", "-q", "--hard", "main")          # drop the fixture's code change on the branch
    with_package(work, tmp_path, monkeypatch, 1)
    git(work, "push", "-q", "origin", "HEAD:main")      # the failing package is on main ...
    git(work, "fetch", "-q", "origin")
    (work / "docs" / "planning" / "plan.md").write_text("repaired plan\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "repair the plan")
    fresh_validator(work, tmp_path, monkeypatch, 1)     # ... and still fails on the branch
    # The merge base changes nothing against itself; it must still be validated (and fail), so the repair merges.
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "changes only planning and documentation files" in capsys.readouterr().out
    assert on_remote(remote, "feature")


CP_VALIDATOR = """#!/usr/bin/env python3
import sys
from pathlib import Path
goals = Path(__file__).resolve().parents[3] / "scripts" / "goal_provenance.py"
if not goals.is_file():
    print("Verdict: compliant (validator without goal provenance)")
    sys.exit(0)
mark = goals.read_text().strip()
print(f"{mark} goal provenance: every goal part names its source (required from 2026-11-13) (1 goal page)")
sys.exit(1 if mark == "FAIL" else 0)
"""


def company_planning(tmp_path: Path, monkeypatch, goal_mark: str | None) -> None:
    """A company-planning clone whose origin/main holds a validator and, unless goal_mark is None, goal_provenance.py.

    The fake validator finds goal_provenance.py where the real one does (three folders up, then scripts/),
    prints the goal provenance line with goal_mark, and exits 1 only for FAIL.
    """
    origin = tmp_path / "cp-origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    cp = tmp_path / "company-planning"
    subprocess.run(["git", "init", "-q", "-b", "main", str(cp)], check=True)
    git(cp, "config", "user.email", "t@example.com")
    git(cp, "config", "user.name", "t")
    validator = cp / gates.VALIDATOR
    validator.parent.mkdir(parents=True)
    validator.write_text(CP_VALIDATOR)
    if goal_mark is not None:
        goals = cp / gates.GOAL_PROVENANCE[0]
        goals.parent.mkdir(parents=True, exist_ok=True)
        goals.write_text(goal_mark + "\n")
        (cp / gates.GOAL_PROVENANCE[1]).write_text("name: prompt\n")
    git(cp, "add", "-A")
    git(cp, "commit", "-q", "-m", "validator")
    git(cp, "remote", "add", "origin", str(origin))
    git(cp, "push", "-q", "origin", "main")
    monkeypatch.delenv("SHIP_PLANNING_VALIDATOR", raising=False)
    monkeypatch.setenv("SHIP_COMPANY_PLANNING", str(cp))


@pytest.mark.req("ship/the-goal-provenance-check-is-extracted-beside-the-validator")
def test_the_goal_provenance_check_is_extracted_beside_the_validator(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    company_planning(tmp_path, monkeypatch, "WAIT")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "ship: goal provenance: WAIT (required from 2026-11-13)" in out
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-goal-provenance-failure-refuses-the-merge")
def test_a_goal_provenance_failure_refuses_the_merge(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    company_planning(tmp_path, monkeypatch, "FAIL")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "ship: goal provenance: FAIL (required from 2026-11-13)" in capsys.readouterr().out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/an-older-company-planning-without-the-check-still-validates", existing=True)
def test_an_older_company_planning_without_the_check_still_validates(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    company_planning(tmp_path, monkeypatch, None)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "validator without goal provenance" in out
    assert "ship: goal provenance:" not in out
    assert on_remote(remote, "feature")


def upkeep_branch(work: Path, new_line: str) -> None:
    """Put a file naming a model on main, then change it on the feature branch to new_line."""
    git(work, "checkout", "-q", "main")
    (work / "llm.py").write_text('MODEL = "openrouter/openai/gpt-5.6-luna"\nTIMEOUT = 30\n')
    (work / "poetry.lock").write_text("old\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "model on main")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")
    git(work, "reset", "-q", "--hard", "main")
    (work / "llm.py").write_text(new_line)
    (work / "poetry.lock").write_text("new\n")
    git(work, "commit", "-q", "-am", "update model")


@pytest.mark.req("ship/an-upkeep-only-branch-merges-without-a-package")
def test_an_upkeep_only_branch_merges_in_a_repository_with_no_package(new_repo, capsys):
    work, remote, _ = new_repo
    upkeep_branch(work, 'MODEL = "openrouter/openai/gpt-6-luna"\nTIMEOUT = 30\n')
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "upkeep only (2 files" in capsys.readouterr().out


@pytest.mark.req("ship/a-behavior-change-beside-a-model-update-is-still-refused", existing=True)
def test_a_behavior_change_beside_a_model_update_is_still_refused(new_repo, capsys):
    work, remote, _ = new_repo
    upkeep_branch(work, 'MODEL = "openrouter/openai/gpt-6-luna"\nTIMEOUT = 90\n')
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")
    assert "no planning package" in capsys.readouterr().out


def record_branch(work: Path, extra: str | None) -> None:
    """On the feature branch, add a case-folder record, and also change extra (a path) when given."""
    git(work, "checkout", "-q", "main")
    git(work, "checkout", "-q", "feature")
    git(work, "reset", "-q", "--hard", "main")
    case = work / "cases" / "x"
    case.mkdir(parents=True)
    (case / "run.py").write_text("print(1)\n")
    (case / "result.json").write_text("{}\n")
    if extra:
        (work / extra).parent.mkdir(parents=True, exist_ok=True)
        (work / extra).write_text("x = 1\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "record")


@pytest.mark.req("ship/a-branch-that-only-adds-a-case-record-merges-without-a-package")
def test_a_record_only_branch_merges_in_a_repository_with_no_package(new_repo, capsys):
    work, remote, _ = new_repo
    record_branch(work, None)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "upkeep only (2 files" in capsys.readouterr().out


@pytest.mark.req("ship/a-code-change-beside-a-case-record-is-still-refused")
def test_a_code_change_beside_a_record_is_still_refused(new_repo, capsys):
    work, remote, _ = new_repo
    record_branch(work, "src/app.py")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")
    assert "no planning package" in capsys.readouterr().out


def hold_slots(tmp_path: Path, count: int) -> list:
    """Lock `count` check slots the way another ship run would, and return the open files."""
    import fcntl
    folder = tmp_path / "state" / "check-slots"
    folder.mkdir(parents=True, exist_ok=True)
    held = []
    for n in range(count):
        handle = open(folder / f"slot-{n}.lock", "a+", encoding="utf-8")
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        handle.truncate()
        handle.write(f"other-repo-{n} (pid 1)")
        handle.flush()
        held.append(handle)
    return held


@pytest.mark.req("ship/every-slot-taken-and-none-freed-stops-the-run-with-nothing-pushed")
def test_every_slot_taken_and_none_freed_stops_the_run_with_nothing_pushed(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "2")
    monkeypatch.setenv("SHIP_SLOT_WAIT", "0.3")
    monkeypatch.setattr(ship, "SLOT_POLL", 0.05)
    held = hold_slots(tmp_path, 2)
    marker = tmp_path / "check-ran"
    try:
        assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    finally:
        for handle in held:
            handle.close()
    out = capsys.readouterr().out
    assert "all 2 check slots are taken" in out and "other-repo-0" in out and "other-repo-1" in out
    assert not marker.exists()
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-slot-that-frees-lets-the-check-run")
def test_a_slot_that_frees_lets_the_check_run(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "1")
    monkeypatch.setenv("SHIP_SLOT_WAIT", "20")
    monkeypatch.setattr(ship, "SLOT_POLL", 0.05)
    held = hold_slots(tmp_path, 1)
    # Free the slot when ship says it is waiting for it. Not on a timer (on a loaded machine the steps before the
    # check outlasted a 0.4 s timer, 2026-11-11), and not on the first time.sleep: that patch is process-wide, and
    # subprocess.run(..., timeout=...) calls time.sleep while it waits for a child, so the slot could be freed
    # before ship looked and "taken" was never printed (5 failures in the ship logs, 2026-11-09 to 2026-11-16).
    real_write = ship.Run.write
    def write_then_free(self, text):
        real_write(self, text)
        if "check slots are taken" in text and not held[0].closed:
            held[0].close()
    monkeypatch.setattr(ship.Run, "write", write_then_free)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "all 1 check slots are taken" in out and "check slot 0 free after" in out
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/the-slot-is-released-after-the-check")
def test_the_slot_is_released_after_the_check(repo, tmp_path, monkeypatch):
    import fcntl
    work, _, _ = repo
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    with open(tmp_path / "state" / "check-slots" / "slot-0.lock", "a+", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)   # raises BlockingIOError if ship still holds it


def plan_content(work: Path, base: str, head: str, validator: Path) -> subprocess.CompletedProcess:
    """Run scripts/plan_content.py, as the push hook does."""
    script = Path(__file__).resolve().parents[1] / "scripts" / "plan_content.py"
    return subprocess.run([sys.executable, str(script), "--repo", str(work), "--base", base, "--head", head,
                           "--validator", str(validator)], capture_output=True, text=True)


@pytest.mark.req("ship/the-push-hook-asks-the-same-question")
def test_the_push_hook_asks_the_same_question(repo, tmp_path, monkeypatch):
    work, _, _ = repo                                   # the branch changes only a.txt
    fresh_validator(work, tmp_path, monkeypatch, 1)
    validator = tmp_path / "fresh_validator.py"
    base, head = git(work, "merge-base", "HEAD", "origin/main"), git(work, "rev-parse", "HEAD")
    done = plan_content(work, base, head, validator)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.startswith("skip: no plan content changed since")
    (work / "docs" / "planning" / "plan.md").write_text("a new plan\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "plan")
    head = git(work, "rev-parse", "HEAD")
    done = plan_content(work, base, head, validator)
    assert done.returncode == 1 and done.stdout.startswith("validate:")
    assert plan_content(work, base, base, validator).returncode == 1, "a pushed commit that is not HEAD validates"
    assert plan_content(work, "nope", head, validator).returncode == 1, "a base that is no commit validates"


@pytest.mark.req("ship/the-push-hook-asks-the-same-question")
def test_the_push_hook_question_takes_relative_paths(repo, tmp_path, monkeypatch):
    work, _, _ = repo
    fresh_validator(work, tmp_path, monkeypatch, 1)
    base, head = git(work, "merge-base", "HEAD", "origin/main"), git(work, "rev-parse", "HEAD")
    script = Path(__file__).resolve().parents[1] / "scripts" / "plan_content.py"
    done = subprocess.run([sys.executable, str(script), "--repo", ".", "--base", base, "--head", head,
                           "--validator", "../fresh_validator.py"], cwd=work, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


# The one-page plan for small planned work (decision record 0010; agents/topics/working-method.md, "Plan size").
ONE_PAGE = """# Plan: a small thing

Plan size: small
Independent read: 2026-11-15, pass (a fresh subagent; nothing to fix)

## Goal

Brian, 2026-11-15: "do the small thing".

## How Brian judges it

He opens the page and sees the thing.

## Cost and time

No model spend (worked out: no model calls).

## Scoring fixed beforehand

No run.

## What already exists

Looked in docs/capabilities.md; nothing is reused.

## Steps

1. Do it.

## How to undo

`git revert` the merge.
"""
NO_COST_PART = ONE_PAGE.replace("## Cost and time", "## Spend")
# The heading is on the page, but only as a quotation inside a code block.
COST_PART_IN_A_FENCE = ONE_PAGE.replace("## Cost and time\n", "```text\n## Cost and time\n```\n")
# The marker is the first line of the file, behind a byte-order mark.
WITH_BYTE_ORDER_MARK = "\ufeff" + NO_COST_PART.replace("# Plan: a small thing\n\n", "", 1)
NOT_UTF8 = NO_COST_PART.encode() + b"\xff\xfe is not UTF-8\n"
QUOTED_FORMAT = """# How to write a one-page plan

Start the page with these two lines:

```text
Plan size: small
Independent read: <YYYY-MM-DD>, pass (<who read it, and what was fixed>)
```
"""


def add_plan(work: Path, text: str | bytes, name: str = "small-thing.md") -> str:
    """Commit a plan page on the current branch; return its repository path."""
    page = work / "docs" / "plans" / name
    page.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        page.write_bytes(text)
    else:
        page.write_text(text, encoding="utf-8")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "plan")
    return f"docs/plans/{name}"


def plan_on_main(work: Path, text: str) -> str:
    """Put a plan page on the default branch, then restart the feature branch from it with a change to a.txt only."""
    git(work, "checkout", "-q", "main")
    path = add_plan(work, text)
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    (work / "a.txt").write_text("c\n")
    git(work, "commit", "-q", "-am", "change")
    return path


def refused_before_the_check(work: Path, remote: Path, tmp_path: Path) -> None:
    """ship exits 1, the check never runs and nothing is pushed."""
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists(), "the check does not run"
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-complete-one-page-plan-merges")
def test_a_complete_one_page_plan_merges(repo, capsys):
    work, remote, _ = repo
    path = add_plan(work, ONE_PAGE)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert f"one-page plan {path} is complete" in out
    logged = "".join(p.read_text() for p in Path(os.environ["SHIP_LOG_DIR"]).glob("*.log"))
    assert f"one-page plan {path} is complete" in logged, "the line is logged as well as printed"


@pytest.mark.req("ship/a-one-page-plan-missing-a-part-is-refused")
@pytest.mark.parametrize("text, name", [
    (NO_COST_PART, "small-thing.md"),
    (NO_COST_PART, "2026/small-thing.md"),          # a subfolder of docs/plans/
    (NO_COST_PART, "café plan.md"),                 # git puts such a name in quotes unless asked not to
    (COST_PART_IN_A_FENCE, "small-thing.md"),
    (WITH_BYTE_ORDER_MARK, "small-thing.md"),
    (NOT_UTF8, "small-thing.md"),
], ids=["plain", "subfolder", "accented-name", "heading-only-in-a-code-block", "byte-order-mark", "not-utf8"])
def test_a_one_page_plan_missing_a_part_is_refused(repo, tmp_path, capsys, text, name):
    work, remote, _ = repo
    path = add_plan(work, text, name)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert f"{path} lacks" in out and "`## Cost and time`" in out and "Plan size" in out
    assert "`## Goal`" not in out, "only what is missing is named"


@pytest.mark.req("ship/a-one-page-plan-missing-a-part-is-refused")
def test_a_renamed_one_page_plan_is_checked_under_its_new_name(repo, tmp_path, capsys):
    work, remote, _ = repo
    old = plan_on_main(work, NO_COST_PART)
    git(work, "mv", old, "docs/plans/renamed.md")
    git(work, "commit", "-q", "-m", "rename the page")
    refused_before_the_check(work, remote, tmp_path)
    assert "docs/plans/renamed.md lacks" in capsys.readouterr().out


@pytest.mark.req("ship/a-plan-repair-or-an-upkeep-only-branch-does-not-excuse-an-incomplete-one-page-plan")
def test_a_plan_repair_does_not_excuse_an_incomplete_one_page_plan(new_repo, tmp_path, capsys):
    """A new repository with no package fails the planning gate on the branch and on its base, so the plan-repair
    exception would let a documentation-only branch merge; the page check stops it first."""
    work, remote, _ = new_repo
    git(work, "reset", "-q", "--hard", "origin/main")       # drop the a.txt change: the branch adds only the page
    path = add_plan(work, NO_COST_PART)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert f"{path} lacks" in out and "may merge" not in out


@pytest.mark.req("ship/a-plan-repair-or-an-upkeep-only-branch-does-not-excuse-an-incomplete-one-page-plan")
def test_an_upkeep_only_branch_does_not_excuse_an_incomplete_one_page_plan(new_repo, tmp_path, capsys):
    """A model name, a lock file and a document: the upkeep exception would let this branch merge."""
    work, remote, _ = new_repo
    upkeep_branch(work, 'MODEL = "openrouter/openai/gpt-6-luna"\nTIMEOUT = 30\n')
    path = add_plan(work, NO_COST_PART)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert f"{path} lacks" in out and "may merge" not in out


@pytest.mark.req("ship/with-no-merge-base-every-committed-one-page-plan-is-checked")
def test_with_no_merge_base_every_committed_one_page_plan_is_checked(repo, tmp_path, capsys):
    work, remote, _ = repo
    path = plan_on_main(work, NO_COST_PART)
    git(work, "update-ref", "-d", "refs/remotes/origin/main")       # git can no longer say where the branch left main
    # ship fetches origin first; fetch nothing back into origin/main so the merge base stays unknown.
    git(work, "config", "remote.origin.fetch", "+refs/heads/none:refs/remotes/origin/none")
    refused_before_the_check(work, remote, tmp_path)
    assert f"{path} lacks" in capsys.readouterr().out


@pytest.mark.req("ship/a-one-page-plan-over-150-lines-is-refused")
def test_a_one_page_plan_over_150_lines_is_refused(repo, tmp_path, capsys):
    work, remote, _ = repo
    long_page = ONE_PAGE + "".join(f"{n}. One more step.\n" for n in range(150))
    path = add_plan(work, long_page)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert path in out and "at most 150 lines" in out and f"it has {len(long_page.splitlines())}" in out


@pytest.mark.req("ship/a-one-page-plan-over-150-lines-is-refused")
def test_a_one_page_plan_of_exactly_150_lines_merges(repo, capsys):
    work, remote, _ = repo
    page = ONE_PAGE + "".join("One more line.\n" for _ in range(150 - len(ONE_PAGE.splitlines())))
    assert len(page.splitlines()) == 150
    path = add_plan(work, page)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert f"one-page plan {path} is complete" in capsys.readouterr().out


@pytest.mark.req("ship/a-one-page-plan-with-no-passing-independent-read-is-refused")
@pytest.mark.parametrize("read_line", [
    "",                                                              # no line at all
    "Independent read: 2026-11-15, revise (two conditions fail)",    # read, and it did not pass
    "Independent read: pass",                                        # no date
    "Independent read: pending",
    "Independent read: 2026-13-45, pass (no such day)",
    # The page was read again after it changed, and that read did not pass: the last line counts.
    "Independent read: 2026-11-15, pass (first read)\nIndependent read: 2026-11-16, revise (the cost is a guess)",
], ids=["no-line", "revise", "no-date", "pending", "no-such-day", "a-later-read-did-not-pass"])
def test_a_one_page_plan_with_no_passing_independent_read_is_refused(repo, tmp_path, capsys, read_line):
    work, remote, _ = repo
    page = ONE_PAGE.replace("Independent read: 2026-11-15, pass (a fresh subagent; nothing to fix)", read_line)
    path = add_plan(work, page)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert path in out and "Independent read: <YYYY-MM-DD>, pass" in out


@pytest.mark.req("ship/a-plan-page-that-does-not-call-itself-small-is-not-checked")
def test_a_plan_page_that_does_not_call_itself_small_is_not_checked(repo, capsys):
    """The branch adds two pages: only the one that calls itself small is read."""
    work, remote, _ = repo
    full = add_plan(work, "# A full plan\n\nPlan size: large\n\nIts package is docs/planning/planning-package.json.\n",
                    "full-plan.md")
    small = add_plan(work, ONE_PAGE)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert f"one-page plan {small} is complete" in out and full not in out


@pytest.mark.req("ship/a-format-quoted-in-a-code-block-is-not-a-one-page-plan")
def test_a_format_quoted_in_a_code_block_is_not_a_one_page_plan(repo, capsys):
    """The branch adds a page that quotes the two opening lines in a code block, and a real one-page plan."""
    work, remote, _ = repo
    quoted = add_plan(work, QUOTED_FORMAT, "README.md")
    small = add_plan(work, ONE_PAGE)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert f"one-page plan {small} is complete" in out and quoted not in out


@pytest.mark.req("ship/a-one-page-plan-the-merge-deletes-is-not-checked")
def test_a_one_page_plan_the_merge_deletes_is_not_checked(repo, capsys):
    """An incomplete page is on main; the branch deletes it and adds a complete one."""
    work, remote, _ = repo
    deleted = plan_on_main(work, NO_COST_PART)
    git(work, "rm", "-q", deleted)
    git(work, "commit", "-q", "-m", "drop the page")
    added = add_plan(work, ONE_PAGE, "another-small-thing.md")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert f"one-page plan {added} is complete" in out and deleted not in out


@pytest.mark.req("ship/a-one-page-plan-the-merge-does-not-touch-is-not-checked")
def test_a_one_page_plan_the_merge_does_not_touch_is_not_checked(repo, capsys):
    """An incomplete page is already on main; the branch adds a complete one: only the added page is checked."""
    work, remote, _ = repo
    untouched = plan_on_main(work, NO_COST_PART)
    added = add_plan(work, ONE_PAGE, "another-small-thing.md")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert f"one-page plan {added} is complete" in out and untouched not in out


@pytest.mark.req("ship/a-new-repository-with-a-one-page-plan-and-no-package-merges")
def test_a_new_repository_with_a_one_page_plan_and_no_package_merges(new_repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = new_repo
    monkeypatch.setenv("SHIP_PERSONAL_VPS", str(tmp_path / "no-such-clone"))   # reading the plan list would fail
    path = add_plan(work, ONE_PAGE)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "new repository" in out and f"one-page plan ({path})" in out
    assert "plan list" not in out


@pytest.mark.req("ship/a-new-repository-with-a-one-page-plan-and-no-package-merges")
def test_a_new_repository_keeps_merging_on_a_one_page_plan_already_on_main(new_repo, capsys):
    work, remote, _ = new_repo
    path = plan_on_main(work, ONE_PAGE)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert f"one-page plan ({path})" in capsys.readouterr().out


@pytest.mark.req("ship/a-new-repository-whose-only-one-page-plan-is-incomplete-is-refused")
def test_a_new_repository_whose_only_one_page_plan_is_incomplete_is_refused(new_repo, tmp_path, capsys):
    work, remote, _ = new_repo
    path = plan_on_main(work, NO_COST_PART)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert "new repository" in out and path in out and "`## Cost and time`" in out
    assert "company-planning:planning-compliance" in out


@pytest.mark.req("ship/an-uncommitted-one-page-plan-does-not-stand-in-for-the-package")
def test_an_uncommitted_one_page_plan_does_not_stand_in_for_the_package(new_repo, tmp_path, capsys):
    """git ignores the plans folder, so the complete page in the working tree is not on GitHub for Brian to read."""
    work, remote, _ = new_repo
    (work / ".gitignore").write_text("docs/plans/\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "ignore the plans folder")
    page = work / "docs" / "plans" / "small-thing.md"
    page.parent.mkdir(parents=True)
    page.write_text(ONE_PAGE)
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert "no complete one-page plan" in out and "is complete" not in out


@pytest.mark.req("ship/a-new-repository-with-no-plan-list-named-is-refused")
def test_a_new_repository_with_no_plan_list_named_is_refused(tmp_path, monkeypatch, capsys):
    """With neither the environment nor graph-config.yaml naming the plan list, the merge stops and nothing is pushed."""
    work, remote, _ = make_repo(tmp_path, monkeypatch, "2026-11-06T00:00:00+00:00", package=True)
    monkeypatch.delenv("SHIP_PLAN_LIST")
    monkeypatch.delenv("SHIP_PERSONAL_VPS", raising=False)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "no plan list is named" in out and "plan_list_checkout" in out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/the-plan-list-location-is-read-from-graph-config")
def test_the_plan_list_location_is_read_from_graph_config(tmp_path, monkeypatch):
    """graph-config.yaml names the checkout and path; the environment wins over it."""
    from lockstep.checks.project_graph import graph_setting
    config = tmp_path / "graph-config.yaml"
    config.write_text("owner: someone\nplan_list_checkout: /srv/plans   # comment\nplan_list_path: a/b.conf\n")
    monkeypatch.delenv("SHIP_PERSONAL_VPS", raising=False)
    monkeypatch.delenv("SHIP_PLAN_LIST", raising=False)
    assert graph_setting("plan_list_checkout", "SHIP_PERSONAL_VPS", config) == "/srv/plans"
    assert graph_setting("plan_list_path", "SHIP_PLAN_LIST", config) == "a/b.conf"
    monkeypatch.setenv("SHIP_PLAN_LIST", "c.conf")
    assert graph_setting("plan_list_path", "SHIP_PLAN_LIST", config) == "c.conf"
    assert graph_setting("missing", "SHIP_NO_SUCH_VARIABLE", config) is None


# The prior-art record at the merge point (code2-workspace issue 833, slice 1).
def add_change(work: Path, name: str = "add-x") -> str:
    """Commit an OpenSpec change folder on the current branch; return the path of its proposal."""
    folder = work / "openspec" / "changes" / name
    folder.mkdir(parents=True)
    (folder / "proposal.md").write_text("## Why\n\nBecause.\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "change")
    return f"openspec/changes/{name}/proposal.md"


def prior_art_calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "prior-art.log"
    return log.read_text().splitlines() if log.exists() else []


@pytest.mark.req("ship/a-change-with-no-record-is-refused")
def test_a_change_with_no_record_is_refused(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    add_change(work)
    monkeypatch.setenv("FAKE_PRIOR_ART_EXIT", "1")
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert "add-x: no prior-art record" in out


@pytest.mark.req("ship/a-change-with-a-record-merges")
def test_a_change_with_a_record_merges(repo, tmp_path, capsys):
    work, remote, _ = repo
    proposal = add_change(work)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    [call] = prior_art_calls(tmp_path)
    assert f"--repo {work}" in call and f"--files {proposal}" in call
    out = capsys.readouterr().out
    assert "prior-art: 1 changes looked at" in out
    logged = "".join(p.read_text() for p in Path(os.environ["SHIP_LOG_DIR"]).glob("*.log"))
    assert "prior-art: 1 changes looked at" in logged


@pytest.mark.req("ship/a-merge-that-touches-no-change-runs-nothing")
def test_a_merge_that_touches_no_change_runs_nothing(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setenv("FAKE_PRIOR_ART_EXIT", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert prior_art_calls(tmp_path) == []
    assert "prior-art check not run: this merge adds or changes no OpenSpec change" in capsys.readouterr().out


@pytest.mark.req("ship/a-missing-prior-art-check-refuses")
def test_a_missing_prior_art_check_refuses(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    add_change(work)
    monkeypatch.setattr(ship_gates, "PRIOR_ART_CHECK", tmp_path / "no-lockstep" / "prior_art.py")
    refused_before_the_check(work, remote, tmp_path)
    assert "reinstall ship" in capsys.readouterr().out


@pytest.mark.req("ship/a-prior-art-check-that-cannot-run-refuses")
def test_a_prior_art_check_that_cannot_run_refuses(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    add_change(work)
    monkeypatch.setenv("FAKE_PRIOR_ART_EXIT", "2")
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert "exit 2" in out and "not a verdict on the record" in out


@pytest.mark.req("ship/ship-skips-prior-art-when-checks-prior-art-is-off-on-the-default-branch")
def test_ship_skips_prior_art_when_off_on_default_branch(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    (work / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks:\n  prior-art: off\n  future-check: block\n")
    monkeypatch.setattr(ship, "REGENERATE", "true")
    git(work, "add", "lockstep.yaml")
    git(work, "commit", "-q", "-m", "prior-art off")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature", "main")
    add_change(work)
    monkeypatch.setenv("FAKE_PRIOR_ART_EXIT", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert prior_art_calls(tmp_path) == []
    assert "ship: prior-art: off (lockstep.yaml checks.prior-art: off)" in capsys.readouterr().out
    verdicts = list((Path(os.environ["SHIP_LOG_DIR"]) / "planning-verdicts").glob("*.jsonl"))
    records = [json.loads(line) for p in verdicts for line in p.read_text().splitlines()]
    assert any(r.get("gate") == "prior-art" and r.get("outcome") == "off" for r in records)


@pytest.mark.req("ship/ship-warns-and-merges-when-checks-prior-art-is-warn-and-a-prior-art-record-is-missing")
def test_ship_warns_and_merges_when_prior_art_is_warn(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    (work / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks:\n  prior-art: warn\n")
    git(work, "add", "lockstep.yaml")
    git(work, "commit", "-q", "-m", "prior-art warn")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature", "main")
    add_change(work)
    monkeypatch.setenv("FAKE_PRIOR_ART_EXIT", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert len(prior_art_calls(tmp_path)) == 1
    out = capsys.readouterr().out
    assert "ship: warning: prior-art:" in out and "not refused (lockstep.yaml checks.prior-art: warn)" in out
    from lockstep.checks.parts import parts as report_parts
    by_name = {p.part: p for p in report_parts(work)}
    assert by_name["prior-art"].last.startswith("warn ")


# ---- add-on switches from the copier answers, and the hidden acceptance gate (2026-11-20) -------------------------


def answers_on_main(work: Path, text: str) -> None:
    """Put .copier-answers.yml on the default branch, then restart the feature branch from it with a change to a.txt."""
    git(work, "checkout", "-q", "main")
    (work / ".copier-answers.yml").write_text(text)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "answers")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    (work / "a.txt").write_text("c\n")
    git(work, "commit", "-q", "-am", "change")


@pytest.mark.req("ship/the-planning-gate-is-switched-off")
def test_the_planning_gate_is_switched_off(new_repo, capsys):
    work, remote, _ = new_repo
    answers_on_main(work, "_src_path: gh:o/template\nship_planning_gate: false\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "ship: planning gate: off (.copier-answers.yml ship_planning_gate: false)" in capsys.readouterr().out


@pytest.mark.req("ship/the-one-page-plan-check-is-switched-off")
def test_the_one_page_plan_check_is_switched_off(repo, capsys):
    work, remote, _ = repo
    answers_on_main(work, "ship_one_page_plans: false\n")
    add_plan(work, NO_COST_PART)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "ship: one-page plans: off (.copier-answers.yml ship_one_page_plans: false)" in capsys.readouterr().out


@pytest.mark.req("ship/no-answers-file-keeps-every-gate-on")
def test_no_answers_file_keeps_every_gate_on(new_repo, tmp_path):
    work, remote, _ = new_repo
    refused_before_the_check(work, remote, tmp_path)


@pytest.mark.req("ship/no-answers-file-keeps-every-gate-on")
def test_a_branch_cannot_switch_its_own_gate_off(new_repo, tmp_path):
    """The switches are read from the default branch, so a branch that adds `false` is still gated."""
    work, remote, _ = new_repo
    (work / ".copier-answers.yml").write_text("ship_planning_gate: false\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "turn the gate off on the branch")
    refused_before_the_check(work, remote, tmp_path)


# ---- planning gates set in lockstep.yaml (2026-11-25, 786ab0cd6:docs/planning/next.goal.md slice 1) ------------------


def lockstep_on_main(work: Path, text: str) -> None:
    """Put lockstep.yaml on the default branch, then restart the feature branch from it with a change to a.txt."""
    git(work, "checkout", "-q", "main")
    (work / "lockstep.yaml").write_text(text)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "settings")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    (work / "a.txt").write_text("d\n")
    git(work, "commit", "-q", "-am", "change")


@pytest.mark.req("ship/off-in-lockstep-yaml-on-the-default-branch-skips-the-gate")
def test_off_in_lockstep_yaml_on_the_default_branch_skips_the_gate(new_repo, capsys):
    work, remote, _ = new_repo
    lockstep_on_main(work, "planning:\n  gate: off\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "ship: planning gate: off (lockstep.yaml planning.gate: off)" in capsys.readouterr().out


@pytest.mark.req("ship/off-in-lockstep-yaml-on-the-default-branch-skips-the-gate")
def test_one_page_plans_off_in_lockstep_yaml(repo, capsys):
    work, remote, _ = repo
    lockstep_on_main(work, "planning: {one_page_plans: 'off'}\n")
    add_plan(work, NO_COST_PART)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "ship: one-page plans: off (lockstep.yaml planning.one_page_plans: off)" in capsys.readouterr().out


@pytest.mark.req("ship/an-enabled-gate-whose-add-on-is-missing-refuses")
def test_an_enabled_gate_whose_add_on_is_missing_refuses(new_repo, tmp_path, monkeypatch, capsys):
    """With the add-on not importable, an enabled gate refuses as unavailable instead of passing."""
    work, remote, _ = new_repo
    import aes_addons.company_planning as package
    monkeypatch.delattr(package, "gates")                                         # the import must not find the loaded module
    monkeypatch.setitem(sys.modules, "aes_addons.company_planning.gates", None)   # makes the import raise ImportError
    refused_before_the_check(work, remote, tmp_path)
    assert "Company Planning add-on (aes_addons.company_planning) could not be imported" in capsys.readouterr().out


@pytest.mark.req("ship/a-gate-that-is-off-never-loads-the-add-on-s-checks")
def test_a_gate_that_is_off_runs_no_planning_check(new_repo, monkeypatch, capsys):
    work, remote, _ = new_repo
    lockstep_on_main(work, "planning:\n  gate: off\n  one_page_plans: off\n")

    def refuse(*_args, **_kwargs):
        raise AssertionError("a planning check ran although both gates are off")
    monkeypatch.setattr(gates, "planning_gate", refuse)
    monkeypatch.setattr(gates, "one_page_plan_refusal", refuse)
    import aes_addons.company_planning as package
    monkeypatch.delattr(package, "gates")                                         # an import of the add-on now fails,
    monkeypatch.setitem(sys.modules, "aes_addons.company_planning.gates", None)   # so loading it would refuse the merge
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "could not be imported" not in out
    assert "ship: planning gate: off (lockstep.yaml planning.gate: off)" in out
    assert "ship: one-page plans: off (lockstep.yaml planning.one_page_plans: off)" in out


@pytest.mark.req("ship/a-branch-cannot-switch-its-own-planning-gate-off-in-lockstep-yaml", existing=True)   # old ship never read lockstep.yaml; this guards it
def test_a_branch_cannot_switch_its_own_planning_gate_off_in_lockstep_yaml(new_repo, tmp_path):
    work, remote, _ = new_repo
    (work / "lockstep.yaml").write_text("planning:\n  gate: off\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "turn the gate off on the branch")
    refused_before_the_check(work, remote, tmp_path)


@pytest.mark.req("ship/warn-passes-a-plan-verdict")
def test_warn_passes_a_missing_package(new_repo, capsys):
    work, remote, _ = new_repo
    lockstep_on_main(work, "planning:\n  gate: warn\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "ship: warning: planning gate:" in capsys.readouterr().out


@pytest.mark.req("ship/warn-passes-a-plan-verdict")
def test_warn_passes_a_validator_rejection(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    lockstep_on_main(work, "planning:\n  gate: warn\n")
    with_package(work, tmp_path, monkeypatch, 1)
    (work / gates.PACKAGE).write_text('{"changed": true}\n')
    git(work, "commit", "-q", "-am", "package change")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "ship: warning: planning gate:" in capsys.readouterr().out


@pytest.mark.req("ship/warn-still-refuses-a-validator-that-cannot-be-fetched", existing=True)   # an unfetchable validator already refused; this guards it under warn
def test_warn_still_refuses_a_validator_that_cannot_be_fetched(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    lockstep_on_main(work, "planning:\n  gate: warn\n")
    with_package(work, tmp_path, monkeypatch, 0)
    (work / gates.PACKAGE).write_text('{"changed": true}\n')
    git(work, "commit", "-q", "-am", "package change")
    monkeypatch.delenv("SHIP_PLANNING_VALIDATOR")
    monkeypatch.setenv("SHIP_COMPANY_PLANNING", str(tmp_path / "no-such-repo"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-bad-planning-mode-refuses")
def test_a_bad_planning_mode_refuses(repo, tmp_path, capsys):
    work, remote, _ = repo
    lockstep_on_main(work, "planning:\n  gate: sometimes\n")
    refused_before_the_check(work, remote, tmp_path)
    assert "sometimes" in capsys.readouterr().out


def run_record(tmp_path: Path, monkeypatch, work: Path, **fields) -> None:
    """Write a `lockstep accept check` summary for the feature branch at HEAD, overridden by fields."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    rec = {"run_id": "20261120T000000Z-0001", "change": "add-x", "branch": "feature",
           "head": git(work, "rev-parse", "HEAD"), "accept": {"exit": 0, "passed": 2, "failed": 0, "errors": 0},
           "check_exit": 0, "collisions": [], "uncommitted": 0, **fields}
    d = tmp_path / "xdg" / "lockstep-runs" / work.name / rec["run_id"]
    d.mkdir(parents=True)
    (d / "summary.json").write_text(json.dumps(rec))


@pytest.mark.req("ship/a-passing-record-at-head-merges")
def test_a_passing_hidden_test_record_at_head_merges(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    assert "hidden tests passed" in capsys.readouterr().out


@pytest.mark.req("ship/a-failing-or-out-of-date-record-is-refused")
@pytest.mark.parametrize("fields", [
    {"accept": {"exit": 1, "passed": 1, "failed": 1, "errors": 0}},
    {"head": "0" * 40},
    {"uncommitted": 2},
    {"accept": None, "collisions": ["tests/test_accept_1.py"]},
], ids=["failed", "other-commit", "uncommitted", "no-hidden-tests-ran"])
def test_a_failing_or_out_of_date_hidden_test_record_is_refused(repo, tmp_path, monkeypatch, capsys, fields):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, **fields)
    refused_before_the_check(work, remote, tmp_path)
    assert "lockstep accept check add-x" in capsys.readouterr().out


@pytest.mark.req("ship/a-successful-exit-without-a-passing-count-is-refused")
@pytest.mark.parametrize("accept", [
    {"exit": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 2},
    {"exit": 0, "passed": None, "failed": None, "errors": None},
    {"exit": 0, "passed": True, "failed": 0, "errors": 0},
    {"exit": 0, "passed": 2, "failed": 1, "errors": 0},
    ["exit", 0],
], ids=["skipped", "unreadable-counts", "boolean-count", "contradictory-counts", "malformed-record"])
def test_ship_requires_positive_pass_evidence(repo, tmp_path, monkeypatch, capsys, accept):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, accept=accept)
    refused_before_the_check(work, remote, tmp_path)
    assert "lockstep accept check add-x" in capsys.readouterr().out


@pytest.mark.req("ship/a-failing-or-out-of-date-record-is-refused")
def test_the_newest_record_counts(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work)  # passing, older
    run_record(tmp_path, monkeypatch, work, run_id="20261120T010000Z-0002", accept={"exit": 1})
    refused_before_the_check(work, remote, tmp_path)


@pytest.mark.req("ship/no-record-goes-on")
def test_no_hidden_test_record_goes_on(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "ship: no hidden-test run recorded for this branch" in capsys.readouterr().out


@pytest.mark.req("ship/a-passing-record-at-head-merges")
def test_a_record_made_on_a_detached_head_is_found_by_its_commit(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, branch="HEAD", accept={"exit": 1})
    refused_before_the_check(work, remote, tmp_path)


@pytest.mark.req("ship/a-failing-or-out-of-date-record-is-refused")
def test_an_unreadable_record_is_skipped_with_a_warning(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    d = tmp_path / "xdg" / "lockstep-runs" / work.name / "20261120T000000Z-0001"
    d.mkdir(parents=True)
    (d / "summary.json").write_text("{half")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "unreadable run record" in out and "no hidden-test run recorded" in out


# ---- ship installs as a command from the public package (2026-11-20) ----------------------------------------------

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.req("ship/the-command-and-the-old-file-both-run")
def test_the_command_and_the_old_file_both_run():
    bare = subprocess.run(["/usr/bin/python3", "-I", str(ROOT / "scripts" / "ship.py"), "--help"],
                          capture_output=True, text=True)
    assert bare.returncode == 0, bare.stderr
    assert "usage" in bare.stdout.lower()
    module = subprocess.run([sys.executable, "-m", "lockstep.ship", "--help"], capture_output=True, text=True,
                            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    assert module.returncode == 0, module.stderr
    assert bare.stdout == module.stdout


@pytest.mark.req("ship/the-old-import-path-is-the-moved-module")
def test_the_old_import_path_is_the_moved_module():
    import lockstep.ship

    assert ship is lockstep.ship
    assert ship_gates.PRIOR_ART_CHECK == Path(lockstep.ship.__file__).resolve().with_name("prior_art.py")
    assert ship_gates.PRIOR_ART_CHECK.is_file()


def test_names_other_repositories_read_from_ship_still_import():
    # code2-workspace reads these from lockstep.ship: git-hooks/planning-gate.sh and scripts/repo_verdict.py.
    from lockstep.ship import PLANS_DIR, incomplete_pages, one_page_plans  # noqa: F401  # the import is the test
    from lockstep.ship_planning import one_page_plan_gaps  # noqa: F401  # planning-gate.sh's fallback


def test_log_folders_leave_no_code2_folder_on_another_machine(tmp_path, monkeypatch):
    """A second user's home gets logs under the XDG state folder; Brian's ~/code2 keeps its log folders."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    assert ship.default_log_dir("ship") == tmp_path / ".local" / "state" / "ship" / "logs"
    (tmp_path / "code2").mkdir()
    assert ship.default_log_dir("ship") == tmp_path / "code2" / ".ship-logs"


# ---- generated status page conflicts and hidden tests after ship's own rebase (2026-11-22) -------------------------

FAKE_REGENERATE = "printf 'regenerated\\n' > docs/status.md"


def status_conflict(work: Path, *, also: str | None = None) -> None:
    """Branch and main each rewrite docs/status.md (and, with also, the same line of another file)."""
    git(work, "checkout", "-q", "main")
    (work / "docs").mkdir(exist_ok=True)
    (work / "docs" / "status.md").write_text("base\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "status")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    (work / "docs" / "status.md").write_text("mine\n")
    (work / "mine.txt").write_text("mine\n")
    if also:
        (work / also).write_text("mine\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "my plan")
    git(work, "checkout", "-q", "main")
    (work / "docs" / "status.md").write_text("theirs\n")
    if also:
        (work / also).write_text("theirs\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "their plan")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")


@pytest.mark.req("ship/a-conflict-only-in-the-status-page-is-regenerated")
def test_a_conflict_only_in_the_status_page_is_regenerated(repo, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setattr(ship, "REGENERATE", FAKE_REGENERATE)
    monkeypatch.setenv("GIT_EDITOR", "false")
    status_conflict(work)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert (work / "docs" / "status.md").read_text() == "regenerated\n"
    assert (work / "mine.txt").exists() and git(work, "status", "--porcelain") == ""
    assert git(work, "merge-base", "--is-ancestor", "origin/main", "HEAD") == ""
    assert "regenerated docs/status.md" in capsys.readouterr().out
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-conflict-only-in-the-status-page-is-regenerated")
def test_a_status_page_conflict_with_another_conflict_still_stops(repo, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setattr(ship, "REGENERATE", FAKE_REGENERATE)
    status_conflict(work, also="other.txt")
    before = git(work, "rev-parse", "HEAD")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "other.txt" in capsys.readouterr().out
    assert git(work, "rev-parse", "HEAD") == before and git(work, "status", "--porcelain") == ""
    assert not (work / ".git" / "rebase-merge").exists() and not on_remote(remote, "feature")


def fake_rerun(tmp_path: Path, work: Path, exit_status: int, *, passed: int = 2, on_main: bool = True) -> Path:
    """A committed `ship.accept_rerun` command that rewrites the run record at the current HEAD with the given hidden-test exit."""
    script = tmp_path / "fake_rerun.py"
    script.write_text(
        "import json, subprocess, sys\n"
        "run_dir = sys.argv[sys.argv.index('--run-dir') + 1]\n"
        "p = run_dir + '/summary.json'; rec = json.load(open(p))\n"
        "rec['head'] = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()\n"
        f"rec['accept'] = {{'exit': {exit_status}, 'passed': {passed}, 'failed': {exit_status}, 'errors': 0}}\n"
        "json.dump(rec, open(p, 'w')); open(run_dir + '/rerun.log', 'w').write(' '.join(sys.argv[1:]))\n")
    command = f"{sys.executable} {script} {{change}} --run-dir {{run_dir}}"
    if on_main:  # the committed setting ship reads: lockstep.yaml ship.accept_rerun on the default branch
        advance_main(work, "lockstep.yaml", yaml.safe_dump({"ship": {"accept_rerun": command}}))
    else:  # set only on the branch being shipped, which ship must ignore
        (work / "lockstep.yaml").write_text(yaml.safe_dump({"ship": {"accept_rerun": command}}))
        git(work, "add", "lockstep.yaml")
        git(work, "commit", "-q", "-m", "branch sets accept_rerun")
    return tmp_path / "xdg" / "lockstep-runs" / "work" / "20261120T000000Z-0001" / "rerun.log"


@pytest.mark.req("ship/hidden-tests-run-again-after-ship-s-own-rebase")
@pytest.mark.parametrize("exit_status, merged", [(0, 0), (1, 1)], ids=["pass", "fail"])
def test_hidden_tests_run_again_after_ships_own_rebase(repo, tmp_path, monkeypatch, capsys, exit_status, merged):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work)  # passing, at the branch head before the rebase
    advance_main(work, "other.txt", "other\n")
    rerun_log = fake_rerun(tmp_path, work, exit_status)
    assert ship.main(["--repo", str(work), "--check", "true"]) == merged
    assert rerun_log.read_text().startswith("add-x --run-dir ")
    assert on_remote(remote, "feature") == (merged == 0)
    assert "running the hidden tests again" in capsys.readouterr().out


@pytest.mark.req("ship/a-successful-exit-without-a-passing-count-is-refused")
@pytest.mark.parametrize("passed, should_rerun", [(0, False), (2, True)], ids=["original", "rerun"])
def test_ship_requires_pass_evidence_before_and_after_rebase(repo, tmp_path, monkeypatch, passed, should_rerun):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, accept={"exit": 0, "passed": passed, "failed": 0, "errors": 0})
    advance_main(work, "other.txt", "other\n")
    rerun_log = fake_rerun(tmp_path, work, 0, passed=0)
    refused_before_the_check(work, remote, tmp_path)
    assert rerun_log.exists() == should_rerun


@pytest.mark.req("ship/only-the-default-branch-s-accept-rerun-command-is-run")
def test_the_default_branchs_accept_rerun_command_is_run(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    monkeypatch.setattr(ship.ship_check_choice, "ACCEPT_RERUN", "true")  # the built-in default: rewrites nothing, so the stale record refuses
    run_record(tmp_path, monkeypatch, work)
    advance_main(work, "other.txt", "other\n")
    rerun_log = fake_rerun(tmp_path, work, 0)  # committed on the default branch
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert rerun_log.exists() and on_remote(remote, "feature")


# existing=True: no earlier ship read a branch's lockstep.yaml for this command either.
@pytest.mark.req("ship/only-the-default-branch-s-accept-rerun-command-is-run", existing=True)
def test_an_accept_rerun_set_only_on_the_shipped_branch_is_not_run(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    monkeypatch.setattr(ship.ship_check_choice, "ACCEPT_RERUN", "true")
    rerun_log = fake_rerun(tmp_path, work, 0, on_main=False)
    run_record(tmp_path, monkeypatch, work)
    advance_main(work, "other.txt", "other\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not rerun_log.exists() and not on_remote(remote, "feature")


@pytest.mark.req("ship/hidden-tests-run-again-after-ship-s-own-rebase")
def test_a_record_out_of_date_without_a_ship_rebase_is_still_refused(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, head="0" * 40)
    rerun_log = fake_rerun(tmp_path, work, 0)
    refused_before_the_check(work, remote, tmp_path)
    assert not rerun_log.exists()


@pytest.mark.req("ship/a-conflict-only-in-the-status-page-is-regenerated")
def test_a_commit_that_only_changed_the_status_page_is_dropped_and_regenerated(repo, monkeypatch):
    work, remote, _ = repo
    monkeypatch.setattr(ship, "REGENERATE", FAKE_REGENERATE)
    status_conflict(work)
    (work / "docs" / "status.md").write_text("mine again\n")
    git(work, "commit", "-q", "-am", "status only")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert (work / "docs" / "status.md").read_text() == "regenerated\n" and (work / "mine.txt").exists()
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/hidden-tests-run-again-after-ship-s-own-rebase")
def test_a_record_under_another_branch_name_is_found_after_ships_rebase(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    run_record(tmp_path, monkeypatch, work, branch="HEAD")  # recorded on a detached head at the branch tip
    advance_main(work, "other.txt", "other\n")
    rerun_log = fake_rerun(tmp_path, work, 1)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert rerun_log.exists() and not on_remote(remote, "feature")


@pytest.mark.req("ship/a-conflict-only-in-the-status-page-is-regenerated")
def test_a_regenerate_that_changes_other_files_stops(repo, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setattr(ship, "REGENERATE", FAKE_REGENERATE + " && echo x > stray.txt")
    status_conflict(work)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "stray.txt" in capsys.readouterr().out and not on_remote(remote, "feature")


@pytest.mark.req("ship/a-bad-planning-mode-refuses")
def test_non_text_planning_keys_refuse_instead_of_crashing():
    """`planning: {1: x, a: y}` raised TypeError (sorting mixed keys), escaping ship's ConfigError handler."""
    from lockstep.checks.config import ConfigError, planning_modes
    with pytest.raises(ConfigError, match="unknown key"):
        planning_modes({"planning": {1: "x", "a": "y"}})


# ---- absent means warn, and every gate run is recorded (2026-11-25) ----------------------------------------------


def verdicts() -> list[dict]:
    """Every planning-gate record ship wrote under $SHIP_LOG_DIR."""
    folder = Path(os.environ["SHIP_LOG_DIR"]) / "planning-verdicts"
    return [json.loads(line) for f in sorted(folder.glob("*.jsonl")) for line in f.read_text().splitlines()]


@pytest.mark.req("ship/an-absent-planning-setting-warns")
def test_an_absent_planning_setting_warns(new_repo, monkeypatch, capsys):
    # Undo the autouse `block` with monkeypatch, not importlib.reload: a reload makes a second ConfigError class, so
    # modules that imported the first stop catching configuration errors (test_ship_sprawl failed after this, 2026-12-10).
    assert REAL_PLANNING_DEFAULT == "off"
    monkeypatch.setattr(_config, "PLANNING_DEFAULT", REAL_PLANNING_DEFAULT)
    work, remote, _ = new_repo
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "ship: planning gate: off (lockstep.yaml planning.gate: off)" in out
    assert "ship: warning: planning gate:" not in out


@pytest.mark.req("ship/a-warned-gate-is-recorded")
def test_a_warned_gate_is_recorded(new_repo, monkeypatch):
    import lockstep.checks.config as config
    monkeypatch.setattr(config, "PLANNING_DEFAULT", "warn")
    work, remote, _ = new_repo
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    [warned] = [v for v in verdicts() if v["gate"] == "planning gate"]
    assert warned["outcome"] == "warn" and warned["mode"] == "warn" and warned["reason"]
    assert warned["branch"] == "feature" and len(warned["head"]) == 40 and warned["log"].endswith(".log")


@pytest.mark.req("ship/refused-passed-and-off-gates-are-recorded")
def test_refused_passed_and_off_gates_are_recorded(new_repo, tmp_path):
    work, remote, _ = new_repo
    refused_before_the_check(work, remote, tmp_path)
    assert [v["outcome"] for v in verdicts() if v["gate"] == "planning gate"] == ["refuse"]
    lockstep_on_main(work, "planning:\n  gate: off\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    outcomes = {(v["gate"], v["outcome"]) for v in verdicts()}
    assert ("planning gate", "off") in outcomes and ("one-page plans", "skipped") in outcomes


@pytest.mark.req("ship/a-skipped-gate-is-recorded-as-skipped")
def test_a_skipped_gate_is_recorded_as_skipped(repo, tmp_path, monkeypatch):
    work, remote, _ = repo
    fresh_validator(work, tmp_path, monkeypatch, 0)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    by_gate = {v["gate"]: v for v in verdicts()}
    assert by_gate["one-page plans"]["outcome"] == "skipped" and by_gate["one-page plans"]["reason"]
    assert by_gate["planning gate"]["outcome"] == "skipped" and by_gate["planning gate"]["reason"]


# ---- the project graph named in lockstep.yaml (2026-11-26, 786ab0cd6:docs/planning/next.goal.md parking list) ----------------


@pytest.mark.req("ship/planning-project-graph-on-the-default-branch-names-the-graph")
def test_planning_project_graph_on_the_default_branch_names_the_graph(tmp_path, monkeypatch, capsys):
    """ship reads graph-config.yaml from the folder lockstep.yaml names, and says where it looked and why."""
    work, remote, _ = make_repo(tmp_path, monkeypatch, "2026-11-06T00:00:00+00:00", package=True)
    graph = tmp_path / "settings" / "PROJECT_GRAPH.json"
    graph.parent.mkdir()
    (graph.parent / "graph-config.yaml").write_text("owner: someone\n")   # names no plan list
    lockstep_on_main(work, f"planning:\n  project_graph: {graph}\n")
    monkeypatch.delenv("SHIP_PLAN_LIST")
    monkeypatch.delenv("SHIP_PERSONAL_VPS", raising=False)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert f"ship: project graph: {graph.parent} (lockstep.yaml planning.project_graph)" in out
    assert f"no plan list is named" in out and str(graph.parent / "graph-config.yaml") in out
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/an-unusable-planning-project-graph-is-refused")
def test_an_unusable_planning_project_graph_is_refused(tmp_path, monkeypatch, capsys):
    """A git address is not a path ship can read; the merge stops naming the value."""
    work, remote, _ = make_repo(tmp_path, monkeypatch, "2026-11-06T00:00:00+00:00", package=True)
    lockstep_on_main(work, "planning:\n  project_graph: git@github.com:o/settings.git\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "planning.project_graph" in out and "git address" in out
    assert not on_remote(remote, "feature")


@pytest.mark.req("lockstep-checks/both-validator-entry-points-use-the-installed-graph-schema", existing=True)
@pytest.mark.parametrize("command", ["plan", "ship"])
def test_installed_graph_schema_reaches_both_validator_runs(repo, tmp_path, monkeypatch, command):
    """The freshness retry uses the same schema as the strict check, including paths with spaces."""
    from lockstep.plan_check import plan_cli

    work, _, _ = repo
    schema = tmp_path / "managed data" / "typed-graph.schema.json"
    seen = tmp_path / "argv.jsonl"
    monkeypatch.setenv("SHIP_TYPED_GRAPH_SCHEMA", str(schema))
    validator = Path(os.environ["SHIP_PLANNING_VALIDATOR"])
    validator.write_text(
        "import json, sys\n"
        f"with open({str(seen)!r}, 'a') as log: print(json.dumps(sys.argv[1:]), file=log)\n"
        "sys.exit(0 if '--no-freshness' in sys.argv else 1)\n"
    )
    if command == "plan":
        assert plan_cli(["check", "--repo", str(work)]) == 0
    else:
        assert gates.planning_gate(ship.Run(work), work, always_validate=True) is None
    strict, retry = [json.loads(line) for line in seen.read_text().splitlines()]
    assert strict[strict.index("--typed-graph-schema") + 1] == str(schema)
    assert retry == [*strict, "--no-freshness"]


def unread_public(repo, monkeypatch) -> tuple[Path, Path, Path]:
    """The feature branch of a repository gh reports as public."""
    monkeypatch.setenv("FAKE_GH_VISIBILITY", "PUBLIC")
    return repo


def pushed(remote: Path) -> bool:
    return bool(subprocess.run(["git", "-C", str(remote), "branch", "--list", "feature"],
                               capture_output=True, text=True, check=True).stdout.strip())


def read_at_head(work: Path) -> int:
    return ship.main(["--repo", str(work), "--record-privacy-check", git(work, "rev-parse", "HEAD"), "--by", "t"])


def commit_file(work: Path, name: str, text: str) -> str:
    (work / name).write_text(text)
    git(work, "add", name)
    git(work, "commit", "-q", "-m", f"add {name}")
    return git(work, "rev-parse", "HEAD")


@pytest.mark.req("ship/an-unread-commit-on-a-public-repository-pushes-nothing")
def test_privacy_unread_public_refused(repo, monkeypatch, capsys):
    work, remote, _ = unread_public(repo, monkeypatch)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    head = git(work, "rev-parse", "HEAD")
    assert f"ship --record-privacy-check {head} --by" in capsys.readouterr().out
    assert not pushed(remote)


@pytest.mark.req("ship/a-recorded-read-merges-and-still-counts-after-a-rebase")
def test_privacy_recorded_read_survives_ships_rebase(repo, monkeypatch):
    work, remote, _ = unread_public(repo, monkeypatch)
    assert read_at_head(work) == 0
    assert not pushed(remote), "recording ships nothing"
    git(work, "checkout", "-q", "main")
    commit_file(work, "main-only.txt", "m\n")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")
    before = git(work, "rev-parse", "HEAD")
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == 0
    assert git(work, "rev-parse", "HEAD") != before


@pytest.mark.req("ship/a-commit-added-after-the-read-is-refused")
def test_privacy_commit_after_the_read(repo, monkeypatch, capsys):
    work, remote, _ = unread_public(repo, monkeypatch)
    read = git(work, "rev-parse", "HEAD")
    assert read_at_head(work) == 0
    added = commit_file(work, "late.txt", "added after the read\n")
    capsys.readouterr()
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert added[:12] in out and read[:12] not in out
    assert not pushed(remote)


@pytest.mark.req("ship/a-commit-added-after-the-read-is-refused")
@pytest.mark.parametrize("change", ["message", "content", "binary"])
def test_privacy_changed_commit_is_unread(repo, monkeypatch, change):
    work, _, _ = unread_public(repo, monkeypatch)
    assert read_at_head(work) == 0
    if change == "message":
        git(work, "commit", "-q", "--amend", "-m", "other words")
    elif change == "content":
        (work / "a.txt").write_text("c\n")
        git(work, "commit", "-q", "-a", "--amend", "--no-edit")
    else:
        (work / "blob.bin").write_bytes(b"\x00\x01")
        git(work, "add", "blob.bin")
        git(work, "commit", "-q", "--amend", "--no-edit")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1


@pytest.mark.req("ship/a-private-repository-needs-no-read-and-an-unreadable-one-is-refused")
def test_privacy_private_needs_none_and_unreadable_is_refused(repo, monkeypatch):
    work, remote, _ = repo
    monkeypatch.setenv("FAKE_GH_VISIBILITY", "unreadable")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not pushed(remote)
    monkeypatch.setenv("FAKE_GH_VISIBILITY", "PRIVATE")
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == 0


@pytest.mark.req("ship/a-delete-only-commit-needs-a-read-too")
def test_privacy_delete_only_with_secret_message_still_blocked(repo, monkeypatch):
    work, remote, _ = unread_public(repo, monkeypatch)
    git(work, "reset", "-q", "--hard", "main")
    git(work, "rm", "-q", "a.txt")
    git(work, "commit", "-q", "-m", "remove a with " + "sk-" + "testtoken1234567890")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not pushed(remote)


@pytest.mark.req("ship/a-clean-delete-only-commit-auto-passes-without-a-read")
def test_privacy_delete_only_branch(repo, monkeypatch, capsys):
    work, remote, _ = unread_public(repo, monkeypatch)
    git(work, "reset", "-q", "--hard", "main")
    git(work, "rm", "-q", "a.txt")
    git(work, "commit", "-q", "-m", "remove a")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "pure-deletion" in capsys.readouterr().out
    assert pushed(remote)


@pytest.mark.req("ship/a-private-repository-needs-no-read-and-an-unreadable-one-is-refused")
@pytest.mark.parametrize("url", ["git@github-personal:me/public-mirror.git", "https://gitlab.example/me/mirror.git",
                                 "https://github.mycorp.example/me/mirror.git", "git@github.mycorp.example:me/mirror.git"])
def test_privacy_push_address_is_the_one_asked_about(repo, monkeypatch, capsys, url):
    work, remote, _ = repo
    monkeypatch.setenv("FAKE_GH_PUBLIC_REPO", "me/public-mirror")
    git(work, "remote", "set-url", "--push", "origin", url)
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "have no recorded privacy check" in capsys.readouterr().out
    assert not pushed(remote)


@pytest.mark.req("ship/a-commit-added-after-the-read-is-refused")
def test_privacy_octopus_merge_content_is_unread(repo, monkeypatch):
    work, remote, _ = unread_public(repo, monkeypatch)
    for name in ("s1", "s2"):
        git(work, "checkout", "-q", "-b", name, "main")
        commit_file(work, f"{name}.txt", f"{name}\n")
        assert read_at_head(work) == 0
    git(work, "checkout", "-q", "feature")
    assert read_at_head(work) == 0
    git(work, "merge", "-q", "--no-ff", "--no-commit", "s1", "s2")
    commit_file(work, "extra.txt", "in no parent\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert not pushed(remote)


def refused(work: Path, override: str | None = None) -> str | None:
    return privacy_gate.refusal(work, git(work, "rev-parse", "HEAD"), override, lambda line: None)


@pytest.mark.req("ship/a-commit-added-after-the-read-is-refused")
def test_privacy_root_commit_content_counts_without_showroot(repo, monkeypatch):
    work, _, _ = unread_public(repo, monkeypatch)
    git(work, "config", "log.showRoot", "false")
    git(work, "checkout", "-q", "--orphan", "alone")
    git(work, "commit", "-q", "-m", "root")
    assert read_at_head(work) == 0 and refused(work) is None
    (work / "a.txt").write_text("other\n")
    git(work, "commit", "-q", "-a", "--amend", "--no-edit")
    assert refused(work)


@pytest.mark.req("ship/a-recorded-read-merges-and-still-counts-after-a-rebase")
def test_privacy_diff_settings_do_not_cancel_a_read(repo, monkeypatch):
    work, _, _ = unread_public(repo, monkeypatch)
    assert read_at_head(work) == 0
    git(work, "config", "diff.noprefix", "true")
    assert refused(work) is None


@pytest.mark.req("ship/a-read-follows-ship-s-own-rebase-of-a-status-page")
@pytest.mark.parametrize("read, status", [(True, 0), (False, 1)])
def test_privacy_read_and_status_page_rebase(repo, monkeypatch, read, status):
    work, _, _ = unread_public(repo, monkeypatch)
    monkeypatch.setattr(ship, "REGENERATE", FAKE_REGENERATE)
    status_conflict(work)
    if read:
        assert read_at_head(work) == 0
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == status


@pytest.mark.req("ship/an-override-ships-and-is-recorded")
def test_privacy_missing_default_branch_and_unlistable_commits(repo, monkeypatch):
    work, _, _ = unread_public(repo, monkeypatch)
    assert privacy_gate.refusal(work, "0" * 40, None, lambda line: None)
    assert privacy_gate.refusal(work, "0" * 40, "no list", lambda line: None) is None
    git(work, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/gone")
    git(work, "update-ref", "-d", "refs/remotes/origin/main")
    assert read_at_head(work) == 0 and refused(work) is None


@pytest.mark.req("ship/a-recorded-read-merges-and-still-counts-after-a-rebase")
def test_privacy_record_of_an_empty_sha_ships_nothing(repo):
    work, remote, _ = repo
    assert ship.main(["--repo", str(work), "--check", "true", "--record-privacy-check", "", "--by", "t"]) == 1
    assert not pushed(remote)


@pytest.mark.req("ship/an-override-ships-and-is-recorded")
def test_privacy_override(repo, monkeypatch, tmp_path):
    work, remote, _ = unread_public(repo, monkeypatch)
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane", "--privacy-override", "no checker here"]) == 0
    record = (tmp_path / "state" / "privacy.jsonl").read_text()
    assert "no checker here" in record and f'"origin": "{remote}"' in record


@pytest.mark.req("ship/a-commit-the-default-branch-lost-is-not-carried-over-as-read")
def test_privacy_commit_the_default_branch_lost_is_unread(repo, monkeypatch, tmp_path):
    work, remote, _ = unread_public(repo, monkeypatch)
    git(work, "checkout", "-q", "main")
    commit_file(work, "leak.txt", "removed later\n")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "-B", "feature")
    commit_file(work, "f.txt", "feature work\n")
    assert read_at_head(work) == 0
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    git(other, "config", "user.name", "t")
    git(other, "config", "user.email", "t@example.invalid")
    git(other, "reset", "-q", "--hard", "HEAD~1")
    commit_file(other, "m.txt", "after the removal\n")
    git(other, "push", "-q", "--force", "origin", "main")
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == 1
    assert not pushed(remote)


@pytest.mark.req("ship/a-read-follows-ship-s-own-rebase-of-a-status-page")
def test_privacy_read_kept_when_regenerating_fails(repo, monkeypatch):
    work, _, _ = unread_public(repo, monkeypatch)
    status_conflict(work)
    assert read_at_head(work) == 0
    monkeypatch.setattr(ship, "REGENERATE", "false")
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == 1
    assert refused(work) is None


@pytest.mark.req("ship/a-recorded-read-merges-and-still-counts-after-a-rebase")
def test_privacy_signature_display_does_not_cancel_a_read(repo, monkeypatch, tmp_path):
    work, _, _ = unread_public(repo, monkeypatch)
    key = tmp_path / "signing"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
    git(work, "config", "gpg.format", "ssh")
    git(work, "config", "user.signingkey", f"{key}.pub")
    git(work, "commit", "-q", "--amend", "--no-edit", "-S")
    assert read_at_head(work) == 0
    git(work, "config", "log.showSignature", "true")
    assert refused(work) is None


@pytest.mark.req("ship/configured-or-path-owner-wrapper-is-used-instead-of-plain-gh")
def test_configured_or_path_owner_wrapper_is_used_instead_of_plain_gh(repo, tmp_path, monkeypatch):
    from lockstep.privacy_gate import gh_for_repo

    work, remote, gh_log = repo
    bindir = tmp_path / "org-bin"
    bindir.mkdir()
    wrapper = bindir / "gh-acmeorg"
    wrapper.write_text(FAKE_GH)
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IEXEC)
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir()
    (cfg_dir / "graph-config.yaml").write_text("github_accounts:\n  Acme-Org: gh-acmeorg\n")
    monkeypatch.setenv("PROJECT_GRAPH", str(cfg_dir / "PROJECT_GRAPH.json"))
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("GH_CONFIG_DIR", raising=False)
    monkeypatch.delenv("SHIP_GH", raising=False)

    # Configured github_accounts entry resolves to gh-acmeorg.
    assert gh_for_repo(work, "Acme-Org/widget") == "gh-acmeorg"
    # Even without graph-config, PATH discovery finds gh-acmeorg for Acme-Org.
    monkeypatch.setenv("PROJECT_GRAPH", str(tmp_path / "missing" / "PROJECT_GRAPH.json"))
    assert gh_for_repo(work, "Acme-Org/widget") == "gh-acmeorg"
    # Local bare remote stays on plain gh.
    assert gh_for_repo(work) == "gh"

    # End-to-end ship uses the resolved wrapper for every gh call.
    monkeypatch.setenv("SHIP_GH", "gh-acmeorg")
    called = tmp_path / "org-gh.log"
    monkeypatch.setenv("FAKE_GH_LOG", str(called))
    assert ship.main(["--repo", str(work), "--check", "true", "--keep-lane"]) == 0
    logged = called.read_text()
    assert "repo view" in logged and "pr create" in logged and "pr merge" in logged
    assert not gh_log.exists()


@pytest.mark.req("ship/explicit-gh-config-dir-keeps-plain-gh")
def test_explicit_gh_config_dir_keeps_plain_gh(repo, tmp_path, monkeypatch):
    from lockstep.privacy_gate import gh_for_repo

    work, _, _ = repo
    bindir = tmp_path / "org-bin"
    bindir.mkdir()
    wrapper = bindir / "gh-acmeorg"
    wrapper.write_text("#!/bin/sh\nexit 0\n")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("SHIP_GH", raising=False)
    monkeypatch.setenv("GH_CONFIG_DIR", str(tmp_path / "custom-gh"))
    assert gh_for_repo(work, "Acme-Org/widget") == "gh"


@pytest.mark.req("ship/running-ship-from-inside-a-lane-keeps-it-and-sweeps-other-lanes")
def test_running_ship_from_inside_a_lane_keeps_it_and_sweeps_other_lanes(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    other = shipped_lane(work, tmp_path, "other-idle")
    git(work, "pull", "-q", "--ff-only", "origin", "main")
    lane = shipped_lane(work, tmp_path, "inside-kept")
    make_idle(other)
    monkeypatch.chdir(lane)
    assert ship.main(["--check", "true"]) == 0
    out = capsys.readouterr().out
    assert f"cd {work.resolve()}" in out and "--sweep-current" in out
    assert lane.exists()
    assert not other.exists()


@pytest.mark.req("ship/sweep-current-removes-the-lane-even-when-invoked-from-inside-it")
def test_sweep_current_removes_the_lane_even_when_invoked_from_inside_it(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    lane = shipped_lane(work, tmp_path, "inside-swept")
    monkeypatch.chdir(lane)
    try:
        assert ship.main(["--check", "true", "--sweep-current"]) == 0
        out = capsys.readouterr().out
        assert f"cd {work.resolve()}" in out
        assert not lane.exists()
    finally:
        monkeypatch.chdir(work)


def test_sweep_current_does_not_claim_removed_when_lane_remains(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    git(work, "checkout", "-q", "main")
    lane = shipped_lane(work, tmp_path, "inside-kept-on-fail")
    fake_sweep = tmp_path / "noop_sweep.py"
    fake_sweep.write_text("import sys; sys.exit(1)\n")
    monkeypatch.setattr(ship, "sweep_script", lambda: fake_sweep)
    monkeypatch.chdir(lane)
    try:
        assert ship.main(["--check", "true", "--sweep-current"]) == 0
        out = capsys.readouterr().out
        assert "removed current lane" not in out
        assert "still exists after lane sweep" in out
        assert lane.exists()
    finally:
        monkeypatch.chdir(work)


def _write_criteria(work: Path, rows: list[dict]) -> None:
    (work / "docs" / "planning").mkdir(parents=True, exist_ok=True)
    (work / "docs" / "planning" / "asks.json").write_text(json.dumps({"entries": rows}, indent=2) + "\n")
    (work / "criteria-list.json").write_text(
        json.dumps({"lists": [{"source": "chat asks", "files": ["docs/planning/asks.json"]}]}, indent=2) + "\n"
    )
    git(work, "add", "criteria-list.json", "docs/planning/asks.json")
    git(work, "commit", "-q", "-m", "update criteria")


@pytest.mark.req("ship/ship-prints-criteria-counts-and-refuses-built-rows-missing-surface-link-or-independent-judge")
def test_ship_prints_criteria_counts_and_refuses_built_rows_missing_evidence(repo, capsys):
    work, _, _ = repo
    _write_criteria(work, [
        {"id": "R1", "criterion": "uniform cards", "status": "built", "surface_link": "", "judged_by": "self"},
        {"id": "R2", "criterion": "prose polish", "status": "partly"},
        {"id": "R3", "criterion": "variable steps", "status": "not built"},
    ])
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "ship: criteria 1 built, 1 partly, 1 not built" in out
    assert "R1" in out and "surface_link" in out and "judged_by" in out


@pytest.mark.req("ship/ship-refuses-newly-built-rows-until-a-content-hashed-delivery-check-receipt-is-recorded")
def test_ship_refuses_newly_built_rows_until_delivery_receipt_recorded(repo, capsys):
    work, _, _ = repo
    _write_criteria(work, [
        {
            "id": "R1",
            "criterion": "uniform cards",
            "status": "built",
            "surface_link": "https://example.com/report",
            "judged_by": "delivery-auditor",
        },
        {"id": "R2", "criterion": "prose polish", "status": "partly"},
    ])
    head = git(work, "rev-parse", "HEAD")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out1 = capsys.readouterr().out
    assert f"ship --record-delivery-check {head} --by" in out1

    assert ship.main(["--repo", str(work), "--record-delivery-check", head, "--by", "delivery-auditor"]) == 0
    assert "recorded delivery check" in capsys.readouterr().out
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0


@pytest.mark.req("ship/repositories-without-criteria-list-json-or-without-built-rows-skip-receipt-enforcement")
def test_repositories_without_criteria_or_without_built_rows_skip_receipt(repo, capsys):
    work, _, _ = repo
    _write_criteria(work, [
        {"id": "R1", "criterion": "still wip", "status": "not built"},
        {"id": "R2", "criterion": "partial wip", "status": "partly"},
        {"id": "R3", "criterion": "cut ask", "cut": {"quote": "drop it", "date": "2026-12-06"}},
    ])
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "ship: criteria 0 built, 1 partly, 1 not built, 1 cut" in out


@pytest.mark.req("ship/accepted-status-rows-require-the-same-delivery-evidence-and-receipt-as-built-rows")
def test_ship_refuses_accepted_rows_missing_evidence_or_receipt(repo, capsys):
    work, _, _ = repo
    _write_criteria(work, [
        {"id": "R1", "criterion": "uniform cards", "status": "accepted", "surface_link": "", "judged_by": "self"},
    ])
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out_missing = capsys.readouterr().out
    assert "ship: criteria 1 built, 0 partly, 0 not built" in out_missing
    assert "R1" in out_missing and "surface_link" in out_missing and "judged_by" in out_missing

    _write_criteria(work, [
        {
            "id": "R1",
            "criterion": "uniform cards",
            "status": "accepted",
            "surface_link": "https://example.com/report",
            "judged_by": "person",
        },
    ])
    head = git(work, "rev-parse", "HEAD")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out_receipt = capsys.readouterr().out
    assert f"ship --record-delivery-check {head} --by" in out_receipt

    assert ship.main(["--repo", str(work), "--record-delivery-check", head, "--by", "person"]) == 0
    assert "recorded delivery check" in capsys.readouterr().out
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0


def _concurrent_advance_check(
    tmp_path: Path,
    remote: Path,
    *,
    advances: int,
    filename: str = "concurrent_{n}.txt",
    require_on_retry: str | None = None,
) -> tuple[str, Path, Path]:
    """Return `(check_cmd, count_file, pushed_shas_file)` advancing bare `remote` `main` during check runs."""
    count = tmp_path / "post-check-runs"
    shas = tmp_path / "post-check-shas"
    script = tmp_path / "advance_during_check.py"
    script.write_text(
        "import pathlib, subprocess, sys\n"
        f"count = pathlib.Path({str(count)!r})\n"
        f"shas = pathlib.Path({str(shas)!r})\n"
        f"remote = pathlib.Path({str(remote)!r})\n"
        f"scratch = pathlib.Path({str(tmp_path)!r})\n"
        f"advances = {advances}\n"
        f"filename = {filename!r}\n"
        f"require_on_retry = {require_on_retry!r}\n"
        "n = len(count.read_text().splitlines()) + 1 if count.exists() else 1\n"
        "with count.open('a') as fh: fh.write(f'run-{n}\\n')\n"
        "if n > 1 and require_on_retry and not pathlib.Path(require_on_retry).exists():\n"
        "    sys.stderr.write(f'missing {require_on_retry} on retry check\\n')\n"
        "    sys.exit(1)\n"
        "if n <= advances:\n"
        "    clone = scratch / f'pusher-{n}'\n"
        "    subprocess.run(['git', 'clone', '-q', str(remote), str(clone)], check=True)\n"
        "    subprocess.run(['git', '-C', str(clone), 'config', 'user.email', 'other@example.com'], check=True)\n"
        "    subprocess.run(['git', '-C', str(clone), 'config', 'user.name', 'other'], check=True)\n"
        "    target = clone / filename.format(n=n)\n"
        "    target.write_text(f'concurrent-{n}\\n')\n"
        "    subprocess.run(['git', '-C', str(clone), 'add', '-A'], check=True)\n"
        "    subprocess.run(['git', '-C', str(clone), 'commit', '-q', '-m', f'concurrent main {n}'], check=True)\n"
        "    sha = subprocess.run(['git', '-C', str(clone), 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()\n"
        "    subprocess.run(['git', '-C', str(clone), 'push', '-q', 'origin', 'main'], check=True)\n"
        "    with shas.open('a') as fh: fh.write(sha + '\\n')\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {script}", count, shas


@pytest.mark.req("ship/remote-default-unchanged-during-check-merges-after-one-check")
def test_remote_default_unchanged_during_check_merges_after_one_check(repo, tmp_path):
    work, remote, gh_log = repo
    head = git(work, "rev-parse", "HEAD")
    check, count, _ = _concurrent_advance_check(tmp_path, remote, advances=0)
    assert ship.main(["--repo", str(work), "--check", check]) == 0
    assert runs(count) == 1
    assert on_remote(remote, "feature")
    assert f"--match-head-commit {head}" in gh_log.read_text()
    logged = "".join(p.read_text() for p in Path(os.environ["SHIP_LOG_DIR"]).glob("*.log"))
    assert "post-check freshness: origin/main unchanged" in logged


@pytest.mark.req("ship/remote-default-advancing-during-check-triggers-one-rebase-and-recheck-before-merge")
def test_remote_default_advancing_during_check_rebases_and_rechecks_before_merge(repo, tmp_path, monkeypatch, capsys):
    work, remote, gh_log = unread_public(repo, monkeypatch)
    assert read_at_head(work) == 0
    before = git(work, "rev-parse", "HEAD")
    check, count, shas = _concurrent_advance_check(
        tmp_path, remote, advances=1, filename="concurrent_{n}.txt", require_on_retry="concurrent_1.txt"
    )
    assert ship.main(["--repo", str(work), "--check", check, "--keep-lane"]) == 0
    after = git(work, "rev-parse", "HEAD")
    pushed_sha = shas.read_text().splitlines()[0]
    assert runs(count) == 2
    assert after != before
    assert git(work, "merge-base", "--is-ancestor", pushed_sha, "HEAD") == ""
    assert (work / "concurrent_1.txt").exists()
    assert f"--match-head-commit {after}" in gh_log.read_text()
    assert "moved during check" in capsys.readouterr().out


@pytest.mark.req("ship/conflicting-default-branch-advance-during-check-aborts-rebase-and-refuses-merge")
def test_conflicting_default_branch_advance_during_check_aborts_and_refuses(repo, tmp_path, capsys):
    work, remote, gh_log = repo
    before = git(work, "rev-parse", "HEAD")
    check, count, _ = _concurrent_advance_check(tmp_path, remote, advances=1, filename="a.txt")
    assert ship.main(["--repo", str(work), "--check", check]) == 1
    out = capsys.readouterr().out
    assert runs(count) == 1
    assert "a.txt" in out
    assert git(work, "rev-parse", "HEAD") == before
    assert git(work, "status", "--porcelain") == ""
    assert not (work / ".git" / "rebase-merge").exists() and not (work / ".git" / "rebase-apply").exists()
    assert not on_remote(remote, "feature")
    assert "pr merge" not in (gh_log.read_text() if gh_log.exists() else "")


@pytest.mark.req("ship/remote-default-advancing-again-after-the-retry-refuses-merge-with-nothing-pushed")
def test_remote_default_advancing_again_after_retry_refuses_with_nothing_pushed(repo, tmp_path, capsys):
    work, remote, gh_log = repo
    check, count, shas = _concurrent_advance_check(tmp_path, remote, advances=2, filename="concurrent_{n}.txt")
    assert ship.main(["--repo", str(work), "--check", check]) == 1
    out = capsys.readouterr().out
    pushed = shas.read_text().splitlines()
    assert len(pushed) == 2
    assert runs(count) == 2
    assert pushed[1][:12] in out and "re-run ship" in out
    assert not on_remote(remote, "feature")
    assert "pr merge" not in (gh_log.read_text() if gh_log.exists() else "")


@pytest.mark.req("ship/pushed-branch-whose-default-branch-advances-during-check-refuses-merge-with-nothing-pushed")
def test_pushed_branch_whose_default_advances_during_check_refuses_stale_merge(repo, tmp_path, capsys):
    work, remote, gh_log = repo
    git(work, "push", "-q", "origin", "feature")
    before = git(work, "rev-parse", "HEAD")
    check, count, shas = _concurrent_advance_check(tmp_path, remote, advances=1, filename="concurrent_{n}.txt")
    assert ship.main(["--repo", str(work), "--check", check]) == 1
    out = capsys.readouterr().out
    pushed_sha = shas.read_text().splitlines()[0]
    assert runs(count) == 1
    assert git(work, "rev-parse", "HEAD") == before
    assert git(remote, "rev-parse", "refs/heads/feature") == before
    assert pushed_sha[:12] in out and "on the remote" in out
    assert "pr merge" not in (gh_log.read_text() if gh_log.exists() else "")


def test_post_check_freshness_preserves_offline_fetch_and_fails_closed_when_origin_drops(repo, tmp_path, capsys):
    """Offline initial fetch preserves existing merge path; origin dropping only after check refuses closed."""
    work, remote, gh_log = repo
    # 1. Origin unreachable from the start -> initial fetch fails, post-check skips probe, push fails as before.
    git(work, "remote", "set-url", "origin", str(tmp_path / "missing-remote.git"))
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "not rebased: the fetch failed" in out
    assert "post-check freshness skipped" in out
    assert "push failed" in out

    # 2. Origin reachable at fetch time, then breaks during check -> post-check probe refuses before push.
    git(work, "remote", "set-url", "origin", str(remote))
    drop = tmp_path / "drop_remote.py"
    drop.write_text(f"import shutil; shutil.rmtree({str(remote)!r})\n", encoding="utf-8")
    assert ship.main(["--repo", str(work), "--check", f"{sys.executable} {drop}"]) == 1
    out2 = capsys.readouterr().out
    assert "git ls-remote" in out2 and "nothing was pushed" in out2
    assert "push:" not in out2
    assert "pr merge" not in (gh_log.read_text() if gh_log.exists() else "")


# The deletion guards at the merge point (2026-12-08 backtest: they ran only as commit hooks).
CONTRACT = "tests/test_user_contract.py"


def contract_on_main(work: Path, remote: Path) -> None:
    """Put a two-test contract file on main at origin and rebase the feature branch onto it."""
    git(work, "checkout", "-q", "main")
    (work / "tests").mkdir(exist_ok=True)
    (work / CONTRACT).write_text("def test_nav():\n    assert True\n\n\ndef test_header():\n    assert True\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "contract")
    git(work, "push", "-q", "origin", "main")
    git(work, "checkout", "-q", "feature")
    git(work, "rebase", "-q", "main")


@pytest.mark.req("ship/deleting-a-contract-test-is-refused-at-merge")
def test_deleting_a_contract_test_is_refused_at_merge(repo, tmp_path, capsys):
    work, remote, _ = repo
    contract_on_main(work, remote)
    (work / CONTRACT).write_text("def test_nav():\n    assert True\n")
    git(work, "commit", "-q", "-am", "drop a contract test")
    refused_before_the_check(work, remote, tmp_path)
    out = capsys.readouterr().out
    assert "contract-lock refused this merge" in out and "test_header" in out


@pytest.mark.req("ship/an-approved-contract-change-merges")
def test_an_approved_contract_change_merges(repo):
    work, remote, _ = repo
    contract_on_main(work, remote)
    (work / CONTRACT).write_text('# CONTRACT-CUT: "drop the header test" (2026-12-08)\ndef test_nav():\n    assert True\n')
    git(work, "commit", "-q", "-am", "approved cut")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert on_remote(remote, "feature")


@pytest.mark.req("ship/a-repository-without-guarded-files-merges-silently")
def test_a_repository_without_guarded_files_merges_silently(repo, capsys):
    work, remote, _ = repo
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "deletion guards passed" in out and "refused" not in out


@pytest.mark.req("ship/no-merge-base-refuses")
def test_no_merge_base_refuses(repo, tmp_path, monkeypatch, capsys):
    work, remote, _ = repo
    monkeypatch.setattr(ship.deletion_guards, "merge_base", lambda _repo: "")
    refused_before_the_check(work, remote, tmp_path)
    assert "deletion guards could not run" in capsys.readouterr().out


# Which check ship runs: the repository's own, from the default branch (rollout step (a), aes-direction.md).
def committed_check(work: Path, command: str | None, override: str | None = None) -> None:
    """Put `ship.check` (and `ship.check_override`) into lockstep.yaml on the remote default branch."""
    lines = ["ship:"] + ([f"  check: {json.dumps(command)}"] if command else []) + ([f"  check_override: {override}"] if override else [])
    advance_main(work, "lockstep.yaml", "\n".join(lines) + "\n")


def check_records(tmp_path: Path) -> list[dict]:
    files = sorted((tmp_path / "logs" / "planning-verdicts").glob("*.jsonl"))
    rows = [json.loads(line) for f in files for line in f.read_text().splitlines()]
    return [r for r in rows if r["gate"] == "check-choice"]


@pytest.mark.req("ship/the-committed-setting-is-used")
def test_the_committed_check_is_used_when_no_flag_is_given(repo, tmp_path, capsys):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    committed_check(work, f"touch {marker}")
    assert ship.main(["--repo", str(work)]) == 0
    assert marker.exists() and on_remote(remote, "feature")
    assert "committed" in capsys.readouterr().out


@pytest.mark.req("ship/without-a-setting-the-makefile-check-is-used")
def test_without_a_setting_the_makefile_check_target_is_used(repo, tmp_path):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    (work / "Makefile").write_text(f"check:\n\ttouch {marker}\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "makefile")
    assert ship.main(["--repo", str(work)]) == 0
    assert marker.exists()
    assert check_records(tmp_path)[0]["check_source"] == "makefile"


@pytest.mark.req("ship/with-neither-ship-refuses")
def test_with_no_setting_and_no_makefile_check_ship_refuses_and_says_how_to_add_one(repo, capsys):
    work, remote, _ = repo
    assert ship.main(["--repo", str(work)]) == 1
    assert not on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "ship:" in out and "check:" in out and "lockstep.yaml" in out


@pytest.mark.req("ship/a-branch-cannot-choose-its-own-check")
def test_a_setting_only_on_the_branch_is_ignored(repo, tmp_path):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    (work / "lockstep.yaml").write_text(f"ship:\n  check: {json.dumps(f'touch {marker}')}\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "branch sets its own check")
    assert ship.main(["--repo", str(work)]) == 1
    assert not marker.exists() and not on_remote(remote, "feature")


@pytest.mark.req("ship/the-committed-setting-is-used")
def test_a_malformed_check_setting_refuses_naming_it(repo, capsys):
    work, remote, _ = repo
    advance_main(work, "lockstep.yaml", "ship:\n  check: [make, check]\n")
    assert ship.main(["--repo", str(work)]) == 1
    assert "ship.check" in capsys.readouterr().out and not on_remote(remote, "feature")


@pytest.mark.req("ship/the-committed-setting-is-used")
def test_the_doc_only_fast_lane_applies_to_the_committed_check(repo, tmp_path, capsys):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    committed_check(work, f"touch {marker}")
    git(work, "reset", "-q", "--hard", "main")
    (work / "notes.md").write_text("doc\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "doc only")
    assert ship.main(["--repo", str(work)]) == 0
    assert marker.exists() and "fast lane" in capsys.readouterr().out


@pytest.mark.req("ship/off-mode-runs-the-flag-silently")
def test_a_differing_flag_in_off_mode_runs_silently(repo, tmp_path, capsys):
    work, remote, _ = repo
    marker = tmp_path / "flag-ran"
    committed_check(work, "true", "off")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 0
    assert marker.exists() and "warning" not in capsys.readouterr().out


@pytest.mark.req("ship/warn-mode-warns-and-runs-the-flag")
def test_a_differing_flag_in_warn_mode_warns_and_runs(repo, tmp_path, capsys):
    work, remote, _ = repo
    marker = tmp_path / "flag-ran"
    committed_check(work, "true", "warn")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 0
    out = capsys.readouterr().out
    assert marker.exists() and out.count("ship: warning: --check") == 1


@pytest.mark.req("ship/block-mode-refuses-a-differing-flag")
def test_a_differing_flag_in_block_mode_is_refused_and_does_not_run(repo, tmp_path, capsys):
    work, remote, _ = repo
    marker = tmp_path / "flag-ran"
    committed_check(work, "true", "block")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists() and not on_remote(remote, "feature")
    assert "ship.check_override" in capsys.readouterr().out
    assert check_records(tmp_path)[0]["outcome"] == "refuse"


@pytest.mark.req("ship/block-mode-refuses-a-differing-flag")
def test_a_flag_equal_to_the_committed_check_is_not_an_override_even_in_block_mode(repo, tmp_path):
    work, remote, _ = repo
    committed_check(work, "true", "block")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert check_records(tmp_path)[0]["flag_overrode_check"] is False


@pytest.mark.req("ship/warn-mode-runs-a-flag-where-the-repository-has-no-check")
def test_a_flag_where_the_repository_has_no_check_is_not_an_override(repo, tmp_path):
    work, remote, _ = repo
    committed_check(work, None, "warn")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    [rec] = check_records(tmp_path)
    assert rec["check_source"] == "flag" and rec["committed_check"] is None and rec["flag_overrode_check"] is False


@pytest.mark.req("ship/block-mode-refuses-a-differing-flag")
def test_a_branch_cannot_turn_its_own_override_mode_off(repo, tmp_path):
    work, remote, _ = repo
    committed_check(work, "true", "block")
    (work / "lockstep.yaml").write_text('ship:\n  check: "true"\n  check_override: off\n')
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "branch loosens block")
    assert ship.main(["--repo", str(work), "--check", "touch nothing-here"]) == 1


@pytest.mark.req("ship/the-record-names-the-check-and-its-source")
def test_the_run_records_the_check_its_source_and_whether_a_flag_overrode_it(repo, tmp_path):
    work, remote, _ = repo
    committed_check(work, "true", "warn")
    assert ship.main(["--repo", str(work), "--check", "echo other"]) == 0
    [rec] = check_records(tmp_path)
    assert (rec["check"], rec["check_source"], rec["committed_check"], rec["flag_overrode_check"]) == ("echo other", "flag", "true", True)
    assert (rec["mode"], rec["outcome"]) == ("warn", "warn") and rec["repo"] and rec["head"]


@pytest.mark.req("ship/the-record-names-the-check-and-its-source")
def test_a_committed_check_run_records_source_committed(repo, tmp_path):
    work, remote, _ = repo
    committed_check(work, "true")
    assert ship.main(["--repo", str(work)]) == 0
    [rec] = check_records(tmp_path)
    assert (rec["check"], rec["check_source"], rec["flag_overrode_check"], rec["outcome"]) == ("true", "committed", False, "pass")


# ship regenerates stale generated pages before the check (issue #1258).
def regen_setting(work: Path, value: str | None) -> None:
    """Commit lockstep.yaml to the remote default branch, with ship.regenerate when a value is given."""
    advance_main(work, "lockstep.yaml", "ship:\n  check: \"true\"\n" + (f"  regenerate: {value}\n" if value else ""))


@pytest.mark.req("ship/a-stale-generated-page-is-regenerated-and-committed")
def test_a_stale_generated_page_is_regenerated_and_committed_before_the_check(repo, monkeypatch, capsys):
    work, remote, _ = repo
    regen_setting(work, None)
    monkeypatch.setattr(ship, "REGENERATE", "mkdir -p generated && printf 'fresh\\n' > generated/files.md")
    assert ship.main(["--repo", str(work), "--check", "test -f generated/files.md"]) == 0
    assert git(work, "show", "HEAD:generated/files.md") == "fresh"
    assert git(work, "status", "--porcelain") == "" and on_remote(remote, "feature")
    regen = git(work, "log", "-1", "--format=%h", "--grep=Regenerate stale generated pages")
    assert f"regenerated generated/files.md and committed it as {regen}" in capsys.readouterr().out


@pytest.mark.req("ship/the-setting-off-leaves-stale-pages-to-the-check")
@pytest.mark.parametrize("value", ["off", "false"])
def test_regenerate_off_leaves_stale_pages_to_the_check(repo, monkeypatch, tmp_path, value):
    work, remote, _ = repo
    regen_setting(work, value)
    marker = tmp_path / "regen-ran"
    monkeypatch.setattr(ship, "REGENERATE", f"touch {marker}")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert not marker.exists()


@pytest.mark.req("ship/a-failing-regenerate-command-refuses")
def test_a_failing_regenerate_command_refuses_with_its_output(repo, monkeypatch, capsys):
    work, remote, _ = repo
    regen_setting(work, "on")
    monkeypatch.setattr(ship, "REGENERATE", "echo generator-broke >&2; exit 3")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "exit 3" in out and "generator-broke" in out and not on_remote(remote, "feature")


@pytest.mark.req("ship/a-non-generated-failure-still-stops-the-merge")
def test_a_non_generated_failure_still_stops_the_merge(repo, monkeypatch):
    work, remote, _ = repo
    regen_setting(work, None)
    monkeypatch.setattr(ship, "REGENERATE", "true")
    assert ship.main(["--repo", str(work), "--check", "exit 1"]) == 1
    assert not on_remote(remote, "feature")


@pytest.mark.req("ship/a-malformed-setting-refuses")
def test_a_malformed_regenerate_setting_refuses_naming_it(repo, monkeypatch, capsys):
    work, remote, _ = repo
    regen_setting(work, "maybe")
    monkeypatch.setattr(ship, "REGENERATE", "true")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "ship.regenerate" in capsys.readouterr().out and not on_remote(remote, "feature")


@pytest.mark.req("ship/a-stale-generated-page-is-regenerated-and-committed")
def test_a_repository_without_lockstep_yaml_on_the_default_branch_is_untouched(repo, monkeypatch, tmp_path):
    work, remote, _ = repo
    marker = tmp_path / "regen-ran"
    monkeypatch.setattr(ship, "REGENERATE", f"touch {marker}")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert not marker.exists()



# Step 0(d): `block` by default, a flag with no repository check refused, the bootstrap path (aes-direction.md, open question 6).
@pytest.fixture
def real_override_default(monkeypatch):
    """Undo conftest's `warn` so the shipped default applies."""
    import lockstep.ship_check_choice as choice
    monkeypatch.setattr(choice, "DEFAULT_OVERRIDE", "block")


def branch_sets_check(work: Path, command: str) -> None:
    (work / "lockstep.yaml").write_text(f"ship:\n  check: {json.dumps(command)}\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "branch adds ship.check")


@pytest.mark.req("ship/a-flag-where-the-repository-has-no-check-is-refused")
def test_a_flag_where_the_repository_has_no_check_is_refused_by_default(repo, tmp_path, capsys, real_override_default):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists() and not on_remote(remote, "feature")
    out = capsys.readouterr().out
    assert "in this change" in out and "ship.check" in out
    assert check_records(tmp_path)[0]["outcome"] == "refuse"


@pytest.mark.req("ship/a-branch-that-adds-its-own-check-ships-with-it")
def test_a_branch_that_adds_its_own_check_ships_with_that_command(repo, tmp_path, real_override_default):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    branch_sets_check(work, f"touch {marker}")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 0
    assert marker.exists() and on_remote(remote, "feature")
    [rec] = check_records(tmp_path)
    assert (rec["check_source"], rec["outcome"], rec["committed_check"]) == ("branch", "pass", None)


@pytest.mark.req("ship/a-flag-that-differs-from-the-added-check-is-refused")
def test_a_flag_that_differs_from_the_check_the_branch_adds_is_refused(repo, tmp_path, real_override_default):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    branch_sets_check(work, "true")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists() and not on_remote(remote, "feature")


@pytest.mark.req("ship/a-branch-that-adds-a-makefile-check-ships-with-make-check")
def test_a_branch_that_adds_a_makefile_check_ships_with_make_check(repo, tmp_path, real_override_default):
    work, remote, _ = repo
    marker = tmp_path / "ran"
    (work / "Makefile").write_text(f"check:\n\ttouch {marker}\n")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "branch adds a check target")
    assert ship.main(["--repo", str(work), "--check", "make check"]) == 0
    assert marker.exists() and on_remote(remote, "feature")


@pytest.mark.req("ship/without-a-setting-a-differing-flag-is-refused")
def test_a_differing_flag_is_refused_when_no_mode_is_set(repo, tmp_path, real_override_default):
    work, remote, _ = repo
    marker = tmp_path / "flag-ran"
    committed_check(work, "true")
    assert ship.main(["--repo", str(work), "--check", f"touch {marker}"]) == 1
    assert not marker.exists() and not on_remote(remote, "feature")


@pytest.mark.req("ship/the-replay-lists-runs-the-new-default-would-refuse")
def test_the_replay_lists_the_runs_block_would_refuse(tmp_path):
    rows = [
        {"repo": "o/typed", "branch": "b1", "time": "t1", "gate": "check-choice", "check": "echo hi", "check_source": "flag",
         "committed_check": None, "flag_overrode_check": False, "mode": "warn", "outcome": "pass"},
        {"repo": "o/own", "branch": "b2", "time": "t2", "gate": "check-choice", "check": "make check", "check_source": "makefile",
         "committed_check": "make check", "flag_overrode_check": False, "mode": "warn", "outcome": "pass"},
        {"repo": "o/differs", "branch": "b3", "time": "t3", "gate": "check-choice", "check": "true", "check_source": "flag",
         "committed_check": "make check", "flag_overrode_check": True, "mode": "warn", "outcome": "warn"},
        {"repo": "o/other", "gate": "privacy", "outcome": "pass"},
    ]
    (tmp_path / "2026-12-10.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    script = Path(__file__).resolve().parents[1] / "scripts" / "replay_check_choice.py"
    done = subprocess.run([sys.executable, str(script), "--mode", "block", str(tmp_path)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    refused = [line for line in done.stdout.splitlines() if line.startswith("REFUSE")]
    assert len(refused) == 2 and "o/typed" in refused[0] and "o/differs" in refused[1]
    assert "3 runs" in done.stdout and "2 would be refused" in done.stdout


# Commit status `ship` on the checked head (aes-direction.md, open question 1).
def gh_calls(gh_log: Path) -> list[str]:
    return gh_log.read_text().splitlines()


@pytest.mark.req("ship/the-status-is-posted-between-push-and-merge")
def test_a_ship_status_is_posted_on_the_checked_head_before_the_merge(repo):
    work, remote, gh_log = repo
    head = git(work, "rev-parse", "HEAD")
    tree = git(work, "rev-parse", "HEAD^{tree}")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    calls = gh_calls(gh_log)
    [status] = [i for i, c in enumerate(calls) if "/statuses/" in c]
    assert f"/statuses/{head}" in calls[status] and "context=ship" in calls[status] and "state=success" in calls[status]
    assert tree[:12] in calls[status] and "true" in calls[status]
    assert status < next(i for i, c in enumerate(calls) if c.startswith("pr merge"))
    assert status > next(i for i, c in enumerate(calls) if c.startswith("pr list"))  # after the push


@pytest.mark.req("ship/a-failed-post-does-not-stop-the-merge")
def test_a_refused_status_post_is_logged_and_the_merge_proceeds(repo, monkeypatch, capsys):
    work, remote, gh_log = repo
    monkeypatch.setenv("FAKE_GH_STATUS_FAIL", "1")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert "status" in capsys.readouterr().out and any(c.startswith("pr merge") for c in gh_calls(gh_log))


@pytest.mark.req("ship/the-setting-false-posts-nothing")
def test_post_status_false_posts_nothing(repo):
    work, remote, gh_log = repo
    advance_main(work, "lockstep.yaml", "ship:\n  check_override: warn\n  post_status: false\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 0
    assert not any("/statuses/" in c for c in gh_calls(gh_log))


@pytest.mark.req("ship/the-setting-false-posts-nothing")
def test_a_malformed_post_status_refuses_naming_it(repo, capsys):
    work, remote, gh_log = repo
    advance_main(work, "lockstep.yaml", "ship:\n  post_status: maybe\n")
    assert ship.main(["--repo", str(work), "--check", "true"]) == 1
    assert "ship.post_status" in capsys.readouterr().out and not on_remote(remote, "feature")
