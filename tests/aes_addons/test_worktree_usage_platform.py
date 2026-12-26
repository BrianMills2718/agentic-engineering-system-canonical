"""Cross-platform tests for `worktree_usage` (runs on Windows as well as Linux)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from aes_addons.worktree_cleanup import worktree_usage


@pytest.mark.req("worktree-usage/posix-without-proc-keeps-the-lane")
def test_busy_fails_closed_on_posix_without_proc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    orig_is_dir = Path.is_dir
    monkeypatch.setattr(Path, "is_dir", lambda self: False if str(self).replace("\\", "/") == "/proc" else orig_is_dir(self))
    reason = worktree_usage.busy(tmp_path, set())
    assert isinstance(reason, str) and "no /proc" in reason
