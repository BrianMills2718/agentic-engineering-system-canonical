"""Tests for AGENTS.md OpenSpec capability index sync and adopt-when-changed Core Model check."""

from __future__ import annotations

import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

from lockstep.checks_cli import run
from lockstep.checks_domain.project_docstrings import project
from lockstep_checks_support import SPEC, write


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def _commit_all(root: Path, msg: str = "init") -> None:
    if not (root / ".git").exists():
        _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg)


def _spec(purpose: str, req: str = "Do the thing", body: str = "The tool SHALL do the thing.") -> str:
    return (
        f"# Spec\n\n## Purpose\n\n{purpose}\n\n## Requirements\n\n"
        f"### Requirement: {req}\n\n{body}\n\n"
        "#### Scenario: It works\n\n- **THEN** it works\n"
    )


@pytest.mark.req("project-docstrings/project-syncs-openspec-capability-index-into-agents-md-markers-and-detects-staleness")
def test_project_syncs_openspec_index_into_agents_md_and_detects_staleness(tmp_path: Path, capsys, monkeypatch) -> None:
    from lockstep.checks_domain.project_facts import refresh_cli

    write(tmp_path, "openspec/specs/beta/spec.md", _spec("Beta capability handles billing. Extra sentence omitted."))
    write(tmp_path, "openspec/specs/alpha/spec.md", _spec("Alpha capability parses inputs."))
    agents = write(
        tmp_path,
        "AGENTS.md",
        "# Demo\n\n"
        "## Core Model\n\n"
        "- Primitives: Alpha, Beta.\n"
        "- Inline mention of `<!-- lockstep:specs:start -->` in prose stays untouched.\n\n"
        "```markdown\n"
        "<!-- lockstep:specs:start -->\n"
        "example inside fence\n"
        "<!-- lockstep:specs:end -->\n"
        "```\n\n"
        "<!-- lockstep:specs:start -->\n"
        "- [old](openspec/specs/old/spec.md) — Outdated.\n"
        "<!-- lockstep:specs:end -->\n\n"
        "## Notes\n\n"
        "Keep this prose.\n",
    )
    before = agents.read_text(encoding="utf-8")

    # --check detects staleness without writing.
    assert run(["project", "--repo", str(tmp_path), "--check"]) == 1
    out = capsys.readouterr().out
    assert "stale         AGENTS.md" in out
    assert "RESULT project stale=1" in out
    assert agents.read_text(encoding="utf-8") == before

    # Apply rewrites only the marked block and preserves surrounding prose and fenced examples.
    assert run(["project", "--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "rewrote AGENTS.md" in out
    assert "warning:" not in out
    after = agents.read_text(encoding="utf-8")
    expected_block = (
        "<!-- lockstep:specs:start -->\n"
        "- [alpha](openspec/specs/alpha/spec.md) — Alpha capability parses inputs.\n"
        "- [beta](openspec/specs/beta/spec.md) — Beta capability handles billing.\n"
        "<!-- lockstep:specs:end -->"
    )
    assert expected_block in after
    assert "Extra sentence omitted." not in after
    assert "example inside fence" in after
    assert "## Notes\n\nKeep this prose.\n" in after

    # Second --check passes cleanly.
    assert run(["project", "--repo", str(tmp_path), "--check"]) == 0
    assert "RESULT project stale=0 no_copy=0 exit=0" in capsys.readouterr().out

    # PostToolUse `lockstep refresh` also keeps AGENTS.md synced when an accepted spec changes.
    write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\n")
    gamma = write(tmp_path, "openspec/specs/gamma/spec.md", _spec("Gamma routes events."))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({
        "cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": str(gamma)},
    })))
    assert refresh_cli(["--client", "claude"]) == 0
    assert "- [gamma](openspec/specs/gamma/spec.md) — Gamma routes events." in agents.read_text(encoding="utf-8")
    assert project(tmp_path, check=True) == []


@pytest.mark.req("project-docstrings/project-skips-placeholder-tbd-purpose-and-warns-when-agents-md-omits-openspec-specs")
def test_project_skips_tbd_purpose_rejects_malformed_markers_and_warns_when_unreferenced(tmp_path: Path, capsys) -> None:
    # 1. Placeholder TBD purpose is skipped cleanly without copying TBD boilerplate.
    tbd_repo = tmp_path / "tbd"
    write(tbd_repo, "openspec/specs/draft/spec.md", _spec("TBD - created by archiving change demo. Update Purpose after archive."))
    write(tbd_repo, "openspec/specs/empty/spec.md", "# empty\n\n## Requirements\n\n### Requirement: R\nIt SHALL work.\n")
    write(
        tbd_repo,
        "AGENTS.md",
        "# Demo\n\n<!-- lockstep:specs:start -->\n<!-- lockstep:specs:end -->\n",
    )
    assert run(["project", "--repo", str(tbd_repo)]) == 0
    capsys.readouterr()
    synced = (tbd_repo / "AGENTS.md").read_text(encoding="utf-8")
    assert "- [draft](openspec/specs/draft/spec.md)\n" in synced
    assert "- [empty](openspec/specs/empty/spec.md)\n" in synced
    assert "TBD" not in synced

    # 2. Malformed/unmatched markers exit 2 without writing.
    bad_repo = tmp_path / "bad"
    write(bad_repo, "openspec/specs/core/spec.md", _spec("Core purpose."))
    bad_agents = write(bad_repo, "AGENTS.md", "# Demo\n\n<!-- lockstep:specs:start -->\n- orphan\n")
    bad_before = bad_agents.read_text(encoding="utf-8")
    assert run(["project", "--repo", str(bad_repo)]) == 2
    assert "lockstep:specs" in capsys.readouterr().err
    assert bad_agents.read_text(encoding="utf-8") == bad_before

    # 3. Missing openspec/specs reference emits a non-breaking warning in apply and --check modes.
    warn_repo = tmp_path / "warn"
    write(warn_repo, "openspec/specs/core/spec.md", _spec("Core purpose."))
    write(warn_repo, "AGENTS.md", "# Demo\n\nNo spec links anywhere here.\n")
    for argv in (["project", "--repo", str(warn_repo), "--check"], ["project", "--repo", str(warn_repo)]):
        assert run(argv) == 0
        out = capsys.readouterr().out
        assert "warning:" in out and "openspec/specs" in out and "lockstep:specs:start" in out

    # 4. Plain openspec/specs link without markers produces no warning.
    linked_repo = tmp_path / "linked"
    write(linked_repo, "openspec/specs/core/spec.md", _spec("Core purpose."))
    write(linked_repo, "AGENTS.md", "# Demo\n\nSpecs live in `openspec/specs/`.\n")
    assert run(["project", "--repo", str(linked_repo), "--check"]) == 0
    assert "warning:" not in capsys.readouterr().out


@pytest.mark.req("check-core-model/core-model-check-flags-missing-section-when-specs-change-and-honors-block-warn-and-off")
def test_core_model_check_flags_missing_section_and_honors_modes(tmp_path: Path, capsys) -> None:
    write(tmp_path, "openspec/specs/core/spec.md", SPEC)
    write(
        tmp_path,
        "AGENTS.md",
        "# Demo\n\n```markdown\n## Core Model\nInside fence only.\n```\n",
    )
    _commit_all(tmp_path, "base")
    _git(tmp_path, "checkout", "-qb", "feat/spec-edit")
    write(tmp_path, "openspec/specs/core/spec.md", SPEC.replace("do the thing.", "do the new thing."))

    # Default mode is warn: prints finding + warning and exits 0.
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 0
    out = capsys.readouterr().out
    assert "missing-core-model AGENTS.md" in out
    assert "openspec/specs/core/spec.md" in out
    assert "RESULT core-model specs_changed=1 has_core_model=0 exit=1" in out
    assert "warning: core-model failed" in out

    # Explicit block mode exits 1.
    write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  core-model: block\n")
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 1
    out = capsys.readouterr().out
    assert "missing-core-model AGENTS.md" in out
    assert "RESULT core-model specs_changed=1 has_core_model=0 exit=1" in out

    # Untracked new spec file also triggers under block.
    _git(tmp_path, "checkout", "--", "openspec/specs/core/spec.md")
    write(tmp_path, "openspec/specs/newcap/spec.md", _spec("New cap."))
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 1
    assert "openspec/specs/newcap/spec.md" in capsys.readouterr().out

    # Explicit off mode skips with exit 0.
    write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  core-model: off\n")
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 0
    assert "core-model: skipped (off)" in capsys.readouterr().out


@pytest.mark.req("check-core-model/core-model-check-passes-when-core-model-or-current-working-baseline-exists-or-no-specs-changed")
def test_core_model_check_passes_with_section_or_when_no_specs_changed(tmp_path: Path, capsys) -> None:
    write(tmp_path, "openspec/specs/core/spec.md", SPEC)
    write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  core-model: block\n")
    write(tmp_path, "AGENTS.md", "# Demo\n\nNo core model yet.\n")
    write(tmp_path, "src/app.py", "X = 1\n")
    _commit_all(tmp_path, "base")
    _git(tmp_path, "checkout", "-qb", "feat/code-only")

    # 1. Code-only change (no openspec/specs/*/spec.md touched) passes under block.
    write(tmp_path, "src/app.py", "X = 2\n")
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 0
    assert "RESULT core-model specs_changed=0 has_core_model=0 exit=0" in capsys.readouterr().out

    # 2. Spec change passes when ## Core Model is present.
    write(tmp_path, "openspec/specs/core/spec.md", SPEC.replace("do the thing.", "do more."))
    write(tmp_path, "AGENTS.md", "# Demo\n\n## Core Model\n\n- Primitives: Task.\n")
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 0
    assert "RESULT core-model specs_changed=1 has_core_model=1 exit=0" in capsys.readouterr().out

    # 3. Spec change also passes when ## Current Working Baseline is present.
    write(tmp_path, "AGENTS.md", "# Demo\n\n## Current Working Baseline\n\n- Baseline.\n")
    assert run(["core-model", "--repo", str(tmp_path), "--base", "main"]) == 0
    assert "RESULT core-model specs_changed=1 has_core_model=1 exit=0" in capsys.readouterr().out

    # 4. Missing base revision skips cleanly with exit 0.
    assert run(["core-model", "--repo", str(tmp_path), "--base", "no-such-branch"]) == 0
    assert 'RESULT core-model skipped="base no-such-branch not found" exit=0' in capsys.readouterr().out


@pytest.mark.req("check-core-model/core-model-check-skips-prototype-exempt-repos-and-repos-without-agents-md")
def test_core_model_check_skips_prototype_exempt_and_missing_agents_md(tmp_path: Path, capsys) -> None:
    from lockstep.plumbing.side_file import side_file_problems

    # 1. prototype_exempt: true skips cleanly even under checks.core-model: block, and passes side_file_problems.
    proto = tmp_path / "proto"
    write(proto, "openspec/specs/core/spec.md", SPEC)
    write(proto, "AGENTS.md", "# Prototype\n\nNo core model.\n")
    write(proto, "lockstep.yaml", "schema: lockstep.side.v1\nprototype_exempt: true\nchecks:\n  core-model: block\n")
    _commit_all(proto, "base")
    _git(proto, "checkout", "-qb", "feat/spec")
    write(proto, "openspec/specs/core/spec.md", SPEC.replace("do the thing.", "do prototype thing."))
    assert side_file_problems(proto, {}) == []
    assert run(["core-model", "--repo", str(proto), "--base", "main"]) == 0
    assert 'RESULT core-model skipped="prototype_exempt" exit=0' in capsys.readouterr().out

    # 2. Missing AGENTS.md skips cleanly even under block.
    no_agents = tmp_path / "no-agents"
    write(no_agents, "openspec/specs/core/spec.md", SPEC)
    write(no_agents, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  core-model: block\n")
    _commit_all(no_agents, "base")
    _git(no_agents, "checkout", "-qb", "feat/spec")
    write(no_agents, "openspec/specs/core/spec.md", SPEC.replace("do the thing.", "do other thing."))
    assert run(["core-model", "--repo", str(no_agents), "--base", "main"]) == 0
    assert 'RESULT core-model skipped="no AGENTS.md" exit=0' in capsys.readouterr().out

    # 3. Invalid non-boolean prototype_exempt exits 2 as a ConfigError and is reported by side_file_problems.
    bad = tmp_path / "bad-proto"
    write(bad, "lockstep.yaml", "schema: lockstep.side.v1\nprototype_exempt: yes-please\n")
    assert run(["core-model", "--repo", str(bad), "--base", "main"]) == 2
    assert "prototype_exempt" in capsys.readouterr().err
    assert any("prototype_exempt" in p for p in side_file_problems(bad, {}))
