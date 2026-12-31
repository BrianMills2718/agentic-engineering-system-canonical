"""Tests for `src/aes_addons/semantic_spectrum/plan_workflow.py` (`lockstep planning status|check`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from aes_addons.semantic_spectrum.plan_workflow import main as planning_main


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        check=True, capture_output=True, text=True,
    )


def _init_repo(tmp_path: Path, name: str, side_yaml: str) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".gitignore").write_text("docs/generated/plan-review.md\n", encoding="utf-8")
    (repo / "lockstep.yaml").write_text(side_yaml, encoding="utf-8")
    (repo / "docs" / "architecture").mkdir(parents=True)
    (repo / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n}\n", encoding="utf-8",
    )
    (repo / "docs" / "model").mkdir(parents=True)
    (repo / "docs" / "model" / "glossary.yaml").write_text(
        "schema: lockstep.glossary.v1\nterms:\n  widget:\n    kind: artifact\n    definition: A widget.\n    source: 'Brian, 2026-12-28'\n",
        encoding="utf-8",
    )
    (repo / "docs" / "decisions").mkdir(parents=True)
    (repo / "docs" / "decisions" / "DECISIONS.md").write_text(
        "# Decisions\n\n### 2026-12-01 — Old decision\n- Source: Brian, 2026-12-01: 'old'\n",
        encoding="utf-8",
    )
    (repo / "docs" / "GOAL.md").write_text("# Goal\nShip clean code.\n", encoding="utf-8")
    (repo / "openspec" / "specs" / "core").mkdir(parents=True)
    (repo / "openspec" / "specs" / "core" / "spec.md").write_text(
        "# core\n\n### Requirement: Base\nBase.\n\nSource: Brian, 2026-12-01: 'base'\n", encoding="utf-8",
    )
    (repo / "src" / "pkg").mkdir(parents=True)
    (repo / "src" / "pkg" / "core.py").write_text("X = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "checkout", "-q", "-b", "feat/work")
    return repo


_FULL_SIDE = """\
schema: lockstep.side.v1
governed:
  - src/pkg/
guard:
  mode: warn
  derived_targets: block
  spec_first: block
addons:
  semantic-spectrum:
    mode: block
    glossary: docs/model/glossary.yaml
    rungs:
      glossary: on
      architecture: on
  plan-fidelity:
    mode: warn
    require_plan_lines: 60
  plan-review:
    mode: block
    require_plan_lines: 60
    output: docs/generated/plan-review.md
"""


@pytest.mark.req("plan-workflow/planning-status-surfaces-unconfigured-repos-missing-steps-and-clean-ready-branches")
def test_planning_status_unconfigured_tier1_and_ready_tier0(tmp_path, capsys):
    # 1. Unconfigured repo with legacy docs/architecture/GOAL.md reports active_gates=0 and lists setup steps.
    bare = tmp_path / "bare"
    bare.mkdir()
    _git(bare, "init", "-q", "-b", "main")
    (bare / "lockstep.yaml").write_text("schema: lockstep.side.v1\n", encoding="utf-8")
    (bare / "docs" / "architecture").mkdir(parents=True)
    (bare / "docs" / "architecture" / "GOAL.md").write_text("# Legacy goal\n", encoding="utf-8")
    _git(bare, "add", "-A")
    _git(bare, "commit", "-q", "-m", "init")
    assert planning_main(["status", "--repo", str(bare), "--base", "main", "--json"]) == 0
    ev_bare = json.loads(capsys.readouterr().out)
    assert ev_bare["active_gates"] == []
    assert ev_bare["normative"]["goal"]["legacy"] == "docs/architecture/GOAL.md"
    assert any("Enable planning gates" in s for s in ev_bare["next_steps"])
    assert any("legacy docs/architecture/GOAL.md" in s for s in ev_bare["next_steps"])

    # 2. Tier 1 unapproved model.c4 edit reports tier=1 and actionable next steps.
    repo = _init_repo(tmp_path, "configured", _FULL_SIDE)
    (repo / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  api = package 'API' {}\n}\n", encoding="utf-8",
    )
    assert planning_main(["status", "--repo", str(repo), "--base", "main"]) == 0
    out_t1 = capsys.readouterr().out
    assert "tier=1" in out_t1 and "Source:" in out_t1 and "lockstep planning check --render" in out_t1

    # 3. Clean Tier 0 small fix reports ready to code with next_steps=0.
    r0 = _init_repo(tmp_path, "tier0", _FULL_SIDE)
    (r0 / "src" / "pkg" / "core.py").write_text("X = 2\n", encoding="utf-8")
    assert planning_main(["status", "--repo", str(r0), "--base", "main"]) == 0
    out_t0 = capsys.readouterr().out
    assert "Ready to code" in out_t0 and "next_steps=0 exit=0" in out_t0


@pytest.mark.req("plan-workflow/planning-check-renders-packets-respects-warn-vs-block-across-add-ons-and-fails-closed-on-invalid-base")
def test_planning_check_render_warn_vs_block_and_fail_closed_base(tmp_path, capsys):
    # 1. Triggered Tier 1 branch with Brian provenance fails before --render and passes with --render.
    r1 = _init_repo(tmp_path, "t1_render", _FULL_SIDE)
    (r1 / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  api = package 'API' {}\n}\n", encoding="utf-8",
    )
    (r1 / "docs" / "decisions" / "DECISIONS.md").write_text(
        (r1 / "docs" / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        + "\n### 2026-12-28 — Add API package\n- Source: Brian, 2026-12-28: \"approved\"\n",
        encoding="utf-8",
    )
    assert planning_main(["check", "--repo", str(r1), "--base", "main"]) == 1
    assert "stale-review-packet" in capsys.readouterr().out
    assert planning_main(["check", "--repo", str(r1), "--base", "main", "--render"]) == 0
    out_ok = capsys.readouterr().out
    assert "rendered=1 exit=0" in out_ok and (r1 / "docs" / "generated" / "plan-review.md").is_file()

    # 2. Tier 2 large diff with reversible Agent call in DECISIONS.md passes while plan-fidelity (warn) emits warning.
    r2 = _init_repo(tmp_path, "t2_warn", _FULL_SIDE)
    (r2 / "src" / "pkg" / "core.py").write_text("\n".join(f"V{i} = {i}" for i in range(70)) + "\n", encoding="utf-8")
    (r2 / "docs" / "decisions" / "DECISIONS.md").write_text(
        (r2 / "docs" / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        + "\nAgent call: confidence=high, reversible=true, reason=Refactor constants\n",
        encoding="utf-8",
    )
    assert planning_main(["check", "--repo", str(r2), "--base", "main", "--render", "--json"]) == 0
    ev2 = json.loads(capsys.readouterr().out)
    assert ev2["blocking"] == [] and any(w["gate"] == "plan-fidelity" for w in ev2["warnings"])

    # 3. Broken glossary fails planning check with exit 1.
    (r2 / "docs" / "model" / "glossary.yaml").write_text(
        "schema: lockstep.glossary.v1\nterms:\n  spec:\n    kind: artifact\n    definition: Clash.\n    source: 'Brian, 2026-12-28'\n",
        encoding="utf-8",
    )
    assert planning_main(["check", "--repo", str(r2), "--base", "main"]) == 1
    assert "redefines-shared" in capsys.readouterr().out

    # 4. Invalid --base fails closed with exit 2 even when plan-review is off, and --json emits valid JSON.
    r_off = _init_repo(tmp_path, "off_base", "schema: lockstep.side.v1\n")
    assert planning_main(["check", "--repo", str(r_off), "--base", "nonexistent-ref"]) == 2
    assert planning_main(["status", "--repo", str(r_off), "--base", "nonexistent-ref"]) == 2
    capsys.readouterr()
    assert planning_main(["check", "--repo", str(r_off), "--base", "nonexistent-ref", "--json"]) == 2
    err_json = json.loads(capsys.readouterr().out)
    assert err_json["exit"] == 2 and "error" in err_json

    # 5. Offline plan-fidelity require_plan_lines threshold still blocks in planning check when mode is off.
    off_thresh = "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_plan_lines: 10\n"
    r_thr = _init_repo(tmp_path, "off_thresh", off_thresh)
    (r_thr / "src" / "pkg" / "core.py").write_text("\n".join(f"L{i} = {i}" for i in range(15)) + "\n", encoding="utf-8")
    assert planning_main(["check", "--repo", str(r_thr), "--base", "main"]) == 1
    assert "missing-plan" in capsys.readouterr().out

    # 6. refresh_addon_projections skips plan-review cleanly when a repo has no origin/main remote (zero errors).
    from aes_addons.semantic_spectrum.plan_workflow import refresh_addon_projections

    r_local = _init_repo(tmp_path, "local_only", "schema: lockstep.side.v1\naddons:\n  plan-review:\n    mode: block\n")
    rewritten, errors = refresh_addon_projections(r_local)
    assert errors == [] and rewritten == []


@pytest.mark.req("plan-workflow/planning-check-renders-packets-respects-warn-vs-block-across-add-ons-and-fails-closed-on-invalid-base")
@pytest.mark.parametrize("settings, section", [
    ("mode: off\n    require_plan_lines: 60", "Deliverables"),
    ("mode: block\n    require_plan: true\n    require_code_vs_agent: true", "Code vs. Agent Boundaries"),
])
def test_active_plan_matches_pre_push(tmp_path: Path, settings: str, section: str) -> None:
    from aes_addons.plan_fidelity.plan_contract import pre_push_check

    repo = _init_repo(tmp_path, "parity", f"schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    {settings}\n")
    plan = repo / "docs/planning/task-plan.md"
    plan.parent.mkdir()
    body = "## Verbatim request\nChange X\n## Shortcuts / Left Out\nNone\n"
    if section != "Deliverables":
        body += "## Deliverables\nSet X to two\n"
    plan.write_text(body, encoding="utf-8")
    _git(repo, "add", ".")
    args = ["check", "--repo", str(repo), "--base", "main"]
    assert planning_main(args) == pre_push_check(repo, "main") == 0
    (repo / "src/pkg/core.py").write_text("X = 2\n", encoding="utf-8")
    assert planning_main(args) == pre_push_check(repo, "main") == 1
    plan.write_text(body + f"## {section}\nSet X in code\n", encoding="utf-8")
    assert planning_main(args) == pre_push_check(repo, "main") == 0
