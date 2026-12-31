"""Tests for `src/aes_addons/semantic_spectrum/plan_workflow.py` (`lockstep planning status|check`)."""

from __future__ import annotations

import json
from pathlib import Path
from runpy import run_path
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


@pytest.mark.req("plan-workflow/planning-status-separates-configured-findings-from-file-inventory")
def test_planning_status_separates_findings_from_inventory(tmp_path, capsys):
    # 1. Unconfigured repo with legacy docs/architecture/GOAL.md retains legacy information without setup steps.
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
    assert ev_bare["next_steps"] == ev_bare["blocking"] == ev_bare["warnings"] == []
    assert planning_main(["status", "--repo", str(bare), "--base", "main"]) == 0
    plain = capsys.readouterr().out
    assert "No planning checks enabled." in plain and "legacy docs/architecture/GOAL.md" in plain
    assert "Enable planning" not in plain and "Add missing" not in plain and "passed" not in plain

    # 2. Tier 1 unapproved model.c4 edit reports tier=1 and actionable next steps.
    repo = _init_repo(tmp_path, "configured", _FULL_SIDE)
    (repo / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  api = package 'API' {}\n}\n", encoding="utf-8",
    )
    assert planning_main(["status", "--repo", str(repo), "--base", "main"]) == 0
    out_t1 = capsys.readouterr().out
    assert "Worked example:" in out_t1 and "Confirmed review:" in out_t1
    assert "[plan-review/block]" in out_t1 and "tier=1" in out_t1 and "Source:" in out_t1 and "lockstep planning check --render" in out_t1

    # 3. Clean Tier 0 reports the scope of checks even when an unrelated document is absent.
    r0 = _init_repo(tmp_path, "tier0", _FULL_SIDE)
    (r0 / "docs" / "decisions" / "DECISIONS.md").unlink()
    (r0 / "src" / "pkg" / "core.py").write_text("X = 2\n", encoding="utf-8")
    assert planning_main(["status", "--repo", str(r0), "--base", "main"]) == 0
    out_t0 = capsys.readouterr().out
    assert "docs/decisions/DECISIONS.md" in out_t0 and "next_steps=0 exit=0" in out_t0
    assert "Configured planning checks passed." in out_t0 and "Ready to code" not in out_t0


@pytest.mark.req("plan-workflow/planning-status-separates-configured-findings-from-file-inventory")
def test_edit_time_guard_alone_never_claims_it_ran(tmp_path, capsys):
    repo = _init_repo(tmp_path, "guard", "guard:\n  spec_first: block\n")
    assert planning_main(["status", "--repo", str(repo), "--base", "main"]) == 0
    out = capsys.readouterr().out
    assert "guard.spec_first" in out and "edit time" in out and "passed" not in out


@pytest.mark.req("plan-workflow/review-size-triggers-cannot-certify-delivery")
@pytest.mark.parametrize("mode", ["warn", "block"])
def test_review_size_and_export_outcomes_are_independent(tmp_path, capsys, mode):
    repo = _init_repo(tmp_path, mode, f"addons:\n  plan-review:\n    mode: {mode}\n")
    src = repo / "src" / "pkg" / "core.py"
    baseline = "def export(rows): return rows\n"
    src.write_text(baseline, encoding="utf-8")
    _git(repo, "commit", "-am", "Existing export")
    args = ["--repo", str(repo), "--base", "HEAD"]
    for content, expected, tier in (
        (baseline + "# note\n" * 60, [1, 2, 3], 0),
        (baseline + "# note\n" * 61, [1, 2, 3], 2),
        ("def export(rows): return rows[:2]\n", [1, 2], 0),
    ):
        src.write_text(content, encoding="utf-8")
        assert run_path(str(src))["export"]([1, 2, 3]) == expected
        assert planning_main(["status", *args]) == 0
        status = capsys.readouterr().out
        assert f"tier={tier}" in status and "Ready to code" not in status
        if tier == 2:
            assert f"[plan-review/{mode}]" in status
            if mode == "warn":
                assert "BLOCKED" not in status
        else:
            assert "Configured planning checks passed." in status
        assert planning_main(["check", *args]) == int(tier == 2 and mode == "block")
        capsys.readouterr()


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
    from aes_addons.semantic_spectrum.plan_review import _evaluate

    with (r1 / "docs/decisions/DECISIONS.md").open("a", encoding="utf-8") as f:
        f.write("- Worked example: The API package owns request handling.\n")
    key = _evaluate(r1, "main")["review_key"]
    with (r1 / "docs/decisions/DECISIONS.md").open("a", encoding="utf-8") as f:
        f.write(f"- Confirmed review: {key}\n")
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
