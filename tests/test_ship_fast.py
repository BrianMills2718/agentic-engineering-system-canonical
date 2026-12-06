"""Tests for ship's doc-only fast lane, merge retry, push dedup, and lane-sweep PYTHONPATH."""
from __future__ import annotations

import fcntl
import os
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep import ship
from lockstep.ship_fast import (
    FAST_CHECK_CMD,
    merge_pr_with_retry,
    push_env,
    resolve_doc_fast_check,
    sweep_env,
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


@pytest.mark.req("ship/a-doc-only-branch-with-a-makefile-fast-target-uses-make-fast-on-the-fast-slot-lane")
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
    assert any("doc-only change (1 .md files)" in line for line in run.lines)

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
        fcntl.flock(heavy_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ship.check_slot(run, repo, fast=False) as heavy_slot:
            assert heavy_slot is None
        with ship.check_slot(run, repo, fast=True) as fast_slot:
            assert fast_slot == 0
    finally:
        heavy_lock.close()


@pytest.mark.req("ship/a-branch-changing-a-python-file-or-setting-ship-doc-fast-0-uses-the-normal-check")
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

    # Markdown under tests/ or template/ stays on the normal lane.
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

    # Repo without a `fast:` target stays on the normal lane even for pure doc edits.
    no_fast = _init_repo(tmp_path / "sub", {"Makefile": "check:\n\t@true\n", "README.md": "hi\n"})
    (no_fast / "README.md").write_text("hello\n", encoding="utf-8")
    _git(no_fast, "add", "-A")
    _git(no_fast, "commit", "-m", "readme")
    assert resolve_doc_fast_check(_FakeRun(), no_fast, "make check") == ("make check", False)


@pytest.mark.req("ship/a-transient-base-branch-modified-error-succeeds-on-retry")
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


@pytest.mark.req("ship/a-non-transient-merge-error-fails-without-retrying")
def test_non_transient_merge_error_fails_without_retrying(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_MERGE_RETRIES", "2")
    monkeypatch.setenv("SHIP_MERGE_RETRY_DELAY", "0")
    run = _FakeRun([subprocess.CompletedProcess([], 1, "", "Pull request is not mergeable: conflict")])
    result = merge_pr_with_retry(run, "1180", "merge", "abc12345")
    assert result.returncode == 1
    assert len(run.steps) == 1


@pytest.mark.req("ship/ship-push-excludes-lockstep-fast-while-preserving-existing-exclusions-and-secrets-push")
def test_push_env_excludes_lockstep_fast_and_preserves_existing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LEFTHOOK_EXCLUDE", "other-job")
    env = push_env()
    assert env == {"LEFTHOOK_EXCLUDE": "other-job,lockstep-fast"}
    assert "secrets-push" not in env["LEFTHOOK_EXCLUDE"]

    monkeypatch.delenv("LEFTHOOK_EXCLUDE", raising=False)
    assert push_env() == {"LEFTHOOK_EXCLUDE": "lockstep-fast"}


@pytest.mark.req("ship/ship-lane-sweep-environment-includes-the-lockstep-src-root-on-pythonpath")
def test_sweep_env_sets_src_pythonpath_for_lane_sweep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTHONPATH", "/custom/lib")
    env = sweep_env(Path(ship.__file__))
    expected_src = str(Path(ship.__file__).resolve().parents[1])
    parts = env["PYTHONPATH"].split(os.pathsep)
    assert parts[0] == expected_src
    assert "/custom/lib" in parts

    # End-to-end import check mimicking running lane_sweep.py directly as a script.
    probe = subprocess.run(
        [sys.executable, "-c", "import lockstep.lane_usage; print('ok')"],
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )
    assert probe.returncode == 0
    assert probe.stdout.strip() == "ok"
