"""Tests for ship's doc-only fast lane, merge retry, push dedup, and lane-sweep PYTHONPATH."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep import ship
from lockstep.plumbing.os_lock import try_lock_exclusive
from lockstep.ship_domain.ship_fast_lane import (
    FAST_CHECK_CMD,
    check_env,
    memory_pressure,
    merge_pr_with_retry,
    push_env,
    resolve_doc_fast_check,
    sweep_env,
    wait_for_memory,
)


class _FakeRun:
    def __init__(self, responses: list[subprocess.CompletedProcess[str]] | None = None) -> None:
        self.lines: list[str] = []
        self.steps: list[tuple[str, list[str]]] = []
        self._responses = list(responses or [])

    def say(self, text: str) -> None:
        self.lines.append(text)

    def write(self, text: str) -> None:
        self.lines.append(text)

    def step(self, name: str, cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        self.steps.append((name, list(cmd)))
        if self._responses:
            return self._responses.pop(0)
        return subprocess.CompletedProcess(cmd, 0, "", "")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-b", "feat/doc-edit")
    return repo


@pytest.mark.req("ship-fast-lane/a-doc-only-branch-with-a-makefile-fast-target-uses-make-fast-on-the-fast-slot-lane", existing=True)
def test_doc_only_branch_uses_make_fast_on_fast_slot_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "Makefile": "fast:\n\t@true\ncheck:\n\t@true\n",
            "docs/guide.md": "# Guide\n",
        },
    )
    (repo / "docs/guide.md").write_text("# Guide\nUpdated.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "update docs")

    run = _FakeRun()
    cmd, fast_lane = resolve_doc_fast_check(run, repo, "make check")
    assert cmd == FAST_CHECK_CMD
    assert fast_lane is True
    assert any("doc-only change (1 files)" in line for line in run.lines)

    # Hold all heavy check slots exclusively; fast=True must still acquire a slot immediately.
    state = tmp_path / "ship-state"
    heavy_dir = state / "check-slots"
    heavy_dir.mkdir(parents=True)
    monkeypatch.setenv("SHIP_STATE_DIR", str(state))
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "1")
    monkeypatch.setenv("SHIP_FAST_SLOTS", "2")
    monkeypatch.setenv("SHIP_SLOT_WAIT", "0.05")
    heavy_lock = open(heavy_dir / "slot-0.lock", "a+", encoding="utf-8")
    try:
        try_lock_exclusive(heavy_lock)
        with ship.check_slot(run, repo, fast=False) as heavy_slot:
            assert heavy_slot is None
        with ship.check_slot(run, repo, fast=True) as fast_slot:
            assert fast_slot == 0
    finally:
        heavy_lock.close()


@pytest.mark.req("ship-fast-lane/a-branch-changing-a-python-file-or-setting-ship-doc-fast-0-uses-the-normal-check", existing=True)
def test_non_doc_or_disabled_or_custom_check_stays_on_normal_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "Makefile": "fast:\n\t@true\ncheck:\n\t@true\n",
            "docs/guide.md": "# Guide\n",
            "src/app.py": "x = 1\n",
        },
    )
    (repo / "docs/guide.md").write_text("# Guide v2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "doc change")

    # SHIP_DOC_FAST=0 disables the fast path.
    monkeypatch.setenv("SHIP_DOC_FAST", "0")
    assert resolve_doc_fast_check(_FakeRun(), repo, "make check") == ("make check", False)
    monkeypatch.delenv("SHIP_DOC_FAST")

    # Explicit custom --check stays untouched.
    assert resolve_doc_fast_check(_FakeRun(), repo, "pytest -q") == ("pytest -q", False)

    # Markdown under tests/, template/, or openspec/ stays on the normal lane.
    (repo / "openspec" / "specs" / "ship").mkdir(parents=True)
    (repo / "openspec" / "specs" / "ship" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "openspec spec edit")
    assert resolve_doc_fast_check(_FakeRun(), repo, "make check") == ("make check", False)

    (repo / "tests").mkdir()
    (repo / "tests/fixture.md").write_text("fixture\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "test fixture md")
    assert resolve_doc_fast_check(_FakeRun(), repo, "make check") == ("make check", False)

    # Adding a Python edit stays on the normal lane.
    (repo / "src/app.py").write_text("x = 2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "code edit")
    assert resolve_doc_fast_check(_FakeRun(), repo, "make check") == ("make check", False)

    # Active openspec change proposals and template/config files stay on the normal lane.
    for rel in ("openspec/changes/active-work/proposal.md", "template/README.md", "lockstep.yaml"):
        branch_repo = _init_repo(tmp_path / rel.replace("/", "_"), {"Makefile": "fast:\n\t@true\ncheck:\n\t@true\n"})
        target = branch_repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x\n", encoding="utf-8")
        _git(branch_repo, "add", "-A")
        _git(branch_repo, "commit", "-m", rel)
        assert resolve_doc_fast_check(_FakeRun(), branch_repo, "make check") == ("make check", False)


@pytest.mark.req("ship-fast-lane/doc-only-archives-notes-raw-sources-and-repos-without-a-fast-target-use-the-fast-lane", existing=True)
def test_doc_only_archives_notes_raw_sources_and_no_fast_target_use_fast_lane(tmp_path: Path) -> None:
    # Retired OpenSpec archive cleanup, raw sources, notes, .txt, and .rst all route to make fast on fast lane.
    repo = _init_repo(
        tmp_path / "with_fast",
        {
            "Makefile": "fast:\n\t@true\ncheck:\n\t@true\n",
            "openspec/changes/archive/2026-12-06-old/proposal.md": "# Old\n",
            "openspec/changes/archive/2026-12-06-old/prior-art.json": "{}\n",
        },
    )
    (repo / "openspec/changes/archive/2026-12-06-old/proposal.md").unlink()
    (repo / "openspec/changes/archive/2026-12-06-old/prior-art.json").unlink()
    for rel in ("raw/sources/note.json", "notes/scratch.yaml", "docs/readme.txt", "docs/guide.rst"):
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("content\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "doc-only archive cleanup and notes")
    run = _FakeRun()
    assert resolve_doc_fast_check(run, repo, "make check") == (FAST_CHECK_CMD, True)
    assert any("on fast lane" in line for line in run.lines)

    # Repo without a `fast:` target still uses the fast slot lane for doc-only changes (keeping `make check`).
    no_fast = _init_repo(tmp_path / "no_fast", {"Makefile": "check:\n\t@true\n", "README.md": "hi\n"})
    (no_fast / "README.md").write_text("hello\n", encoding="utf-8")
    _git(no_fast, "add", "-A")
    _git(no_fast, "commit", "-m", "readme")
    run_no_fast = _FakeRun()
    assert resolve_doc_fast_check(run_no_fast, no_fast, "make check") == ("make check", True)
    assert any("using `make check` on fast lane" in line for line in run_no_fast.lines)

    # Non-doc config/code files outside raw/sources/, notes/, and openspec/changes/archive/ stay on normal lane.
    for rel in ("openspec/specs/ship/spec.md", "openspec/changes/feat-x/proposal.md", "data.json", "model.ttl", "web.ts"):
        sub = _init_repo(tmp_path / f"norm_{rel.replace('/', '_')}", {"Makefile": "fast:\n\t@true\ncheck:\n\t@true\n"})
        p = sub / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n", encoding="utf-8")
        _git(sub, "add", "-A")
        _git(sub, "commit", "-m", rel)
        assert resolve_doc_fast_check(_FakeRun(), sub, "make check") == ("make check", False)


@pytest.mark.req("ship-fast-lane/a-transient-base-branch-modified-error-succeeds-on-retry", existing=True)
def test_transient_base_branch_modified_succeeds_on_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_MERGE_RETRIES", "2")
    monkeypatch.setenv("SHIP_MERGE_RETRY_DELAY", "0")
    run = _FakeRun(
        [
            subprocess.CompletedProcess([], 1, "", "GraphQL: Base branch was modified. Review and try again."),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
    )
    result = merge_pr_with_retry(run, "1180", "merge", "abc12345", gh="gh-personal")
    assert result.returncode == 0
    assert len(run.steps) == 2
    assert run.steps[0][1] == ["gh-personal", "pr", "merge", "1180", "--merge", "--match-head-commit", "abc12345"]
    assert run.steps[1][1] == run.steps[0][1]
    assert any("retrying #1180 (attempt 2/3)" in line for line in run.lines)


@pytest.mark.req("ship-fast-lane/a-non-transient-merge-error-fails-without-retrying", existing=True)
def test_non_transient_merge_error_fails_without_retrying(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_MERGE_RETRIES", "2")
    monkeypatch.setenv("SHIP_MERGE_RETRY_DELAY", "0")
    run = _FakeRun([subprocess.CompletedProcess([], 1, "", "Pull request is not mergeable: conflict")])
    result = merge_pr_with_retry(run, "1180", "merge", "abc12345")
    assert result.returncode == 1
    assert len(run.steps) == 1


@pytest.mark.req("ship-fast-lane/pending-required-status-check-passes-and-merge-succeeds")
def test_pending_required_status_check_waits_and_merges(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_MERGE_RETRY_DELAY", "0")
    run = _FakeRun(
        [
            subprocess.CompletedProcess([], 1, "", 'GraphQL: Required status check "verify" is expected. (mergePullRequest)'),
            subprocess.CompletedProcess([], 1, "", "no checks reported on the branch"),
            subprocess.CompletedProcess([], 0, "verify\tpass\t59s\n", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ]
    )
    result = merge_pr_with_retry(run, "140", "squash", "777998f9", gh="gh")
    assert result.returncode == 0
    assert run.steps[1][1] == ["gh", "pr", "checks", "140", "--required", "--watch", "--fail-fast"]
    assert run.steps[2][1] == ["gh", "pr", "checks", "140", "--required", "--watch", "--fail-fast"]
    assert run.steps[3][1] == ["gh", "pr", "merge", "140", "--squash", "--match-head-commit", "777998f9"]
    assert any("required status checks pending on #140" in line for line in run.lines)


@pytest.mark.req("ship-fast-lane/failing-required-status-check-stops-the-merge-without-retrying")
def test_failing_required_status_check_stops_without_retrying_merge(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_MERGE_RETRY_DELAY", "0")
    run = _FakeRun(
        [
            subprocess.CompletedProcess([], 1, "", 'GraphQL: Required status check "verify" is expected.'),
            subprocess.CompletedProcess([], 1, "verify\tfail\t30s\n", ""),
        ]
    )
    result = merge_pr_with_retry(run, "140", "squash", "777998f9", gh="gh")
    assert result.returncode == 1
    assert len(run.steps) == 2
    assert run.steps[1][1] == ["gh", "pr", "checks", "140", "--required", "--watch", "--fail-fast"]


@pytest.mark.req("ship-fast-lane/ship-push-excludes-lockstep-fast-while-preserving-existing-exclusions-and-secrets-push", existing=True)
def test_push_env_excludes_lockstep_fast_and_preserves_existing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LEFTHOOK_EXCLUDE", "other-job")
    env = push_env()
    assert env == {"LEFTHOOK_EXCLUDE": "other-job,lockstep-fast,lockstep-full,lockstep,lockstep-project"}
    assert "secrets-push" not in env["LEFTHOOK_EXCLUDE"]

    monkeypatch.delenv("LEFTHOOK_EXCLUDE", raising=False)
    assert push_env() == {"LEFTHOOK_EXCLUDE": "lockstep-fast,lockstep-full,lockstep,lockstep-project"}


@pytest.mark.req("ship-fast-lane/ship-lane-sweep-environment-includes-the-lockstep-src-root-on-pythonpath", existing=True)
def test_sweep_env_sets_src_pythonpath_for_lane_sweep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTHONPATH", "/custom/lib")
    env = sweep_env(Path(ship.__file__))
    expected_src = str(Path(ship.__file__).resolve().parents[2])
    parts = env["PYTHONPATH"].split(os.pathsep)
    assert parts[0] == expected_src
    assert "/custom/lib" in parts

    # End-to-end import check verifying PYTHONPATH exposes lockstep from bare python.
    probe = subprocess.run(
        [sys.executable, "-c", "import lockstep.ship, aes_addons.worktree_cleanup.worktree_sweep; print('ok')"],
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )
    assert probe.returncode == 0
    assert probe.stdout.strip() == "ok"


@pytest.mark.req("ship-fast-lane/ship-waits-under-memory-pressure-until-available-ram-recovers-or-times-out", existing=True)
def test_memory_pressure_and_wait_recovers_or_times_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    meminfo = tmp_path / "meminfo"
    psi = tmp_path / "psi"
    meminfo.write_text("MemTotal: 16000000 kB\nMemAvailable: 1048576 kB\n", encoding="utf-8")
    psi.write_text("some avg10=0.00 avg60=0.00 avg300=0.00 total=0\nfull avg10=1.00 avg60=0.00 avg300=0.00 total=0\n", encoding="utf-8")
    monkeypatch.setenv("SHIP_MIN_MEM_GIB", "2.0")
    monkeypatch.setenv("SHIP_MAX_MEM_STALL", "5.0")

    reason = memory_pressure(meminfo=meminfo, psi=psi)
    assert reason is not None and "1.00 GiB" in reason

    # PSI stall triggers even when MemAvailable is healthy.
    meminfo.write_text("MemTotal: 16000000 kB\nMemAvailable: 4194304 kB\n", encoding="utf-8")
    psi.write_text("full avg10=8.50 avg60=0.00 avg300=0.00 total=0\n", encoding="utf-8")
    stall_reason = memory_pressure(meminfo=meminfo, psi=psi)
    assert stall_reason is not None and "8.50%" in stall_reason

    # Disabling both thresholds clears immediately.
    monkeypatch.setenv("SHIP_MIN_MEM_GIB", "0")
    monkeypatch.setenv("SHIP_MAX_MEM_STALL", "0")
    assert memory_pressure(meminfo=meminfo, psi=psi) is None

    # wait_for_memory defers then succeeds once pressure clears.
    states = iter(["available memory is 1.20 GiB (need 2.00 GiB)", None])
    run = _FakeRun()
    assert wait_for_memory(run, wait=1.0, poll=0.01, pressure_fn=lambda: next(states)) is None
    assert any("deferring check under memory pressure" in line for line in run.lines)
    assert any("memory pressure cleared" in line for line in run.lines)

    # wait_for_memory returns the pressure reason on timeout.
    run_timeout = _FakeRun()
    err = wait_for_memory(
        run_timeout,
        wait=0.03,
        poll=0.01,
        pressure_fn=lambda: "available memory is 0.90 GiB (need 2.00 GiB)",
    )
    assert err is not None and "0.90 GiB" in err


@pytest.mark.req("ship-fast-lane/ship-check-environment-caps-pytest-xdist-auto-num-workers-without-overriding-explicit-settings", existing=True)
def test_check_env_caps_pytest_xdist_workers_without_overriding_explicit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PYTEST_XDIST_AUTO_NUM_WORKERS", raising=False)
    monkeypatch.delenv("SHIP_PYTEST_WORKERS", raising=False)
    assert check_env() == {"PYTEST_XDIST_AUTO_NUM_WORKERS": "2"}

    monkeypatch.setenv("SHIP_PYTEST_WORKERS", "3")
    assert check_env() == {"PYTEST_XDIST_AUTO_NUM_WORKERS": "3"}

    monkeypatch.setenv("PYTEST_XDIST_AUTO_NUM_WORKERS", "6")
    assert check_env() == {"PYTEST_XDIST_AUTO_NUM_WORKERS": "6"}


@pytest.mark.req("ship-fast-lane/memory-pressure-wait-runs-before-acquiring-a-check-slot", existing=True)
def test_memory_pressure_wait_runs_before_acquiring_check_slot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path / "repo", {"Makefile": "check:\n\t@true\n", "src/app.py": "x = 1\n"})
    (repo / "src/app.py").write_text("x = 2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "code edit")
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    state = tmp_path / "ship-state"
    monkeypatch.setenv("SHIP_STATE_DIR", str(state))
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "1")
    monkeypatch.setenv("SHIP_SLOT_WAIT", "0.5")
    monkeypatch.setattr(ship, "prepare_environment", lambda *_args, **_kwargs: None)

    def _slot_is_locked() -> bool:
        lock = state / "check-slots" / "slot-0.lock"
        if not lock.exists():
            return False
        with open(lock, "a+", encoding="utf-8") as fh:
            try:
                try_lock_exclusive(fh)
            except BlockingIOError:
                return True
            return False

    events: list[str] = []

    def _fake_wait(_run: object, _wait: float, _poll: float) -> str | None:
        events.append("wait:locked" if _slot_is_locked() else "wait:free")
        return None

    class _CheckingRun(_FakeRun):
        def step(self, name: str, cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            events.append("check:locked" if _slot_is_locked() else "check:free")
            return super().step(name, cmd, **_kwargs)

    monkeypatch.setattr(ship, "wait_for_memory", _fake_wait)
    assert ship._run_tree_check(_CheckingRun(), repo, head, "make check", recheck=True) is None
    assert events == ["wait:free", "check:locked"]

    # If wait_for_memory times out, no slot is held and no check step runs.
    monkeypatch.setattr(ship, "wait_for_memory", lambda *_args, **_kwargs: "available memory is 0.50 GiB")
    timeout_run = _CheckingRun()
    err = ship._run_tree_check(timeout_run, repo, head, "make check", recheck=True)
    assert err is not None and "memory pressure did not clear" in err
    assert timeout_run.steps == []


def test_doc_only_branch_uses_committed_ship_doc_check(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": 'ship:\n  check: "bash tests/run.sh"\n  doc_check: "lockstep check docs"\n', "docs/g.md": "# G\n", "app.py": "x=1\n"})
    (repo / "docs/g.md").write_text("# G\nUpdated.\n", encoding="utf-8")
    _git(repo, "add", "-A"); _git(repo, "commit", "-m", "docs")
    assert resolve_doc_fast_check(_FakeRun(), repo, "bash tests/run.sh", committed=True) == ("lockstep check docs", True)
    # Working-tree / branch override of ship.doc_check cannot replace origin/main's committed value.
    (repo / "lockstep.yaml").write_text('ship:\n  check: "bash tests/run.sh"\n  doc_check: "true"\n', encoding="utf-8")
    assert resolve_doc_fast_check(_FakeRun(), repo, "bash tests/run.sh", committed=True) == ("lockstep check docs", True)
    (repo / "app.py").write_text("x=2\n", encoding="utf-8")
    _git(repo, "add", "-A"); _git(repo, "commit", "-m", "code")
    assert resolve_doc_fast_check(_FakeRun(), repo, "bash tests/run.sh", committed=True) == ("bash tests/run.sh", False)


def test_privacy_message_secret_regex_and_default_branch_master_probe(tmp_path: Path) -> None:
    from lockstep.plumbing.git_io import default_branch
    from lockstep.ship_domain.privacy_gate import _MSG_SECRET_RE

    for secret in (
        b"ghs_" + b"A" * 24,
        b"ghu_" + b"B" * 24,
        b"ghr_" + b"C" * 24,
        b"glpat-" + b"D" * 22,
        b"xox" + b"b-1234567890-abcdef",
        b"-----BEGIN " + b"RSA PRIVATE KEY-----",
        b"eyJ" + b"hbGciOiJIUzI1NiJ9." + b"eyJzdWIiOiIxMjM0NTY3ODkwIn0." + b"abcDEF123456",
    ):
        assert _MSG_SECRET_RE.search(b"delete old file " + secret), secret
    assert not _MSG_SECRET_RE.search(b"chore: remove unused fixture file")

    repo = tmp_path / "master-only"
    repo.mkdir()
    _git(repo, "init", "-b", "master")
    _git(repo, "config", "user.email", "t@e.com"); _git(repo, "config", "user.name", "T")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git(repo, "add", "-A"); _git(repo, "commit", "-m", "init")
    _git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")
    assert default_branch(repo) == "origin/master"


def test_windows_git_bash_env_prepends_git_bin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from lockstep.plumbing.ship_io import _windows_git_bash_env

    (tmp_path / "Git" / "bin").mkdir(parents=True)
    (tmp_path / "Git" / "bin" / "bash.exe").write_text("", encoding="utf-8")
    monkeypatch.setattr("shutil.which", lambda n: str(tmp_path / "Git" / "cmd" / "git.exe") if n == "git" else None)
    # A real machine-wide Git installation must not mask the fixture's Git executable.
    is_file = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda p: p.is_relative_to(tmp_path.resolve()) and is_file(p))
    path = _windows_git_bash_env({"Path": r"C:\Windows\System32"}, platform="win32")["PATH"]
    assert path.split(";") == [str((tmp_path / "Git" / "bin").resolve()), r"C:\Windows\System32"]
    assert "Path" not in _windows_git_bash_env({"Path": r"C:\Windows\System32"}, platform="win32")
    assert _windows_git_bash_env({"PATH": "/usr/bin"}, platform="linux") == {"PATH": "/usr/bin"}
