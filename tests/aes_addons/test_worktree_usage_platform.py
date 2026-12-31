"""Cross-platform tests for `worktree_usage` (runs on Windows as well as Linux)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from aes_addons.worktree_cleanup import worktree_sweep, worktree_usage


@pytest.mark.req("worktree-usage/posix-without-proc-keeps-the-lane")
def test_busy_fails_closed_on_posix_without_proc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    orig_is_dir = Path.is_dir
    monkeypatch.setattr(Path, "is_dir", lambda self: False if str(self).replace("\\", "/") == "/proc" else orig_is_dir(self))
    reason = worktree_usage.busy(tmp_path, set())
    assert isinstance(reason, str) and "no /proc" in reason


def test_default_root_picks_c_code_on_windows_when_code2_missing(tmp_path: Path) -> None:
    home = tmp_path / "home"
    win_code = tmp_path / "code"
    home.mkdir()
    win_code.mkdir()
    assert worktree_sweep._default_root(home=home, platform="win32", win_code=win_code) == win_code
    assert worktree_sweep._default_root(home=home, platform="linux", win_code=win_code) == home / "code2"
    (home / "code2").mkdir()
    assert worktree_sweep._default_root(home=home, platform="win32", win_code=win_code) == home / "code2"


def test_graph_config_found_under_c_code_on_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: the graph-config default was hard-coded to ~/code2/aes-config, so on native Windows (C:/code)
    # the gh-wrapper and github_accounts settings were silently never read.
    from lockstep.plumbing import ship_io

    win_code = tmp_path / "code"
    (win_code / "aes-config").mkdir(parents=True)
    monkeypatch.delenv("PROJECT_GRAPH", raising=False)
    monkeypatch.setattr(ship_io, "workspace_root", lambda: ship_io.Path(win_code))
    assert ship_io.default_graph_config() == win_code / "aes-config" / "graph-config.yaml"
    monkeypatch.setenv("PROJECT_GRAPH", str(tmp_path / "elsewhere" / "PROJECT_GRAPH.json"))
    assert ship_io.default_graph_config() == tmp_path / "elsewhere" / "graph-config.yaml"
