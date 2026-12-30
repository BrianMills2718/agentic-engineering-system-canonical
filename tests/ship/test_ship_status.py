"""Tests for `ship-ruleset` (src/lockstep/ship_status.py) against a fake gh that logs each call and its input."""

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from lockstep.ship_domain import ship_status

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
body = sys.stdin.read() if "--input" in args else ""
with open(os.environ["FAKE_GH_LOG"], "a") as log:
    log.write(json.dumps({"args": args, "body": body}) + "\\n")
if args[:2] == ["api", "repos/o/r"] and "--method" not in args:
    print(json.dumps({"visibility": "private", "delete_branch_on_merge": os.environ.get("FAKE_DELETE_ON_MERGE") == "1"}))
elif args[:2] == ["api", "repos/o/r/rulesets"] and "--method" not in args:
    print(os.environ.get("FAKE_RULESETS", "[]"))
"""


@pytest.fixture
def gh(tmp_path, monkeypatch):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "gh"
    fake.write_text(FAKE_GH)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    if sys.platform == "win32":
        (bindir / "gh.cmd").write_text(f'@"{sys.executable}" "%~dp0gh" %*\r\n', encoding="utf-8")
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    log = tmp_path / "gh.log"
    monkeypatch.setenv("FAKE_GH_LOG", str(log))
    return log


def calls(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def writes(log: Path) -> list[dict]:
    return [c for c in calls(log) if "--method" in c["args"]]


@pytest.mark.req("ship-status/a-repository-without-the-ruleset-gets-one", existing=True)
def test_a_repository_without_the_ruleset_gets_one(gh):
    assert ship_status.ruleset_main(["--repo", "o/r"]) == 0
    patch_call, rule_call = writes(gh)
    assert patch_call["args"][:4] == ["api", "repos/o/r", "--method", "PATCH"]
    assert json.loads(patch_call["body"]) == {"delete_branch_on_merge": True}
    assert rule_call["args"][:4] == ["api", "repos/o/r/rulesets", "--method", "POST"]
    body = json.loads(rule_call["body"])
    assert body["name"] == "ship" and body["enforcement"] == "active" and body["bypass_actors"] == []
    assert body["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
    [rule] = body["rules"]
    assert rule["type"] == "required_status_checks"
    assert rule["parameters"]["required_status_checks"] == [{"context": "ship"}]


@pytest.mark.req("ship-status/running-it-again-updates-rather-than-duplicates", existing=True)
def test_running_it_again_updates_the_existing_ruleset(gh, monkeypatch):
    monkeypatch.setenv("FAKE_RULESETS", json.dumps([{"id": 9, "name": "other"}, {"id": 42, "name": "ship"}]))
    monkeypatch.setenv("FAKE_DELETE_ON_MERGE", "1")
    assert ship_status.ruleset_main(["--repo", "o/r"]) == 0
    [call] = writes(gh)
    assert call["args"][:4] == ["api", "repos/o/r/rulesets/42", "--method", "PUT"]


@pytest.mark.req("ship-status/dry-run-sends-nothing", existing=True)
def test_dry_run_prints_visibility_and_request_and_sends_nothing(gh, capsys):
    assert ship_status.ruleset_main(["--repo", "o/r", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "private" in out and "delete_branch_on_merge" in out and "required_status_checks" in out and "POST" in out
    assert writes(gh) == []


@pytest.mark.req("ship-status/remove-deletes-the-ship-ruleset", existing=True)
def test_remove_deletes_the_ship_ruleset(gh, monkeypatch):
    monkeypatch.setenv("FAKE_RULESETS", json.dumps([{"id": 42, "name": "ship"}]))
    assert ship_status.ruleset_main(["--repo", "o/r", "--remove"]) == 0
    [call] = writes(gh)
    assert call["args"][:4] == ["api", "repos/o/r/rulesets/42", "--method", "DELETE"]


@pytest.mark.req("ship-status/remove-deletes-the-ship-ruleset", existing=True)
def test_remove_with_no_ruleset_does_nothing(gh):
    assert ship_status.ruleset_main(["--repo", "o/r", "--remove"]) == 0
    assert writes(gh) == []
