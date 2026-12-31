"""Exercise task measures and cause review through the public feedback CLI with isolated logs."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from aes_addons.feedback_triage.feedback_triage import main


@pytest.fixture
def feedback(tmp_path, capsys):
    paths = ["--events-file", str(tmp_path / "events.jsonl"), "--state-dir", str(tmp_path / "state"),
             "--ship-log-dir", str(tmp_path / "ship"), "--verdicts-file", str(tmp_path / "labels")]

    def command(*args, code=0):
        status = main([*args, *paths])
        output = capsys.readouterr()
        assert status == code, output.err + output.out
        return output.out

    return command


OUTCOME = ("outcome", "--comparison", "purpose", "--repo", "maps", "--goal", "Explain new files",
           "--strategy", "Check consumers on push", "--result", "Fixed an unlinked file",
           "--evidence", "run/17", "--correction-minutes", "3", "--violations", "1")
CAUSE = ("learn", "--cause", "The scanner ignores configured consumers", "--action", "tool",
         "--change", "Read the manifest", "--evidence", "trace/27",
         "--simpler", "Removing the check also hides genuinely unused files")


@pytest.mark.req("feedback-learning/a-corrected-task-counts-once")
def test_corrected_task_counts_once(feedback, tmp_path):
    task = (*OUTCOME, "--task", "a", "--cohort", "baseline")
    feedback(*task, "--delivery-minutes", "2")
    feedback(*task, "--delivery-minutes", "8", "--maintenance-minutes", "0")
    feedback(*OUTCOME, "--cohort", "trial", "--task", "b", "--delivery-minutes", "4")
    feedback(*OUTCOME, "--cohort", "trial", "--task", "c")
    feedback(*OUTCOME, "--cohort", "baseline", "--task", "d", "--comparison", "other")
    report = json.loads(feedback("results", "--comparison", "purpose", "--json"))
    assert len(report["outcomes"]) == 3
    groups = report["comparisons"]["purpose"]
    assert groups["baseline"]["tasks"] == 1 and groups["trial"]["tasks"] == 2
    assert groups["baseline"]["delivery_minutes"] == {"known": 1, "mean": 8}
    assert groups["trial"]["delivery_minutes"] == {"known": 1, "mean": 4}
    assert groups["trial"]["maintenance_minutes"] == {"known": 0, "mean": None}
    assert groups["baseline"]["maintenance_minutes"] == {"known": 1, "mean": 0}
    assert groups["baseline"]["violations"]["mean"] == 1
    assert len((tmp_path / "events.jsonl").read_text().splitlines()) == 5
    assert "unknown" in feedback("results")
    assert json.loads(feedback("digest", "--json"))["open_items_count"] == 0


@pytest.mark.parametrize("flag,value", [("--delivery-minutes", "NaN"), ("--correction-minutes", "-2"),
                                        ("--avoidable-minutes", "inf"), ("--violations", "1.2"), ("--goal", " ")])
def test_invalid_measurements_and_blank_context_are_refused(feedback, tmp_path, flag, value):
    feedback(*OUTCOME, "--task", "a", "--cohort", "baseline", flag, value, code=2)
    assert not (tmp_path / "events.jsonl").exists()


@pytest.mark.req("feedback-learning/a-lasting-intervention-needs-evidence")
def test_intervention_records_cause_and_linked_cases(feedback, tmp_path):
    def incident(repo):
        return feedback("log", "--repo", repo, "--kind", "friction", "--target", "check:purpose",
                        "--summary", "Missed a declared consumer", "--evidence", f"{repo}/run").splitlines()[0]

    a, b = incident("maps"), incident("jobs")
    common = (*CAUSE, "--incident", a, "--incident", a, "--incident", b)
    feedback(*common, "--stage", "provisional")
    feedback(*common, "--stage", "verified", code=2)
    feedback(*common, "--stage", "verified", "--original", "run/a", "--ordinary", "run/a",
             "--preserved", "run/c", code=2)
    feedback(*common, "--stage", "verified", "--original", "run/a", "--ordinary", "run/b",
             "--preserved", "run/c", "--simpler", "", code=2)
    feedback(*common, "--stage", "verified", "--original", "run/a", "--ordinary", "run/b",
             "--preserved", "run/c")
    feedback(*CAUSE, "--incident", "not-found", code=2)
    provisional, verified = json.loads(feedback("results", "--json"))["interventions"]
    assert provisional["stage"] == "provisional" and verified["stage"] == "verified"
    assert {i["repo"] for i in verified["incidents"]} == {"maps", "jobs"}
    assert [i["key"] for i in verified["incidents"]] == [a, b]
    assert verified["ordinary"] == "run/b"
    assert "Read the manifest" in feedback("results")
    assert not (tmp_path / "labels").exists()


def test_finding_can_be_linked_without_promoting_retries(feedback, tmp_path):
    root = tmp_path / "state" / "maps"
    root.mkdir(parents=True)
    row = {"event": "check_run", "check": "purpose", "outcome": "warn", "task_id": "abc",
           "findings": [{"target": "README.md", "code": "link", "detail": "Missing consumer"}]}
    path = root / f"hook-{dt.date.today().isoformat()}.jsonl"
    path.write_text((json.dumps(row) + "\n") * 4)
    key = json.loads(feedback("review", "--json"))["items"][0]["key"]
    verdict = {"key": key, "task_id": "abc", "cause": "registry location", "label": "false_alarm",
               "reason": "Manifest was present", "evidence": "run/abc"}
    item = {"schema": "agent-feedback.v1", "record_type": "item", "id": "fb-legacy", "kind": "correction",
            "repo": "jobs", "target": "check:purpose", "summary": "Wrong path", "evidence": "run/xyz",
            "task_id": "xyz", "cause": "moved path"}
    (tmp_path / "labels").write_text(json.dumps(verdict) + "\n")
    (tmp_path / "events.jsonl").write_text(json.dumps(item) + "\n")
    feedback(*CAUSE, "--incident", key, "--incident", item["id"])
    snapshot = json.loads(feedback("results", "--json"))["interventions"][0]["incidents"]
    assert len(snapshot) == 2 and snapshot[0]["key"] == key
    assert snapshot[0]["repo"] == "maps"
    assert all(snapshot[0][field] == value for field, value in verdict.items())
    assert snapshot[1]["cause"] == "moved path" and snapshot[1]["task_id"] == "xyz"


def test_incomplete_verification_in_external_records_is_flagged(feedback, tmp_path):
    row = {"record_type": "intervention", "stage": "verified", "incidents": [{"key": "fb-test"}],
           "cause": "Missing manifest", "action": "simplify", "change": "Remove alias", "evidence": "run/a"}
    (tmp_path / "events.jsonl").write_text(json.dumps(row) + "\n")
    report = json.loads(feedback("results", "--json"))
    assert report["interventions"] == [] and report["corrupt_lines"] == 1


def test_correction_for_same_task_in_another_repo_counts_once(feedback):
    task = (*OUTCOME, "--task", "shared#5", "--cohort", "baseline")
    feedback(*task, "--delivery-minutes", "7")
    feedback(*task, "--repo", "frontend", "--delivery-minutes", "11")
    report = json.loads(feedback("results", "--comparison", "purpose", "--json"))
    assert len(report["outcomes"]) == 1
    assert report["comparisons"]["purpose"]["baseline"]["delivery_minutes"] == {"known": 1, "mean": 11}


def test_closed_feedback_and_later_labeled_finding_keep_one_cause(feedback, tmp_path):
    ident = feedback("log", "--kind", "friction", "--target", "guard", "--summary", "Unlinked",
                     "--task-id", "task-a", "--cause", "stale index", "--evidence", "run/1").splitlines()[0]
    feedback("close", ident, "fixed", "--note", "index refreshed")
    folder = tmp_path / "state" / "app"
    folder.mkdir(parents=True)
    row = {"event": "check_run", "check": "docs", "task_id": "task-b", "outcome": "warn",
           "findings": [{"target": "new.md", "code": "orphan", "detail": "Missing reader"}]}
    path = folder / f"hook-{dt.date.today().isoformat()}.jsonl"
    path.write_text((json.dumps(row) + "\n") * 3)
    key = json.loads(feedback("review", "--json"))["items"][0]["key"]
    feedback("label", key, "false_alarm", "--reason", "reader exists",
             "--evidence", "run/2", "--cause", "stale index")
    data = json.loads(feedback("digest", "--json"))
    assert data["open_items_count"] == 0
    history = data["cause_history"]["stale index"]
    assert history["tasks"] == 2
    assert history["incidents"][0]["disposition"] == "fixed"
    assert history["incidents"][1]["key"] == key
    assert "stale index" in feedback("digest")
