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


def test_all_src_path_text_io_specifies_explicit_utf8_encoding() -> None:
    """Prevent Windows cp1252 mojibake: every Path text read/write/open in `src/` must declare `encoding=`."""
    import ast

    root = Path(__file__).resolve().parents[2]
    missing: list[str] = []
    for path in sorted((root / "src").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            attr = node.func.attr
            if attr not in ("read_text", "write_text", "open"):
                continue
            if attr == "read_text" and len(node.args) == 1 and not node.keywords:
                continue  # importlib.metadata.Distribution.read_text(filename)
            if attr == "open" and isinstance(node.func.value, ast.Name) and node.func.value.id == "tarfile":
                continue
            if any(kw.arg == "encoding" for kw in node.keywords):
                continue
            if attr == "open":
                modes = [
                    a.value for a in node.args[:1] if isinstance(a, ast.Constant) and isinstance(a.value, str)
                ] + [
                    kw.value.value for kw in node.keywords
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)
                ]
                if any("b" in m for m in modes):
                    continue
            missing.append(f"{path.relative_to(root).as_posix()}:{node.lineno} .{attr}()")
    assert not missing, f"src/ text IO missing explicit encoding='utf-8': {missing}"


def test_project_check_preserves_utf8_em_dashes_under_non_utf8_locale() -> None:
    """`lockstep check project --check` stays clean under PYTHONUTF8=0 (Windows cp1252 default locale)."""
    import os

    root = Path(__file__).resolve().parents[2]
    env = {**os.environ, "PYTHONUTF8": "0"}
    res = subprocess.run(
        [sys.executable, "-m", "lockstep.cli", "check", "project", "--repo", str(root), "--check"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr


def test_shell_exec_posixify_win_paths_is_python311_compatible() -> None:
    """`shell_exec.py` avoids PEP 701 f-string backslashes (Python 3.11 compat) and converts drive paths."""
    from lockstep.plumbing.shell_exec import _posixify_win_paths

    src = (Path(__file__).resolve().parents[2] / "src/lockstep/plumbing/shell_exec.py").read_text(encoding="utf-8")
    assert "replace('\\\\'" not in src and 'replace("\\\\"' not in src.split("_posixify_win_paths")[1].split("def ")[0].split("f\"")[0] if 'f"' in src.split("_posixify_win_paths")[1].split("def ")[0] else True
    assert _posixify_win_paths(r"C:\code\repo\.venv\Scripts\python.exe -m lockstep.cli") == "C:/code/repo/.venv/Scripts/python.exe -m lockstep.cli"


def test_verify_convention_test_targets_includes_addon_module_stem_tests() -> None:
    """`verify._convention_test_targets` selects both folder and module-stem tests for multi-module add-ons."""
    from lockstep.verify import _convention_test_targets

    root = Path(__file__).resolve().parents[2]
    assert "tests/aes_addons/test_plan_review.py" in _convention_test_targets(root, "src/aes_addons/semantic_spectrum/plan_review.py")
    assert "tests/aes_addons/test_plan_contract.py" in _convention_test_targets(root, "src/aes_addons/plan_fidelity/plan_contract.py")
    assert "tests/aes_addons/test_worktree_usage_platform.py" in _convention_test_targets(root, "src/aes_addons/worktree_cleanup/worktree_usage.py")

