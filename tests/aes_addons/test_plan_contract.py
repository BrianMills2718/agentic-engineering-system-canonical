"""Tests for `aes_addons.plan_fidelity.plan_contract` (config validation, failure modes, offline line threshold)."""

from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

from aes_addons.plan_fidelity.plan_contract import main, pre_push_check


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "demo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "T")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nprofile: lean\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    _git(repo, "checkout", "-b", "feat/work")
    return repo


@pytest.mark.req("plan-contract/missing-config-defaults-to-off-and-invalid-or-typo-keys-fail-closed")
def test_missing_config_defaults_to_off_and_invalid_or_typo_keys_fail_closed(tmp_path: Path, capsys) -> None:
    repo = _make_repo(tmp_path)

    # Absent section -> off, exit 0
    assert pre_push_check(repo, "main") == 0
    assert main(["check", "--repo", str(repo), "--base", "main"]) == 0
    assert "skipped (off)" in capsys.readouterr().out

    # Unquoted `mode: off` (PyYAML parses as False) -> off, exit 0
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n", encoding="utf-8")
    assert pre_push_check(repo, "main") == 0

    # Underscore typo fails closed with exit 2
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\naddons:\n  plan_fidelity:\n    mode: block\n", encoding="utf-8")
    assert pre_push_check(repo, "main") == 2
    assert "addons.plan-fidelity" in capsys.readouterr().err

    # Unknown sub-key fails closed with exit 2
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    bogus: 1\n", encoding="utf-8")
    assert pre_push_check(repo, "main") == 2
    assert "unknown key" in capsys.readouterr().err

    # Negative or boolean require_plan_lines, non-boolean require_failure_modes, and retired LLM keys fail closed with exit 2
    for bad in (
        "require_plan_lines: -1",
        "require_plan_lines: true",
        "require_failure_modes: yes_please",
        "model: meta/muse-ember-1.1",
        "api_base: https://example.invalid/v1",
    ):
        (repo / "lockstep.yaml").write_text(f"schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    {bad}\n", encoding="utf-8")
        assert pre_push_check(repo, "main") == 2, bad


@pytest.mark.req("plan-contract/init-scaffolds-a-valid-task-plan-template-and-check-plan-rejects-unfilled-fenced-stale-or-missing-failure-modes-plans")
def test_init_scaffolds_failure_modes_and_check_plan_validates_offline(tmp_path: Path, capsys) -> None:
    repo = _make_repo(tmp_path)

    # Init scaffolds task-plan.md including optional Failure modes & controls and refuses overwrite without --force
    assert main(["init", "--repo", str(repo), "--ask", "Add CSV export"]) == 0
    plan = repo / "docs" / "planning" / "task-plan.md"
    assert plan.is_file() and "## Failure modes & controls" in plan.read_text(encoding="utf-8")
    assert main(["init", "--repo", str(repo), "--ask", "Second ask"]) == 1

    # Unfilled placeholder template fails check-plan
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 1
    assert "unfilled" in capsys.readouterr().out

    # Filled deliverables + shortcuts passes with optional failure modes placeholder left alone when require_failure_modes is false
    plan.write_text(
        "# Task Plan\n\n## Verbatim request\nAdd CSV export.\n\n## Deliverables\n- Write `export_csv()` with test.\n\n"
        "## Shortcuts / Left Out\n- No Excel export.\n\n"
        "## Failure modes & controls\n- <optional: list concrete failure modes and controls, or write None>\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 0

    # Turning on require_failure_modes rejects placeholder failure modes and accepts concrete entries
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_failure_modes: true\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 1
    assert "Failure modes & controls" in capsys.readouterr().out
    plan.write_text(
        "# Task Plan\n\n## Verbatim request\nAdd CSV export.\n\n## Deliverables\n- Write `export_csv()` with test.\n\n"
        "## Shortcuts / Left Out\n- No Excel export.\n\n"
        "## Failure modes & controls\n- Commas in values -> use csv.writer quoting.\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 0
    assert "findings=0 exit=0" in capsys.readouterr().out

    # Fenced headings spoof fails check-plan
    plan.write_text(
        "# Task Plan\n\n```md\n## Verbatim request\nAdd CSV\n## Deliverables\n- csv\n## Shortcuts / Left Out\n- None\n## Failure modes & controls\n- None\n```\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 1

    # Stale untouched base-branch plan is rejected, and `init --ask` refreshes it without --force
    _git(repo, "checkout", "main")
    (repo / "docs" / "planning").mkdir(parents=True, exist_ok=True)
    plan.write_text(
        "# Task Plan\n\n## Verbatim request\nOld ask.\n\n## Deliverables\n- Old work.\n\n## Shortcuts / Left Out\n- None.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "docs/planning/task-plan.md")
    _git(repo, "commit", "-m", "land old task plan")
    _git(repo, "checkout", "-b", "feat/second")
    (repo / "src" / "app.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
    _git(repo, "commit", "-am", "change without updating task plan")
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 1
    assert "missing-plan" in capsys.readouterr().out
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_plan: true\n",
        encoding="utf-8",
    )
    assert pre_push_check(repo, "main") == 1
    assert main(["init", "--repo", str(repo), "--base", "main", "--ask", "Fresh second ask"]) == 0
    assert "Fresh second ask" in plan.read_text(encoding="utf-8")
    assert main(["init", "--repo", str(repo), "--base", "main", "--ask", "Clobber attempt"]) == 1


@pytest.mark.req("plan-contract/substantive-diffs-at-or-above-require-plan-lines-require-an-active-branch-plan-offline-while-small-and-binary-diffs-skip")
def test_require_plan_lines_threshold_offline_and_binary_safe(tmp_path: Path, capsys) -> None:
    repo = _make_repo(tmp_path)
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_plan_lines: 10\n",
        encoding="utf-8",
    )
    _git(repo, "checkout", "-B", "main")
    _git(repo, "commit", "-am", "set require_plan_lines")
    _git(repo, "checkout", "-b", "feat/threshold")

    # Small 3-line edit (<10) skips cleanly
    (repo / "src" / "app.py").write_text("def greet():\n    return 'hi'\n\ndef tiny():\n    return 1\n", encoding="utf-8")
    assert pre_push_check(repo, "main") == 0
    assert "skipped=no-active-plan" in capsys.readouterr().out

    # Untracked binary file with many newlines is ignored by line counter
    (repo / "blob.bin").write_bytes(b"\x89PNG\x00" + b"abc\n" * 50)
    assert pre_push_check(repo, "main") == 0
    (repo / "blob.bin").unlink()

    # Substantive 12-line authored addition triggers offline refusal in mode: off (zero network calls)
    (repo / "src" / "feature.py").write_text("\n".join(f"x_{i} = {i}" for i in range(12)) + "\n", encoding="utf-8")
    assert pre_push_check(repo, "main") == 1
    out = capsys.readouterr().out
    assert "missing-plan" in out and "require_plan_lines=10" in out

    # In warn mode, warns and returns 0
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: warn\n    require_plan_lines: 10\n",
        encoding="utf-8",
    )
    assert pre_push_check(repo, "main") == 0
    assert "warning: plan-fidelity missing active branch plan" in capsys.readouterr().out

    # Adding a valid filled branch task plan satisfies offline mode: off + require_plan_lines: 10 cleanly
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_plan_lines: 10\n",
        encoding="utf-8",
    )
    (repo / "docs" / "planning").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nAdd feature.\n\n## Deliverables\n- Add src/feature.py.\n\n## Shortcuts / Left Out\n- None.\n",
        encoding="utf-8",
    )
    assert pre_push_check(repo, "main") == 0
    assert "check-plan" in capsys.readouterr().out


def test_require_code_vs_agent_opt_in_validation(tmp_path: Path, capsys) -> None:
    repo = _make_repo(tmp_path)
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: block\n    require_plan: true\n    require_code_vs_agent: true\n",
        encoding="utf-8",
    )
    _git(repo, "checkout", "-B", "main")
    _git(repo, "commit", "-am", "enable require_code_vs_agent")
    _git(repo, "checkout", "-b", "feat/cva")
    (repo / "src" / "app.py").write_text("def greet():\n    return 'cva'\n", encoding="utf-8")

    # Scaffold includes ## Code vs. Agent Boundaries; unfilled placeholder fails when require_code_vs_agent: true.
    assert main(["init", "--repo", str(repo), "--ask", "Add boundary check"]) == 0
    plan = (repo / "docs" / "planning" / "task-plan.md").read_text(encoding="utf-8")
    assert "## Code vs. Agent Boundaries" in plan
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nAdd boundary check.\n\n## Deliverables\n- Add check.\n\n## Shortcuts / Left Out\n- None.\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 1
    assert "Code vs. Agent Boundaries" in capsys.readouterr().out

    # Filling ## Code vs. Agent Boundaries passes cleanly.
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nAdd boundary check.\n\n## Deliverables\n- Add check.\n\n"
        "## Shortcuts / Left Out\n- None.\n\n## Code vs. Agent Boundaries\n- Programmatic: config validation.\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 0

    # Non-boolean require_code_vs_agent fails closed with exit 2.
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: block\n    require_code_vs_agent: maybe\n",
        encoding="utf-8",
    )
    assert main(["check-plan", "--repo", str(repo), "--base", "main"]) == 2


def test_plan_fidelity_module_entrypoint_and_fenced_sections() -> None:
    import sys
    from aes_addons.plan_fidelity.plan_contract import _extract_sections

    res = subprocess.run([sys.executable, "-m", "aes_addons.plan_fidelity", "--help"], capture_output=True, text=True, check=False)
    assert res.returncode == 0 and "check-plan" in res.stdout
    secs = _extract_sections("# Task Plan\n\n## Deliverables\n```md\n## Fake\n```still-inside\n```\n- Real item\n")
    assert "fake" not in secs and "- Real item" in secs["deliverables"]


def test_early_planning_and_pre_push_agree_on_small_incomplete_and_code_vs_agent_plans(tmp_path: Path) -> None:
    from aes_addons.semantic_spectrum.plan_workflow import _eval_fidelity, main as planning_main

    repo = _make_repo(tmp_path)
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\naddons:\n  plan-fidelity:\n    mode: off\n    require_plan_lines: 60\n    require_code_vs_agent: true\n",
        encoding="utf-8",
    )
    _git(repo, "checkout", "-B", "main")
    _git(repo, "commit", "-am", "configure threshold and code_vs_agent")
    _git(repo, "checkout", "-b", "feat/parity")
    args = ["check", "--repo", str(repo), "--base", "main"]

    # A draft with no authored changes must not block either entry point.
    (repo / "docs" / "planning").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nSmall change.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "docs/planning/task-plan.md")
    assert planning_main(args) == pre_push_check(repo, "main") == 0

    # 1. One added line plus the same draft must fail both checks.
    (repo / "src" / "app.py").write_text("def greet():\n    return 'one line'\n", encoding="utf-8")
    ev1 = _eval_fidelity(repo, "main")
    assert ev1["triggered"] is True and ev1["findings"]
    assert planning_main(args) == pre_push_check(repo, "main") == 1

    # 2. Missing Code vs. Agent Boundaries: BOTH early planning and pre-push reject it.
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nSmall change.\n\n## Deliverables\n- Change greet.\n\n## Shortcuts / Left Out\n- None.\n",
        encoding="utf-8",
    )
    ev2 = _eval_fidelity(repo, "main")
    assert any("Code vs. Agent Boundaries" in f["reason"] for f in ev2["findings"])
    assert planning_main(args) == pre_push_check(repo, "main") == 1

    # 3. Complete plan with Code vs. Agent Boundaries: BOTH accept it.
    (repo / "docs" / "planning" / "task-plan.md").write_text(
        "# Task Plan\n\n## Verbatim request\nSmall change.\n\n## Deliverables\n- Change greet.\n\n"
        "## Shortcuts / Left Out\n- None.\n\n## Code vs. Agent Boundaries\n- Programmatic: unit test.\n",
        encoding="utf-8",
    )
    ev3 = _eval_fidelity(repo, "main")
    assert ev3["triggered"] is True and ev3["findings"] == []
    assert planning_main(args) == pre_push_check(repo, "main") == 0

