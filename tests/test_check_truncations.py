"""Tests for opt-in silent truncation check (`lockstep check truncations`)."""

from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

from lockstep import checks_cli


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "lockstep.yaml").write_text("profile: lean\nchecks:\n  truncations: block\n", encoding="utf-8")
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base")
    return repo


@pytest.mark.req("check-truncations/truncations-an-added-silent-slice-fails")
def test_added_silent_slice_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _init_repo(tmp_path, {"src/app.py": "def f(text: str) -> str:\n    return text\n"})
    (repo / "src/app.py").write_text("def f(text: str) -> str:\n    body = text[:500]\n    return body\n", encoding="utf-8")
    rc = checks_cli.run(["truncations", "--repo", str(repo), "--base", "main"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "silent-truncation src/app.py:2 [:500]" in out
    assert "RESULT truncations added=1 allowed=0 flagged=1 exit=1" in out


@pytest.mark.req("check-truncations/truncations-an-explained-truncate-ok-slice-passes")
def test_explained_truncate_ok_and_short_prefix_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _init_repo(tmp_path, {"src/app.py": "def f(text: str) -> str:\n    return text\n"})
    (repo / "src/app.py").write_text(
        "def f(text: str, digest: str) -> str:\n"
        "    title = text[:200]  # truncate-ok: UI card preview title\n"
        "    short = digest[:16]\n"
        "    return title + short\n",
        encoding="utf-8",
    )
    rc = checks_cli.run(["truncations", "--repo", str(repo), "--base", "main"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "silent-truncation" not in out
    assert "RESULT truncations added=1 allowed=1 flagged=0 exit=0" in out


@pytest.mark.req("check-truncations/truncations-a-slice-already-at-the-base-is-not-judged")
def test_base_slice_not_judged_and_tests_ignored(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _init_repo(tmp_path, {"src/app.py": "def f(text: str) -> str:\n    return text[:500]\n"})
    (repo / "src/app.py").write_text("def f(text: str) -> str:\n    x = 1\n    return text[:500]\n", encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests/test_app.py").write_text("def test_x():\n    assert 'a' * 1000[:500]\n", encoding="utf-8")
    _git(repo, "add", "tests/test_app.py")
    rc = checks_cli.run(["truncations", "--repo", str(repo), "--base", "main"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "RESULT truncations added=0 allowed=0 flagged=0 exit=0" in out


@pytest.mark.req("check-truncations/truncations-a-base-that-names-no-commit-skips")
def test_missing_base_skips(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _init_repo(tmp_path, {"src/app.py": "x = 1\n"})
    rc = checks_cli.run(["truncations", "--repo", str(repo), "--base", "nope"])
    out = capsys.readouterr().out
    assert rc == 0
    assert 'RESULT truncations skipped="base nope not found" exit=0' in out
