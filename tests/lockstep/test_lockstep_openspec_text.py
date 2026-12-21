"""Tests for reading OpenSpec requirement blocks (`lockstep.plumbing.openspec_io`)."""

from pathlib import Path

import pytest

from lockstep.plumbing.openspec_io import read_requirements, requirement_slug

SHIP_SPEC = """\
# ship Specification

## Purpose

Merge a pull request only when the check passed.

## Requirements

### Requirement: Merge only the commit whose check passed

`scripts/ship.py` SHALL run the repository's check and merge only when it exits 0.

Source: Brian, 2026-10-24, "i approve"

#### Scenario: A failing check pushes nothing

- **GIVEN** a clean branch whose check exits 1
- **WHEN** ship runs
- **THEN** it exits 1, and the branch is not on the remote

```sh
# a comment line inside a fence is not a heading
ship --check 'make check'
```

### Requirement: Prepare a fresh worktree's environment (`uv sync`), then check

Before the check, `scripts/ship.py` SHALL run `uv sync --all-extras`.

#### Scenario: A fresh worktree gets its environment

- **THEN** the environment is built first

## Other notes

Text under a plain heading is not part of any requirement.
"""

MERGE = "ship/merge-only-the-commit-whose-check-passed"
PREPARE = "ship/prepare-a-fresh-worktree-s-environment-uv-sync-then-check"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def repo(tmp_path) -> Path:
    write(tmp_path / "openspec/specs/ship/spec.md", SHIP_SPEC)
    return tmp_path


def test_requirement_ids_are_capability_slash_slug():
    assert requirement_slug("Merge only the commit whose check passed") == "merge-only-the-commit-whose-check-passed"
    assert requirement_slug("Prepare a fresh worktree's environment (`uv sync`), then check") == \
        "prepare-a-fresh-worktree-s-environment-uv-sync-then-check"


def test_a_requirement_is_its_text_scenarios_and_source_word_for_word(repo):
    reqs = read_requirements(repo)
    assert set(reqs) == {MERGE, PREPARE}
    text = reqs[MERGE]
    assert text.startswith("### Requirement: Merge only the commit whose check passed")
    assert "SHALL run the repository's check and merge only when it exits 0." in text
    assert 'Source: Brian, 2026-10-24, "i approve"' in text
    assert "#### Scenario: A failing check pushes nothing" in text
    assert "- **THEN** it exits 1, and the branch is not on the remote" in text
    assert "# a comment line inside a fence is not a heading" in text
    assert "uv sync" not in text and "Text under a plain heading" not in reqs[PREPARE]


def test_an_active_change_adds_and_overrides_but_an_archived_one_does_not(repo):
    write(repo / "openspec/changes/more/specs/ship/spec.md",
          "## ADDED Requirements\n\n### Requirement: Log every run\n\nShip SHALL log every run.\n\n"
          "## MODIFIED Requirements\n\n"
          "### Requirement: Merge only the commit whose check passed\n\nShip SHALL merge only the checked commit.\n")
    write(repo / "openspec/changes/archive/2026-01-01-old/specs/ship/spec.md",
          "### Requirement: Old and gone\n\nThis was archived.\n")
    reqs = read_requirements(repo)
    assert "ship/log-every-run" in reqs and "Ship SHALL log every run." in reqs["ship/log-every-run"]
    assert "Ship SHALL merge only the checked commit." in reqs[MERGE]
    assert "SHALL run the repository's check" not in reqs[MERGE]
    assert not any("old-and-gone" in ident for ident in reqs)
