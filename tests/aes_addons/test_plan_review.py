"""Tests for `src/aes_addons/semantic_spectrum/plan_review.py` (`lockstep plan-review`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from aes_addons.semantic_spectrum.plan_review import main as plan_review_main
from lockstep.guard_domain import edit_guard


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        check=True, capture_output=True, text=True,
    )


def _init_repo(tmp_path: Path, name: str) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / ".gitignore").write_text("docs/generated/plan-review.md\n", encoding="utf-8")
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "governed:\n  - src/pkg/\n"
        "guard:\n  mode: warn\n  derived_targets: block\n"
        "addons:\n"
        "  semantic-spectrum:\n"
        "    mode: block\n"
        "    glossary: docs/model/glossary.yaml\n"
        "    rungs:\n"
        "      glossary: on\n"
        "      architecture: on\n"
        "  plan-review:\n"
        "    mode: block\n"
        "    require_plan_lines: 60\n"
        "    output: docs/generated/plan-review.md\n",
        encoding="utf-8",
    )
    (repo / "docs" / "architecture").mkdir(parents=True)
    (repo / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  ui = package 'UI' {}\n  ui -> core 'calls'\n}\n",
        encoding="utf-8",
    )
    (repo / "docs" / "model").mkdir(parents=True)
    (repo / "docs" / "model" / "glossary.yaml").write_text(
        "schema: lockstep.glossary.v1\nterms:\n  widget:\n    kind: artifact\n    definition: A widget.\n    source: 'Brian, 2026-12-28'\n",
        encoding="utf-8",
    )
    (repo / "docs" / "decisions").mkdir(parents=True)
    (repo / "docs" / "decisions" / "DECISIONS.md").write_text(
        "# Decisions\n\n### 2026-12-01 — Old settled decision\n- Source: Brian, 2026-12-01: 'old'\n",
        encoding="utf-8",
    )
    (repo / "docs" / "planning").mkdir(parents=True)
    (repo / "docs" / "planning" / "open-questions.json").write_text(
        json.dumps({
            "questions": [
                {"id": "Q71", "short": "Live dogfood", "status": "open", "sources": ["lockstep.yaml", "docs/model/glossary.yaml"]},
                {"id": "Q99", "short": "Explicit blocker", "status": "open", "blocks_paths": ["src/pkg/blocked.py"]},
            ]
        }),
        encoding="utf-8",
    )
    (repo / "src" / "pkg").mkdir(parents=True)
    (repo / "src" / "pkg" / "core.py").write_text("X = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "checkout", "-q", "-b", "feat/work")
    return repo


@pytest.mark.req("plan-review/untriggered-fixes-pass-silently-and-triggered-tier-1-and-tier-2-branches-render-and-pass-with-committed-provenance")
def test_untriggered_and_triggered_tier1_tier2_pass_and_guard_protects_output(tmp_path, capsys):
    repo = _init_repo(tmp_path, "pass_repo")

    # 1. Small 5-line bugfix stays silent with no plan-review.md (and Q71 descriptive sources do not block).
    (repo / "src" / "pkg" / "core.py").write_text("X = 2\nY = 3\n", encoding="utf-8")
    assert plan_review_main(["check", "--repo", str(repo), "--base", "main"]) == 0
    assert "triggered=0" in capsys.readouterr().out

    # 2. Tier 2 large diff (>60 lines) passes with explicit reversible Agent call in docs/planning/task-plan.md.
    (repo / "src" / "pkg" / "core.py").write_text("\n".join(f"V{i} = {i}" for i in range(70)) + "\n", encoding="utf-8")
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\nAgent call: confidence=high, reversible=true, reason=Pure refactor of core constants\n",
        encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(repo), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(repo), "--base", "main"]) == 0
    assert "triggered=1 tier=2 stale=0 findings=0 exit=0" in capsys.readouterr().out

    # 3. Tier 1 branch editing model.c4 + glossary + new spec with Source: Brian passes and renders colorblind-safe Mermaid.
    (repo / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  ui = package 'UI' {}\n  api = package 'API' {}\n  ui -> core 'calls'\n  api -> core 'reads'\n}\n",
        encoding="utf-8",
    )
    (repo / "docs" / "model" / "glossary.yaml").write_text(
        "schema: lockstep.glossary.v1\nterms:\n"
        "  widget:\n    kind: artifact\n    definition: A widget.\n    source: 'Brian, 2026-12-28'\n"
        "  gateway:\n    kind: mechanism\n    definition: API gateway.\n    source: 'Brian, 2026-12-28'\n",
        encoding="utf-8",
    )
    (repo / "openspec" / "specs" / "api").mkdir(parents=True)
    (repo / "openspec" / "specs" / "api" / "spec.md").write_text(
        "# api\n\n### Requirement: Serve API\nServe it.\n\nSource: Brian, 2026-12-28: \"approved\"\n",
        encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(repo), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(repo), "--base", "main"]) == 0
    assert "triggered=1 tier=1 stale=0 findings=0 exit=0" in capsys.readouterr().out

    rendered = (repo / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "[ADDED]" in rendered and "#2563eb" in rendered and "#d97706" in rendered and "`gateway`" in rendered

    # 4. edit_guard denies direct hand-edits to gitignored docs/generated/plan-review.md.
    verdict = edit_guard.decide({
        "cwd": str(repo), "tool_name": "Write",
        "tool_input": {"file_path": str(repo / "docs/generated/plan-review.md"), "content": "hand edit\n"},
    })
    assert verdict is not None and verdict["hookSpecificOutput"]["permissionDecision"] == "deny"

    # 5. Deleted model.c4 nodes and deleted glossary terms render as [REMOVED] in the review packet.
    r_del = _init_repo(tmp_path, "del_repo")
    (r_del / "docs" / "architecture" / "model.c4").write_text("model {\n  core = package 'Core' {}\n}\n", encoding="utf-8")
    (r_del / "docs" / "model" / "glossary.yaml").write_text("schema: lockstep.glossary.v1\nterms: {}\n", encoding="utf-8")
    (r_del / "docs" / "decisions" / "DECISIONS.md").write_text(
        (r_del / "docs" / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        + "\n### 2026-12-28 — Prune unused UI and widget\n- Source: Brian, 2026-12-28: \"approved\"\n",
        encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(r_del), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r_del), "--base", "main"]) == 0
    del_packet = (r_del / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "## Architecture Diff" in del_packet and "UI [REMOVED]" in del_packet
    assert "## Glossary Changes" in del_packet and "| REMOVED | `widget` |" in del_packet


@pytest.mark.req("plan-review/negative-controls-refuse-stale-packet-missing-tier-1-approval-inferred-new-spec-irreversible-agent-call-and-explicitly-linked-open-question")
def test_negative_controls_refuse_every_plan_review_violation(tmp_path, capsys):
    # 1. Tier 1 model.c4 edit with only historical DECISIONS.md and missing packet fails both rules.
    r1 = _init_repo(tmp_path, "neg1")
    (r1 / "docs" / "architecture" / "model.c4").write_text(
        "model {\n  core = package 'Core' {}\n  ui = package 'UI' {}\n  x = package 'X' {}\n  ui -> core 'calls'\n}\n",
        encoding="utf-8",
    )
    assert plan_review_main(["check", "--repo", str(r1), "--base", "main", "--json"]) == 1
    rules1 = {f["rule"] for f in json.loads(capsys.readouterr().out)["findings"]}
    assert {"missing-human-approval", "stale-review-packet"}.issubset(rules1)

    # 2. New spec with `Source: inferred by agent` + explicit Open-question: Q99 citation both fail.
    r2 = _init_repo(tmp_path, "neg2")
    (r2 / "openspec" / "specs" / "newcap").mkdir(parents=True)
    (r2 / "openspec" / "specs" / "newcap" / "spec.md").write_text(
        "# newcap\n\n### Requirement: Guess feature\nGuessed.\n\nSource: inferred by agent\nOpen-question: Q99\n",
        encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(r2), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r2), "--base", "main", "--json"]) == 1
    rules2 = {f["rule"] for f in json.loads(capsys.readouterr().out)["findings"]}
    assert {"new-spec-unapproved", "open-question-unresolved", "missing-human-approval"}.issubset(rules2)

    # 3. Tier 2 large diff with `reversible: false` escalates to Tier 1 and fails without Brian approval.
    r3 = _init_repo(tmp_path, "neg3")
    (r3 / "src" / "pkg" / "core.py").write_text("\n".join(f"V{i} = {i}" for i in range(70)) + "\n", encoding="utf-8")
    (r3 / "docs" / "planning" / "task-plan.md").write_text(
        "# Plan\nAgent call: confidence=high, reversible=false, reason=Schema drop\n", encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(r3), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r3), "--base", "main", "--json"]) == 1
    assert "missing-human-approval" in {f["rule"] for f in json.loads(capsys.readouterr().out)["findings"]}

    # 4. Warn mode exits 0 with warning; bad config (underscore typo or bool require_plan_lines) exits 2.
    (r3 / "lockstep.yaml").write_text(
        (r3 / "lockstep.yaml").read_text(encoding="utf-8").replace("mode: block", "mode: warn"), encoding="utf-8",
    )
    assert plan_review_main(["check", "--repo", str(r3), "--base", "main"]) == 0
    assert "warning: plan-review" in capsys.readouterr().out

    (r3 / "lockstep.yaml").write_text("schema: lockstep.side.v1\naddons:\n  plan_review:\n    mode: block\n", encoding="utf-8")
    assert plan_review_main(["check", "--repo", str(r3), "--base", "main"]) == 2
    (r3 / "lockstep.yaml").write_text("schema: lockstep.side.v1\naddons:\n  plan-review:\n    mode: block\n    require_plan_lines: true\n", encoding="utf-8")
    assert plan_review_main(["check", "--repo", str(r3), "--base", "main"]) == 2

    # 5. Missing/invalid --base fails closed with exit 2 (never silently triggered=0 exit=0).
    assert plan_review_main(["check", "--repo", str(r1), "--base", "nonexistent-ref"]) == 2
    assert plan_review_main(["check", "--repo", str(r1)]) == 2  # no origin/main in local fixture
    capsys.readouterr()

    # 6. Governance-weakening triggers Tier 1 for profile full->lean, deleted max_prod_lines, and downgraded maintainability/addons modes.
    r4 = _init_repo(tmp_path, "neg_gov")
    (r4 / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nprofile: full\n"
        "maintainability:\n  max_prod_lines: 1000\n  total_mode: block\n  unused_mode: block\n"
        "addons:\n  semantic-spectrum:\n    mode: block\n  plan-review:\n    mode: block\n",
        encoding="utf-8",
    )
    _git(r4, "checkout", "-q", "main")
    (r4 / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nprofile: full\n"
        "maintainability:\n  max_prod_lines: 1000\n  total_mode: block\n  unused_mode: block\n"
        "addons:\n  semantic-spectrum:\n    mode: block\n  plan-review:\n    mode: block\n",
        encoding="utf-8",
    )
    _git(r4, "commit", "-q", "-am", "strict-base")
    _git(r4, "checkout", "-q", "-B", "feat/weaken")
    (r4 / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nprofile: lean\n"
        "maintainability:\n  total_mode: report\n  unused_mode: off\n"
        "addons:\n  semantic-spectrum:\n    mode: off\n  plan-review:\n    mode: block\n",
        encoding="utf-8",
    )
    assert plan_review_main(["check", "--repo", str(r4), "--base", "main", "--json"]) == 1
    ev4 = json.loads(capsys.readouterr().out)
    assert ev4["triggered"] is True and ev4["tier"] == 1
    assert "missing-human-approval" in {f["rule"] for f in ev4["findings"]}
