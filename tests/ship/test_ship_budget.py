"""Tests for ship's check time budget: setting parsing, slow-step naming, and an overrun on a deliberately slow check."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from lockstep import ship
from lockstep.ship_domain import ship_budget
from lockstep.plumbing.checks_config import ConfigError

REQ = "ship/report-a-merge-check-that-overruns-its-time-budget-and-name-its-slow-steps"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def _repo(tmp_path: Path, budget_yaml: str) -> tuple[Path, str]:
    """A repo whose `origin/main` holds a lockstep.yaml with the given text, and a branch one commit ahead."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    repo = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", str(origin), str(repo)], check=True, capture_output=True)
    for k, v in (("user.email", "t@example.com"), ("user.name", "t")):
        _git(repo, "config", k, v)
    (repo / "lockstep.yaml").write_text(budget_yaml, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "push", "-q", "origin", "HEAD:main")
    _git(repo, "fetch", "-q", "origin")
    _git(repo, "remote", "set-head", "origin", "main")
    (repo / "x.txt").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "work")
    return repo, _git(repo, "rev-parse", "HEAD")


@pytest.fixture(autouse=True)
def _quiet_ship(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHIP_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("SHIP_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("SHIP_CHECK_SLOTS", "0")
    monkeypatch.setattr(ship, "wait_for_memory", lambda *_a, **_k: None)
    monkeypatch.setattr(ship, "prepare_environment", lambda *_a, **_k: None)


@pytest.mark.req(REQ)
def test_defaults_and_valid_settings() -> None:
    assert ship_budget.parse_budget(None) == (120.0, "report")
    assert ship_budget.parse_budget({"ship": {"check_budget": {"seconds": 45, "mode": "block"}}}) == (45.0, "block")


@pytest.mark.req(REQ)
@pytest.mark.parametrize("section", [{"seconds": 0}, {"seconds": "9"}, {"seconds": True}, {"mode": "kill"}, {"secs": 5}, "fast"])
def test_bad_settings_are_refused(section: object) -> None:
    with pytest.raises(ConfigError):
        ship_budget.parse_budget({"ship": {"check_budget": section}})


@pytest.mark.req(REQ)
def test_slow_steps_name_the_line_before_each_long_gap() -> None:
    stamps = [(0.5, "static checks"), (1.0, "RESULT static ok"), (1.2, "running tests"), (31.2, "RESULT tests ok")]
    assert ship_budget.slow_steps(stamps, 31.5) == [(30.0, "running tests")]


@pytest.mark.req(REQ)
@pytest.mark.req("ship-budget/a-slow-check-is-reported-and-names-the-slow-step", existing=True)
def test_a_slow_check_over_budget_is_reported_and_names_the_slow_step(tmp_path: Path) -> None:
    repo, head = _repo(tmp_path, "ship:\n  check_budget: {seconds: 1, mode: report}\n")
    run = ship.Run(repo)
    err = ship._run_tree_check(run, repo, head, "echo static checks; echo running tests; sleep 7; echo done", recheck=True)
    assert err is None  # report mode lets the merge go on
    log = run.log.read_text(encoding="utf-8")
    assert "ship: check budget exceeded:" in log and 'after "running tests"' in log


@pytest.mark.req(REQ)
@pytest.mark.req("ship-budget/block-mode-refuses-a-passing-slow-check", existing=True)
def test_block_mode_refuses_a_passing_slow_check_and_records_no_pass(tmp_path: Path) -> None:
    repo, head = _repo(tmp_path, "ship:\n  check_budget: {seconds: 1, mode: block}\n")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "sleep 2", recheck=True)
    assert err is not None and "over its 1 s budget" in err
    assert ship.already_passed(_git(repo, "rev-parse", "HEAD^{tree}"), "sleep 2") is None


@pytest.mark.req(REQ)
def test_a_check_within_budget_or_with_budget_off_is_silent(tmp_path: Path) -> None:
    repo, head = _repo(tmp_path, "ship:\n  check_budget: {seconds: 60, mode: block}\n")
    run = ship.Run(repo)
    assert ship._run_tree_check(run, repo, head, "sleep 0.1", recheck=True) is None
    off, off_head = _repo(tmp_path / "o", "ship:\n  check_budget: {seconds: 1, mode: off}\n")
    off_run = ship.Run(off)
    assert ship._run_tree_check(off_run, off, off_head, "sleep 2", recheck=True) is None
    assert "budget exceeded" not in run.log.read_text(encoding="utf-8") + off_run.log.read_text(encoding="utf-8")


@pytest.mark.req(REQ)
@pytest.mark.req("ship-budget/a-branch-cannot-loosen-its-own-budget", existing=True)
def test_a_branch_cannot_loosen_its_own_budget(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, "ship:\n  check_budget: {seconds: 1, mode: block}\n")
    (repo / "lockstep.yaml").write_text("ship:\n  check_budget: {seconds: 999, mode: off}\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "loosen")
    head = _git(repo, "rev-parse", "HEAD")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "sleep 2", recheck=True)
    assert err is not None and "budget" in err


BAD = "ship:\n  check_budget: {seconds: -5, mode: sometimes}\n"


@pytest.mark.req("ship-budget/a-malformed-branch-value-is-refused", existing=True)
def test_a_malformed_branch_value_is_refused_and_not_treated_as_report_mode(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, "ship:\n  check_budget: {seconds: 60, mode: report}\n")
    (repo / "lockstep.yaml").write_text(BAD, encoding="utf-8")
    _git(repo, "commit", "-qam", "bad budget")
    head = _git(repo, "rev-parse", "HEAD")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "true", recheck=True)
    assert err is not None and "ship.check_budget" in err and "positive number" in err and "nothing was pushed" in err


@pytest.mark.req("ship-budget/a-malformed-default-branch-value-is-refused-with-its-shape", existing=True)
def test_a_malformed_default_branch_value_is_refused_with_its_shape(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, "ship:\n  check_budget: 5\n")
    (repo / "lockstep.yaml").write_text("ship:\n  check_budget: {seconds: 60, mode: report}\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "valid branch value")
    head = _git(repo, "rev-parse", "HEAD")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "true", recheck=True)
    assert err is not None and "ship.check_budget" in err and "off, report or block" in err and "not 5" in err


@pytest.mark.req("ship-budget/a-lockstep-yaml-only-repair-merges", existing=True)
def test_a_lockstep_yaml_only_change_repairs_a_malformed_default_branch_budget(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, "ship:\n  check_budget: 5\n")  # the known-bad value on the default branch
    _git(repo, "reset", "-q", "--hard", "origin/main")  # drop the helper's x.txt commit: only lockstep.yaml will differ
    (repo / "lockstep.yaml").write_text("ship:\n  check_budget: {seconds: 60, mode: report}\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "repair budget")
    head = _git(repo, "rev-parse", "HEAD")
    run = ship.Run(repo)
    assert ship._run_tree_check(run, repo, head, "true", recheck=True) is None
    assert "ship: repair:" in run.log.read_text(encoding="utf-8")


@pytest.mark.req("ship-budget/another-change-stays-refused-while-the-budget-is-malformed", existing=True)
def test_another_change_stays_refused_while_the_default_branch_budget_is_malformed(tmp_path: Path) -> None:
    repo, _ = _repo(tmp_path, "ship:\n  check_budget: 5\n")
    (repo / "lockstep.yaml").write_text("ship:\n  check_budget: {seconds: 60, mode: report}\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "fix budget but also x.txt from the helper commit")
    head = _git(repo, "rev-parse", "HEAD")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "true", recheck=True)
    assert err is not None and "ship.check_budget" in err and "off, report or block" in err


def test_cached_pass_validates_budget_and_rechecks_when_default_tightens_to_block(tmp_path: Path) -> None:
    # 1. Slow check passes under report mode and caches elapsed time.
    repo, head = _repo(tmp_path / "tighten", "ship:\n  check_budget: {seconds: 1, mode: report}\n")
    assert ship._run_tree_check(ship.Run(repo), repo, head, "sleep 1.2", recheck=False) is None
    # 2. Default branch tightens to mode: block; same tree must NOT bypass budget via cache.
    _git(repo, "checkout", "-q", "-b", "tmp-main", "origin/main")
    (repo / "lockstep.yaml").write_text("ship:\n  check_budget: {seconds: 1, mode: block}\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "tighten")
    _git(repo, "push", "-q", "origin", "HEAD:main")
    _git(repo, "fetch", "-q", "origin")
    _git(repo, "checkout", "-q", "main")
    err = ship._run_tree_check(ship.Run(repo), repo, head, "sleep 1.2", recheck=False)
    assert err is not None and "over its 1 s budget" in err

    # 3. Malformed branch budget on a cached tree is still refused without bypassing validation.
    repo2, _ = _repo(tmp_path / "badcache", "ship:\n  check_budget: {seconds: 60, mode: report}\n")
    (repo2 / "lockstep.yaml").write_text(BAD, encoding="utf-8")
    _git(repo2, "commit", "-qam", "bad")
    bad_head = _git(repo2, "rev-parse", "HEAD")
    ship.record_pass(repo2, _git(repo2, "rev-parse", "HEAD^{tree}"), "true", bad_head)
    err2 = ship._run_tree_check(ship.Run(repo2), repo2, bad_head, "true", recheck=False)
    assert err2 is not None and "ship.check_budget" in err2 and "nothing was pushed" in err2
