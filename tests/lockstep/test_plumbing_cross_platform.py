"""Tests for cross-platform `lockstep.plumbing` helpers (`os_lock`, `shell_exec`, `verify`)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from lockstep.plumbing.os_lock import try_lock_exclusive
from lockstep.plumbing.shell_exec import shell_command


def test_try_lock_exclusive_blocks_second_process_and_allows_reading_label(tmp_path: Path) -> None:
    lock_file = tmp_path / "slot-0.lock"
    with lock_file.open("a+", encoding="utf-8") as held:
        try_lock_exclusive(held)
        held.seek(0)
        held.truncate()
        held.write("demo-repo (pid 42)")
        held.flush()

        probe = (
            "import sys\n"
            "from pathlib import Path\n"
            "from lockstep.plumbing.os_lock import try_lock_exclusive\n"
            f"p = Path({str(lock_file)!r})\n"
            "h = p.open('a+', encoding='utf-8')\n"
            "try:\n"
            "    try_lock_exclusive(h)\n"
            "    sys.exit(2)\n"
            "except BlockingIOError:\n"
            "    h.seek(0)\n"
            "    print(h.read().strip())\n"
            "    sys.exit(0)\n"
        )
        res = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=False)
        assert res.returncode == 0, res.stdout + res.stderr
        assert "demo-repo (pid 42)" in res.stdout


def test_shell_command_runs_plain_python_and_shell_pipelines(tmp_path: Path) -> None:
    plain = f"{sys.executable} -c 'print(2 + 2)'"
    out = subprocess.run(shell_command(plain), cwd=tmp_path, capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip() == "4"

    pipe_fail = "false | true"
    res = subprocess.run(shell_command(pipe_fail), cwd=tmp_path, capture_output=True, text=True, check=False)
    assert res.returncode != 0, res.stdout + res.stderr


def test_verify_step_doc_facts_and_instructions_run_cleanly() -> None:
    root = Path(__file__).resolve().parents[2]
    for step in ("doc-facts", "instructions"):
        res = subprocess.run(
            [sys.executable, "-m", "lockstep.plumbing.verify", "--repo", str(root), "--step", step],
            capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, (step, res.stdout, res.stderr)


def test_ast_import_contract_fallback_detects_forbidden_import(tmp_path: Path) -> None:
    from lockstep.checks_domain.check_arch import _check_forbidden_contracts_ast

    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "src" / "demo" / "a.py").write_text("from demo import b\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "b.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / ".importlinter").write_text(
        "[importlinter]\nroot_packages =\n    demo\n\n"
        "[importlinter:contract:demo.a]\nname = demo.a forbidden\ntype = forbidden\n"
        "source_modules = demo.a\nforbidden_modules =\n    demo.b\nallow_indirect_imports = True\n",
        encoding="utf-8",
    )
    broken, report = _check_forbidden_contracts_ast(tmp_path)
    assert broken == 1 and "BROKEN" in report and "demo.b" in report

    (tmp_path / "src" / "demo" / "a.py").write_text("Y = 2\n", encoding="utf-8")
    broken_ok, report_ok = _check_forbidden_contracts_ast(tmp_path)
    assert broken_ok == 0 and "KEPT" in report_ok
