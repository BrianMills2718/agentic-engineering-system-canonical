"""AES's own `lockstep.yaml` governs its 1-behavior domain packages by OpenSpec convention, and its client settings run the edit hook."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
DOMAINS = (
    "src/aes_addons/system_map/",
    "src/lockstep/ship_domain/",
    "src/lockstep/guard_domain/",
    "src/lockstep/checks_domain/",
    "src/aes_addons/worktree_cleanup/",
    "src/aes_addons/plan_fidelity/",
    "src/aes_addons/full_checks/",
    "src/aes_addons/seams/",
    "src/aes_addons/feedback_triage/",
    "src/aes_addons/semantic_spectrum/",
)
FIXED_DOMAINS = (
    "src/aes_addons/system_map/*",
    "src/lockstep/ship_domain/*",
    "src/lockstep/guard_domain/*",
    "src/lockstep/checks_domain/*",
    "src/aes_addons/worktree_cleanup/*",
    "src/aes_addons/plan_fidelity/*",
    "src/aes_addons/full_checks/*",
    "src/aes_addons/seams/*",
    "src/aes_addons/feedback_triage/*",
    "src/aes_addons/semantic_spectrum/*",
)


def _pretool_commands(settings: Path) -> list[str]:
    data = json.loads(settings.read_text(encoding="utf-8"))
    return [h.get("command", "") for entry in data.get("hooks", {}).get("PreToolUse", []) for h in entry.get("hooks", [])]


@pytest.mark.req("check-layout/every-package-file-is-planned-and-the-hook-refuses-an-unplanned-one", existing=True)
def test_every_package_file_is_planned_and_the_hook_refuses_an_unplanned_one(tmp_path):
    side = yaml.safe_load((ROOT / "lockstep.yaml").read_text(encoding="utf-8"))
    assert "layout" not in side, "canonical retired its hand-maintained layout: table in favor of 1-behavior convention governance"
    assert side.get("governed") == list(DOMAINS), f"expected governed={list(DOMAINS)}, got {side.get('governed')}"
    assert side.get("fixed") == list(FIXED_DOMAINS), f"expected fixed={list(FIXED_DOMAINS)}, got {side.get('fixed')}"

    tracked = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", *DOMAINS], check=True, capture_output=True, text=True
    ).stdout.split()
    behavior_files = [p for p in tracked if p.endswith(".py") and Path(p).name not in ("__init__.py", "__main__.py")]
    assert behavior_files, "git lists no behavior files under src/lockstep/*_domain/"
    for rel in behavior_files:
        kebab = Path(rel).stem.replace("_", "-")
        assert (ROOT / "openspec" / "specs" / kebab / "spec.md").is_file(), f"{rel} has no matching openspec/specs/{kebab}/spec.md"
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert re.search(rf"Implements:\s*[^\n]*\b{re.escape(kebab)}/", text), f"{rel} does not declare Implements: {kebab}/..."

    for settings in (ROOT / ".claude/settings.json", ROOT / ".codex/hooks.json"):
        assert any("lockstep-hook" in c for c in _pretool_commands(settings)), f"{settings} runs no lockstep-hook"

    call = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(ROOT),
            "tool_input": {"file_path": str(ROOT / "src/lockstep/checks_domain/not_planned.py"), "content": "x = 1\n"}}
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_STATE_HOME": str(tmp_path / "state")}
    for win_var in ("SYSTEMROOT", "COMSPEC", "WINDIR"):
        if win_var in os.environ:
            env[win_var] = os.environ[win_var]
    out = subprocess.run([sys.executable, "-m", "lockstep.hook"], input=json.dumps(call), capture_output=True,
                         text=True, cwd=ROOT, env=env)
    decision = json.loads(out.stdout or "{}").get("hookSpecificOutput", {})
    assert decision.get("permissionDecision") == "deny", out.stdout + out.stderr
    assert "lockstep.yaml" in decision.get("permissionDecisionReason", "")


def test_canonical_antigravity_hooks_execute_natively_in_host_shell(tmp_path):
    """Canonical's `.agents/hooks.json` runs natively via `cmd /c` (Windows) or `sh -c` (Unix) without failing open."""
    cfg = json.loads((ROOT / ".agents/hooks.json").read_text(encoding="utf-8"))["lockstep"]
    pre_cmd = cfg["PreToolUse"][0]["hooks"][0]["command"]
    start_cmd = cfg["SessionStart"][0]["command"]
    shell_argv = (lambda cmd: ["cmd", "/c", cmd]) if sys.platform == "win32" else (lambda cmd: ["sh", "-c", cmd])
    env = {**os.environ, "XDG_STATE_HOME": str(tmp_path / "state")}
    env.pop("LOCKSTEP_LOG_DIR", None)

    pre_call = {
        "hookEventName": "PreToolUse",
        "cwd": str(ROOT),
        "toolCall": {"name": "edit_file", "args": {"Path": str(ROOT / "docs/INDEX.md")}},
    }
    pre = subprocess.run(shell_argv(pre_cmd), input=json.dumps(pre_call), capture_output=True, text=True,
                         cwd=ROOT / ".agents", env=env, timeout=30)
    assert pre.returncode == 0, pre.stdout + pre.stderr
    pre_out = json.loads(pre.stdout)
    assert pre_out.get("decision") == "deny", pre_out

    start = subprocess.run(shell_argv(start_cmd), input=json.dumps({"hookEventName": "SessionStart", "cwd": str(ROOT)}),
                           capture_output=True, text=True, cwd=ROOT / ".agents", env=env, timeout=30)
    assert start.returncode == 0, start.stdout + start.stderr
    start_out = json.loads(start.stdout)
    msg = start_out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "Repository Routing Index" in msg and "Current working baseline" not in msg

