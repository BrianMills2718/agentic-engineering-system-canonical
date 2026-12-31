"""Regression tests for Windows Git Bash routing and pinned-AES regeneration in ship."""
import shutil
import sys
from pathlib import Path
from lockstep.plumbing import shell_exec
from lockstep.ship_domain import ship_merge


def test_windows_bash_command_never_uses_system32_wsl_stub(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shutil, "which", lambda exe: r"C:\Windows\System32\bash.exe" if exe == "bash" else None)
    monkeypatch.setattr(shell_exec, "_find_git_bash", lambda: r"C:\Program Files\Git\usr\bin\bash.exe")
    argv = shell_exec.shell_command("bash tests/run.sh")
    assert argv[0] == r"C:\Program Files\Git\usr\bin\bash.exe" and "bash tests/run.sh" in argv[-1]


def test_regenerate_command_honors_pinned_aes_sha_from_pre_push_hook(tmp_path: Path):
    hook = tmp_path / ".githooks" / "pre-push"
    hook.parent.mkdir(parents=True)
    pin = "git+https://github.com/BrianMills2718/agentic-engineering-system-canonical.git@58fccfa74abe7178d0012df3d3f09ae7691b67b3"
    hook.write_text(f"#!/usr/bin/env bash\nuvx --from {pin} lockstep pre-push\n", encoding="utf-8")
    cmd = ship_merge._regenerate_command(tmp_path)
    assert pin in cmd and "lockstep check project" in cmd
