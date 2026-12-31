"""Tests for the worktree-cleanup add-on against a throwaway repository, a bare remote and linked worktrees.

Moved from code2-workspace tests/test_lane_sweep.py (2026-12-08); behavior that already worked there is marked existing=True.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from aes_addons.worktree_cleanup import worktree_gitlane as gitlane, worktree_removal as removal, worktree_settings as settings, worktree_sweep as cleanup

pytestmark = [
    pytest.mark.skip_ok("worktree-cleanup add-on tests require Linux /proc, systemd, and POSIX symlinks"),
    pytest.mark.skipif(sys.platform == "win32", reason="worktree-cleanup add-on tests require Linux /proc and systemd"),
]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "config", "user.email", "t@example.com")
    git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n")
    (work / ".gitignore").write_text("build/\n")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "base")
    git(work, "remote", "add", "origin", str(remote))
    git(work, "push", "-q", "-u", "origin", "main")
    monkeypatch.setenv("LANE_SWEEP_LOG_DIR", str(tmp_path / "logs"))
    # No test reads the machine's own systemd units: a real timer naming a folder in the temp dir would change the result.
    monkeypatch.setenv("LANE_SWEEP_UNITS_DIR", str(tmp_path / "no-units"))
    # No test reads the person's own settings (gh wrappers, canonical lock).
    monkeypatch.setenv("PROJECT_GRAPH", str(tmp_path / "no-config" / "PROJECT_GRAPH.json"))
    # Nor the person's AES settings file: with no machine config the add-on runs on its defaults.
    monkeypatch.setenv("AES_CONFIG", str(tmp_path / "no-aes-config.yaml"))
    for name in ("PROJECT_GRAPH_OWNER", "LANE_SWEEP_ARCHIVE_AFTER_HOURS", "LANE_SWEEP_GH", "LANE_SWEEP_REBUILDABLE"):
        monkeypatch.delenv(name, raising=False)
    return work


def aes_settings(tmp_path: Path, monkeypatch, *lines: str) -> Path:
    """Point the AES machine config at a settings file whose addons.worktree-cleanup holds lines; return it."""
    path = tmp_path / "aes.yaml"
    path.write_text("addons:\n  worktree-cleanup:\n" + "".join(f"    {line}\n" for line in lines))
    machine = tmp_path / "aes-machine.yaml"
    machine.write_text(f"settings: {path}\n")
    monkeypatch.setenv("AES_CONFIG", str(machine))
    return path


def lane(work: Path, name: str, change: str | None = "b\n") -> Path:
    """Add a worktree on a new branch, optionally committing a change to a.txt."""
    path = work.parent / name
    git(work, "worktree", "add", "-q", "-b", name, str(path))
    if change is not None:
        (path / "a.txt").write_text(change)
        git(path, "commit", "-q", "-am", f"{name} change")
    return path


def age(path: Path, minutes: float = 120) -> None:
    """Make the worktree look idle for the given minutes."""
    gitdir = Path(git(path, "rev-parse", "--absolute-git-dir"))
    old = time.time() - minutes * 60
    for name in ("HEAD", "index", "logs/HEAD"):
        if (gitdir / name).exists():
            os.utime(gitdir / name, (old, old))


def land_on_main(work: Path, branch: str) -> None:
    """Merge the branch into main and push, as a merged pull request would."""
    git(work, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
    git(work, "push", "-q", "origin", "main")


def sweep(work: Path, *extra: str) -> int:
    return cleanup.main(["--repo", str(work), *extra])


def branch_exists(work: Path, name: str) -> bool:
    return bool(git(work, "branch", "--list", name))


@pytest.mark.req("worktree-sweep/a-clean-lane-whose-commits-are-on-main-is-removed", existing=True)
def test_a_clean_lane_whose_commits_are_on_main_is_removed(repo):
    wt = lane(repo, "done")
    (wt / "build").mkdir()
    (wt / "build" / "out.bin").write_text("ignored output\n")
    land_on_main(repo, "done")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    assert not branch_exists(repo, "done")


@pytest.mark.req("worktree-sweep/a-squash-merged-lane-is-removed", existing=True)
@pytest.mark.req("worktree-sweep/a-shipped-lane-is-removed-right-after-merge", existing=True)
def test_a_squash_merged_lane_is_removed(repo):
    wt = lane(repo, "squashed")
    git(repo, "merge", "-q", "--squash", "squashed")
    git(repo, "commit", "-q", "-m", "squash")
    git(repo, "push", "-q", "origin", "main")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    assert not branch_exists(repo, "squashed")


@pytest.mark.req("worktree-sweep/a-lane-with-uncommitted-changes-is-kept", existing=True)
def test_a_lane_with_uncommitted_changes_is_kept(repo, capsys):
    wt = lane(repo, "dirty")
    land_on_main(repo, "dirty")
    (wt / "a.txt").write_text("edit in progress\n")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "dirty")
    assert "uncommitted changes" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-with-submodules-is-kept-not-failed", existing=True)
def test_a_lane_with_submodules_is_kept_not_failed(repo, capsys):
    # 2026-11-11: every run failed on worktrees/sbm-planning-package; git will not move or remove a worktree
    # containing submodules without --force, which the sweep never uses.
    wt = lane(repo, "with-subs", change=None)
    (wt / ".gitmodules").write_text('[submodule "vendor"]\n\tpath = vendor\n\turl = ../vendor.git\n')
    git(wt, "add", ".gitmodules")
    git(wt, "commit", "-q", "-m", "add submodule config")
    land_on_main(repo, "with-subs")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "with-subs")
    assert "submodules" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-locked-worktree-is-kept", existing=True)
def test_a_locked_worktree_is_kept(repo, capsys):
    # 2026-11-05 to 2026-11-13: the sweep removed process_tracing's pinned llm_client checkout six times
    # (~/code2/.lane-sweep-logs/2026-11-13.log:337). It is a detached worktree at a commit on the default
    # branch, used through an editable install with no process running: by every other check, a finished lane.
    pin = repo.parent / "pinned-runtime"
    git(repo, "worktree", "add", "-q", "--detach", str(pin), "origin/main")
    git(repo, "worktree", "lock", "--reason", "pinned runtime for another project; not a lane", str(pin))
    age(pin, minutes=3 * 24 * 60)
    assert sweep(repo, "--apply") == 0
    assert pin.exists()
    assert f"keep {pin} [detached]: locked: pinned runtime for another project; not a lane" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-locked-worktree-is-kept", existing=True)  # guard: the control, true before the change
def test_the_same_worktree_unlocked_is_removed(repo):
    # The control for the test above: without the lock the sweep removes it.
    pin = repo.parent / "pinned-runtime"
    git(repo, "worktree", "add", "-q", "--detach", str(pin), "origin/main")
    age(pin, minutes=3 * 24 * 60)
    assert sweep(repo, "--apply") == 0
    assert not pin.exists()


@pytest.mark.req("worktree-sweep/a-lane-with-work-not-on-main-is-kept", existing=True)
def test_a_lane_with_work_not_on_main_is_kept(repo, capsys):
    wt = lane(repo, "unmerged")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "unmerged")
    assert "work not on origin/main" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-a-process-is-working-in-is-kept", existing=True)
def test_a_lane_a_process_is_working_in_is_kept(repo, capsys):
    wt = lane(repo, "busy")
    land_on_main(repo, "busy")
    age(wt)
    proc = subprocess.Popen(["sleep", "30"], cwd=wt, start_new_session=True)  # another agent: its own session
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert wt.exists() and branch_exists(repo, "busy")
    assert f"in use by process {proc.pid}" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-a-systemd-unit-runs-from-is-kept", existing=True)
def test_a_lane_a_systemd_unit_runs_from_is_kept(repo, capsys, tmp_path, monkeypatch):
    wt = lane(repo, "timer-job")
    land_on_main(repo, "timer-job")
    age(wt)
    units = tmp_path / "units"
    units.mkdir()
    (units / "job.service").write_text(f"[Service]\nWorkingDirectory={wt}\nExecStart=/usr/bin/true\n")
    monkeypatch.setenv("LANE_SWEEP_UNITS_DIR", str(units))
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "timer-job")
    assert "the systemd unit job.service runs from it" in capsys.readouterr().out


@pytest.mark.req("worktree-usage/a-lane-a-pending-transient-timer-runs-from-is-kept", existing=True)
def test_a_lane_a_pending_transient_timer_runs_from_is_kept(repo, capsys, tmp_path, monkeypatch):
    """`systemd-run --user --on-calendar` writes its unit to $XDG_RUNTIME_DIR/systemd/transient, not ~/.config (#76)."""
    wt = lane(repo, "pass2-runtime")
    land_on_main(repo, "pass2-runtime")
    age(wt)
    runtime = tmp_path / "run-user"
    transient = runtime / "systemd" / "transient"
    transient.mkdir(parents=True)
    # The file systemd wrote for a real `systemd-run --user --on-calendar=... --working-directory=<lane> ...` (2026-11-09).
    (transient / "run-u123.service").write_text(
        "# This is a transient unit file, created programmatically via the systemd API. Do not edit.\n"
        "[Unit]\nDescription=run pass 2\n\n[Service]\n"
        f'WorkingDirectory={wt}\nEnvironment="PYTHONPATH={wt}/src"\nExecStart=\nExecStart="/usr/bin/true" "{wt}/run.sh"\n'
    )
    (transient / "run-u123.timer").write_text("[Timer]\nOnCalendar=2099-01-01 22:00:00\nRemainAfterElapse=no\n")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.delenv("LANE_SWEEP_UNITS_DIR")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.setenv("HOME", str(home))
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "pass2-runtime")
    assert "the systemd unit run-u123.service runs from it" in capsys.readouterr().out


@pytest.mark.req("worktree-usage/a-lane-named-only-in-a-unit-s-drop-in-is-kept", existing=True)
def test_a_lane_named_only_in_a_unit_drop_in_is_kept(repo, capsys, tmp_path, monkeypatch):
    wt = lane(repo, "drop-in-job")
    land_on_main(repo, "drop-in-job")
    age(wt)
    units = tmp_path / "units"
    (units / "job.service.d").mkdir(parents=True)
    (units / "job.service").write_text("[Service]\nExecStart=/usr/bin/true\n")
    (units / "job.service.d" / "10-where.conf").write_text(f"[Service]\nWorkingDirectory={wt}\n")
    monkeypatch.setenv("LANE_SWEEP_UNITS_DIR", str(units))
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "drop-in-job")
    assert "the systemd unit job.service runs from it" in capsys.readouterr().out


@pytest.mark.req("worktree-usage/a-unit-that-names-another-folder-does-not-keep-a-lane", existing=True)  # guard: the old scan did not over-keep either
def test_a_unit_that_names_another_folder_does_not_keep_a_lane(repo, tmp_path, monkeypatch):
    wt = lane(repo, "job")
    land_on_main(repo, "job")
    age(wt)
    units = tmp_path / "units"
    units.mkdir()
    # A sibling whose name starts with the lane's name, and the lane's parent folder, are not the lane.
    (units / "other.service").write_text(f"[Service]\nWorkingDirectory={wt}-2\nExecStart=/usr/bin/test {wt.parent}\n")
    monkeypatch.setenv("LANE_SWEEP_UNITS_DIR", str(units))
    assert sweep(repo, "--apply") == 0
    assert not wt.exists() and not branch_exists(repo, "job")


@pytest.mark.req("worktree-sweep/a-lane-a-process-runs-code-from-is-kept", existing=True)
def test_a_lane_a_process_runs_code_from_is_kept(repo, capsys, tmp_path):
    wt = lane(repo, "runs-from")
    land_on_main(repo, "runs-from")
    age(wt)
    tracked = next(p for p in wt.iterdir() if p.is_file())  # a file of the lane, as `<lane>/script.py` would be
    proc = subprocess.Popen(["python3", "-c", "import time; time.sleep(30)", str(tracked)],
                            cwd=tmp_path, start_new_session=True)  # started outside the lane
    try:
        time.sleep(0.3)
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert wt.exists() and branch_exists(repo, "runs-from")
    assert f"in use by process {proc.pid}" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-new-lane-with-no-commits-is-kept", existing=True)
def test_a_new_lane_with_no_commits_is_kept(repo, capsys):
    wt = lane(repo, "fresh", change=None)
    age(wt, minutes=60)  # past the 30-minute limit, inside the 24-hour one for empty branches
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "fresh")
    assert "recently active" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-removal-can-be-undone", existing=True)
def test_a_removal_can_be_undone(repo, tmp_path):
    wt = lane(repo, "undo")
    tip = git(wt, "rev-parse", "HEAD")
    land_on_main(repo, "undo")
    age(wt)
    assert sweep(repo, "--apply") == 0
    log = next((tmp_path / "logs").glob("????-??-??.log")).read_text()
    restore = f"git -C {repo.resolve()} branch undo {tip}"
    assert restore in log
    subprocess.run(restore, shell=True, check=True)
    assert git(repo, "rev-parse", "undo") == tip


@pytest.mark.req("worktree-sweep/without-apply-nothing-changes", existing=True)
def test_without_apply_nothing_changes(repo, capsys):
    wt = lane(repo, "report")
    land_on_main(repo, "report")
    age(wt)
    assert sweep(repo) == 0
    assert wt.exists() and branch_exists(repo, "report")
    out = capsys.readouterr().out
    assert "removable" in out and "removed 0" in out


@pytest.mark.req("worktree-sweep/the-command-that-launched-the-sweep-does-not-hold-the-lane", existing=True)
def test_the_command_that_launched_the_sweep_does_not_hold_the_lane(repo):
    wt = lane(repo, "piped")
    land_on_main(repo, "piped")
    age(wt)
    sibling = subprocess.Popen(["sleep", "30"], cwd=wt)  # same session, like the other end of `ship | tail`
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        sibling.kill()
        sibling.wait()
    assert not wt.exists()


FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
print(json.dumps([{"number": 12, "headRefOid": os.environ["FAKE_PR_HEAD"]}]))
"""


@pytest.mark.req("worktree-sweep/a-lane-at-a-merged-pull-request-head-is-removed", existing=True)
def test_a_lane_at_a_merged_pull_request_head_is_removed(repo, tmp_path, monkeypatch):
    wt = lane(repo, "merged-then-changed")
    tip = git(wt, "rev-parse", "HEAD")
    git(repo, "merge", "-q", "--squash", "merged-then-changed")
    git(repo, "commit", "-q", "-m", "squash")
    (repo / "a.txt").write_text("main changed it again\n")
    git(repo, "commit", "-q", "-am", "later change")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "config", "remote.origin.url", "git@github.com:o/r.git")
    git(repo, "config", f"url.{repo.parent / 'remote.git'}.insteadOf", "git@github.com:o/r.git")
    gh = tmp_path / "fake-gh"
    gh.write_text(FAKE_GH)
    gh.chmod(0o755)
    monkeypatch.setenv("LANE_SWEEP_GH", str(gh))
    monkeypatch.setenv("FAKE_PR_HEAD", "0" * 40)
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists(), "a merged pull request at another commit does not count"
    monkeypatch.setenv("FAKE_PR_HEAD", tip)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    assert not branch_exists(repo, "merged-then-changed")


def advance_origin(work: Path, text: str = "from elsewhere\n") -> str:
    """Push a new commit to origin/main from a second clone, as a merged pull request would; return it."""
    other = work.parent / f"other-{time.monotonic_ns()}"
    subprocess.run(["git", "clone", "-q", str(work.parent / "remote.git"), str(other)], check=True)
    git(other, "config", "user.email", "t@example.com")
    git(other, "config", "user.name", "t")
    (other / "c.txt").write_text(text)
    git(other, "add", "c.txt")
    git(other, "commit", "-q", "-m", "merged elsewhere")
    git(other, "push", "-q", "origin", "main")
    return git(other, "rev-parse", "HEAD")


@pytest.mark.req("worktree-removal/a-clean-idle-primary-checkout-is-fast-forwarded", existing=True)
def test_a_clean_idle_primary_checkout_is_fast_forwarded(repo, tmp_path):
    old = git(repo, "rev-parse", "HEAD")
    new = advance_origin(repo)
    assert sweep(repo, "--apply") == 0
    assert git(repo, "rev-parse", "main") == new
    assert (repo / "c.txt").exists()
    log = next((tmp_path / "logs").glob("????-??-??.log")).read_text()
    assert f"fast-forward {repo.resolve()} [main] {old} -> {new}" in log


@pytest.mark.req("worktree-removal/a-locked-primary-checkout-moves-through-canonical-lock-sync", existing=True)
def test_a_read_only_primary_checkout_is_moved_through_the_lock_tool(repo, tmp_path, monkeypatch):
    new = advance_origin(repo)
    calls = tmp_path / "calls.txt"
    tool = tmp_path / "canonical_lock.py"
    tool.write_text(
        "import subprocess, sys\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "root = sys.argv[2]\n"
        "subprocess.run(['chmod', 'u+w', root], check=True)\n"
        "r = subprocess.run(['git', '-C', root, 'pull', '-q', '--ff-only'])\n"
        "subprocess.run(['chmod', 'a-w', root], check=True)\n"
        "sys.exit(r.returncode)\n")
    monkeypatch.setenv("LANE_SWEEP_CANONICAL_LOCK", str(tool))
    os.chmod(repo, 0o555)
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        os.chmod(repo, 0o755)
    assert git(repo, "rev-parse", "main") == new
    assert calls.read_text().startswith(f"--sync {repo.resolve()}")


@pytest.mark.req("worktree-removal/a-primary-checkout-with-uncommitted-changes-is-not-moved", existing=True)
def test_a_primary_checkout_with_uncommitted_changes_is_not_moved(repo, capsys):
    old = git(repo, "rev-parse", "HEAD")
    advance_origin(repo)
    (repo / "a.txt").write_text("edit in progress\n")
    assert sweep(repo, "--apply") == 0
    assert git(repo, "rev-parse", "main") == old
    assert f"skip fast-forward {repo.resolve()} [main]: uncommitted changes" in capsys.readouterr().out


@pytest.mark.req("worktree-removal/a-primary-checkout-on-another-branch-is-not-moved", existing=True)
def test_a_primary_checkout_on_another_branch_is_not_moved(repo, capsys):
    old = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "-b", "side")
    advance_origin(repo)
    assert sweep(repo, "--apply") == 0
    assert git(repo, "rev-parse", "main") == old and git(repo, "rev-parse", "side") == old
    assert f"skip fast-forward {repo.resolve()} [side]: not on main" in capsys.readouterr().out


@pytest.mark.req("worktree-removal/a-primary-checkout-with-its-own-commits-is-not-moved", existing=True)
def test_a_primary_checkout_with_its_own_commits_is_not_moved(repo, capsys):
    advance_origin(repo)
    (repo / "a.txt").write_text("local only\n")
    git(repo, "commit", "-q", "-am", "local commit")
    local = git(repo, "rev-parse", "HEAD")
    assert sweep(repo, "--apply") == 0
    assert git(repo, "rev-parse", "main") == local
    assert f"skip fast-forward {repo.resolve()} [main]: diverged from origin/main" in capsys.readouterr().out


@pytest.mark.req("worktree-removal/a-primary-checkout-a-process-is-working-in-is-not-moved", existing=True)
def test_a_primary_checkout_a_process_is_working_in_is_not_moved(repo, capsys):
    old = git(repo, "rev-parse", "HEAD")
    advance_origin(repo)
    proc = subprocess.Popen(["sleep", "30"], cwd=repo, start_new_session=True)
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert git(repo, "rev-parse", "main") == old
    assert f"skip fast-forward {repo.resolve()} [main]: in use by process {proc.pid}" in capsys.readouterr().out


@pytest.mark.req("worktree-removal/a-process-in-a-lane-nested-in-the-checkout-does-not-hold-it", existing=True)
def test_a_process_in_a_lane_nested_in_the_checkout_does_not_hold_it(repo):
    (repo / ".gitignore").write_text("build/\n.claude/\n")
    git(repo, "commit", "-q", "-am", "ignore nested lanes")
    git(repo, "push", "-q", "origin", "main")
    nested = repo / ".claude" / "worktrees" / "inner"
    git(repo, "worktree", "add", "-q", "-b", "inner", str(nested))
    new = advance_origin(repo)
    proc = subprocess.Popen(["sleep", "30"], cwd=nested, start_new_session=True)
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert git(repo, "rev-parse", "main") == new


@pytest.mark.req("worktree-removal/without-apply-the-checkout-is-only-reported", existing=True)
def test_without_apply_the_checkout_is_only_reported(repo, capsys):
    old = git(repo, "rev-parse", "HEAD")
    new = advance_origin(repo)
    assert sweep(repo) == 0
    assert git(repo, "rev-parse", "main") == old
    assert f"fast-forwardable {repo.resolve()} [main] {old[:12]} -> {new[:12]}" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-a-process-imports-from-is-kept", existing=True)
def test_a_lane_a_process_imports_from_is_kept(repo, capsys, tmp_path):
    wt = lane(repo, "imported")
    land_on_main(repo, "imported")
    age(wt)
    src = wt / "src"  # like PYTHONPATH=<lane>/src in a greer run started from another worktree
    proc = subprocess.Popen(["python3", "-c", "import time; time.sleep(30)"], cwd=tmp_path, start_new_session=True,
                            env={**os.environ, "PYTHONPATH": f"/nowhere:{src}"})
    try:
        time.sleep(0.3)
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert wt.exists() and branch_exists(repo, "imported")
    assert f"in use by process {proc.pid}" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-an-editable-install-points-into-is-kept", existing=True)
def test_a_lane_an_editable_install_points_into_is_kept(repo, capsys, tmp_path):
    wt = lane(repo, "editable")
    land_on_main(repo, "editable")
    age(wt)
    venv = tmp_path / "venv"  # a virtual environment elsewhere with `pip install -e <lane>`
    site = venv / "lib" / "python3.99" / "site-packages"
    site.mkdir(parents=True)
    (site / "_editable.pth").write_text(f"{wt / 'src'}\n")
    (venv / "pyvenv.cfg").write_text(f"home = {Path(os.path.realpath(sys.executable)).parent}\n")
    (venv / "bin").mkdir()
    (venv / "bin" / "python").symlink_to(os.path.realpath(sys.executable))
    proc = subprocess.Popen([str(venv / "bin" / "python"), "-c", "import time; time.sleep(30)"], cwd=tmp_path,
                            start_new_session=True)
    try:
        time.sleep(0.3)
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert wt.exists() and branch_exists(repo, "editable")
    assert f"in use by process {proc.pid}" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-removal-that-fails-partway-leaves-no-half-tree-at-the-lane-s-path", existing=True)
def test_a_removal_that_fails_partway_leaves_no_half_tree_at_the_lanes_path(repo, tmp_path, monkeypatch):
    # The pre-check below would catch an unwritable folder; switch it off to stand for a failure nobody can
    # foresee (a file appearing mid-delete, an immutable file, the sweep being killed).
    monkeypatch.setattr(removal, "_unwritable_folder", lambda path: None)
    wt = lane(repo, "stuck")
    for i in range(5):
        (wt / f"f{i}.txt").write_text(f"{i}\n")
    git(wt, "add", ".")
    git(wt, "commit", "-q", "-m", "more files")
    land_on_main(repo, "stuck")
    (wt / "build").mkdir()
    (wt / "build" / "out.bin").write_text("ignored output\n")
    (wt / "build").chmod(0o555)  # its file cannot be unlinked, so deletion stops partway
    age(wt)
    aside = wt.with_name(".stuck.lane-sweep-removing")
    try:
        assert sweep(repo, "--apply") == 1
        assert not wt.exists(), "no half-deleted tree is left at the lane's own path"
        assert aside.exists() and branch_exists(repo, "stuck")
        log = next((tmp_path / "logs").glob("????-??-??.log")).read_text()
        assert "worktree-cleanup: repos 1" in log
        restore = f"git -C {repo.resolve()} worktree add {wt.resolve()} stuck"
        assert restore in log
        subprocess.run(restore, shell=True, check=True, capture_output=True)
        assert git(wt, "status", "--porcelain") == "" and (wt / "f4.txt").read_text() == "4\n"
    finally:
        if (aside / "build").exists():
            (aside / "build").chmod(0o755)


@pytest.mark.req("worktree-sweep/a-removal-that-times-out-leaves-the-lane-whole", existing=True)
def test_a_removal_that_times_out_leaves_the_lane_whole(repo, tmp_path, monkeypatch):
    wt = lane(repo, "slow")
    land_on_main(repo, "slow")
    age(wt)
    real_run = subprocess.run

    def run(cmd, *a, **kw):
        if "worktree" in cmd and "remove" in cmd:
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout") or 0)
        return real_run(cmd, *a, **kw)

    monkeypatch.setattr(subprocess, "run", run)
    assert sweep(repo, "--apply") == 1
    assert (wt / "a.txt").read_text() == "b\n" and branch_exists(repo, "slow")
    assert git(wt, "status", "--porcelain") == ""
    assert not wt.with_name(".slow.lane-sweep-removing").exists()
    log = next((tmp_path / "logs").glob("????-??-??.log")).read_text()
    assert "timed out" in log and "worktree-cleanup: repos 1, removed 0" in log


@pytest.mark.req("worktree-removal/a-primary-checkout-with-a-git-lock-is-not-moved", existing=True)
def test_a_primary_checkout_with_a_git_lock_is_not_moved(repo, capsys):
    old = git(repo, "rev-parse", "HEAD")
    advance_origin(repo)
    (repo / ".git" / "index.lock").write_text("")
    assert sweep(repo, "--apply") == 0
    assert git(repo, "rev-parse", "main") == old
    assert f"skip fast-forward {repo.resolve()} [main]: index.lock present" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/a-lane-with-a-folder-that-cannot-be-written-is-kept-whole", existing=True)
def test_a_lane_with_a_folder_that_cannot_be_written_is_kept_whole(repo, tmp_path):
    wt = lane(repo, "readonly")
    land_on_main(repo, "readonly")
    (wt / "build").mkdir()
    (wt / "build" / "out.bin").write_text("ignored output\n")
    (wt / "build").chmod(0o555)
    age(wt)
    try:
        assert sweep(repo, "--apply") == 1
        assert (wt / "a.txt").read_text() == "b\n" and (wt / ".gitignore").exists()
        assert git(wt, "status", "--porcelain") == "" and branch_exists(repo, "readonly")
        log = next((tmp_path / "logs").glob("????-??-??.log")).read_text()
        assert "cannot be written" in log and "moved back" in log
    finally:
        (wt / "build").chmod(0o755)


@pytest.mark.req("worktree-settings/the-gh-wrapper-comes-from-graph-config", existing=True)
def test_the_gh_wrapper_comes_from_graph_config(tmp_path, monkeypatch):
    """An owner listed under github_accounts gets its wrapper; any other owner gets the wrapper of `owner:`."""
    config = tmp_path / "graph-config.yaml"
    config.write_text("owner: Me\ngithub_accounts:   # account -> wrapper\n  Me: gh-me\n  Team: gh-team\n"
                      "default_home: /x\ncanonical_lock: ~/tools/lock.py\n")
    monkeypatch.setenv("PROJECT_GRAPH", str(config.with_name("PROJECT_GRAPH.json")))
    for name in ("LANE_SWEEP_GH", "PROJECT_GRAPH_OWNER", "LANE_SWEEP_CANONICAL_LOCK"):
        monkeypatch.delenv(name, raising=False)
    assert settings.gh_for("Team/repo") == "gh-team"
    assert settings.gh_for("Me/repo") == "gh-me"
    assert settings.gh_for("Upstream/repo") == "gh-me"
    assert settings.canonical_lock() == Path.home() / "tools/lock.py"
    monkeypatch.setenv("LANE_SWEEP_GH", "gh-test")
    assert settings.gh_for("Team/repo") == "gh-test"


@pytest.mark.req("worktree-settings/no-config-uses-plain-gh-and-no-canonical-lock", existing=True)
def test_no_config_uses_plain_gh_and_no_canonical_lock(tmp_path, monkeypatch):
    """Without graph-config.yaml the sweep still runs: plain gh, and checkouts move with a plain merge."""
    monkeypatch.setenv("PROJECT_GRAPH", str(tmp_path / "PROJECT_GRAPH.json"))
    for name in ("LANE_SWEEP_GH", "PROJECT_GRAPH_OWNER", "LANE_SWEEP_CANONICAL_LOCK"):
        monkeypatch.delenv(name, raising=False)
    assert settings.gh_for("Anyone/repo") == "gh"
    assert settings.canonical_lock() is None


# --- Idle unmerged lanes: archive, then remove only the worktree ---------------------------------------------
# 2026-11-19: 136 lanes under ~/code2 held about 23 GB; 47 were unmerged and untouched since 2026-11-13, and the
# sweep kept every one ("work not on origin/main") until they were archived and removed by hand.

ARCHIVE_IDLE = 73 * 60  # minutes: past the 72 h default


def day() -> str:
    return time.strftime("%Y%m%d")


def ref_at(work: Path, ref: str) -> str:
    return subprocess.run(["git", "-C", str(work), "rev-parse", "-q", "--verify", ref], capture_output=True, text=True).stdout.strip()


def day_log(tmp_path: Path) -> str:
    return next((tmp_path / "logs").glob("????-??-??.log")).read_text()


@pytest.mark.req("worktree-removal/a-clean-idle-unmerged-lane-is-archived-and-removed-with-its-branch-kept", existing=True)
def test_a_clean_idle_unmerged_lane_is_archived_and_removed_with_its_branch_kept(repo, tmp_path):
    wt = lane(repo, "abandoned")
    tip = git(wt, "rev-parse", "HEAD")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    assert branch_exists(repo, "abandoned") and git(repo, "rev-parse", "abandoned") == tip
    ref = f"refs/archive/{day()}/abandoned"
    assert ref_at(repo, ref) == tip
    bundles = list((tmp_path / "logs").glob("*.bundle"))
    assert len(bundles) == 1
    subprocess.run(["git", "-C", str(repo), "bundle", "verify", "-q", str(bundles[0])], check=True, capture_output=True)
    log = day_log(tmp_path)
    restore = f"git -C {repo.resolve()} worktree add {wt.resolve()} abandoned"
    assert f"branch=abandoned tip={tip} bundle={bundles[0]}" in log and restore in log
    subprocess.run(restore, shell=True, check=True, capture_output=True)
    assert (wt / "a.txt").read_text() == "b\n"


@pytest.mark.req("worktree-removal/a-detached-unmerged-lane-gets-an-archive-ref", existing=True)
def test_a_detached_unmerged_lane_gets_an_archive_ref(repo, tmp_path):
    wt = repo.parent / "loose"
    git(repo, "worktree", "add", "-q", "--detach", str(wt), "main")
    (wt / "a.txt").write_text("detached work\n")
    git(wt, "commit", "-q", "-am", "detached work")
    tip = git(wt, "rev-parse", "HEAD")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    ref = f"refs/archive/{day()}/loose"
    assert ref_at(repo, ref) == tip
    restore = f"git -C {repo.resolve()} worktree add {wt.resolve()} {ref}"
    assert restore in day_log(tmp_path)
    subprocess.run(restore, shell=True, check=True, capture_output=True)
    assert git(wt, "rev-parse", "HEAD") == tip


@pytest.mark.req("worktree-removal/an-unmerged-lane-whose-tip-is-on-a-remote-branch-needs-no-bundle", existing=True)
def test_an_unmerged_lane_whose_tip_is_on_a_remote_branch_needs_no_bundle(repo, tmp_path):
    wt = lane(repo, "pushed")
    git(wt, "push", "-q", "origin", "pushed")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists() and branch_exists(repo, "pushed")
    assert not list((tmp_path / "logs").glob("*.bundle"))
    assert not git(repo, "for-each-ref", "refs/archive/")
    assert "already on origin/pushed" in day_log(tmp_path)


@pytest.mark.req("worktree-removal/a-dirty-unmerged-lane-is-kept", existing=True)  # guard: dirty lanes were always kept
def test_a_dirty_unmerged_lane_is_kept(repo, tmp_path, capsys):
    wt = lane(repo, "dirty-unmerged")
    (wt / "a.txt").write_text("edit in progress\n")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and (wt / "a.txt").read_text() == "edit in progress\n"
    assert f"keep {wt} [dirty-unmerged]: uncommitted changes" in capsys.readouterr().out
    assert not git(repo, "for-each-ref", "refs/archive/")


@pytest.mark.req("worktree-removal/a-locked-unmerged-lane-is-kept", existing=True)  # guard: locked worktrees were always kept
def test_a_locked_unmerged_lane_is_kept(repo, capsys):
    wt = lane(repo, "locked-unmerged")
    git(repo, "worktree", "lock", "--reason", "pinned", str(wt))
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    assert "locked: pinned" in capsys.readouterr().out
    assert not git(repo, "for-each-ref", "refs/archive/")


@pytest.mark.req("worktree-removal/an-unmerged-lane-idle-less-than-the-limit-is-kept", existing=True)
def test_an_unmerged_lane_idle_less_than_the_limit_is_kept(repo, capsys):
    wt = lane(repo, "fresh-unmerged")
    age(wt, 71 * 60)
    assert sweep(repo, "--apply", "--merged-lane", str(wt)) == 0  # --merged-lane does not shorten this wait
    assert wt.exists()
    assert "work not on origin/main; archived and removed after 72 h idle" in capsys.readouterr().out


@pytest.mark.req("worktree-removal/without-apply-an-unmerged-lane-is-only-reported", existing=True)
def test_without_apply_an_unmerged_lane_is_only_reported(repo, tmp_path, capsys):
    wt = lane(repo, "report-unmerged")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo) == 0
    assert wt.exists()
    assert not git(repo, "for-each-ref", "refs/archive/")
    assert not list((tmp_path / "logs").glob("*.bundle"))
    out = capsys.readouterr().out
    assert f"archivable {wt} [report-unmerged]" in out and "archivable 1" in out


@pytest.mark.req("worktree-removal/a-bundle-that-fails-to-verify-keeps-the-lane", existing=True)
def test_a_bundle_that_fails_to_verify_keeps_the_lane(repo, tmp_path, monkeypatch):
    wt = lane(repo, "bad-bundle")
    age(wt, ARCHIVE_IDLE)
    real_run = subprocess.run

    def run(cmd, *a, **kw):
        if "bundle" in cmd and "verify" in cmd:
            return subprocess.CompletedProcess(cmd, 1, "", "error: not a valid bundle")
        return real_run(cmd, *a, **kw)

    monkeypatch.setattr(subprocess, "run", run)
    assert sweep(repo, "--apply") == 1
    assert wt.exists() and (wt / "a.txt").read_text() == "b\n" and branch_exists(repo, "bad-bundle")
    assert "bundle verify failed, lane kept" in day_log(tmp_path)


FAKE_GH_REPO = """#!/usr/bin/env python3
import json, os, sys
if "pr" in sys.argv:
    print("[]")
else:
    print(json.dumps({"isPrivate": os.environ.get("FAKE_PRIVATE") == "1"}))
"""


@pytest.mark.req("worktree-removal/an-archive-ref-is-pushed-only-to-a-private-repository-of-the-configured-owner", existing=True)
@pytest.mark.parametrize("owner,private,pushed", [("Me", "1", True), ("Other", "1", False), ("Me", "0", False)])
def test_an_archive_ref_is_pushed_only_to_a_private_repository_of_the_configured_owner(repo, tmp_path, monkeypatch, owner, private, pushed):
    config = tmp_path / "graph-config.yaml"
    config.write_text("owner: Me\n")
    monkeypatch.setenv("PROJECT_GRAPH", str(config.with_name("PROJECT_GRAPH.json")))
    url = f"git@github.com:{owner}/r.git"
    git(repo, "config", "remote.origin.url", url)
    git(repo, "config", f"url.{repo.parent / 'remote.git'}.insteadOf", url)
    gh = tmp_path / "fake-gh"
    gh.write_text(FAKE_GH_REPO)
    gh.chmod(0o755)
    monkeypatch.setenv("LANE_SWEEP_GH", str(gh))
    monkeypatch.setenv("FAKE_PRIVATE", private)
    wt = lane(repo, "to-archive")
    tip = git(wt, "rev-parse", "HEAD")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    on_remote = git(repo.parent / "remote.git", "for-each-ref", "--format=%(objectname)", "refs/archive/")
    assert on_remote == (tip if pushed else "")
    assert ("pushed refs/archive/" in day_log(tmp_path)) is pushed


@pytest.mark.req("worktree-sweep/the-sweep-counts-kept-lanes-per-repository", existing=True)
def test_the_sweep_counts_kept_lanes_per_repository(repo, tmp_path, capsys):
    for n in range(9):
        lane(repo, f"many-{n}")
    assert sweep(repo, "--apply") == 0
    line = f"lanes kept per repository: {repo.name} 9 (more than 8)"
    assert line in capsys.readouterr().out and line in day_log(tmp_path)


@pytest.mark.req("worktree-removal/the-archive-limit-comes-from-the-add-on-settings")
def test_the_archive_limit_comes_from_the_add_on_settings(repo, tmp_path, monkeypatch, capsys):
    assert settings.addon_settings().rescue_after_hours == 72
    aes_settings(tmp_path, monkeypatch, "rescue_after_hours: 0   # off")
    assert settings.addon_settings().rescue_after_hours == 0
    wt = lane(repo, "never-archived")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    assert f"keep {wt} [never-archived]: work not on origin/main\n" in capsys.readouterr().out


def ignore_in(work: Path, *patterns: str) -> None:
    """Ignore patterns through the shared info/exclude, so no lane's tracked content changes."""
    common = Path(git(work, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    (common / "info").mkdir(exist_ok=True)
    with (common / "info" / "exclude").open("a") as fh:
        fh.write("".join(f"{p}\n" for p in patterns))


def big(path: Path, size: int = 2 * 1024 * 1024) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


@pytest.mark.req("worktree-sweep/a-lane-holding-ignored-non-cache-files-is-kept", existing=True)
def test_a_lane_holding_ignored_non_cache_files_is_kept(repo, capsys):
    ignore_in(repo, "*.db", "data/", "var/", "results/")
    wt = lane(repo, "with-data")
    big(wt / "data" / "x.db")
    (wt / "var").mkdir()
    (wt / "var" / "state.db-wal").write_text("wal\n")
    land_on_main(repo, "with-data")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and branch_exists(repo, "with-data")
    out = capsys.readouterr().out
    assert f"keep {wt} [with-data]: holds ignored non-cache files: " in out
    assert "data/" in out and "var/" in out


@pytest.mark.req("worktree-removal/an-unmerged-lane-holding-ignored-non-cache-files-is-kept-and-not-archived", existing=True)
def test_an_unmerged_lane_holding_ignored_non_cache_files_is_kept_and_not_archived(repo, tmp_path, capsys):
    ignore_in(repo, "site/", ".claude/hook_log.jsonl")
    wt = lane(repo, "unmerged-with-site")
    big(wt / "site" / "index.html")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    assert "work not on origin/main; holds ignored non-cache files: site/" in capsys.readouterr().out
    assert not git(repo, "for-each-ref", "refs/archive/")
    assert not list((tmp_path / "logs").glob("*.bundle"))


@pytest.mark.req("worktree-sweep/ignored-non-cache-files-under-1-mib-do-not-keep-a-lane", existing=True)
def test_ignored_non_cache_files_under_1_mib_do_not_keep_a_lane(repo, tmp_path):
    ignore_in(repo, ".claude/hook_log.jsonl")
    wt = lane(repo, "small-log")
    (wt / ".claude").mkdir()
    (wt / ".claude" / "hook_log.jsonl").write_text('{"event": 1}\n')
    land_on_main(repo, "small-log")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()
    assert "under 1 MiB): .claude/" in day_log(tmp_path)


@pytest.mark.req("worktree-sweep/regenerable-caches-do-not-keep-a-lane", existing=True)
def test_regenerable_caches_do_not_keep_a_lane(repo):
    ignore_in(repo, ".venv/", "__pycache__/", "pkg/")
    wt = lane(repo, "caches-only")
    big(wt / ".venv" / "lib" / "big.so")
    big(wt / "pkg" / "__pycache__" / "mod.pyc")
    big(wt / "build" / "out.bin")
    land_on_main(repo, "caches-only")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()


@pytest.mark.req("worktree-sweep/hypothesis-typescript-build-info-and-an-ignored-uv-lock-do-not-keep-a-lane")
def test_hypothesis_tsbuildinfo_and_ignored_uv_lock_do_not_keep_a_lane(repo):
    ignore_in(repo, ".hypothesis/", "*.tsbuildinfo", "uv.lock", "out/")
    wt = lane(repo, "tool-caches")
    big(wt / ".hypothesis" / "examples" / "x")
    big(wt / "tsconfig.tsbuildinfo")
    big(wt / "web" / "tsconfig.app.tsbuildinfo")
    big(wt / "uv.lock")
    big(wt / "out" / "pkg" / "uv.lock")  # inside an ignored folder git reports as one entry
    land_on_main(repo, "tool-caches")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()


@pytest.mark.req("worktree-sweep/a-lane-holding-ignored-non-cache-files-is-kept", existing=True)
def test_an_unreadable_ignored_folder_keeps_the_lane(repo, capsys):
    ignore_in(repo, "data/")
    wt = lane(repo, "unreadable-data")
    (wt / "data" / "pg").mkdir(parents=True)
    (wt / "data" / "pg" / "base").write_text("small\n")
    land_on_main(repo, "unreadable-data")
    age(wt)
    os.chmod(wt / "data" / "pg", 0)
    try:
        assert sweep(repo, "--apply") == 0
        assert wt.exists()
        assert f"keep {wt} [unreadable-data]: holds ignored non-cache files: data/" in capsys.readouterr().out
    finally:
        os.chmod(wt / "data" / "pg", 0o755)


@pytest.mark.req("worktree-sweep/mutmut-output-and-configured-cache-folders-do-not-keep-a-lane")
def test_import_linter_cache_and_configured_rebuildable_do_not_keep_a_lane(repo, tmp_path, monkeypatch):
    ignore_in(repo, ".import_linter_cache/", "runs/", "mutants/")
    wt1 = lane(repo, "with-linter-cache")
    big(wt1 / ".import_linter_cache" / "graph.bin")
    big(wt1 / "mutants" / "src" / "mod.py")  # mutmut's output
    land_on_main(repo, "with-linter-cache")
    age(wt1)
    assert sweep(repo, "--apply") == 0
    assert not wt1.exists()

    aes_settings(tmp_path, monkeypatch, "cache_folders: [runs, scratch]   # ephemeral outputs")
    wt2 = lane(repo, "with-configured-runs", change="c\n")
    big(wt2 / "runs" / "dump.json")
    land_on_main(repo, "with-configured-runs")
    age(wt2)
    assert sweep(repo, "--apply") == 0
    assert not wt2.exists()


def declare_regenerable(work: Path, *globs: str) -> None:
    """Commit lockstep.yaml declaring globs under addons.worktree-cleanup.regenerable to main and push it."""
    (work / "lockstep.yaml").write_text("addons:\n  worktree-cleanup:\n    regenerable: [" + ", ".join(globs) + "]\n")
    git(work, "add", "lockstep.yaml")
    git(work, "commit", "-q", "-m", "declare regenerable outputs")
    git(work, "push", "-q", "origin", "main")


@pytest.mark.req("worktree-removal/a-lane-holding-only-declared-regenerable-files-is-removed")
def test_a_lane_holding_only_declared_regenerable_files_is_removed(repo):
    ignore_in(repo, "docs/links.json", "generated/wiki/results.md")
    declare_regenerable(repo, "docs/links.json", "generated/wiki/results.md")
    wt = lane(repo, "declared-only")
    big(wt / "docs" / "links.json")
    big(wt / "generated" / "wiki" / "results.md")
    land_on_main(repo, "declared-only")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert not wt.exists()


@pytest.mark.req("worktree-removal/an-undeclared-ignored-file-still-keeps-the-lane")
def test_an_undeclared_ignored_file_still_keeps_the_lane(repo, capsys):
    ignore_in(repo, "docs/links.json", "data/")
    declare_regenerable(repo, "docs/links.json", "generated/wiki/results.md")
    wt = lane(repo, "declared-and-data")
    big(wt / "docs" / "links.json")
    big(wt / "data" / "x.db")
    land_on_main(repo, "declared-and-data")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    out = capsys.readouterr().out
    assert f"keep {wt} [declared-and-data]: holds ignored non-cache files: data/" in out
    assert "docs/links.json" not in out


@pytest.mark.req("worktree-removal/a-declaration-only-on-the-lane-s-branch-does-not-count")
def test_a_declaration_only_on_the_lanes_branch_does_not_count(repo, capsys):
    ignore_in(repo, "data/")
    wt = lane(repo, "self-declared", change=None)
    (wt / "lockstep.yaml").write_text("addons:\n  worktree-cleanup:\n    regenerable: [data/*]\n")
    git(wt, "add", "lockstep.yaml")
    git(wt, "commit", "-q", "-m", "declare my own outputs")
    big(wt / "data" / "x.db")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    assert "holds ignored non-cache files: data/" in capsys.readouterr().out


@pytest.mark.req("worktree-sweep/the-sweep-counts-kept-lanes-per-repository", existing=True)
def test_stale_ignored_kept_lanes_are_surfaced_in_report(repo, tmp_path, capsys):
    ignore_in(repo, "data/")
    wt = lane(repo, "stale-held")
    big(wt / "data" / "results.db")
    age(wt, ARCHIVE_IDLE)
    assert sweep(repo, "--apply") == 0
    assert wt.exists()
    out = capsys.readouterr().out
    assert f"keep {wt} [stale-held]: work not on origin/main; holds ignored non-cache files: data/" in out
    assert "(stale: 73h idle)" in out
    assert "stale kept lanes: 1 (" in out and "stale-held (73h idle)" in out
    assert "stale kept lanes: 1 (" in day_log(tmp_path)
    assert "stale kept lanes: 1 (" in (tmp_path / "logs" / "last-report.txt").read_text()


@pytest.mark.req("worktree-gitlane/an-orphan-local-branch-whose-commits-are-on-main-is-pruned", existing=True)
def test_orphan_merged_and_squash_merged_branches_are_pruned(repo, tmp_path):
    # Create an ancestor-merged orphan branch and a squash-merged orphan branch, both without worktrees.
    wt1 = lane(repo, "orphan-merged")
    land_on_main(repo, "orphan-merged")
    git(repo, "worktree", "remove", str(wt1))

    wt2 = lane(repo, "orphan-squashed", change="squashed\n")
    git(repo, "merge", "-q", "--squash", "orphan-squashed")
    git(repo, "commit", "-q", "-m", "squash orphan")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "worktree", "remove", str(wt2))

    assert branch_exists(repo, "orphan-merged")
    assert branch_exists(repo, "orphan-squashed")
    assert sweep(repo, "--apply") == 0
    assert not branch_exists(repo, "orphan-merged")
    assert not branch_exists(repo, "orphan-squashed")
    log = day_log(tmp_path)
    assert "remove-branch" in log and "orphan-merged" in log and "orphan-squashed" in log
    assert "branches: removed 2, removable 0" in log


@pytest.mark.req("worktree-gitlane/an-orphan-local-branch-at-a-merged-pull-request-head-is-pruned", existing=True)
def test_orphan_branch_at_merged_pr_head_is_pruned(repo, tmp_path, monkeypatch):
    wt = lane(repo, "orphan-pr", change="from-pr\n")
    tip = git(wt, "rev-parse", "HEAD")
    git(repo, "worktree", "remove", str(wt))
    # Main later changes the same file so content_on() is False; merged PR head matches tip.
    (repo / "a.txt").write_text("newer-main\n")
    git(repo, "commit", "-q", "-am", "later main change")
    git(repo, "push", "-q", "origin", "main")
    monkeypatch.setattr(gitlane, "merged_pr_heads", lambda _r: {("orphan-pr", tip)})

    assert sweep(repo, "--apply") == 0
    assert not branch_exists(repo, "orphan-pr")
    assert f"git -C {repo} branch orphan-pr {tip}" in day_log(tmp_path)


@pytest.mark.req("worktree-gitlane/unmerged-keep-and-checked-out-orphan-branches-are-preserved", existing=True)
def test_unmerged_keep_and_dry_run_orphan_branches_are_preserved(repo, capsys, monkeypatch):
    monkeypatch.setattr(gitlane, "merged_pr_heads", lambda _r: set())
    git(repo, "branch", "keep/saved", "main")
    wt_unmerged = lane(repo, "orphan-unmerged", change="not-on-main\n")
    git(repo, "worktree", "remove", str(wt_unmerged))
    wt_merged = lane(repo, "orphan-dry", change="dry\n")
    land_on_main(repo, "orphan-dry")
    git(repo, "worktree", "remove", str(wt_merged))

    # Dry-run reports orphan-dry without deleting it.
    assert sweep(repo) == 0
    out = capsys.readouterr().out
    assert "removable-branch" in out and "orphan-dry" in out
    assert branch_exists(repo, "orphan-dry")
    assert branch_exists(repo, "keep/saved")
    assert branch_exists(repo, "orphan-unmerged")

    # With --apply, only orphan-dry is deleted; keep/saved and orphan-unmerged stay.
    assert sweep(repo, "--apply") == 0
    assert not branch_exists(repo, "orphan-dry")
    assert branch_exists(repo, "keep/saved")
    assert branch_exists(repo, "orphan-unmerged")



# --- Settings from the AES settings file -------------------------------------------------------------------------


@pytest.mark.req("worktree-settings/settings-come-from-the-file-the-machine-config-names")
def test_settings_come_from_the_file_the_machine_config_names(repo, tmp_path, monkeypatch, capsys):
    aes_settings(tmp_path, monkeypatch, "idle_minutes: 5", "rescue_after_hours: 10", "cache_folders: [runs]")
    found = settings.addon_settings()
    assert (found.idle_minutes, found.rescue_after_hours, found.cache_folders) == (5, 10, ("runs",))
    wt = lane(repo, "six-minutes")
    land_on_main(repo, "six-minutes")
    age(wt, 6)
    assert sweep(repo, "--idle-minutes", "7") == 0
    assert f"keep {wt} [six-minutes]: recently active" in capsys.readouterr().out
    assert sweep(repo) == 0
    assert f"removable {wt} [six-minutes]" in capsys.readouterr().out


@pytest.mark.req("worktree-settings/no-aes-configuration-gives-the-defaults")
def test_no_aes_configuration_gives_the_defaults(repo):
    assert settings.addon_settings() == settings.AddonSettings(True, 30.0, 72.0, (), None)


@pytest.mark.req("worktree-settings/the-add-on-switched-off-does-nothing")
def test_the_add_on_switched_off_does_nothing(repo, tmp_path, monkeypatch, capsys):
    aes_settings(tmp_path, monkeypatch, "on: false")
    wt = lane(repo, "finished")
    land_on_main(repo, "finished")
    age(wt)
    assert sweep(repo, "--apply") == 0
    assert wt.exists() and "switched off" in capsys.readouterr().out


@pytest.mark.req("worktree-settings/a-malformed-settings-file-stops-the-run")
def test_a_malformed_settings_file_stops_the_run(repo, tmp_path, monkeypatch, capsys):
    path = aes_settings(tmp_path, monkeypatch, "rescue_after_hours: soon")
    wt = lane(repo, "finished")
    land_on_main(repo, "finished")
    age(wt)
    assert sweep(repo, "--apply") == 2
    out = capsys.readouterr().out
    assert wt.exists() and str(path) in out and "rescue_after_hours" in out


# --- Rescue of idle uncommitted work -----------------------------------------------------------------------------

FAKE_GH_RESCUE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:2] == ["repo", "view"]:
    print(json.dumps({"isPrivate": os.environ.get("FAKE_PRIVATE", "1") == "1"}))
elif args[:2] == ["pr", "list"]:
    print("[]")
elif args[:1] == ["issue"]:
    with open(os.environ["FAKE_GH_CALLS"], "a") as fh:
        fh.write(json.dumps({"args": args, "body": sys.stdin.read() if "--body-file" in args else ""}) + "\\n")
    if os.environ.get("FAKE_GH_FAIL") == "1":
        sys.exit(1)
    print(os.environ.get("FAKE_ISSUES", "[]") if args[1] == "list" else "https://github.com/Me/ws/issues/7")
"""


@pytest.fixture
def private(repo, tmp_path, monkeypatch):
    """Make origin look like a private GitHub repository of the configured owner `Me`."""
    config = tmp_path / "graph-config.yaml"
    config.write_text("owner: Me\n")
    monkeypatch.setenv("PROJECT_GRAPH", str(config.with_name("PROJECT_GRAPH.json")))
    url = "git@github.com:Me/r.git"
    git(repo, "config", "remote.origin.url", url)
    git(repo, "config", f"url.{repo.parent / 'remote.git'}.insteadOf", url)
    gh = tmp_path / "fake-gh"
    gh.write_text(FAKE_GH_RESCUE)
    gh.chmod(0o755)
    monkeypatch.setenv("LANE_SWEEP_GH", str(gh))
    monkeypatch.setenv("FAKE_GH_CALLS", str(tmp_path / "gh-calls.jsonl"))
    return repo


def abandon(work: Path, name: str, untracked: str = "notes\n") -> Path:
    """A lane with an edit and an untracked file, idle past the rescue limit, files included."""
    wt = lane(work, name)
    (wt / "a.txt").write_text("unfinished edit\n")
    (wt / "new.txt").write_text(untracked)
    age(wt, ARCHIVE_IDLE)
    old = time.time() - ARCHIVE_IDLE * 60
    for f in ("a.txt", "new.txt"):
        os.utime(wt / f, (old, old))
    return wt


def status_lines(wt: Path) -> list[str]:
    """The lane's `git status --porcelain` lines, stripped and sorted: unstaged and staged edits look alike."""
    lines = sorted(line.strip() for line in git(wt, "status", "--porcelain", "--untracked-files=all").splitlines())
    staged = git(wt, "diff", "--cached", "--name-only")
    return lines + ([f"staged: {staged}"] if staged else [])


def remote_branch(work: Path, branch: str) -> str:
    return git(work.parent / "remote.git", "for-each-ref", "--format=%(objectname)", f"refs/heads/{branch}")


def hook(work: Path, name: str) -> None:
    path = Path(git(work, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "hooks" / name
    path.write_text("#!/bin/sh\necho refused by test hook >&2\nexit 1\n")
    path.chmod(0o755)


@pytest.mark.req("worktree-rescue/an-idle-dirty-lane-is-rescued-and-removed")
def test_an_idle_dirty_lane_is_rescued_and_removed(private, tmp_path):
    ignore_in(private, ".claude/")
    wt = abandon(private, "left")
    (wt / ".claude").mkdir()
    (wt / ".claude" / "hook_log.jsonl").write_text("{}\n")
    assert sweep(private, "--apply") == 0
    branch = f"rescue/left-{day()}"
    sha = remote_branch(private, branch)
    assert sha and sha == git(private, "rev-parse", f"refs/heads/{branch}")
    files = git(private, "show", "--name-only", "--format=", sha).split()
    assert sorted(files) == ["a.txt", "new.txt"]
    assert not wt.exists()
    log = day_log(tmp_path)
    assert f"branch={branch} commit={sha}" in log and f"worktree add {wt} {branch}" in log


@pytest.mark.req("worktree-rescue/a-refused-commit-leaves-the-lane-as-it-was")
def test_a_refused_commit_leaves_the_lane_as_it_was(private, capsys):
    wt = abandon(private, "no-commit")
    hook(private, "pre-commit")
    assert sweep(private, "--apply") == 0
    assert git(wt, "branch", "--show-current") == "no-commit"
    assert status_lines(wt) == ["?? new.txt", "M a.txt"]
    assert not git(private, "branch", "--list", "rescue/*") and not remote_branch(private, f"rescue/no-commit-{day()}")
    assert f"keep {wt} [no-commit]: rescue refused: commit: refused by test hook" in capsys.readouterr().out


@pytest.mark.req("worktree-rescue/a-refused-push-leaves-the-lane-as-it-was")
def test_a_refused_push_leaves_the_lane_as_it_was(private, capsys):
    wt = abandon(private, "no-push")
    hook(private, "pre-push")
    assert sweep(private, "--apply") == 0
    assert git(wt, "branch", "--show-current") == "no-push"
    assert status_lines(wt) == ["?? new.txt", "M a.txt"]
    assert git(wt, "rev-parse", "HEAD") == git(private, "rev-parse", "no-push")
    assert not git(private, "branch", "--list", "rescue/*") and not remote_branch(private, f"rescue/no-push-{day()}")
    assert "rescue refused: push" in capsys.readouterr().out


@pytest.mark.req("worktree-rescue/a-staged-secret-stops-the-rescue")
def test_a_staged_secret_stops_the_rescue(private, capsys):
    import random
    import string

    token = "ghp_" + "".join(random.choices(string.ascii_letters + string.digits, k=36))  # built here, never in the file
    wt = abandon(private, "leaky", untracked=f"GITHUB_TOKEN={token}\n")
    assert sweep(private, "--apply") == 0
    assert status_lines(wt) == ["?? new.txt", "M a.txt"]
    assert not git(private, "branch", "--list", "rescue/*") and not remote_branch(private, f"rescue/leaky-{day()}")
    out = capsys.readouterr().out
    assert "rescue refused: scan" in out
    assert "gitleaks is not installed" not in out


@pytest.mark.req("worktree-rescue/a-dirty-lane-of-a-public-repository-is-kept")
def test_a_dirty_lane_of_a_public_repository_is_kept(private, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_PRIVATE", "0")
    wt = abandon(private, "public")
    assert sweep(private, "--apply") == 0
    assert wt.exists() and not git(private, "branch", "--list", "rescue/*")
    assert f"keep {wt} [public]: uncommitted changes; not rescued: origin is not a private repository of the owner" in capsys.readouterr().out


@pytest.mark.req("worktree-rescue/a-lane-in-the-middle-of-a-rebase-is-kept")
def test_a_lane_in_the_middle_of_a_rebase_is_kept(private, capsys):
    wt = abandon(private, "rebasing")
    (Path(git(wt, "rev-parse", "--absolute-git-dir")) / "rebase-merge").mkdir()
    assert sweep(private, "--apply") == 0
    assert wt.exists() and not git(private, "branch", "--list", "rescue/*")
    assert "git operation in progress: rebase" in capsys.readouterr().out


@pytest.mark.req("worktree-rescue/a-lane-edited-recently-is-not-rescued")
def test_a_lane_edited_recently_is_not_rescued(private, capsys):
    wt = abandon(private, "editing")
    hour_ago = time.time() - 3600
    os.utime(wt / "a.txt", (hour_ago, hour_ago))
    assert sweep(private, "--apply") == 0
    assert wt.exists() and not git(private, "branch", "--list", "rescue/*")
    assert f"keep {wt} [editing]: uncommitted changes\n" in capsys.readouterr().out


@pytest.mark.req("worktree-rescue/a-taken-rescue-name-gets-a-suffix")
def test_a_taken_rescue_name_gets_a_suffix(private):
    taken = f"rescue/named-{day()}"
    git(private, "push", "-q", "origin", f"main:refs/heads/{taken}")
    before = remote_branch(private, taken)
    wt = abandon(private, "named")
    assert sweep(private, "--apply") == 0
    assert remote_branch(private, taken) == before
    assert remote_branch(private, f"{taken}-2") and not wt.exists()


@pytest.mark.req("worktree-rescue/without-apply-a-dirty-lane-is-only-listed-as-rescuable")
def test_without_apply_a_dirty_lane_is_only_listed_as_rescuable(private, capsys):
    wt = abandon(private, "maybe")
    assert sweep(private) == 0
    assert wt.exists() and not git(private, "branch", "--list", "rescue/*")
    assert f"rescuable {wt} [maybe]" in capsys.readouterr().out


# --- Review issue ------------------------------------------------------------------------------------------------


def gh_calls(tmp_path: Path) -> list[dict]:
    path = tmp_path / "gh-calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.mark.req("worktree-rescue/a-run-that-rescued-a-lane-comments-on-the-open-review-issue")
def test_a_run_that_rescued_a_lane_comments_on_the_open_review_issue(private, tmp_path, monkeypatch):
    aes_settings(tmp_path, monkeypatch, "review_issue_repo: Me/ws")
    monkeypatch.setenv("FAKE_ISSUES", json.dumps([{"number": 7, "title": "Review rescued worktrees"}]))
    abandon(private, "reviewed")
    assert sweep(private, "--apply") == 0
    calls = gh_calls(tmp_path)
    assert [c["args"][:2] for c in calls] == [["issue", "list"], ["issue", "comment"]]
    assert calls[1]["args"][2] == "7" and "Me/ws" in calls[1]["args"]
    body = calls[1]["body"]
    assert f"rescue/reviewed-{day()}" in body and "reviewed change" in body and "`new.txt`" in body and "worktree add" in body


@pytest.mark.req("worktree-rescue/the-first-rescue-opens-the-review-issue")
def test_the_first_rescue_opens_the_review_issue(private, tmp_path, monkeypatch):
    aes_settings(tmp_path, monkeypatch, "review_issue_repo: Me/ws")
    abandon(private, "first")
    assert sweep(private, "--apply") == 0
    create = gh_calls(tmp_path)[1]
    assert create["args"][:2] == ["issue", "create"]
    assert "Review rescued worktrees" in create["args"] and "owner:agent" in create["args"]
    assert f"rescue/first-{day()}" in create["body"]


@pytest.mark.req("worktree-rescue/a-failed-issue-call-keeps-the-rescue-and-fails-the-run")
def test_a_failed_issue_call_keeps_the_rescue_and_fails_the_run(private, tmp_path, monkeypatch):
    aes_settings(tmp_path, monkeypatch, "review_issue_repo: Me/ws")
    monkeypatch.setenv("FAKE_GH_FAIL", "1")
    wt = abandon(private, "unreported")
    assert sweep(private, "--apply") == 1
    assert remote_branch(private, f"rescue/unreported-{day()}") and not wt.exists()
    assert "review issue: listing issues in Me/ws failed" in day_log(tmp_path)


@pytest.mark.req("worktree-rescue/a-run-with-nothing-rescued-leaves-the-issue-alone")
def test_a_run_with_nothing_rescued_leaves_the_issue_alone(private, tmp_path, monkeypatch):
    aes_settings(tmp_path, monkeypatch, "review_issue_repo: Me/ws")
    wt = lane(private, "finished")
    land_on_main(private, "finished")
    age(wt)
    assert sweep(private, "--apply") == 0
    assert not wt.exists() and gh_calls(tmp_path) == []


# --- Symlinked repositories --------------------------------------------------------------------------------------


@pytest.mark.req("worktree-sweep/a-symlinked-repository-is-swept-once")
def test_a_symlinked_repository_is_swept_once(repo, tmp_path, capsys):
    root = tmp_path / "root"
    root.mkdir()
    (root / "a").symlink_to(repo)
    (root / "b").symlink_to(repo)
    wt = lane(repo, "listed-once")
    assert cleanup.main(["--root", str(root), "--no-fetch"]) == 0
    out = capsys.readouterr().out
    assert out.count(f"keep {wt} [listed-once]") == 1 and "worktree-cleanup: repos 1," in out


# --- leftovers the sweep can verify as safe (issue 1253) ---

def locked_detached(work: Path, reason: str, name: str = "pinned") -> Path:
    path = work.parent / name
    git(work, "worktree", "add", "-q", "--detach", str(path), "origin/main")
    git(work, "worktree", "lock", "--reason", reason, str(path))
    age(path, minutes=3 * 24 * 60)
    return path


@pytest.mark.req("worktree-leftovers/a-clean-launcher-locked-lane-on-a-remote-is-removed")
def test_a_clean_launcher_locked_lane_on_a_remote_is_removed(repo):
    path = locked_detached(repo, "ui-open launcher")
    assert sweep(repo, "--apply") == 0
    assert not path.exists()


@pytest.mark.req("worktree-leftovers/a-launcher-locked-lane-with-changes-or-unpushed-work-is-kept")
def test_a_launcher_locked_lane_with_changes_or_unpushed_work_is_kept(repo, capsys):
    dirty = locked_detached(repo, "ui-open launcher", "dirty")
    (dirty / "a.txt").write_text("edited\n")
    local = repo.parent / "local"
    git(repo, "worktree", "add", "-q", "--detach", str(local))
    (local / "a.txt").write_text("c\n")
    git(local, "commit", "-q", "-am", "unpushed")
    git(repo, "worktree", "lock", "--reason", "ui-open launcher", str(local))
    age(local, minutes=3 * 24 * 60)
    assert sweep(repo, "--apply") == 0
    out = capsys.readouterr().out
    assert dirty.exists() and local.exists()
    assert "launcher lock, but the lane has uncommitted changes" in out and "its commit is on no remote" in out


@pytest.mark.req("worktree-leftovers/a-lock-naming-a-missing-unit-is-stale")
def test_a_lock_naming_a_missing_unit_is_stale_and_an_existing_unit_keeps_the_lane(repo, tmp_path, monkeypatch, capsys):
    units = tmp_path / "units"
    units.mkdir()
    (units / "alive.service").write_text("[Service]\nExecStart=/bin/true\n")
    monkeypatch.setenv("LANE_SWEEP_UNITS_DIR", str(units))
    gone = locked_detached(repo, "systemd unit label-speakers runs from here", "gone")
    alive = locked_detached(repo, "systemd unit alive runs from here", "alive")
    assert sweep(repo, "--apply") == 0
    assert not gone.exists() and alive.exists()
    assert "locked: systemd unit alive runs from here" in capsys.readouterr().out


@pytest.mark.req("worktree-leftovers/each-leftover-removal-can-be-switched-off")
def test_each_leftover_removal_can_be_switched_off(repo, tmp_path, monkeypatch):
    aes_settings(tmp_path, monkeypatch, "launcher_locks: false", "stale_unit_locks: false", "generated_files: []",
                 "empty_folders: false", "standalone_clones: false", "broken_registrations: false")
    launcher = locked_detached(repo, "ui-open launcher")
    stale = locked_detached(repo, "systemd unit nobody runs from here", "stale")
    empty = repo.parent / "worktrees" / "empty" / "deeper"
    empty.mkdir(parents=True)
    os.utime(empty, (0, 0))
    assert sweep(repo, "--apply", "--no-fetch") == 0
    assert launcher.exists() and stale.exists() and empty.exists()


@pytest.mark.req("worktree-leftovers/empty-folder-trees-are-removed-with-rmdir-semantics")
def test_empty_folder_trees_are_removed_and_folders_with_files_stay(repo):
    folder = repo / "worktrees"
    empty, full = folder / "empty" / "deeper", folder / "full" / "deeper"
    empty.mkdir(parents=True)
    full.mkdir(parents=True)
    (full / "note.txt").write_text("keep\n")
    fresh = folder / "fresh"
    fresh.mkdir()
    for path in (empty.parent, empty, full, full.parent):
        os.utime(path, (0, 0))
    assert sweep(repo, "--apply", "--no-fetch") == 0
    assert not empty.parent.exists() and (full / "note.txt").exists() and fresh.exists() and folder.exists()


def clone(repo: Path, name: str) -> Path:
    path = repo / "worktrees" / name
    path.parent.mkdir(exist_ok=True)
    subprocess.run(["git", "clone", "-q", str(repo.parent / "remote.git"), str(path)], check=True)
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")
    return path


@pytest.mark.req("worktree-leftovers/a-standalone-clone-with-every-commit-on-a-remote-is-removed")
def test_a_standalone_clone_with_every_commit_on_a_remote_is_removed(repo):
    path = clone(repo, "obsidian-pr1")
    assert sweep(repo, "--apply") == 0
    assert not path.exists()


@pytest.mark.req("worktree-leftovers/a-standalone-clone-with-unpushed-commits-is-bundled-first")
def test_a_standalone_clone_with_unpushed_commits_is_bundled_first_and_a_dirty_one_is_kept(repo, tmp_path, capsys):
    ahead, dirty = clone(repo, "ahead"), clone(repo, "dirty")
    (ahead / "a.txt").write_text("only here\n")
    git(ahead, "commit", "-q", "-am", "unpushed")
    (dirty / "a.txt").write_text("edited\n")
    assert sweep(repo, "--apply") == 0
    bundles = list((tmp_path / "logs").glob("clone--ahead--*.bundle"))
    assert not ahead.exists() and len(bundles) == 1
    assert subprocess.run(["git", "bundle", "verify", "-q", str(bundles[0])], cwd=repo, check=False).returncode == 0
    assert dirty.exists() and "keep standalone clone" in capsys.readouterr().out


@pytest.mark.req("worktree-leftovers/changes-to-generated-files-alone-do-not-keep-a-lane")
def test_changes_to_generated_files_alone_do_not_keep_a_lane_but_a_real_edit_does(repo):
    (repo / "uv.lock").write_text("v1\n")
    git(repo, "add", "uv.lock")
    git(repo, "commit", "-q", "-m", "lock")
    git(repo, "push", "-q", "origin", "main")
    junk, mixed = lane(repo, "junk", None), lane(repo, "mixed", None)
    for path in (junk, mixed):
        (path / "uv.lock").write_text("regenerated\n")
    (mixed / "a.txt").write_text("real edit\n")
    for path in (junk, mixed):
        age(path, minutes=3 * 24 * 60)
    assert sweep(repo, "--apply") == 0
    assert not junk.exists() and (mixed / "a.txt").read_text() == "real edit\n"
    assert (mixed / "uv.lock").read_text() == "regenerated\n"


@pytest.mark.req("worktree-leftovers/a-folder-whose-worktree-record-is-gone-is-moved-aside")
def test_a_folder_whose_worktree_record_is_gone_is_moved_aside(repo):
    orphan = repo / "worktrees" / "infinite-rpg"
    orphan.mkdir(parents=True)
    (orphan / ".git").write_text(f"gitdir: {repo.parent}/no-such-repo/.git/worktrees/infinite-rpg\n")
    (orphan / "work.txt").write_text("keep\n")
    assert sweep(repo, "--apply") == 0
    aside = orphan.with_name(".infinite-rpg.broken-registration")
    assert not orphan.exists() and (aside / "work.txt").read_text() == "keep\n"


@pytest.mark.req("worktree-leftovers/each-leftover-removal-can-be-switched-off")
def test_a_mistyped_leftover_switch_stops_the_run(repo, tmp_path, monkeypatch, capsys):
    aes_settings(tmp_path, monkeypatch, "empty_folders: sometimes")
    assert sweep(repo, "--apply") == 2
    assert "empty_folders must be true or false" in capsys.readouterr().out


@pytest.mark.req("worktree-leftovers/a-launcher-locked-lane-a-process-uses-is-kept")
def test_a_clean_launcher_locked_lane_a_process_uses_is_kept(repo, capsys):
    path = locked_detached(repo, "ui-open launcher", "in-use")
    # Another session, as another agent or terminal would be: the sweep skips only its own session.
    proc = subprocess.Popen(["sleep", "60"], cwd=path, start_new_session=True)
    try:
        assert sweep(repo, "--apply") == 0
    finally:
        proc.kill()
        proc.wait()
    assert path.exists()
    assert f"launcher lock, but process {proc.pid} uses it" in capsys.readouterr().out


@pytest.mark.req("worktree-leftovers/a-report-only-run-lists-leftovers-and-writes-no-bundle")
def test_a_report_only_run_lists_leftovers_and_writes_no_bundle(repo, tmp_path, capsys):
    ahead = clone(repo, "ahead")
    (ahead / "a.txt").write_text("only here\n")
    git(ahead, "commit", "-q", "-am", "unpushed")
    empty = repo / "worktrees" / "codex" / "gone"
    empty.mkdir(parents=True)
    for path in (empty, empty.parent):
        os.utime(path, (0, 0))
    orphan = repo / "worktrees" / "ladder-prototype"
    orphan.mkdir()
    (orphan / ".git").write_text(f"gitdir: {repo.parent}/no-such-repo/.git/worktrees/ladder-prototype\n")
    assert sweep(repo) == 0
    out = capsys.readouterr().out
    assert ahead.exists() and empty.exists() and orphan.exists()
    assert not list((tmp_path / "logs").glob("*.bundle"))
    assert f"removable standalone clone {ahead}" in out and "bundle first" in out
    assert f"removable empty folder tree {empty.parent}" in out and f"movable broken registration {orphan}" in out


@pytest.mark.req("worktree-leftovers/a-clone-whose-remote-branch-was-deleted-is-bundled-first")
def test_a_clone_whose_remote_branch_was_deleted_is_bundled_not_trusted_to_a_stale_ref(repo, tmp_path):
    path = clone(repo, "stale")
    git(path, "switch", "-q", "-c", "feature")
    (path / "a.txt").write_text("pushed once\n")
    git(path, "commit", "-q", "-am", "feature")
    git(path, "push", "-q", "origin", "feature")
    git(repo, "push", "-q", "origin", "--delete", "feature")  # deleted on the remote; the clone's origin/feature is stale
    assert sweep(repo, "--apply") == 0
    bundles = list((tmp_path / "logs").glob("clone--stale--*.bundle"))
    assert not path.exists() and len(bundles) == 1
    assert subprocess.run(["git", "bundle", "verify", "-q", str(bundles[0])], cwd=repo, check=False).returncode == 0


def test_bundle_clone_does_not_overwrite_same_name_clone_bundle(repo, tmp_path):
    from aes_addons.worktree_cleanup.worktree_leftovers import _bundle_clone

    c1 = clone(repo, "dup")
    (c1 / "a.txt").write_text("first\n")
    git(c1, "commit", "-q", "-am", "first")

    other_root = tmp_path / "other" / "worktrees"
    other_root.mkdir(parents=True)
    c2 = other_root / "dup"
    origin_url = subprocess.check_output(["git", "-C", str(repo), "config", "--get", "remote.origin.url"], text=True).strip()
    subprocess.run(["git", "clone", "-q", origin_url, str(c2)], check=True)
    git(c2, "config", "user.email", "t@example.com")
    git(c2, "config", "user.name", "T")
    (c2 / "a.txt").write_text("second\n")
    git(c2, "commit", "-q", "-am", "second")

    log_dir = tmp_path / "logs"
    log_dir.mkdir(exist_ok=True)
    b1 = _bundle_clone(c1, log_dir, lambda _m: None)
    b2 = _bundle_clone(c2, log_dir, lambda _m: None)
    assert b1 is not None and b2 is not None and b1 != b2
    assert b1.is_file() and b2.is_file()


def test_idle_minutes_fails_closed_when_git_rev_parse_fails(repo, monkeypatch):
    from aes_addons.worktree_cleanup import worktree_gitlane as gitlane

    monkeypatch.setattr(gitlane, "git", lambda *_a, **_kw: subprocess.CompletedProcess([], 124, "", "timed out"))
    lane = gitlane.Lane(repo, "0" * 40, "main", False, False)
    assert gitlane.idle_minutes(repo, lane) == 0.0


def test_uses_still_checks_args_when_cwd_readlink_fails(tmp_path, monkeypatch):
    from aes_addons.worktree_cleanup import worktree_usage as usage

    fake_proc = tmp_path / "proc" / "99999"
    fake_proc.mkdir(parents=True)
    (fake_proc / "cmdline").write_bytes(b"/usr/bin/python3\0/work/lane/run.py\0")
    (fake_proc / "environ").write_bytes(b"")
    monkeypatch.setattr(usage.os, "readlink", lambda _p: (_ for _ in ()).throw(PermissionError("denied")))
    used = usage._uses(fake_proc)
    assert "/work/lane/run.py" in used


def test_gitdir_missing_resolves_relative_path_against_entry(tmp_path):
    from aes_addons.worktree_cleanup.worktree_leftovers import _gitdir_missing

    real_gitdir = tmp_path / "real-gitdir"
    real_gitdir.mkdir()
    entry = tmp_path / "lane"
    entry.mkdir()
    (entry / ".git").write_text("gitdir: ../real-gitdir\n", encoding="utf-8")
    assert _gitdir_missing(entry) is False
    real_gitdir.rmdir()
    assert _gitdir_missing(entry) is True
