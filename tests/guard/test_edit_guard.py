"""Behavior 5.1: at edit time the hook warns about an edit to a file the plan does not declare,
and refuses it for a file the side file marks fixed (or everywhere under `guard: {mode: block}`).

Also the hook's path extraction for Claude Code, Codex and OpenHands payloads, and the
would-block count (`pcw-hook --would-block`).
"""

import datetime as dt
import io
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest
import yaml

from lockstep.guard_domain.edit_guard import WARN_PREFIX, decide, log_dir, main, paths_from_call, shell_command, would_block_counts


def _update_side(proj: Path, **updates) -> None:
    data = yaml.safe_load((proj / "lockstep.yaml").read_text())
    data.update(updates)
    (proj / "lockstep.yaml").write_text(yaml.safe_dump(data, sort_keys=False))


def test_codex_cli_context_only_allow_warning_and_supported_fixed_deny(proj):
    """Codex rejects allow without updatedInput; context-only pass and deny are supported."""
    def invoke(command):
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(proj)}
        done = subprocess.run([sys.executable, "-I", "-m", "lockstep.hook", "--client", "codex"],
                              input=json.dumps(payload), capture_output=True, text=True, cwd=proj)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["hookSpecificOutput"] if done.stdout.strip() else {}

    warning = invoke("echo x >> src/greeter/__init__.py")
    assert "permissionDecision" not in warning
    assert warning["additionalContext"].startswith(WARN_PREFIX)
    fix(proj, "src/greeter/*")
    denied = invoke("echo x >> src/greeter/__init__.py")
    assert denied["permissionDecision"] == "deny"
    assert "skips the plan check" in denied["permissionDecisionReason"]


@pytest.mark.req("edit-guard/a-context-only-answer-carries-no-decision", existing=True)
def test_claude_context_only_answer_carries_no_decision_and_deny_keeps_it(proj):
    """A PreToolUse allow would approve the call past Claude Code's own prompt; warn context alone must not."""
    def invoke(tool: str, tool_input: dict):
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(proj)}
        done = subprocess.run([sys.executable, "-I", "-m", "lockstep.hook"],
                              input=json.dumps(payload), capture_output=True, text=True, cwd=proj)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["hookSpecificOutput"] if done.stdout.strip() else {}

    warn_ctx = invoke("Write", {"file_path": str(proj / "src/greeter/unplanned.py"), "content": "x = 1\n"})
    assert "permissionDecision" not in warn_ctx and warn_ctx["additionalContext"].startswith(WARN_PREFIX)
    # Normal edit to a planned file injects no prose (requirements live in synced docstrings).
    assert invoke("Edit", {"file_path": str(proj / "src/greeter/__init__.py")}) == {}
    fix(proj, "src/greeter/*")
    denied = invoke("Bash", {"command": "echo x >> src/greeter/__init__.py"})
    assert denied["permissionDecision"] == "deny" and denied["permissionDecisionReason"]


def test_openhands_native_cli_reads_warnings_fixed_denials(proj, tmp_path):
    """Native SDK uses working_dir and flat HookResult JSON; exit-zero deny blocks."""
    def invoke(tool, tool_input):
        payload = {"event_type": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                   "working_dir": str(proj), "session_id": "openhands-test"}
        done = subprocess.run([sys.executable, "-I", "-m", "lockstep.hook", "--client", "openhands"],
                              input=json.dumps(payload), capture_output=True, text=True, cwd=tmp_path)
        assert done.returncode == 0, done.stderr
        out = json.loads(done.stdout)
        assert "hookSpecificOutput" not in out
        return out

    create = {"path": "src/greeter/extra.py", "command": "create", "file_text": "pass"}
    assert invoke("file_editor", create)["additionalContext"].startswith(WARN_PREFIX)
    fix(proj, "src/greeter/*")
    assert invoke("file_editor", create)["decision"] == "deny"
    denied = invoke("terminal", {"command": "echo x >> src/greeter/__init__.py"})
    assert denied["decision"] == "deny" and "skips the plan check" in denied["reason"]


def hook(proj, tool: str, tool_input: dict) -> dict:
    return decide({"tool_name": tool, "tool_input": tool_input, "cwd": str(proj)})["hookSpecificOutput"]


def run_hook(proj, tool: str, tool_input: dict, monkeypatch, capsys) -> dict:
    """The hook as the agent client runs it: JSON on stdin, JSON on stdout, one log line written."""
    call = {"tool_name": tool, "tool_input": tool_input, "cwd": str(proj), "tool_use_id": "t1"}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
    monkeypatch.setattr(sys, "argv", ["pcw-hook"])
    assert main() == 0
    out = capsys.readouterr().out
    return json.loads(out)["hookSpecificOutput"] if out.strip() else {}


def log_lines(proj) -> list[dict]:
    path = log_dir(proj) / f"hook-{dt.date.today().isoformat()}.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()]


def fix(proj, *globs: str) -> None:
    _update_side(proj, fixed=list(globs))


def guard(proj, mode: str) -> None:
    """Set `guard.mode` in the project's lockstep.yaml, the only place the guard mode comes from."""
    parsed = yaml.safe_load(f"mode: {mode}")
    _update_side(proj, guard=parsed)


@pytest.mark.req("edit-guard/a-governed-file-outside-every-fixed-glob-is-warned-about", existing=True)
def test_by_default_an_undeclared_governed_file_is_warned_about_and_logged_as_would_block(proj, monkeypatch, capsys):
    out = run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    assert "permissionDecision" not in out and "permissionDecisionReason" not in out
    assert out["additionalContext"].startswith(WARN_PREFIX) and "is not in the plan" in out["additionalContext"]
    (rec,) = log_lines(proj)
    assert rec["decision"] == "would_block" and rec["why"] == "unplanned" and rec["file"] == "src/greeter/extra.py"


@pytest.mark.req("edit-guard/a-file-under-a-fixed-glob-is-refused", existing=True)
def test_a_file_the_side_file_marks_fixed_is_still_refused(proj, monkeypatch, capsys):
    fix(proj, "src/greeter/*")
    out = run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    assert out["permissionDecision"] == "deny" and "is not in the plan" in out["permissionDecisionReason"]
    assert log_lines(proj)[-1]["decision"] == "deny"
    # a file outside the fixed globs is only warned about
    assert hook(proj, "Write", {"file_path": str(proj / "src/other.py")})["permissionDecision"] == "allow"


def test_block_mode_refuses_an_edit_to_an_undeclared_governed_file(proj, monkeypatch):
    guard(proj, "block")
    out = hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")})
    assert out["permissionDecision"] == "deny" and "is not in the plan" in out["permissionDecisionReason"]


def test_shell_write_to_a_planned_file_is_warned_about_by_default_and_refused_when_fixed(proj):
    out = hook(proj, "Bash", {"command": "echo x >> src/greeter/__init__.py"})
    assert out["permissionDecision"] == "allow" and out["additionalContext"].startswith(WARN_PREFIX)
    assert "skips the plan check" in out["additionalContext"]
    fix(proj, "src/greeter/__init__.py")
    out = hook(proj, "Bash", {"command": "echo x >> src/greeter/__init__.py"})
    assert out["permissionDecision"] == "deny" and "skips the plan check" in out["permissionDecisionReason"]


def test_shell_write_creating_an_unplanned_governed_file_is_refused_like_an_edit(proj, monkeypatch, capsys):
    """Q22: `echo x > <new module>` in a governed folder gets the edit's answer, not a silent pass."""
    out = run_hook(proj, "Bash", {"command": "echo x > src/greeter/zz_new.py"}, monkeypatch, capsys)
    assert "permissionDecision" not in out and out["additionalContext"].startswith(WARN_PREFIX)
    assert "src/greeter/zz_new.py" in out["additionalContext"] and "is not in the plan" in out["additionalContext"]
    rec = log_lines(proj)[-1]
    assert rec["decision"] == "would_block" and rec["why"] == "shell_unplanned" and rec["files"] == ["src/greeter/zz_new.py"]
    guard(proj, "block")
    for command in ["echo x > src/greeter/zz_new.py", "cd src/greeter && echo x > zz_new.py",
                    "cd /tmp && echo x > " + (proj / "src/greeter/zz_new.py").as_posix(),
                    "printf x | tee -a src/greeter/zz_new.py", "touch src/greeter/zz_new.py",
                    "cp src/greeter/__init__.py src/greeter/zz_new.py",
                    "cat > src/greeter/zz_new.py <<'EOF'\nif a > b:\n    pass\nEOF",
                    "python - <<'E'\nopen('src/greeter/zz_new.py', 'w').write('x')\nE"]:
        out = hook(proj, "terminal", {"command": command})
        assert out["permissionDecision"] == "deny", command
        assert "src/greeter/zz_new.py" in out["permissionDecisionReason"] and "is not in the plan" in out["permissionDecisionReason"]


def test_shell_write_to_a_planned_file_after_cd_is_caught(proj, monkeypatch):
    guard(proj, "block")
    out = hook(proj, "Bash", {"command": "cd src/greeter && echo x >> __init__.py"})
    assert out["permissionDecision"] == "deny" and "skips the plan check" in out["permissionDecisionReason"]


def test_shell_commands_that_write_no_governed_file_pass(proj, monkeypatch, capsys):
    guard(proj, "block")
    for command in ["ls src/greeter > /tmp/x.txt 2>&1", "python -m pytest tests -q 2>&1 | tail -3",
                    "cat src/greeter/__init__.py | grep greet", "echo 'a > src/greeter/q.py'",
                    "git commit -m 'rm src/greeter/q.py'",
                    "echo x > .lockstep/scratch.txt"]:
        out = decide({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(proj)})
        assert out is None or out["hookSpecificOutput"]["permissionDecision"] == "allow", command
    # a write outside every governed folder is let through, and logged
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_name": "Bash", "cwd": str(proj),
                                                              "tool_input": {"command": "echo x > notes.txt"}})))
    monkeypatch.setattr(sys, "argv", ["pcw-hook"])
    assert main() == 0 and capsys.readouterr().out == ""
    rec = log_lines(proj)[-1]
    assert rec["decision"] == "pass" and rec["files"] == ["notes.txt"]


def test_would_block_counts_per_day(proj, monkeypatch, capsys):
    run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/more.py")}, monkeypatch, capsys)
    run_hook(proj, "Edit", {"file_path": str(proj / "src/greeter/__init__.py")}, monkeypatch, capsys)  # allowed, not counted
    old = log_dir(proj) / "hook-2000-01-01.jsonl"
    old.write_text(json.dumps({"decision": "would_block", "why": "unplanned"}) + "\n")
    today = dt.date.today().isoformat()
    assert would_block_counts(proj, days=14) == {today: 2}
    monkeypatch.chdir(proj)
    monkeypatch.setattr(sys, "argv", ["pcw-hook", "--would-block", "--days", "14"])
    assert main() == 0
    assert f"{today} 2" in capsys.readouterr().out


def test_edit_to_a_declared_file_in_step_is_allowed_silently(proj):
    assert decide({"tool_name": "Edit", "tool_input": {"file_path": str(proj / "src/greeter/__init__.py")}, "cwd": str(proj)}) is None


def test_claude_edit_payload():
    call = {"tool_name": "Edit", "tool_input": {"file_path": "/p/src/a.py"}}
    assert paths_from_call(call) == ["/p/src/a.py"]


def test_codex_apply_patch_payload():
    patch = "*** Begin Patch\n*** Update File: src/a.py\n@@\n-x\n+y\n*** Add File: tests/t.py\n+z\n*** End Patch\n"
    call = {"tool_name": "apply_patch", "tool_input": {"input": patch}}
    assert paths_from_call(call) == ["src/a.py", "tests/t.py"]


def test_other_tools_are_ignored():
    assert paths_from_call({"tool_name": "Bash", "tool_input": {"command": "ls"}}) == []


def test_shell_write_detection():
    from lockstep.guard_domain.shell_targets import written_paths
    f = "src/a.py"
    cwd = Path("/repo")

    def shell_writes(command: str, path: str) -> bool:
        return cwd / path in written_paths(command, cwd)
    writes = ["python - <<'E'\nopen('src/a.py','w').write(x)\nE", "sed -i 's/a/b/' src/a.py", "echo x > src/a.py",
              "cat >> src/a.py <<EOF", "cp b src/a.py", "printf x | tee src/a.py"]
    reads = ["cat src/a.py", "grep -n greet src/a.py", "sed -n 1,5p src/a.py", "git diff src/a.py",
             "python -m pytest tests 2>&1", 'git commit -m "x <a@b.com>" && aes evidence record VS --depends-on src/a.py',
             "make project >/dev/null && aes evidence record VS --depends-on src/a.py", "cat src/a.py > /tmp/copy.txt"]
    assert all(shell_writes(c, f) for c in writes), [c for c in writes if not shell_writes(c, f)]
    assert not any(shell_writes(c, f) for c in reads), [c for c in reads if shell_writes(c, f)]


def test_governed_folders_match_declared_roots(tmp_path):
    from lockstep.plumbing.layout_io import is_governed

    (tmp_path / "lockstep.yaml").write_text("schema: lockstep.side.v1\ngoverned: [deploy/]\nlayout: []\n")
    assert is_governed(tmp_path, "deploy/new.py")
    assert not is_governed(tmp_path, "src/other.py")


def test_openhands_file_editor_names_its_path():
    call = {"tool_name": "file_editor", "tool_input": {"command": "str_replace", "path": "/workspace/repo/src/a.py"}}
    assert paths_from_call(call) == ["/workspace/repo/src/a.py"]
    assert paths_from_call({"tool_name": "file_editor", "tool_input": {"command": "view", "path": "/w/src/a.py"}}) == []


def test_openhands_terminal_is_a_shell_tool():
    assert shell_command({"tool_name": "terminal", "tool_input": {"command": "echo x > src/a.py"}}) == "echo x > src/a.py"


def test_a_refusal_or_warning_points_at_layout_and_lockstep_show(proj, monkeypatch):
    """Q20: an agent that is stopped is told where to look next."""
    out = hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")})
    assert out["permissionDecision"] == "allow" and "uv run lockstep show" in out["additionalContext"]
    guard(proj, "block")
    out = hook(proj, "Bash", {"command": "echo x > src/greeter/extra.py"})
    assert out["permissionDecision"] == "deny" and "uv run lockstep show" in out["permissionDecisionReason"]


def test_every_call_the_hook_sees_is_logged_including_silent_passes(proj, monkeypatch, capsys):
    """Q21: a call let through with nothing to say leaves a log line too, with the shell command it ran."""
    for tool, tool_input in [("Bash", {"command": "ls src && git status --short"}),
                             ("Write", {"file_path": str(proj / "notes.txt")}),
                             ("Edit", {"file_path": str(proj / "src/greeter/__init__.py")})]:
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_name": tool, "tool_input": tool_input,
                                                                  "cwd": str(proj), "tool_use_id": tool})))
        monkeypatch.setattr(sys, "argv", ["lockstep-hook"])
        assert main() == 0
        capsys.readouterr()
    ls, note, edit = log_lines(proj)
    assert (ls["decision"], ls["why"], ls["command"], ls["files"]) == ("pass", "no_rule", "ls src && git status --short", [])
    assert (note["decision"], note["files"], note["tool_use_id"]) == ("pass", ["notes.txt"], "Write") and "command" not in note
    assert edit["decision"] == "pass" and edit["files"] == ["src/greeter/__init__.py"]


def test_a_call_outside_any_project_is_not_logged(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"},
                                                              "cwd": str(tmp_path)})))
    monkeypatch.setattr(sys, "argv", ["pcw-hook"])
    assert main() == 0 and capsys.readouterr().out == ""
    assert not (tmp_path / ".lockstep").exists() and not (tmp_path / "state").exists()


@pytest.mark.req("edit-guard/a-decision-is-logged-outside-the-checkout", existing=True)
def test_a_decision_is_logged_outside_the_checkout_and_old_logs_still_count(proj, tmp_path, monkeypatch, capsys):
    run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    today = dt.date.today().isoformat()
    assert (tmp_path / "state" / "lockstep" / proj.name / f"hook-{today}.jsonl").exists()
    assert not (proj / ".lockstep").exists() and not (proj / ".pcw").exists()
    for old in (proj / ".pcw", proj / ".lockstep"):  # logs from before the move still count
        old.mkdir()
        (old / f"hook-{today}.jsonl").write_text(json.dumps({"decision": "would_block"}) + "\n")
    assert would_block_counts(proj, days=14) == {today: 3}


@pytest.mark.req("edit-guard/a-worktree-logs-under-its-repository-name", existing=True)
def test_a_worktree_logs_under_its_main_repository_name(tmp_path):
    main_repo, lane = tmp_path / "myrepo", tmp_path / "myrepo-lane"
    (main_repo / ".git" / "worktrees" / "myrepo-lane").mkdir(parents=True)
    lane.mkdir()
    (lane / ".git").write_text(f"gitdir: {main_repo / '.git' / 'worktrees' / 'myrepo-lane'}\n")
    assert log_dir(lane) == log_dir(main_repo) == tmp_path / "state" / "lockstep" / "myrepo"


@pytest.mark.req("edit-guard/a-worktree-logs-under-its-repository-name", existing=True)
@pytest.mark.parametrize("layout", ["relative-claude-worktree", "bare"])
def test_other_worktree_layouts_find_the_main_checkout(tmp_path, layout):
    if layout == "bare":
        common, lane = tmp_path / "myrepo.git", tmp_path / "lane"
        lane.mkdir()
        (common / "worktrees" / "lane").mkdir(parents=True)
        (lane / ".git").write_text(f"gitdir: {common / 'worktrees' / 'lane'}\n")
    else:
        main_repo = tmp_path / "myrepo"
        lane = main_repo / ".claude" / "worktrees" / "x"
        (main_repo / ".git" / "worktrees" / "x").mkdir(parents=True)
        lane.mkdir(parents=True)
        (lane / ".git").write_text("gitdir: ../../../.git/worktrees/x\n")
    assert log_dir(lane) == tmp_path / "state" / "lockstep" / "myrepo"


def test_an_unwritable_log_folder_does_not_stop_the_call(proj, tmp_path, monkeypatch, capsys):
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(blocker / "logs"))
    call = {"tool_name": "Write", "tool_input": {"file_path": str(proj / "src/greeter/extra.py")}, "cwd": str(proj)}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(call)))
    monkeypatch.setattr(sys, "argv", ["pcw-hook"])
    assert main() == 0
    out = capsys.readouterr()
    assert "permissionDecision" not in json.loads(out.out)["hookSpecificOutput"]
    assert "could not write the guard log" in out.err and "LOCKSTEP_LOG_DIR" in out.err


def test_a_same_named_repository_sharing_the_folder_is_not_counted(proj, monkeypatch, capsys):
    run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    today = dt.date.today().isoformat()
    with open(log_dir(proj) / f"hook-{today}.jsonl", "a") as fh:
        fh.write(json.dumps({"decision": "would_block", "repository": "/elsewhere/" + proj.name}) + "\n")
    assert would_block_counts(proj, days=14) == {today: 1}


@pytest.mark.req("edit-guard/an-override-names-the-folder", existing=True)
def test_lockstep_log_dir_overrides_the_folder(proj, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(proj / ".lockstep"))
    run_hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")}, monkeypatch, capsys)
    assert (proj / ".lockstep" / f"hook-{dt.date.today().isoformat()}.jsonl").exists()
    assert would_block_counts(proj, days=14) == {dt.date.today().isoformat(): 1}


@pytest.mark.req("edit-guard/a-refusal-lists-the-files-the-plan-allows", existing=True)
def test_a_refusal_lists_the_files_the_plan_does_allow(proj, monkeypatch):
    guard(proj, "block")
    edit = hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")})
    shell = hook(proj, "Bash", {"command": "echo x > src/greeter/extra.py"})
    for out in (edit, shell):
        assert out["permissionDecision"] == "deny"
        assert "The plan does allow these files" in out["permissionDecisionReason"]
        assert "src/greeter/__init__.py" in out["permissionDecisionReason"].split("The plan does allow")[1]


@pytest.mark.req("edit-guard/a-refusal-lists-the-files-the-plan-allows", existing=True)
def test_the_list_is_capped_and_puts_the_same_folder_first(tmp_path, monkeypatch):
    rows = "".join(f"  - path: {p}\n    purpose: x\n" for p in
                   [*(f"docs/a{i}.py" for i in range(20)), "src/pkg/near.py"])
    (tmp_path / "lockstep.yaml").write_text(f"schema: lockstep.side.v1\nguard: {{mode: block}}\ngoverned: [src/, docs/]\nlayout:\n{rows}")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    out = hook(tmp_path, "Write", {"file_path": str(tmp_path / "src/pkg/extra.py")})
    reason = out["permissionDecisionReason"]
    listed = reason.split("The plan does allow these files")[1]
    assert "src/pkg/near.py" in listed.splitlines()[1]  # first: it shares the refused file's folder
    assert "and 6 more" in listed and listed.count("docs/a") == 14


@pytest.mark.req("edit-guard/guard-mode-block-refuses-an-unplanned-governed-file", existing=True)
def test_guard_mode_in_lockstep_yaml_sets_refuse_or_warn(proj, monkeypatch, capsys):
    unplanned = {"file_path": str(proj / "src/greeter/extra.py")}
    for mode in ("block", "true"):
        guard(proj, mode)
        out = hook(proj, "Write", unplanned)
        assert out["permissionDecision"] == "deny" and "is not in the plan" in out["permissionDecisionReason"], mode
    for mode in ("warn",):
        guard(proj, mode)
        out = run_hook(proj, "Write", unplanned, monkeypatch, capsys)
        assert "permissionDecision" not in out and out["additionalContext"].startswith(WARN_PREFIX), mode
        assert log_lines(proj)[-1]["decision"] == "would_block"


@pytest.mark.req("edit-guard/an-environment-variable-does-not-change-the-guard-mode", existing=True)
@pytest.mark.parametrize("env", ["off", "warn", "block", "strict"])
def test_a_set_pcw_mode_no_longer_changes_the_guard_mode(proj, monkeypatch, capsys, env):
    """Only lockstep.yaml sets the mode: `guard.mode: block` still refuses and `warn` still only warns, whatever PCW_MODE says."""
    unplanned = {"file_path": str(proj / "src/greeter/extra.py")}
    monkeypatch.setenv("PCW_MODE", env)
    guard(proj, "block")
    out = hook(proj, "Write", unplanned)
    assert out["permissionDecision"] == "deny" and "is not in the plan" in out["permissionDecisionReason"], env
    shell = hook(proj, "Bash", {"command": "echo x > src/greeter/extra.py"})
    assert shell["permissionDecision"] == "deny", env
    guard(proj, "warn")
    out = hook(proj, "Write", unplanned)
    assert out["permissionDecision"] == "allow" and out["additionalContext"].startswith(WARN_PREFIX), env
    assert "PCW_MODE" not in capsys.readouterr().err


@pytest.mark.req("edit-guard/an-unknown-guard-mode-refuses-and-is-reported", existing=True)
def test_an_unknown_guard_mode_refuses_and_is_reported(proj):
    from lockstep.plumbing.side_file import side_file_problems
    guard(proj, "strict")
    assert hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")})["permissionDecision"] == "deny"
    problems = side_file_problems(proj, {})
    assert any("guard.mode" in p and "strict" in p for p in problems), problems
    guard(proj, "block")
    assert not [p for p in side_file_problems(proj, {}) if "guard" in p]


@pytest.mark.req("edit-guard/off-skips-a-fixed-file-edit-and-shell-write", existing=True)
@pytest.mark.parametrize("mode", ["off", '"off"', "false"])
def test_off_skips_a_fixed_file_edit_and_shell_write(proj, monkeypatch, mode):
    guard(proj, mode)
    with (proj / "lockstep.yaml").open("a") as fh:
        fh.write("fixed: [src/**]\n")
    edit = {"tool_name": "Write", "tool_input": {"file_path": str(proj / "src/greeter/extra.py")}}
    shell = {"tool_name": "Bash", "tool_input": {"command": "echo x > src/greeter/extra.py"}}
    assert decide({**edit, "cwd": str(proj)}) is None
    assert decide({**shell, "cwd": str(proj)}) is None
    assert not list(log_dir(proj).glob("hook-*.jsonl"))


def _proj_repo(tmp_path: Path) -> Path:
    root = tmp_path / "derived"
    (root / "src").mkdir(parents=True)
    (root / "docs").mkdir(parents=True)
    (root / "generated" / "wiki").mkdir(parents=True)
    (root / "src" / "mod.py").write_text('"""Mod summary."""\n')
    (root / "docs" / "page.md").write_text(
        "# Title\n\nAuthored intro.\n\n<!-- lockstep facts: mod-status -->\nold fact\n<!-- /lockstep facts: mod-status -->\n")
    (root / "generated" / "wiki" / "core.md").write_text("# core\n")
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nguard:\n  mode: block\ngoverned: [src/]\nlayout:\n"
        "  - path: src/mod.py\n    purpose: mod\n"
        "projections:\n  - id: mod-status\n    source: src/mod.py\n    target: docs/page.md\n    fields: [description]\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


@pytest.mark.req("edit-guard/editing-inside-a-projected-fact-block-is-refused-naming-the-source", existing=True)
@pytest.mark.req("edit-guard/editing-prose-outside-a-projected-fact-block-is-allowed", existing=True)
def test_editing_inside_projected_fact_block_is_refused_and_outside_is_allowed(tmp_path, monkeypatch):
    root = _proj_repo(tmp_path)
    out = hook(root, "Edit", {"file_path": str(root / "docs/page.md"),
                              "old_string": "old fact", "new_string": "hand edited"})
    assert out["permissionDecision"] == "deny"
    reason = out["permissionDecisionReason"]
    assert "src/mod.py" in reason and "lockstep refresh" in reason
    ok = decide({"cwd": str(root), "tool_name": "Edit",
                 "tool_input": {"file_path": str(root / "docs/page.md"),
                                "old_string": "Authored intro.", "new_string": "Updated intro."}})
    assert ok is None or ok.get("hookSpecificOutput", {}).get("permissionDecision") != "deny"


@pytest.mark.req("edit-guard/editing-a-generated-wiki-file-directly-is-refused", existing=True)
def test_editing_generated_wiki_file_directly_is_refused(tmp_path, monkeypatch):
    root = _proj_repo(tmp_path)
    out = hook(root, "Edit", {"file_path": str(root / "generated/wiki/core.md"),
                              "old_string": "# core", "new_string": "# hacked"})
    assert out["permissionDecision"] == "deny"
    reason = out["permissionDecisionReason"]
    assert "openspec/specs/" in reason and "lockstep check project" in reason


@pytest.mark.req("edit-guard/editing-a-generated-wiki-file-directly-is-refused")
def test_layout_free_repo_blocks_generated_edits_and_allows_normal_python_edits(tmp_path, monkeypatch):
    root = tmp_path / "lean"
    (root / "src").mkdir(parents=True)
    (root / "docs" / "generated" / "wiki").mkdir(parents=True)
    (root / "generated" / "wiki").mkdir(parents=True)
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n", encoding="utf-8")
    (root / "docs" / "INDEX.md").write_text("# Index\n", encoding="utf-8")
    (root / "docs" / "generated" / "wiki" / "core.md").write_text("# core\n", encoding="utf-8")
    (root / "generated" / "wiki" / "core.md").write_text("# core\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for rel in ("docs/INDEX.md", "docs/generated/wiki/core.md", "generated/wiki/core.md"):
        denied = hook(root, "Edit", {"file_path": str(root / rel),
                                     "old_string": "# ", "new_string": "# hacked "})
        assert denied["permissionDecision"] == "deny", rel
        assert "openspec/specs/" in denied["permissionDecisionReason"], rel
    assert decide({"cwd": str(root), "tool_name": "Bash",
                   "tool_input": {"command": "echo hacked > docs/generated/wiki/core.md"}}) is None
    allowed = decide({"cwd": str(root), "tool_name": "Write",
                      "tool_input": {"file_path": str(root / "src/brand_new.py"), "content": '"""New module."""\n'}})
    assert allowed is None or allowed.get("hookSpecificOutput", {}).get("permissionDecision") != "deny"


def test_layout_free_guard_regressions(tmp_path, monkeypatch):
    """Audit regressions: out-of-repo nonexistent parent, guard.mode off, ignored .venv shell read, _log_pass, and document_homes."""
    import io

    from lockstep.guard_domain.edit_guard import main as hook_main

    root = tmp_path / "lean"
    (root / "openspec" / "specs" / "core").mkdir(parents=True)
    (root / "openspec" / "specs" / "core" / "spec.md").write_text(
        "## Purpose\nCore.\n\n## Requirements\n### Requirement: Do it\nShall do it.\n"
    )
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text('"""App.\n\nImplements: core/do-it\n"""\n')
    (root / ".venv" / "pkg").mkdir(parents=True)
    (root / ".venv" / "pkg" / "mod.py").write_text('"""Foreign.\n\nImplements: foreign/missing\n"""\n')
    (root / ".gitignore").write_text(".venv/\n")
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngenerated_wiki: true\ndocument_homes:\n  openspec/: specs\n  generated/: gen\n"
    )
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    log_folder = tmp_path / "logs"
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(log_folder))

    # 1. Writing to a nonexistent directory outside the repo must not crash with ValueError.
    outside = tmp_path / "nonexistent_parent_dir" / "foo.py"
    assert decide({"cwd": str(root), "tool_name": "Write",
                   "tool_input": {"file_path": str(outside), "content": "x = 1\n"}}) is None

    # 2. Shell command reading a git-ignored .venv/.py file must not emit fake missing-requirement text.
    assert decide({"cwd": str(root), "tool_name": "Bash",
                   "tool_input": {"command": "sed -n 1,5p .venv/pkg/mod.py"}}) is None

    # 3. Misplaced Markdown file outside document_homes triggers a document_home warning/refusal on Write,
    #    while Bash shell commands do not trigger document_home heuristics (2026-12-29 Q71 telemetry cut).
    stray = decide({"cwd": str(root), "tool_name": "Write",
                    "tool_input": {"file_path": str(root / "stray.md"), "content": "# stray\n"}})
    assert stray is not None and "document_homes" in (
        stray["hookSpecificOutput"].get("permissionDecisionReason")
        or stray["hookSpecificOutput"].get("additionalContext") or ""
    )
    stray_sh = decide({"cwd": str(root), "tool_name": "Bash",
                       "tool_input": {"command": "cat > stray.md <<'EOF'\n# stray\nEOF"}})
    assert stray_sh is None

    # 4. Passing call in a layout-free repo is logged by _log_pass.
    monkeypatch.setattr(sys, "argv", ["lockstep-hook"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({
        "cwd": str(root), "tool_name": "Write",
        "tool_input": {"file_path": str(root / "src/plain.py"), "content": "x = 1\n"},
    })))
    assert hook_main() == 0
    logged = [json.loads(line) for p in log_folder.glob("hook-*.jsonl") for line in p.read_text().splitlines()]
    assert any(r.get("decision") == "pass" and "src/plain.py" in (r.get("files") or []) for r in logged)

    # 5. guard.mode: off suppresses PreToolUse OpenSpec handover on both Edit and Bash in layout-free repos.
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  mode: off\n")
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(root / "src/app.py"), "old_string": "App.", "new_string": "App2."}}) is None
    assert decide({"cwd": str(root), "tool_name": "Bash",
                   "tool_input": {"command": "cat src/app.py"}}) is None


@pytest.mark.req("edit-guard/antigravity-pretooluse-logs-and-enforces-derived-targets-and-requirement-handovers", existing=True)
def test_antigravity_pretooluse_logs_and_enforces_derived_targets_and_requirement_handovers(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\ngenerated_wiki: true\n")
    (root / "openspec/specs/core").mkdir(parents=True)
    (root / "openspec/specs/core/spec.md").write_text("### Requirement: Greets user\n\nThe app SHALL greet.\n")
    (root / "src").mkdir(parents=True)
    (root / "src/app.py").write_text('"""App.\n\nImplements: core/greets-user\n"""\n')
    (root / "generated/wiki").mkdir(parents=True)
    (root / "generated/wiki/core.md").write_text("# core\n")
    log_folder = tmp_path / "logs"
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(log_folder))

    def call_agy(tool_name: str, args: dict) -> dict:
        payload = {"cwd": str(root), "hookEventName": "PreToolUse",
                   "toolCall": {"id": "tc-1", "name": tool_name, "args": args}}
        monkeypatch.setattr(sys, "argv", ["lockstep-hook", "--client", "antigravity"])
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        assert main() == 0
        return json.loads(capsys.readouterr().out)

    denied = call_agy("edit_file", {"Path": str(root / "generated/wiki/core.md")})
    assert denied["decision"] == "deny" and "openspec/specs/" in denied["reason"]

    allowed = call_agy("edit_file", {"Path": str(root / "src/app.py")})
    assert allowed == {"decision": "allow"}

    shell_allowed = call_agy("run_command", {"CommandLine": "echo hacked > generated/wiki/core.md"})
    assert shell_allowed["decision"] == "allow"

    logged = [json.loads(line) for p in log_folder.glob("hook-*.jsonl") for line in p.read_text().splitlines()]
    assert len(logged) == 3 and logged[0]["decision"] == "deny" and logged[1]["decision"] == "pass"


@pytest.mark.req("edit-guard/context-handover-can-be-switched-off-while-derived-target-protection-blocks", existing=True)
def test_context_handover_off_while_derived_targets_blocks(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngenerated_wiki: true\nguard:\n  derived_targets: block\n"
    )
    (root / "openspec/specs/core").mkdir(parents=True)
    (root / "openspec/specs/core/spec.md").write_text("### Requirement: Greets user\n\nThe app SHALL greet.\n")
    (root / "src").mkdir(parents=True)
    (root / "src/app.py").write_text('"""App.\n\nImplements: core/greets-user\n"""\n')
    (root / "generated/wiki").mkdir(parents=True)
    (root / "generated/wiki/core.md").write_text("# core\n")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))

    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(root / "src/app.py")}}) is None
    assert decide({"cwd": str(root), "tool_name": "Bash",
                   "tool_input": {"command": "cat src/app.py"}}) is None
    denied = decide({"cwd": str(root), "tool_name": "Edit",
                     "tool_input": {"file_path": str(root / "generated/wiki/core.md")}})
    assert denied is not None and denied["hookSpecificOutput"]["permissionDecision"] == "deny"

    from lockstep.checks_domain.check_show import parts as report_parts
    by_name = {p.part: p.mode for p in report_parts(root)}
    assert by_name["guard.derived_targets"] == "block" and "guard.context_handover" not in by_name


@pytest.mark.req("edit-guard/derived-targets-can-be-set-to-warn-or-off-independently", existing=True)
def test_derived_targets_warn_and_off_independently(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "generated/wiki").mkdir(parents=True)
    (root / "generated/wiki/core.md").write_text("# core\n")
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))

    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  derived_targets: warn\n")
    warned = decide({"cwd": str(root), "tool_name": "Edit",
                     "tool_input": {"file_path": str(root / "generated/wiki/core.md")}})
    assert warned is not None and warned["hookSpecificOutput"]["permissionDecision"] == "allow"
    assert warned["hookSpecificOutput"]["additionalContext"].startswith(WARN_PREFIX)

    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  derived_targets: off\n")
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(root / "generated/wiki/core.md")}}) is None


@pytest.mark.req("edit-guard/unplanned-files-and-symbols-can-be-switched-off-mid-turn-independently-of-layout", existing=True)
def test_unplanned_files_and_symbols_off_mid_turn_under_fixed(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "src").mkdir(parents=True)
    (root / "src/mod.py").write_text('"""Mod."""\n\ndef kept() -> int:\n    return 1\n')
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "governed: [src/]\n"
        "fixed: ['src/*']\n"
        "guard:\n  unplanned_files: off\n  symbols: off\n"
        "layout:\n"
        "  - path: src/mod.py\n    purpose: planned\n    implements: []\n    exports: ['kept() -> int']\n"
    )
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))

    assert decide({"cwd": str(root), "tool_name": "Write",
                   "tool_input": {"file_path": str(root / "src/extra.py"), "content": "x = 1\n"}}) is None
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(root / "src/mod.py"),
                                  "old_string": "return 1\n",
                                  "new_string": "return 1\n\ndef extra() -> int:\n    return 2\n"}}) is None

    # PCW_MODE=block in the environment no longer overrides committed guard.symbols: off / guard.unplanned_files: off.
    monkeypatch.setenv("PCW_MODE", "block")
    assert decide({"cwd": str(root), "tool_name": "Write",
                   "tool_input": {"file_path": str(root / "src/extra.py"), "content": "x = 1\n"}}) is None
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(root / "src/mod.py"),
                                  "old_string": "return 1\n",
                                  "new_string": "return 1\n\ndef extra() -> int:\n    return 2\n"}}) is None

    # Explicit guard.unplanned_files: warn still blocks fixed: globs; read-only shell commands inject nothing in layout repos.
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "governed: [src/]\n"
        "fixed: ['src/*']\n"
        "guard:\n  unplanned_files: warn\n"
        "layout:\n"
        "  - path: src/mod.py\n    purpose: planned\n    implements: []\n    exports: ['kept() -> int']\n"
    )
    fixed_denied = decide({"cwd": str(root), "tool_name": "Write",
                           "tool_input": {"file_path": str(root / "src/extra.py"), "content": "x = 1\n"}})
    assert fixed_denied is not None and fixed_denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert decide({"cwd": str(root), "tool_name": "Bash",
                   "tool_input": {"command": "sed -n '1,5p' src/mod.py"}}) is None

    # side_file._read returns a deep copy so mutating it cannot corrupt subsequent reads.
    from lockstep.plumbing.side_file import _read
    first = _read(root)
    assert first is not None
    first["guard"]["unplanned_files"] = "off"
    second = _read(root)
    assert second is not None and second["guard"]["unplanned_files"] == "warn"


@pytest.mark.req("edit-guard/unknown-guard-sub-key-or-mode-fails-closed-and-is-reported", existing=True)
def test_unknown_guard_sub_key_or_mode_fails_closed_and_reported(proj, monkeypatch):
    from lockstep.plumbing.side_file import side_file_problems
    # Retired guard keys set to off are silently accepted for backward compatibility.
    _update_side(proj, guard={"derived_targets": "block", "context_handover": "off", "reads": False})
    assert side_file_problems(proj, {}) == []
    # Active retired guard keys are explicitly reported as retired.
    _update_side(proj, guard={"context_handover": "warn", "reads": "block"})
    retired_problems = side_file_problems(proj, {})
    assert any("guard.context_handover" in p and "retired" in p for p in retired_problems), retired_problems
    assert any("guard.reads" in p and "retired" in p for p in retired_problems), retired_problems
    _update_side(proj, guard={"unplanned_files": "strict", "bogus_key": "warn"})
    problems = side_file_problems(proj, {})
    assert any("guard.unplanned_files" in p and "strict" in p for p in problems), problems
    assert any("bogus_key" in p for p in problems), problems
    out = hook(proj, "Write", {"file_path": str(proj / "src/greeter/extra.py")})
    assert out["permissionDecision"] == "deny"


@pytest.mark.req("edit-guard/editing-inside-a-generated-requirement-docstring-block-is-refused-while-normal-code-edits-are-allowed", existing=True)
def test_editing_generated_requirement_docstring_block_is_refused(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  mode: warn\n  derived_targets: block\n")
    (root / "src").mkdir()
    mod = root / "src/mod.py"
    mod.write_text(
        '"""Module summary.\n\n'
        'Implements: core/greet\n\n'
        'Requirement text (generated):\n'
        '    core/greet: The app SHALL greet.\n'
        '"""\n\n'
        'def greet() -> str:\n'
        '    """Say hello.\n\n'
        '    Implements: core/greet\n\n'
        '    Requirement text (generated):\n'
        '        core/greet: The app SHALL greet.\n'
        '    """\n'
        '    return "hi"\n'
    )
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(tmp_path / "logs"))

    # Editing inside a Requirement text (generated): block is refused naming openspec/specs/ and lockstep check project.
    denied = decide({"cwd": str(root), "tool_name": "Edit",
                     "tool_input": {"file_path": str(mod),
                                    "old_string": "        core/greet: The app SHALL greet.",
                                    "new_string": "        core/greet: Hand-edited requirement."}})
    assert denied is not None and denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    reason = denied["hookSpecificOutput"]["permissionDecisionReason"]
    assert "openspec/specs/" in reason and "lockstep check project" in reason

    # Editing normal Python code or authored docstring text outside the generated block is allowed.
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(mod),
                                  "old_string": 'return "hi"',
                                  "new_string": 'return "hello"'}}) is None
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(mod),
                                  "old_string": "Say hello.",
                                  "new_string": "Say hello warmly."}}) is None

    # Deleting the whole function (not hand-editing its generated block) is allowed.
    assert decide({"cwd": str(root), "tool_name": "Write",
                   "tool_input": {"file_path": str(mod),
                                  "content": mod.read_text().split("\ndef greet")[0] + "\n"}}) is None

    # Turning derived_targets off allows editing inside the block.
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  derived_targets: off\n")
    assert decide({"cwd": str(root), "tool_name": "Edit",
                   "tool_input": {"file_path": str(mod),
                                  "old_string": "        core/greet: The app SHALL greet.",
                                  "new_string": "        core/greet: Hand-edited requirement."}}) is None


@pytest.mark.req("edit-guard/derived-targets-can-be-set-to-warn-or-off-independently", existing=True)
def test_guard_warn_applies_to_derived_targets(tmp_path, monkeypatch):
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngenerated_wiki: true\nguard: {mode: warn, derived_targets: warn}\n")
    (tmp_path / "generated/wiki").mkdir(parents=True)
    (tmp_path / "generated/wiki/index.md").write_text("# Index\n")
    out = decide({"cwd": str(tmp_path), "tool_name": "Write",
                  "tool_input": {"file_path": str(tmp_path / "generated/wiki/index.md"), "content": "x"}})
    assert out is not None and out["hookSpecificOutput"]["permissionDecision"] == "allow"
    assert "generated/wiki/index.md" in out["hookSpecificOutput"]["additionalContext"]


@pytest.mark.req("edit-guard/antigravity-pretooluse-logs-and-enforces-derived-targets-and-requirement-handovers", existing=True)
def test_antigravity_normalization_preserves_content_and_ignores_dot_agents_cwd(tmp_path, monkeypatch):
    from lockstep.guard_domain.edit_guard import _normalize_antigravity
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngenerated_wiki: true\n"
        "projections:\n  - id: p1\n    source: src/a.py\n    target: README.md\n"
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text('"""demo"""\n')
    (tmp_path / "generated/wiki").mkdir(parents=True)
    (tmp_path / "generated/wiki/index.md").write_text("# Index\n")
    (tmp_path / "README.md").write_text(
        "# Doc\n<!-- lockstep facts: p1 -->\nold\n<!-- /lockstep facts: p1 -->\n"
    )
    (tmp_path / ".agents").mkdir()
    monkeypatch.chdir(tmp_path)

    # Relative path with payload cwd=.agents resolves against post-`cd ..` repo root.
    rel_out = decide(_normalize_antigravity({
        "cwd": str(tmp_path / ".agents"),
        "toolCall": {"id": "t-rel", "name": "edit_file", "args": {"Path": "generated/wiki/index.md"}},
    }))
    assert rel_out is not None and rel_out["hookSpecificOutput"]["permissionDecision"] == "deny"

    # Write content and edit Target/Replacement are forwarded so projected fact-block edits are refused.
    write_out = decide(_normalize_antigravity({
        "cwd": str(tmp_path / ".agents"),
        "toolCall": {
            "id": "t-w",
            "name": "write_to_file",
            "args": {
                "TargetFile": str(tmp_path / "README.md"),
                "CodeContent": "# Doc\n<!-- lockstep facts: p1 -->\ntampered\n<!-- /lockstep facts: p1 -->\n",
            },
        },
    }))
    assert write_out is not None and write_out["hookSpecificOutput"]["permissionDecision"] == "deny"

    edit_out = decide(_normalize_antigravity({
        "cwd": str(tmp_path / ".agents"),
        "toolCall": {
            "id": "t-e",
            "name": "edit_file",
            "args": {"Path": "README.md", "Target": "old", "Replacement": "tampered"},
        },
    }))
    assert edit_out is not None and edit_out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_warn_document_home_does_not_bypass_block_unplanned_or_fixed(tmp_path, monkeypatch):
    (tmp_path / "openspec/specs/core").mkdir(parents=True)
    (tmp_path / "openspec/specs/core/spec.md").write_text("# core\n\n### Requirement: Keep\n\nKeep.\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/planned.py").write_text('"""Implements: core/keep"""\n', encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "governed: [src/]\n"
        "fixed: ['src/*']\n"
        "guard:\n"
        "  mode: warn\n"
        "document_homes:\n"
        "  docs/arch/: Architecture docs\n"
        "layout:\n"
        "  - path: src/planned.py\n"
        "    purpose: Planned module\n"
        "    implements: [core/keep]\n"
        "    tests: [tests/test_planned.py]\n",
        encoding="utf-8",
    )
    # 1) Shell command touching a warn-only misplaced doc AND a fixed/unplanned code file MUST deny.
    out = decide({"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "echo hi > rogue.md && echo x=1 > src/unplanned.py"}})
    assert out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    # 2) Edit-vs-shell parity when unplanned_files is block and document_homes is warn.
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "governed: [docs/]\n"
        "guard:\n"
        "  mode: warn\n"
        "  unplanned_files: block\n"
        "  document_homes: warn\n"
        "document_homes:\n"
        "  docs/arch/: Architecture docs\n"
        "layout:\n"
        "  - path: src/planned.py\n"
        "    purpose: Planned module\n"
        "    implements: [core/keep]\n"
        "    tests: [tests/test_planned.py]\n",
        encoding="utf-8",
    )
    shell_out = decide({"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "echo hi > docs/rogue.md"}})
    assert shell_out is not None and shell_out["hookSpecificOutput"]["permissionDecision"] == "deny"

    # 3) Multi-file apply_patch where file 1 warns (document_home) and file 2 denies (unplanned) MUST deny
    #    and keep only the deny record relative to prior _PENDING entries.
    from lockstep.guard_domain import edit_guard as _hook
    _hook._PENDING.clear()
    _hook._PENDING.append((tmp_path, {"decision": "prior"}))
    patch = "*** Begin Patch\n*** Add File: rogue.md\n+hi\n*** Add File: docs/unplanned.md\n+x\n*** End Patch\n"
    patch_out = decide({"tool_name": "apply_patch", "cwd": str(tmp_path), "tool_input": {"input": patch}})
    assert patch_out is not None and patch_out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert [r["decision"] for _, r in _hook._PENDING] == ["prior", "deny"]
    _hook._PENDING.clear()

    # 4) fixed: globs stay blocking under guard.derived_targets: warn.
    (tmp_path / "generated").mkdir(exist_ok=True)
    (tmp_path / "generated/files.md").write_text("# Files\n", encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nfixed: ['generated/*']\nguard:\n  mode: warn\n  derived_targets: warn\n",
        encoding="utf-8",
    )
    fixed_out = decide({"tool_name": "Edit", "cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "generated/files.md")}})
    assert fixed_out is not None and fixed_out["hookSpecificOutput"]["permissionDecision"] == "deny"
    _hook._PENDING.clear()


def test_captured_codex_cli_0_174_0_hook_payloads_replay_cleanly(tmp_path, monkeypatch, capsys):
    """Q26: replay sanitized real codex-cli 0.174.0 SessionStart/PreToolUse/PostToolUse payloads."""
    import io
    import sys
    from lockstep.refresh_cli import refresh_cli
    from lockstep.guard_domain.edit_guard import main as hook_main
    from lockstep.guard_domain.session_start import session_start_cli

    fixture = json.loads(
        (Path(__file__).parent.parent / "lockstep" / "fixtures" / "codex-cli-0.174.0-hooks.json").read_text(encoding="utf-8")
    )
    assert fixture["codex_cli_version"] == "codex-cli 0.174.0"
    assert fixture["observed_environment"] == {"codex_project_dir_set": False, "hook_cwd_equals_repo_root": True}

    root = tmp_path / "codex-repo"
    (root / ".git").mkdir(parents=True)
    (root / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nowner: Example\ngenerated_wiki: true\nfile_index: true\n"
        "guard:\n  mode: warn\n  derived_targets: block\n",
        encoding="utf-8",
    )
    (root / "openspec/specs/demo").mkdir(parents=True)
    (root / "openspec/specs/demo/spec.md").write_text(
        "## Requirements\n\n### Requirement: Greets user\n\nThe app SHALL greet the caller warmly.\n",
        encoding="utf-8",
    )
    (root / "src").mkdir()
    (root / "src/app.py").write_text('"""Demo app.\n\nImplements: demo/greets-user\n"""\n\ndef greet() -> str:\n    return "hello"\n')
    (root / "wiki").mkdir()
    (root / "wiki/index.md").write_text("# Demo Wiki\n\nCANARY_SESSION_START_TOKEN\n", encoding="utf-8")
    (root / "generated/wiki").mkdir(parents=True)
    (root / "generated/wiki/index.md").write_text("# Generated Wiki Index\nORIGINAL_GENERATED_LINE\n", encoding="utf-8")

    log_dir = tmp_path / "logs"
    monkeypatch.setenv("LOCKSTEP_LOG_DIR", str(log_dir))
    monkeypatch.chdir(root)

    def _event(name: str) -> dict:
        ev = dict(fixture["events"][name])
        ev["cwd"] = str(root)
        return ev

    # 1. SessionStart delivers wiki/index.md orientation for codex.
    assert session_start_cli(["--client", "codex", "--repo", str(root)]) == 0
    ss_out = json.loads(capsys.readouterr().out)
    assert ss_out["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert "CANARY_SESSION_START_TOKEN" in ss_out["hookSpecificOutput"]["additionalContext"]

    # 2. PreToolUse apply_patch targeting generated/wiki/index.md denies cleanly.
    monkeypatch.setattr(sys, "argv", ["lockstep-hook", "--client", "codex"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(_event("pre_tool_use_deny"))))
    assert hook_main() == 0
    deny_out = json.loads(capsys.readouterr().out)
    assert deny_out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "generated/wiki/index.md" in deny_out["hookSpecificOutput"]["permissionDecisionReason"]

    # 3. PreToolUse apply_patch targeting src/app.py allows cleanly (no stdout).
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(_event("pre_tool_use_allow"))))
    assert hook_main() == 0
    assert capsys.readouterr().out == ""

    # 4. PostToolUse apply_patch targeting src/app.py refreshes docstrings and generated wiki/index.
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(_event("post_tool_use_refresh"))))
    assert refresh_cli(["--client", "codex"]) == 0
    capsys.readouterr()
    assert "Requirement text (generated):" in (root / "src/app.py").read_text(encoding="utf-8")
    assert "demo/greets-user: The app SHALL greet the caller warmly." in (root / "src/app.py").read_text(encoding="utf-8")
    assert (root / "docs/INDEX.md").is_file() and (root / "docs/generated/files.md").is_file()

    # Verify full lifecycle events and both PreToolUse decisions were logged accurately.
    records = [json.loads(line) for p in sorted(log_dir.glob("hook-*.jsonl")) for line in p.read_text().splitlines()]
    assert [r.get("event") for r in records] == ["session_start", "pre_tool", "pre_tool", "post_refresh"]
    pre_records = [r for r in records if r.get("event") == "pre_tool"]
    assert [r["decision"] for r in pre_records] == ["deny", "pass"]
    assert pre_records[0]["file"] == "generated/wiki/index.md" and pre_records[1]["files"] == ["src/app.py"]


def test_notebook_edit_uses_notebook_path_for_guard(tmp_path):
    (tmp_path / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  mode: block\n", encoding="utf-8")
    (tmp_path / "generated").mkdir()
    nb = tmp_path / "generated/report.ipynb"
    nb.write_text("{}", encoding="utf-8")
    call = {"tool_name": "NotebookEdit", "cwd": str(tmp_path), "tool_input": {"notebook_path": str(nb)}}
    assert paths_from_call(call) == [str(nb)]
    out = decide(call)
    assert out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_req_markers_preserves_enclosing_class_name(tmp_path):
    from lockstep.plumbing.openspec_io import req_markers

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_cls.py").write_text(
        'import pytest\n\nclass TestDemo:\n    @pytest.mark.req("demo/works")\n    def test_inside(self):\n        assert True\n',
        encoding="utf-8",
    )
    found = req_markers(tmp_path)
    assert [(sid, nodeid) for sid, _where, nodeid in found] == [("demo/works", "tests/test_cls.py::TestDemo::test_inside")]


def test_malformed_lockstep_yaml_fails_closed_in_derived_target_guard(tmp_path):
    (tmp_path / "lockstep.yaml").write_text("schema: [unclosed\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Doc\n", encoding="utf-8")
    out = decide({"tool_name": "Edit", "cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "README.md")}})
    assert out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "lockstep.yaml" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_editing_inside_arch_diagram_or_specs_block_is_refused_and_outside_is_allowed(tmp_path):
    (tmp_path / "lockstep.yaml").write_text("schema: lockstep.side.v1\n", encoding="utf-8")
    arc = tmp_path / "docs/architecture/arc42.md"
    arc.parent.mkdir(parents=True)
    arc.write_text(
        "# Arch\n\nIntro.\n\n<!-- lockstep arch-diagram -->\n```mermaid\nflowchart TD\n```\n<!-- /lockstep arch-diagram -->\n",
        encoding="utf-8",
    )
    # Editing inside the generated diagram block is denied.
    deny = decide({
        "tool_name": "Edit",
        "cwd": str(tmp_path),
        "tool_input": {"file_path": str(arc), "old_string": "flowchart TD", "new_string": "flowchart LR"},
    })
    assert deny is not None and deny["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "lockstep arch-diagram" in deny["hookSpecificOutput"]["permissionDecisionReason"]

    # Editing hand-written prose outside the diagram block is allowed.
    allow = decide({
        "tool_name": "Edit",
        "cwd": str(tmp_path),
        "tool_input": {"file_path": str(arc), "old_string": "Intro.", "new_string": "Updated intro."},
    })
    assert allow is None or allow["hookSpecificOutput"]["permissionDecision"] == "allow"

    # Editing inside AGENTS.md <!-- lockstep:specs:start --> is also denied.
    agents = tmp_path / "AGENTS.md"
    agents.write_text(
        "# Agents\n\n<!-- lockstep:specs:start -->\n- [core](openspec/specs/core/spec.md)\n<!-- lockstep:specs:end -->\n",
        encoding="utf-8",
    )
    deny_specs = decide({
        "tool_name": "Edit",
        "cwd": str(tmp_path),
        "tool_input": {"file_path": str(agents), "old_string": "- [core]", "new_string": "- [hacked]"},
    })
    assert deny_specs is not None and deny_specs["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "lockstep:specs:start" in deny_specs["hookSpecificOutput"]["permissionDecisionReason"]

    # Shell commands skip derived_target heuristics at edit time (2026-12-29 Q71 cut; pre-push/ship enforce deterministically).
    shell_pass = decide({
        "tool_name": "Bash",
        "cwd": str(tmp_path),
        "tool_input": {"command": "echo hacked > docs/architecture/arc42.md"},
    })
    assert shell_pass is None

    # Direct edit to generated .importlinter is denied.
    il = tmp_path / ".importlinter"
    il.write_text("# Generated from docs/architecture/*.c4 by `lockstep check arch gen`. Do not edit by hand.\n", encoding="utf-8")
    deny_il = decide({
        "tool_name": "Edit",
        "cwd": str(tmp_path),
        "tool_input": {"file_path": str(il), "old_string": "Generated", "new_string": "Edited"},
    })
    assert deny_il is not None and deny_il["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert ".importlinter" in deny_il["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.req("edit-guard/opt-in-spec-first-guard-blocks-new-governed-behavior-until-approved-spec-exists")
def test_opt_in_spec_first_guard_blocks_new_governed_behavior_until_approved_spec_exists(tmp_path):
    (tmp_path / "src" / "pkg").mkdir(parents=True)
    existing = tmp_path / "src" / "pkg" / "existing.py"
    existing.write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngoverned:\n  - src/pkg/\n"
        "guard:\n  mode: warn\n  derived_targets: block\n  spec_first: block\n",
        encoding="utf-8",
    )

    # 1. Missing spec blocks both Write and Bash creation of new governed behavior.
    billing = tmp_path / "src" / "pkg" / "billing.py"
    d1 = decide({"tool_name": "Write", "cwd": str(tmp_path), "tool_input": {"file_path": str(billing), "content": "X = 1\n"}})
    assert d1 is not None and d1["hookSpecificOutput"]["permissionDecision"] == "deny"
    r1 = d1["hookSpecificOutput"]["permissionDecisionReason"]
    assert "lockstep.yaml" in r1 and "openspec/specs/billing/spec.md" in r1 and "lockstep planning" in r1
    d1_sh = decide({"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "echo 'X = 1' > src/pkg/billing.py"}})
    assert d1_sh is not None and d1_sh["hookSpecificOutput"]["permissionDecision"] == "deny"

    # 2. Spec with only `Source: inferred by agent` still blocks.
    spec = tmp_path / "openspec" / "specs" / "billing" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# billing\n\n### Requirement: Bill users\nBills users.\n\nSource: inferred by agent\n", encoding="utf-8")
    d2 = decide({"tool_name": "Write", "cwd": str(tmp_path), "tool_input": {"file_path": str(billing), "content": "X = 1\n"}})
    assert d2 is not None and d2["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "lockstep.yaml" in d2["hookSpecificOutput"]["permissionDecisionReason"]

    # 3. Spec with stakeholder approval (`Source: Brian`) allows creating the new behavior file.
    spec.write_text("# billing\n\n### Requirement: Bill users\nBills users.\n\nSource: Brian, 2026-12-28: \"approved\"\n", encoding="utf-8")
    assert decide({"tool_name": "Write", "cwd": str(tmp_path), "tool_input": {"file_path": str(billing), "content": "X = 1\n"}}) is None

    # 4. Existing governed file edit is never blocked by spec_first (even if its spec has no Source:).
    ex_spec = tmp_path / "openspec" / "specs" / "existing" / "spec.md"
    ex_spec.parent.mkdir(parents=True)
    ex_spec.write_text("# existing\n\n### Requirement: Legacy\nLegacy.\n", encoding="utf-8")
    assert decide({"tool_name": "Edit", "cwd": str(tmp_path),
                   "tool_input": {"file_path": str(existing), "old_string": "X = 1", "new_string": "X = 2"}}) is None

    # 5. Default when guard.spec_first is omitted (`off`) does not block new governed files.
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngoverned:\n  - src/pkg/\nguard:\n  mode: warn\n  derived_targets: block\n",
        encoding="utf-8",
    )
    other = tmp_path / "src" / "pkg" / "unplanned_new.py"
    d_off = decide({"tool_name": "Write", "cwd": str(tmp_path), "tool_input": {"file_path": str(other), "content": "X = 1\n"}})
    assert d_off is None or d_off["hookSpecificOutput"]["permissionDecision"] != "deny"


def test_malformed_lockstep_yaml_in_shell_spec_first_and_gitignored_index_refuse_cleanly(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "docs").mkdir()
    idx = tmp_path / "docs" / "INDEX.md"
    idx.write_text("# Index\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("docs/INDEX.md\n", encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text("schema: lockstep.side.v1\nguard:\n  derived_targets: block\n", encoding="utf-8")
    d_idx = decide({"tool_name": "Edit", "cwd": str(tmp_path), "tool_input": {"file_path": str(idx), "old_string": "Index", "new_string": "Hacked"}})
    assert d_idx is not None and d_idx["hookSpecificOutput"]["permissionDecision"] == "deny"

    # Malformed lockstep.yaml in shell spec-first path denies cleanly instead of raising ConfigError.
    (tmp_path / "lockstep.yaml").write_text("schema: [broken\n", encoding="utf-8")
    d_bad = decide({"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "echo 'X=1' > src/pkg/new_mod.py"}})
    assert d_bad is not None and d_bad["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "lockstep.yaml" in d_bad["hookSpecificOutput"]["permissionDecisionReason"]


def test_apply_patch_fails_closed_on_derived_blocks_and_spec_first_supports_dot_and_exact_governed(tmp_path):
    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    mod = tmp_path / "src" / "pkg" / "mod.py"
    mod.write_text('"""Mod.\n\nImplements: core/a\n\nRequirement text (generated):\n    core/a: Spec.\n"""\n', encoding="utf-8")
    page = tmp_path / "docs" / "page.md"
    page.write_text("# Doc\n<!-- lockstep arch-diagram -->\nold\n<!-- /lockstep arch-diagram -->\n", encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\ngoverned: ['.']\nguard:\n  derived_targets: block\n  spec_first: block\n",
        encoding="utf-8",
    )
    patch_mod = "*** Begin Patch\n*** Update File: src/pkg/mod.py\n@@\n-    core/a: Spec.\n+    core/a: Hacked.\n*** End Patch\n"
    d_mod = decide({"tool_name": "apply_patch", "cwd": str(tmp_path), "tool_input": {"input": patch_mod}})
    assert d_mod is not None and d_mod["hookSpecificOutput"]["permissionDecision"] == "deny"
    patch_md = "*** Begin Patch\n*** Update File: docs/page.md\n@@\n-old\n+hacked\n*** End Patch\n"
    d_md = decide({"tool_name": "apply_patch", "cwd": str(tmp_path), "tool_input": {"input": patch_md}})
    assert d_md is not None and d_md["hookSpecificOutput"]["permissionDecision"] == "deny"
    d_dot = decide({"tool_name": "Write", "cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "src/pkg/new_beh.py"), "content": "x=1\n"}})
    assert d_dot is not None and d_dot["hookSpecificOutput"]["permissionDecision"] == "deny"

