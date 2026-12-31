"""Tests for `src/aes_addons/semantic_spectrum/plan_review.py` (`lockstep plan-review`)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from aes_addons.semantic_spectrum.plan_review import _evaluate, main as plan_review_main
from lockstep.guard_domain import edit_guard


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        check=True, capture_output=True, text=True,
    )


def _confirm(repo: Path, example: str) -> None:
    decision = repo / "docs/decisions/DECISIONS.md"
    with decision.open("a", encoding="utf-8") as f:
        f.write(f'\n- Source: Brian, 2026-12-31: "yes"\n- Worked example: {example}\n')
    key = _evaluate(repo, "main")["review_key"]
    with decision.open("a", encoding="utf-8") as f:
        f.write(f"- Confirmed review: {key}\n")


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
    _confirm(repo, "An API request reads core data.")
    assert plan_review_main(["render", "--repo", str(repo), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(repo), "--base", "main"]) == 0
    assert "triggered=1 tier=1 stale=0 findings=0 exit=0" in capsys.readouterr().out

    rendered = (repo / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "## What to check (~60-second review)" in rendered
    assert rendered.index("## What to check") < rendered.index("## Triggers & Authority")
    assert "**Behavior specs:** added `api`" in rendered
    assert "**Architecture boundaries:** added 1 component(s) (`API`)" in rendered
    assert "**Glossary terms:** added `gateway`" in rendered
    assert "[ADDED]" in rendered and "#2563eb" in rendered and "#d97706" in rendered and "`gateway`" in rendered

    # 4. edit_guard denies direct hand-edits to gitignored docs/generated/plan-review.md.
    verdict = edit_guard.decide({
        "cwd": str(repo), "tool_name": "Write",
        "tool_input": {"file_path": str(repo / "docs/generated/plan-review.md"), "content": "hand edit\n"},
    })
    assert verdict is not None and verdict["hookSpecificOutput"]["permissionDecision"] == "deny"

    # 5. Deleted model.c4 nodes and deleted glossary terms render as [REMOVED] in the review packet,
    #    and Goal/Decisions bullets surface in the top What to check summary.
    r_del = _init_repo(tmp_path, "del_repo")
    (r_del / "docs" / "GOAL.md").write_text("# Goal\nNarrow focus.\n", encoding="utf-8")
    (r_del / "docs" / "architecture" / "model.c4").write_text("model {\n  core = package 'Core' {}\n}\n", encoding="utf-8")
    (r_del / "docs" / "model" / "glossary.yaml").write_text("schema: lockstep.glossary.v1\nterms: {}\n", encoding="utf-8")
    (r_del / "docs" / "decisions" / "DECISIONS.md").write_text(
        (r_del / "docs" / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        + "\n### 2026-12-28 — Prune unused UI and widget\n- Source: Brian, 2026-12-28: \"approved\"\n",
        encoding="utf-8",
    )
    _confirm(r_del, "The widget no longer appears in navigation.")
    assert plan_review_main(["render", "--repo", str(r_del), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r_del), "--base", "main"]) == 0
    del_packet = (r_del / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "**Goal changed:**" in del_packet and 'Prune unused UI and widget' in del_packet
    assert "## Architecture Diff" in del_packet and "UI [REMOVED]" in del_packet
    assert "## Glossary Changes" in del_packet and "| REMOVED | `widget` |" in del_packet

    # 6. Large model.c4 (>8 nodes) renders a focused zoomed view capped to <=8 displayed nodes.
    r_big = _init_repo(tmp_path, "big_c4")
    _git(r_big, "checkout", "-q", "main")
    base_nodes = "\n".join(f"  n{i} = package 'Node {i}' {{}}" for i in range(1, 13))
    (r_big / "docs" / "architecture" / "model.c4").write_text(f"model {{\n{base_nodes}\n  n2 -> n1 'uses'\n}}\n", encoding="utf-8")
    _git(r_big, "commit", "-q", "-am", "large-c4")
    _git(r_big, "checkout", "-q", "-B", "feat/big-zoom")
    extra_nodes = "\n".join(f"  a{i} = package 'Added {i}' {{}}" for i in range(1, 11))
    (r_big / "docs" / "architecture" / "model.c4").write_text(
        f"model {{\n{base_nodes}\n{extra_nodes}\n  n2 -> n1 'uses'\n  a1 -> n1 'calls'\n}}\n", encoding="utf-8",
    )
    (r_big / "docs" / "decisions" / "DECISIONS.md").write_text(
        (r_big / "docs" / "decisions" / "DECISIONS.md").read_text(encoding="utf-8")
        + "\n### 2026-12-28 — Expand architecture\n- Source: Brian, 2026-12-28: \"approved\"\n",
        encoding="utf-8",
    )
    _confirm(r_big, "The new packages can read Node 1.")
    assert plan_review_main(["render", "--repo", str(r_big), "--base", "main"]) == 0
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r_big), "--base", "main"]) == 0
    big_pkt = (r_big / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "Focused zoomed view: showing 8 of 22 components" in big_pkt
    assert "more touched component(s) omitted" in big_pkt
    assert "see focused zoomed view below" in big_pkt
    assert "Node 9" not in big_pkt and "Node 10" not in big_pkt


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
    assert plan_review_main(["render", "--repo", str(r4), "--base", "main"]) == 0
    capsys.readouterr()
    assert "**Governance weakened:**" in (r4 / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert plan_review_main(["check", "--repo", str(r4), "--base", "main", "--json"]) == 1
    ev4 = json.loads(capsys.readouterr().out)
    assert ev4["triggered"] is True and ev4["tier"] == 1
    assert "missing-human-approval" in {f["rule"] for f in ev4["findings"]}

    # 7. Hand-editing the rendered What to check summary is caught as stale-review-packet.
    pkt_path = r4 / "docs" / "generated" / "plan-review.md"
    pkt_path.write_text(pkt_path.read_text(encoding="utf-8").replace("What to check", "All good"), encoding="utf-8")
    assert plan_review_main(["check", "--repo", str(r4), "--base", "main", "--json"]) == 1
    assert "stale-review-packet" in {f["rule"] for f in json.loads(capsys.readouterr().out)["findings"]}


def test_plan_review_locks_spec_examples_as_tier1_and_renders_output_scale(tmp_path: Path, capsys) -> None:
    r = _init_repo(tmp_path, "ex_lock")
    _git(r, "checkout", "-q", "main")
    (r / "openspec" / "specs" / "demo").mkdir(parents=True, exist_ok=True)
    spec = r / "openspec" / "specs" / "demo" / "spec.md"
    spec.write_text(
        "# Demo\n\n### Requirement: Split\nSplits.\n\nSource: Brian, 2026-12-30: \"ok\"\n\n"
        "#### Scenario: Basic\n\n| Case | Input | Expected |\n| --- | --- | --- |\n"
        "| Normal | `a. b.` | `2` |\n| Decimal | `-.5` | `1` |\n",
        encoding="utf-8",
    )
    _git(r, "add", "-A"); _git(r, "commit", "-qm", "base-examples")
    _git(r, "checkout", "-q", "-B", "feat/weaken-example")

    # Weakening an existing Example Table row triggers Tier 1 (blocked without Brian approval) and renders Spec Examples + Output & Scale Check.
    spec.write_text(spec.read_text(encoding="utf-8").replace("| Decimal | `-.5` | `1` |", "| Decimal | `-.5` | `2` |"), encoding="utf-8")
    (r / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Output & Scale Check\n\n- Checked 500 real sentences; 0 regressions.\n",
        encoding="utf-8",
    )
    assert plan_review_main(["render", "--repo", str(r), "--base", "main"]) == 0
    pkt = (r / "docs" / "generated" / "plan-review.md").read_text(encoding="utf-8")
    assert "## Spec Examples" in pkt and "| CHANGED | `demo/basic` | Decimal |" in pkt
    assert "## Output & Scale Check" in pkt and "Checked 500 real sentences" in pkt
    assert "**Spec examples:**" in pkt
    capsys.readouterr()
    assert plan_review_main(["check", "--repo", str(r), "--base", "main", "--json"]) == 1
    ev = json.loads(capsys.readouterr().out)
    assert ev["tier"] == 1 and "missing-human-approval" in {f["rule"] for f in ev["findings"]}


def test_plan_review_invalid_origin_main_fails_closed(tmp_path: Path, capsys) -> None:
    r = _init_repo(tmp_path, "no_origin")
    assert plan_review_main(["check", "--repo", str(r), "--base", "origin/main", "--json"]) == 2
    assert "not a valid commit" in capsys.readouterr().err


@pytest.mark.req("plan-review/a-changed-outcome-reopens-confirmation-while-unrelated-code-preserves-it")
def test_confirmation_scope(tmp_path: Path, capsys) -> None:
    repo = _init_repo(tmp_path, "approval")
    goal = repo / "docs/GOAL.md"
    dec = repo / "docs/decisions/DECISIONS.md"
    args = ["--repo", str(repo), "--base", "main"]
    goal.write_text("# Goal\nInclude all pages.\n", encoding="utf-8")
    dec.write_text(dec.read_text() + "\n### Export\n- Consequence: The third row is included.\n- Source: Brian, 2026-12-31: 'All pages'\n", encoding="utf-8")
    assert plan_review_main(["check", *args, "--json"]) == 1
    unconfirmed = json.loads(capsys.readouterr().out)
    assert "source recorded" in unconfirmed["authority"]
    assert "Brian-approved" not in unconfirmed["authority"]
    assert "missing-human-approval" in {x["rule"] for x in unconfirmed["findings"]}
    _confirm(repo, "Three matches export three rows, even with two visible.")
    assert plan_review_main(["render", *args]) == 0
    assert plan_review_main(["check", *args]) == 0
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "record agreement")
    (repo / "src/pkg/core.py").write_text("X = 2\n")
    confirmed = _evaluate(repo, "main")
    assert not confirmed["findings"]
    assert "Three matches export three rows" in confirmed["packet"]
    assert "**Proposed consequence:** The third row is included." in confirmed["packet"]
    goal.write_text("# Goal\nVisible page only.\n", encoding="utf-8")
    changed = _evaluate(repo, "main")
    assert changed["stale"] and changed["review_key"] != confirmed["review_key"]
    assert "Visible page only." in changed["packet"] and "Three matches export three rows" in changed["packet"]
    assert plan_review_main(["render", *args]) == 0
    assert plan_review_main(["check", *args]) == 1
    assert {f["rule"] for f in _evaluate(repo, "main")["findings"]} == {"missing-human-approval"}
    goal.write_text("# Goal\nInclude all pages.\n")
    original = dec.read_text()
    for token in ("Three matches", "### Export", "All pages"):
        dec.write_text(original.replace(token, token + " changed"))
        assert "missing-human-approval" in {f["rule"] for f in _evaluate(repo, "main")["findings"]}


@pytest.mark.req("plan-review/a-changed-outcome-reopens-confirmation-while-unrelated-code-preserves-it")
@pytest.mark.parametrize("record,rule", [
    ("Open-question: Q71", "open-question-unresolved"),
    ("Agent call: confidence=high, reversible=false, reason=remove data", "missing-human-approval"),
])
def test_small_consequential_edit_still_triggers(tmp_path: Path, record: str, rule: str) -> None:
    repo = _init_repo(tmp_path, "small")
    (repo / "src/pkg/core.py").write_text("X = 2\n")
    task = repo / "docs/planning/task-plan.md"
    task.write_text(f"```text\n{record}\n```\n")
    assert not _evaluate(repo, "main")["triggered"]
    task.write_text(record + "\n")
    ev = _evaluate(repo, "main")
    assert ev["tier"] == 1 and rule in {f["rule"] for f in ev["findings"]}


def test_small_edit_of_governed_path_with_unresolved_question(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "risk")
    (repo / "src/pkg/blocked.py").write_text("X = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add path")
    _git(repo, "branch", "-f", "main", "HEAD")
    (repo / "src/pkg/blocked.py").write_text("X = 2\n")
    ev = _evaluate(repo, "main")
    assert ev["tier"] == 1 and "open-question-unresolved" in {f["rule"] for f in ev["findings"]}


@pytest.mark.parametrize("break_at", ["file", "intervening text", "fence", "two records"])
def test_confirmation_requires_one_complete_local_record(tmp_path: Path, break_at: str) -> None:
    repo = _init_repo(tmp_path, "approval")
    (repo / "docs/GOAL.md").write_text("# Goal\nInclude all pages.\n")
    dec = repo / "docs/decisions/DECISIONS.md"
    spec = repo / "openspec/specs/demo/spec.md"
    spec.parent.mkdir(parents=True)
    source = "- Source: Brian, 2026-12-31: 'Export all'\n"
    example = "- Worked example: Three matching records export three rows.\n"
    first, second = source + example, ""
    if break_at == "file":
        first, second = source, example
    if break_at == "intervening text":
        first = source + "### A different decision\n" + example
    if break_at == "fence":
        first = "```text\n" + first + "CONFIRM\n```\n"
    if break_at == "two records":
        second = source + example
    dec.write_text(first)
    spec.write_text(second)
    key = _evaluate(repo, "main")["review_key"]
    record = f"- Confirmed review: {key}"
    if break_at == "fence":
        dec.write_text(first.replace("CONFIRM\n", ""))
        key = _evaluate(repo, "main")["review_key"]
        dec.write_text(first.replace("CONFIRM", f"- Confirmed review: {key}"))
    elif break_at != "file":
        dec.write_text(first + record + "\n")
    if second:
        spec.write_text(second + record + "\n")
    ev = _evaluate(repo, "main")
    assert key == ev["review_key"]
    assert "missing-human-approval" in {f["rule"] for f in ev["findings"]}


def test_changed_multiline_call_reopens_review(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "risk")
    task = repo / "docs/planning/task-plan.md"
    task.write_text("Agent call:\n- confidence: high\n- reversible: true\n- reason: local cache\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "cache")
    _git(repo, "branch", "-f", "main", "HEAD")
    task.write_text(task.read_text().replace("true", "false"))
    assert _evaluate(repo, "main")["tier"] == 1


def test_output_inspection_refreshes_packet_without_reopening_approval(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "approval")
    (repo / "docs/GOAL.md").write_text("# Goal\nInclude all pages.\n")
    _confirm(repo, "Three matching records export three rows.")
    ev = _evaluate(repo, "main")
    task = repo / "docs/planning/task-plan.md"
    task.write_text("<!-- lockstep status: generated by `lockstep check project`; do not edit -->\n"
                    "Generated links change after a refactor.\n<!-- /lockstep status -->\n"
                    "## Output & Scale Check\nInspected three rows.\n")
    after = _evaluate(repo, "main")
    assert ev["review_key"] == after["review_key"]
    assert ev["packet"] != after["packet"] and "Inspected three rows." in after["packet"]
    assert "missing-human-approval" not in {f["rule"] for f in after["findings"]}
