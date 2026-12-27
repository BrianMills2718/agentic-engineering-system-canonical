"""Tests for unified hook lifecycle telemetry and cross-repo `lockstep telemetry` summary."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


def _make_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(path), "init", "-q", "-b", "main"], check=True)
    (path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\nguard:\n  mode: block\n",
        encoding="utf-8",
    )
    (path / "wiki").mkdir(exist_ok=True)
    (path / "wiki" / "index.md").write_text("# Demo Wiki\n", encoding="utf-8")
    (path / "src").mkdir(exist_ok=True)
    (path / "src" / "app.py").write_text('"""Demo module."""\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "init"], check=True)
    return path


@pytest.mark.req("hook-telemetry/pretooluse-posttooluse-refresh-and-sessionstart-log-client-event-and-latency", existing=True)
def test_all_three_hooks_log_client_event_and_latency(tmp_path):
    repo = _make_repo(tmp_path / "demo")
    log_dir = tmp_path / "logs"
    env = {**os.environ, "LOCKSTEP_LOG_DIR": str(log_dir)}
    py = sys.executable

    # 1. PreToolUse (lockstep-hook --client codex)
    pre_payload = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "src/app.py"}, "cwd": str(repo)})
    pre = subprocess.run(
        [py, "-m", "lockstep.hook", "--client", "codex"],
        cwd=repo,
        input=pre_payload,
        capture_output=True,
        text=True,
        env=env,
    )
    assert pre.returncode == 0

    # 2. PostToolUse (lockstep refresh --client codex)
    post = subprocess.run(
        [py, "-m", "lockstep.cli", "refresh", "--client", "codex"],
        cwd=repo,
        input=pre_payload,
        capture_output=True,
        text=True,
        env=env,
    )
    assert post.returncode == 0

    # 3. SessionStart (lockstep session-start --client codex)
    ss = subprocess.run(
        [py, "-m", "lockstep.cli", "session-start", "--client", "codex"],
        cwd=repo,
        input="{}",
        capture_output=True,
        text=True,
        env=env,
    )
    assert ss.returncode == 0

    today = dt.date.today().isoformat()
    log_file = log_dir / f"hook-{today}.jsonl"
    assert log_file.is_file()
    rows = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_event = {r.get("event"): r for r in rows}
    assert set(by_event) >= {"pre_tool", "post_refresh", "session_start"}

    for ev in ("pre_tool", "post_refresh", "session_start"):
        row = by_event[ev]
        assert row["client"] == "codex"
        assert isinstance(row["elapsed_ms"], int) and row["elapsed_ms"] >= 0

    assert by_event["post_refresh"]["outcome"] in ("rewrote", "noop")
    assert isinstance(by_event["post_refresh"]["rewrote_count"], int)
    assert by_event["session_start"]["outcome"] == "emitted"
    assert isinstance(by_event["session_start"]["context_bytes"], int)
    assert by_event["session_start"]["context_bytes"] > 0


@pytest.mark.req("hook-telemetry/lockstep-telemetry-summarizes-hook-events-and-ship-gate-verdicts-across-repositories", existing=True)
def test_telemetry_cli_summarizes_hooks_and_ship_verdicts(tmp_path, capsys):
    from lockstep.guard_domain.hook_telemetry import telemetry_cli

    today = dt.date.today().isoformat()
    state_dir = tmp_path / "state"
    (state_dir / "alpha").mkdir(parents=True)
    (state_dir / "beta").mkdir(parents=True)
    (state_dir / "alpha" / f"hook-{today}.jsonl").write_text(
        "\n".join([
            json.dumps({"at": f"{today}T10:00:00+00:00", "event": "pre_tool", "client": "claude", "decision": "pass", "elapsed_ms": 12}),
            json.dumps({"at": f"{today}T10:00:01+00:00", "event": "pre_tool", "client": "codex", "decision": "deny", "why": "derived_target", "elapsed_ms": 24}),
            json.dumps({"at": f"{today}T10:00:02+00:00", "event": "post_refresh", "client": "codex", "outcome": "rewrote", "rewrote_count": 2, "elapsed_ms": 40}),
            json.dumps({"at": f"{today}T10:00:03+00:00", "event": "session_start", "client": "claude", "outcome": "emitted", "context_bytes": 1200, "elapsed_ms": 15}),
        ]) + "\n",
        encoding="utf-8",
    )
    (state_dir / "beta" / f"hook-{today}.jsonl").write_text(
        json.dumps({"at": f"{today}T11:00:00+00:00", "event": "pre_tool", "client": "antigravity", "decision": "would_block", "elapsed_ms": 8}) + "\n",
        encoding="utf-8",
    )

    ship_logs = tmp_path / "ship-logs"
    verdicts_dir = ship_logs / "planning-verdicts"
    verdicts_dir.mkdir(parents=True)
    (verdicts_dir / f"{today}.jsonl").write_text(
        "\n".join([
            json.dumps({"time": f"{today}T10:05:00", "repo": "Owner/alpha", "gate": "intent check", "mode": "warn", "outcome": "pass", "reason": None}),
            json.dumps({"time": f"{today}T10:06:00", "repo": "Owner/beta", "gate": "intent check", "mode": "warn", "outcome": "warn", "reason": "missing receipt"}),
        ]) + "\n",
        encoding="utf-8",
    )

    rc_plain = telemetry_cli(["--days", "7", "--state-dir", str(state_dir), "--ship-log-dir", str(ship_logs)])
    plain = capsys.readouterr().out
    assert rc_plain == 0
    assert "alpha" in plain and "beta" in plain
    assert "intent check" in plain
    assert "RESULT telemetry repos=2 hook_events=5 gate_verdicts=2 exit=0" in plain

    rc_json = telemetry_cli(["--days", "7", "--state-dir", str(state_dir), "--ship-log-dir", str(ship_logs), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_json == 0
    assert payload["hook_events"] == 5
    assert payload["gate_verdicts"] == 2
    assert payload["repos"]["alpha"]["pre_tool"]["deny"] == 1
    assert payload["repos"]["alpha"]["post_refresh"]["rewrote_files"] == 2
    assert payload["repos"]["alpha"]["session_start"]["count"] == 1
    assert payload["clients"]["codex"] == 2
    assert payload["gates"]["intent check"]["warn"] == 1
    assert payload["gates"]["intent check"]["pass"] == 1


@pytest.mark.req("hook-telemetry/legacy-hook-logs-without-event-or-client-fields-are-summarized-cleanly", existing=True)
def test_legacy_rows_without_event_or_client_summarize_cleanly(tmp_path, capsys):
    from lockstep.guard_domain.hook_telemetry import telemetry_cli

    today = dt.date.today().isoformat()
    state_dir = tmp_path / "state"
    (state_dir / "legacy-repo").mkdir(parents=True)
    (state_dir / "legacy-repo" / f"hook-{today}.jsonl").write_text(
        json.dumps({"at": f"{today}T09:00:00+00:00", "decision": "pass", "why": "no_rule"}) + "\n",
        encoding="utf-8",
    )

    rc = telemetry_cli(["--days", "7", "--state-dir", str(state_dir), "--ship-log-dir", str(tmp_path / "empty"), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert data["repos"]["legacy-repo"]["pre_tool"]["pass"] == 1
    assert data["clients"]["unknown"] == 1


@pytest.mark.req("hook-telemetry/telemetry-write-errors-never-fail-a-hook-and-lockstep-cli-dispatches-lazily", existing=True)
def test_telemetry_write_errors_fail_open_and_cli_is_lazy(tmp_path):
    repo = _make_repo(tmp_path / "fail-open")
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file blocking mkdir", encoding="utf-8")
    env = {**os.environ, "LOCKSTEP_LOG_DIR": str(blocker)}
    py = sys.executable

    ss = subprocess.run(
        [py, "-m", "lockstep.cli", "session-start", "--client", "claude"],
        cwd=repo,
        input="{}",
        capture_output=True,
        text=True,
        env=env,
    )
    assert ss.returncode == 0
    assert "Demo Wiki" in ss.stdout

    rf = subprocess.run(
        [py, "-m", "lockstep.cli", "refresh", "--client", "claude"],
        cwd=repo,
        input=json.dumps({"tool_name": "Edit", "tool_input": {"file_path": "src/app.py"}, "cwd": str(repo)}),
        capture_output=True,
        text=True,
        env=env,
    )
    assert rf.returncode == 0

    lazy = subprocess.run(
        [py, "-c", "import sys, lockstep.cli as c; assert 'telemetry' in c._SUBCOMMANDS; assert 'agentic_engineering_system' not in sys.modules"],
        capture_output=True,
        text=True,
    )
    assert lazy.returncode == 0, lazy.stderr


@pytest.mark.req("hook-telemetry/commit-checks-record-pass-warn-and-block-firings-summarized-by-telemetry")
def test_commit_checks_record_pass_warn_and_block_firings_and_summarize(tmp_path, capsys):
    from lockstep.guard_domain.hook_telemetry import telemetry_cli

    repo = _make_repo(tmp_path / "check-tel")
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nchecks:\n  trace: block\n  docs: warn\n  sources: block\ndocs:\n  repo_kind: software\n",
        encoding="utf-8",
    )
    (repo / "openspec/specs/demo").mkdir(parents=True)
    (repo / "openspec/specs/demo/spec.md").write_text(
        "## Purpose\nDemo.\n\n## Requirements\n### Requirement: Needs source\nIt SHALL work.\n\n#### Scenario: Works\n- **THEN** ok\n",
        encoding="utf-8",
    )
    state_dir = tmp_path / "state"
    repo_log_dir = state_dir / repo.name
    env = {**os.environ, "LOCKSTEP_LOG_DIR": str(repo_log_dir)}
    py = sys.executable

    # 1. Passing check (`docmeta`)
    res_pass = subprocess.run([py, "-m", "lockstep.cli", "check", "docmeta", "--repo", str(repo)],
                              capture_output=True, text=True, encoding="utf-8", env=env)
    assert res_pass.returncode == 0
    # 2. Warning check (`docs` fails due to software repo with wiki/ + missing docs/ files, mode warn -> exit 0)
    res_warn = subprocess.run([py, "-m", "lockstep.cli", "check", "docs", "--repo", str(repo)],
                              capture_output=True, text=True, encoding="utf-8", env=env)
    assert res_warn.returncode == 0
    # 3. Blocking check (`sources` fails due to missing Source:, mode block -> exit 1)
    res_block = subprocess.run([py, "-m", "lockstep.cli", "check", "sources", "--repo", str(repo)],
                               capture_output=True, text=True, encoding="utf-8", env=env)
    assert res_block.returncode == 1

    today = dt.date.today().isoformat()
    log_file = repo_log_dir / f"hook-{today}.jsonl"
    assert log_file.is_file()
    rows = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_check = {r["check"]: r for r in rows if r.get("event") == "check_run"}
    assert by_check["docmeta"]["outcome"] == "pass" and by_check["docmeta"]["effective_exit"] == 0 and "detail" not in by_check["docmeta"]
    assert by_check["docs"]["outcome"] == "warn" and by_check["docs"]["exit_code"] == 1 and by_check["docs"]["effective_exit"] == 0
    assert by_check["sources"]["outcome"] == "block" and by_check["sources"]["exit_code"] == 1 and by_check["sources"]["effective_exit"] == 1
    assert "detail" in by_check["docs"] and "RESULT docs" in by_check["docs"]["detail"]
    assert "detail" in by_check["sources"] and "RESULT sources" in by_check["sources"]["detail"]
    assert all(isinstance(r["elapsed_ms"], int) and r["elapsed_ms"] >= 0 for r in by_check.values())

    rc_plain = telemetry_cli(["--days", "7", "--state-dir", str(state_dir), "--ship-log-dir", str(tmp_path / "empty")])
    plain = capsys.readouterr().out
    assert rc_plain == 0 and "check firings:" in plain and "sources: block=1" in plain and "docs: warn=1" in plain and "(recent:" in plain

    rc_json = telemetry_cli(["--days", "7", "--state-dir", str(state_dir), "--ship-log-dir", str(tmp_path / "empty"), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc_json == 0
    assert payload["checks"]["docmeta"]["pass"] == 1
    assert payload["checks"]["docs"]["warn"] == 1
    assert payload["checks"]["sources"]["block"] == 1
    assert payload["check_details"]["sources"] and payload["check_details"]["docs"]
    # check_run durations do not pollute hook latency summary (no pre_tool/post_refresh/session_start rows here).
    assert payload["repos"][repo.name]["latency"] is None
