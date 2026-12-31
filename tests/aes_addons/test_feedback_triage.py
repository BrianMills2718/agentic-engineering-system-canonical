"""Tests for `src/aes_addons/feedback_triage/feedback_triage.py` (`lockstep feedback`)."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from aes_addons.feedback_triage.feedback_triage import EVENTS_SCHEMA, main as feedback_main


def _write_jsonl(path: Path, rows: list[dict | str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [r if isinstance(r, str) else json.dumps(r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.req("feedback-triage/review-label-and-digest-weight-firings-separate-infra-errors-and-flag-goal-md-cut-candidates")
def test_review_label_digest_separates_attempts_from_independent_cases(tmp_path, capsys):
    today = dt.date.today().isoformat()
    state_dir = tmp_path / "lockstep"
    ship_dir = tmp_path / "ship"
    verdicts = tmp_path / "verdicts.jsonl"
    events = tmp_path / "events.jsonl"

    hook_rows: list[dict | str] = [
        # 6 Bash document_home would_block false alarms
        *[
            {"task_id": "task-a", "event": "pre_tool", "decision": "would_block", "why": "document_home", "tool": "Bash",
             "files": ["stray.md"], "message": "Lockstep would block this edit (warn mode): stray.md"}
            for _ in range(6)
        ],
        # 20 maintainability blocks (zero true catches after re-labeling as paperwork)
        *[
            {"task_id": "task-b", "event": "check_run", "check": "maintainability", "outcome": "block", "detail": "RESULT maintainability new=1 exit=1"}
            for _ in range(20)
        ],
        # 2 runtime post_refresh errors (must NOT become governance cut candidates)
        {"task_id": "task-b", "event": "post_refresh", "outcome": "error", "error": "charmap codec error"},
        {"task_id": "task-b", "event": "post_refresh", "outcome": "error", "error": "charmap codec error"},
        # 1 corrupt JSON line (must be counted, not silently swallowed)
        "{not valid json",
    ]
    _write_jsonl(state_dir / "demo-repo" / f"hook-{today}.jsonl", hook_rows)
    _write_jsonl(ship_dir / "planning-verdicts" / f"{today}.jsonl", [
        {"time": f"{today}T12:00:00", "repo": "BrianMills2718/demo-repo", "gate": "prior-art", "outcome": "refuse", "reason": "missing prior art"},
    ])

    common = ["--state-dir", str(state_dir), "--ship-log-dir", str(ship_dir),
              "--verdicts-file", str(verdicts), "--events-file", str(events)]

    # 1. Review groups clusters accurately and reports corrupt line count.
    assert feedback_main(["review", "--days", "7", "--json", *common]) == 0
    rev = json.loads(capsys.readouterr().out)
    assert rev["corrupt_lines"] == 1
    by_rule = {it["rule"]: it for it in rev["items"]}
    assert len(rev["items"]) == 4
    assert by_rule["guard:document_home"]["count"] == 6
    assert by_rule["check:maintainability"]["count"] == 20
    assert by_rule["hook:post_refresh"]["category"] == "infra_error"
    assert by_rule["ship:prior-art"]["count"] == 1
    guard, check = by_rule["guard:document_home"]["key"], by_rule["check:maintainability"]["key"]
    assert feedback_main(["label", guard, "true_catch", "--task-id", "incorrect", "--reason", "test", *common]) == 2

    # 2. Negative controls: invalid label, empty reason, unknown key without --force all exit 2.
    assert feedback_main(["label", guard, "bogus", "--reason", "x", *common]) == 2
    assert feedback_main(["label", guard, "false_alarm", "--reason", "   ", *common]) == 2
    assert feedback_main(["label", "nonexistent|key|here", "false_alarm", "--reason", "typo", *common]) == 2
    capsys.readouterr()

    # 3. Label document_home as false_alarm; label maintainability true_catch then re-label paperwork (last-write-wins).
    assert feedback_main(["label", guard, "false_alarm", "--reason", "Bash scratch path", "--evidence", "a:1", *common]) == 0
    assert feedback_main(["label", check, "true_catch", "--reason", "initial", *common]) == 0
    assert feedback_main(["label", check, "paperwork", "--reason", "actually line-budget churn", "--evidence", "b:1", *common]) == 0
    capsys.readouterr()

    # 4. Retries stay visible without inflating the reviewed sample or counting errors as evidence.
    assert feedback_main(["digest", "--days", "7", "--json", *common]) == 0
    dig = json.loads(capsys.readouterr().out)
    rules = {r["rule"]: r for r in dig["rules"]}
    assert rules["guard:document_home"]["false_alarm"] == 1
    assert rules["guard:document_home"]["false_alarm_rate"] == 1.0
    assert rules["guard:document_home"]["status"] == "low-sample"
    assert rules["check:maintainability"]["paperwork"] == 1
    assert rules["check:maintainability"]["true_catch"] == 0
    assert rules["check:maintainability"]["status"] == "low-sample"
    assert dig["cut_candidates"] == 0
    assert "hook:post_refresh" not in rules
    assert len(dig["infra_errors"]) == 1 and dig["infra_errors"][0]["count"] == 2
    assert len(dig["unlabeled_groups"]) == 1 and dig["unlabeled_groups"][0]["key"] == by_rule["ship:prior-art"]["key"]

    # 5. Plain digest ends with RESULT line and surfaces the sample limit and infra errors.
    assert feedback_main(["digest", "--days", "7", *common]) == 0
    plain = capsys.readouterr().out
    assert "low-sample" in plain
    assert "Runtime errors (separate from governance cuts):" in plain
    assert "RESULT feedback open=0 unlabeled=1 cut_candidates=0 exit=0" in plain


@pytest.mark.req("feedback-triage/qualitative-feedback-log-enforces-evidence-drains-on-close-and-keeps-agent-feedback-v1-wire-compatibility")
def test_qualitative_feedback_log_close_and_wire_schema(tmp_path, capsys):
    state_dir = tmp_path / "lockstep"
    ship_dir = tmp_path / "ship"
    verdicts = tmp_path / "verdicts.jsonl"
    events = tmp_path / "events.jsonl"
    common = ["--state-dir", str(state_dir), "--ship-log-dir", str(ship_dir),
              "--verdicts-file", str(verdicts), "--events-file", str(events)]

    # 1. Negative controls: missing/whitespace evidence or invalid kind exits 2 and writes nothing.
    assert feedback_main(["log", "--kind", "friction", "--target", "hook:bash", "--summary", "bad", "--evidence", "   ", *common]) == 2
    assert feedback_main(["log", "--kind", "invalid", "--target", "hook:bash", "--summary", "bad", "--evidence", "a.py:1", *common]) == 2
    assert not events.exists()
    capsys.readouterr()

    # 2. Valid log writes exact agent-feedback.v1 wire format and appears open in digest.
    assert feedback_main([
        "log", "--kind", "friction", "--target", "guard:bash",
        "--summary", "PowerShell Set-Location ignored by shell_targets",
        "--evidence", "src/lockstep/guard_domain/shell_targets.py:33",
        "--repo", "canonical", *common,
    ]) == 0
    out_lines = capsys.readouterr().out.splitlines()
    item_id = out_lines[0].strip()
    assert item_id.startswith("fb-") and len(item_id) == 18
    raw_row = json.loads(events.read_text(encoding="utf-8").splitlines()[0])
    assert raw_row["schema"] == EVENTS_SCHEMA and raw_row["record_type"] == "item"
    assert raw_row["id"] == item_id and raw_row["evidence"] == "src/lockstep/guard_domain/shell_targets.py:33"

    assert feedback_main(["digest", "--days", "7", "--json", *common]) == 0
    dig_open = json.loads(capsys.readouterr().out)
    assert dig_open["open_items_count"] == 1 and "guard:bash" in dig_open["open_by_target"]

    # 3. Closing drains the open queue to zero; closing unknown or already-closed ID exits 2.
    assert feedback_main(["close", "fb-unknown-000000", "fixed", "--note", "nope", *common]) == 2
    assert feedback_main(["close", item_id, "fixed", "--note", "   ", *common]) == 2
    capsys.readouterr()

    assert feedback_main(["close", item_id, "fixed", "--note", "Merged PR #1318", *common]) == 0
    capsys.readouterr()
    assert feedback_main(["close", item_id, "fixed", "--note", "duplicate close", *common]) == 2
    capsys.readouterr()

    assert feedback_main(["digest", "--days", "7", "--json", *common]) == 0
    dig_closed = json.loads(capsys.readouterr().out)
    assert dig_closed["open_items_count"] == 0 and dig_closed["open_by_target"] == {}


def test_default_ship_dir_honors_ship_log_dir_env(tmp_path, monkeypatch):
    from aes_addons.feedback_triage.feedback_triage import _default_ship_dir

    custom = tmp_path / "custom-ship-logs"
    monkeypatch.setenv("SHIP_LOG_DIR", str(custom))
    assert _default_ship_dir() == custom


def test_different_reasons_stay_separate_on_the_same_task(tmp_path, capsys):
    import datetime as dt

    state_dir = tmp_path / "lockstep"
    ship_dir = tmp_path / "ship"
    verdicts = tmp_path / "verdicts.jsonl"
    events = tmp_path / "events.jsonl"
    today = dt.date.today().isoformat()
    log_dir = state_dir / "demo-repo"
    log_dir.mkdir(parents=True)
    rows = [
        {"task_id": "task-b", "event": "check_run", "check": "maintainability", "outcome": "block", "detail": "unused function foo"},
        {"task_id": "task-b", "event": "check_run", "check": "maintainability", "outcome": "block", "detail": "line budget overrun"},
    ]
    (log_dir / f"hook-{today}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    common = ["--state-dir", str(state_dir), "--ship-log-dir", str(ship_dir),
              "--verdicts-file", str(verdicts), "--events-file", str(events)]
    assert feedback_main(["digest", "--days", "7", "--json", *common]) == 0
    dig = json.loads(capsys.readouterr().out)
    row = next(r for r in dig["rules"] if r["rule"] == "check:maintainability")
    assert row["firings"] == 2 and row["groups"] == 2 and row["reviewed_tasks"] == 0
    assert {c["sample"] for c in dig["unlabeled_groups"]} == {r["detail"] for r in rows}


def test_trace_subrule_trial_only_promotes_warnings_while_active(tmp_path, monkeypatch):
    from lockstep import checks_cli
    repo = tmp_path / "trace"
    spec = repo / "openspec/specs/alpha/spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("## Requirements\n### Requirement: Alpha req\nThe tool SHALL work.\n")
    (repo / "src").mkdir()
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo))
    today = dt.datetime.now(dt.timezone.utc).date()
    for end, expected in [(today + dt.timedelta(days=1), 1), (today, 0)]:
        (repo / "lockstep.yaml").write_text(
            "schema: lockstep.side.v1\nchecks: {trace: warn}\ntrace:\n  specs: {alpha: warn}\n"
            f"addons:\n  feedback-triage:\n    trials:\n      trace: {{id: trace-1, until: {end}}}\n")
        assert checks_cli.run(["trace", "--repo", str(repo)]) == expected
    rows = [json.loads(line) for p in repo.glob("hook-*.jsonl") for line in p.read_text().splitlines()]
    assert [r["outcome"] for r in rows] == ["block", "pass"]
    assert rows[0]["findings"] and all(f.get("outcome", "block") == "block" for f in rows[0]["findings"])


def test_two_prior_art_changes_need_two_verdicts(tmp_path, monkeypatch):
    from lockstep import checks_cli
    repo = tmp_path / "demo"
    for name in ("one", "two"):
        spec = repo / f"openspec/changes/{name}/specs/demo/spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("## ADDED Requirements\n### Requirement: Demo\nThe tool SHALL work.\n")
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks: {prior-art: block}\n")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo))
    assert checks_cli.run(["prior-art", "--repo", str(repo)]) == 1
    row = json.loads(next(repo.glob("hook-*.jsonl")).read_text())
    assert {f["target"] for f in row["findings"]} == {"openspec/changes/one", "openspec/changes/two"}
