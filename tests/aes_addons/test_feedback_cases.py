"""Negative controls for case identity, independence and reversible trials."""

import datetime as dt
import json

import pytest

from aes_addons.feedback_triage import feedback_triage as triage


def emit(state, rows, ago=0):
    day = dt.date.today() - dt.timedelta(days=ago)
    path = state / "sample" / f"hook-{day}.jsonl"
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row), file=f)


def example(*files, task="job", outcome="warn"):
    return {"event": "check_run", "check": "system-map", "outcome": outcome, "task_id": task,
            "findings": [{"target": name, "code": "unexplained", "detail": "outside map"} for name in files]}


def digest(root):
    return triage._build_digest(root, root / "ship", root / "verdicts.jsonl", root / "items", 14)


@pytest.mark.req("feedback-cases/a-label-cannot-follow-another-file")
def test_label_cannot_follow_another_file(tmp_path):
    emit(tmp_path, [example("drill", "unowned")])
    cases = digest(tmp_path)["unlabeled_groups"]
    assert len(cases) == 2
    key = next(c["key"] for c in cases if c["target"] == "drill")
    assert triage.main(["label", key, "false_alarm", "--state-dir", str(tmp_path),
                        "--reason", "test input", "--evidence", "drill:1"]) == 0
    emit(tmp_path, [example("unowned", outcome="block")] * 20)
    d = digest(tmp_path)
    assert [(c["target"], c["count"]) for c in d["unlabeled_groups"]] == [("unowned", 21)]
    assert d["rules"][0]["reviewed_tasks"] == 0
    assert d["rules"][0]["retry_count"] == 20
    assert d["cut_candidates"] == 0


@pytest.mark.req("feedback-cases/a-trial-can-only-strengthen-a-warning-temporarily")
def test_trial_expires_and_never_softens_blocks(tmp_path, monkeypatch):
    from lockstep import checks_cli

    repo = tmp_path / "sample"
    repo.mkdir()
    monkeypatch.setenv("LOCKSTEP_TASK_ID", "job")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo))
    today = dt.datetime.now(dt.timezone.utc).date()

    def run(mode, until):
        (repo / "lockstep.yaml").write_text(
            f"schema: lockstep.side.v1\nchecks: {{docs: {mode}}}\ndocs: {{repo_kind: software}}\n"
            f"addons:\n  feedback-triage:\n    trials:\n      docs: {{id: doc-review, until: {until}}}\n")
        return checks_cli.run(["docs", "--repo", str(repo)])

    assert run("warn", today + dt.timedelta(days=1)) == 1
    assert run("warn", today) == 0
    assert run("block", today) == 1
    assert run("off", today) == 0
    rows = [json.loads(line) for p in repo.glob("hook-*.jsonl") for line in p.read_text().splitlines()]
    assert [r["outcome"] for r in rows] == ["block", "warn", "block"]
    assert [r["trial_active"] for r in rows[:2]] == [True, False]
    assert len({r["run_id"] for r in rows}) == 3
    assert all(r["task_id"] == "job" for r in rows)
    assert len(rows[0]["findings"]) >= 2
    cases = digest(tmp_path)["unlabeled_groups"]
    assert len(cases) == len(rows[0]["findings"])
    assert all(case["count"] == 3 for case in cases)
    assert run("warn", "never") == 2


@pytest.mark.parametrize("n,days,alarms,expected", [
    (10, 1, 10, 0), (9, 7, 9, 0), (10, 7, 3, 0), (10, 7, 4, 1), (19, 7, 0, 0), (20, 7, 0, 1),
])
def test_retirement_requires_real_independent_evidence(tmp_path, n, days, alarms, expected):
    for i in range(n):
        emit(tmp_path, [example("first", "second", task=f"case-{i}")] * 3, i % days)
    for case in digest(tmp_path)["unlabeled_groups"]:
        label = "false_alarm" if int(case["task_id"].split("-")[1]) < alarms else "paperwork"
        triage._append_jsonl(tmp_path / "verdicts.jsonl", {
            "key": case["key"], "label": label, "reason": "fixture", "evidence": case["observations"][0]["source"]})
    d = digest(tmp_path)
    assert d["cut_candidates"] == expected
    row = d["rules"][0]
    assert (row["runs"], row["firings"], row["groups"], row["reviewed_tasks"]) == (3*n, 6*n, 2*n, n)
    assert row["observed_days"] == days
    assert row["false_alarm"] == alarms


def test_broad_labels_anonymous_tasks_and_mixed_evidence_never_vote(tmp_path):
    emit(tmp_path, [example("first", "second"), example("third", task="")] + [example("fourth", task=None)] * 20)
    v = tmp_path / "verdicts.jsonl"
    triage._append_jsonl(v, {"key": "sample|check:system-map|warn", "label": "false_alarm"})
    cases = digest(tmp_path)["unlabeled_groups"]
    assert len(cases) == 23
    for case in cases:
        label = "true_catch" if case["target"] == "first" else "false_alarm"
        triage._append_jsonl(v, {"key": case["key"], "label": label, "evidence": "a:1", "reason": "fixture"})
    row = digest(tmp_path)["rules"][0]
    assert row["anonymous_cases"] == 21
    assert row["incomplete_tasks"] == 1
    assert row["reviewed_tasks"] == 0
    assert row["false_alarm_rate"] is None


def test_legacy_guard_keeps_every_target_and_manual_link_needs_evidence(tmp_path):
    emit(tmp_path, [{"event": "pre_tool", "decision": "deny", "why": "docs", "files": ["a", "b"]},
                    {"event": "check_run", "check": "docs", "outcome": "warn", "findings": [1]}])
    d = digest(tmp_path)
    assert d["corrupt_lines"] == 1
    assert {c["target"] for c in d["unlabeled_groups"]} == {"edit:a", "edit:b"}
    for case in d["unlabeled_groups"]:
        args = ["label", case["key"], "paperwork", "--state-dir", str(tmp_path), "--reason", "verified", "--task-id", "one"]
        assert triage.main(args) == 0
        assert digest(tmp_path)["rules"][0]["reviewed_tasks"] == 0
        assert triage.main([*args, "--evidence", "a:1"]) == 0
    assert digest(tmp_path)["rules"][0]["reviewed_tasks"] == 1


def test_warning_on_passing_trace_retains_its_own_outcome(tmp_path, monkeypatch):
    from lockstep import checks_cli

    repo = tmp_path / "demo"
    spec = repo / "openspec/specs/alpha/spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("## Requirements\n### Requirement: Alpha req\nThe tool SHALL work.\n")
    (repo / "src").mkdir()
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nchecks: {trace: block}\ntrace:\n  specs: {alpha: warn, beta: block}\n")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(repo))
    assert checks_cli.run(["trace", "--repo", str(repo)]) == 0
    case = digest(tmp_path)["unlabeled_groups"][0]
    assert case["observations"][0]["outcome"] == "warn"
    assert case["observations"][0]["effective_exit"] == 0


def test_empty_evidence_cannot_supply_a_vote(tmp_path):
    emit(tmp_path, [example("first")])
    case = digest(tmp_path)["unlabeled_groups"][0]
    triage._append_jsonl(tmp_path / "verdicts.jsonl",
                         {"key": case["key"], "label": "paperwork", "evidence": "  ", "reason": "fixture"})
    assert digest(tmp_path)["rules"][0]["reviewed_tasks"] == 0


def test_trial_on_pass_still_returns_for_review(tmp_path, capsys):
    yesterday = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)).isoformat()
    row = {"event": "check_run", "check": "docs", "outcome": "pass", "trial_id": "docs-1",
           "trial_until": yesterday, "trial_active": True, "task_id": "task-a"}
    emit(tmp_path, [row, row], ago=2)
    emit(tmp_path, [{**row, "trial_active": False, "outcome": "warn"}])
    trial, = digest(tmp_path)["trials"]
    assert (trial["active_runs"], trial["blocks"], trial["review_due"]) == (2, 0, True)
    assert triage.main(["digest", "--state-dir", str(tmp_path), "--ship-log-dir", str(tmp_path / "ship"),
                        "--events-file", str(tmp_path / "items")]) == 0
    assert "review due" in capsys.readouterr().out


def test_rolling_window_cannot_make_old_tasks_or_retries_new(tmp_path):
    for i in range(10):
        row = example("same", task=f"job-{i}")
        emit(tmp_path, [row], ago=10)
        emit(tmp_path, [row], ago=i % 7)
    for case in digest(tmp_path)["unlabeled_groups"]:
        triage._append_jsonl(tmp_path / "verdicts.jsonl", {
            "key": case["key"], "label": "false_alarm", "reason": "fixture", "evidence": case["observations"][0]["source"]})
    full, = digest(tmp_path)["rules"]
    assert (full["reviewed_tasks"], full["observed_days"], full["retry_count"]) == (10, 1, 10)
    short = triage._build_digest(tmp_path, tmp_path / "ship", tmp_path / "verdicts.jsonl", tmp_path / "items", 7)
    row, = short["rules"]
    assert (row["runs"], row["firings"], row["groups"], row["retry_count"]) == (10, 10, 10, 10)
    assert (row["prior_tasks"], row["reviewed_tasks"], row["observed_days"]) == (10, 0, 0)
    assert short["cut_candidates"] == 0


def test_history_respects_manual_links_and_keeps_unrelated_rules_and_tasks_eligible(tmp_path):
    emit(tmp_path, [example("old", task=""), example("other", task="same"),
                    {**example("other", task="fresh"), "check": "docs"}], ago=10)
    emit(tmp_path, [example("new", task="linked"), example("new", task="same"), example("new", task="fresh")])
    for case in digest(tmp_path)["unlabeled_groups"]:
        if case["target"] == "other":
            continue
        label = "true_catch" if case["target"] == "old" else "false_alarm"
        triage._append_jsonl(tmp_path / "verdicts.jsonl", {
            "key": case["key"], "task_id": case["task_id"] or "linked", "label": label,
            "reason": "reviewed", "evidence": case["observations"][0]["source"]})
    short = triage._build_digest(tmp_path, tmp_path / "ship", tmp_path / "verdicts.jsonl", tmp_path / "items", 7)
    row, = short["rules"]
    assert (row["prior_tasks"], row["reviewed_tasks"], row["false_alarm"]) == (2, 1, 1)
    assert (row["firings"], row["retry_count"], row["unlabeled"]) == (3, 0, 0)
    full = next(r for r in digest(tmp_path)["rules"] if r["rule"] == "check:system-map")
    assert (full["incomplete_tasks"], full["reviewed_tasks"]) == (2, 1)


def test_missing_or_invalid_outcomes_cannot_create_governance_votes(tmp_path):
    row = example("drill")
    bad = [{k: v for k, v in row.items() if k != "outcome"}, {**row, "outcome": "unknown"},
           {**row, "check": " "}, {**row, "outcome": "pass"}, {**row, "outcome": None},
           {**row, "exit_code": 2}, {**row, "effective_exit": 1}, {**row, "event": "post_refresh", "outcome": "noop"},
           {**row, "findings": [{**row["findings"][0], "outcome": "unknown"}]},
           {**row, "findings": [{"code": "broken", "target": ["a"]}]},
           {**row, "event": "pre_tool", "decision": "unknown"}]
    emit(tmp_path, bad)
    triage._append_jsonl(tmp_path / "ship/planning-verdicts" / f"{dt.date.today()}.jsonl",
                         {"gate": "prior-art", "outcome": "unavailable", "reason": "check failed to run"})
    d = digest(tmp_path)
    assert d["corrupt_lines"] == len(bad)
    assert d["rules"] == [] and d["cut_candidates"] == 0
    assert d["infra_errors"][0]["sample"] == "check failed to run"


def test_warning_and_denial_of_same_guard_finding_share_the_verdict(tmp_path):
    from lockstep.guard_domain.edit_guard import WARN_PREFIX

    row = {"event": "pre_tool", "task_id": "a", "why": "derived_target", "file": "docs/INDEX.md"}
    emit(tmp_path, [{**row, "decision": "would_block", "message": WARN_PREFIX + "generated by the indexer"}])
    key = digest(tmp_path)["unlabeled_groups"][0]["key"]
    assert triage.main(["label", key, "true_catch", "--state-dir", str(tmp_path),
                        "--reason", "generated file", "--evidence", "docs/INDEX.md:1"]) == 0
    emit(tmp_path, [{**row, "decision": "deny", "message": "generated by the indexer"}])
    d = digest(tmp_path)
    rule, = d["rules"]
    assert (rule["groups"], rule["retry_count"], rule["true_catch"]) == (1, 1, 1)
    assert not d["unlabeled_groups"]
