"""Shared fixtures: the smallest layout example (example-layout), laid out and committed."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep.plumbing.shell_exec import shell_command

REPO = Path(__file__).resolve().parent  # tests/lockstep: the layout example
EXAMPLE = REPO / "example-layout"
BIN = Path(sys.executable).parent
# Git exports GIT_DIR, GIT_INDEX_FILE and the like to hooks. Drop them for every test.
for _var in subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True).stdout.split():
    os.environ.pop(_var, None)
ENV = {**os.environ, "PATH": f"{BIN}{os.pathsep}{os.environ['PATH']}", "PYTHONDONTWRITEBYTECODE": "1",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def set_guard_mode(start: Path, mode: str) -> None:
    """Set `guard.mode` in the nearest lockstep.yaml at or above `start` (the only place the edit-guard mode comes from)."""
    import yaml
    side = next(d / "lockstep.yaml" for d in [Path(start), *Path(start).parents] if (d / "lockstep.yaml").is_file())
    data = yaml.load(side.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
    data["guard"] = {**(data.get("guard") or {}), "mode": mode}
    side.write_text(yaml.safe_dump(data, sort_keys=False))


def sh(cmd: str, cwd: Path) -> str:
    p = subprocess.run(shell_command(cmd), cwd=cwd, env=ENV, capture_output=True, text=True)
    assert p.returncode == 0, f"{cmd}: {p.stdout}{p.stderr}"
    return p.stdout


@pytest.fixture(scope="session")
def planned(tmp_path_factory) -> Path:
    """The smallest layout example, laid out and committed: one planned source file and one test file."""
    proj = tmp_path_factory.mktemp("check") / "greeter"
    shutil.copytree(EXAMPLE, proj)
    (proj / ".gitignore").write_text("__pycache__/\n.lockstep/\n")
    sh("git init -q -b main && git add -A && git commit -q -m plan", proj)
    (proj / "src/greeter").mkdir(parents=True, exist_ok=True)
    (proj / "tests").mkdir(parents=True, exist_ok=True)
    (proj / "src/greeter/__init__.py").write_text(
        '"""The greet function.\n\n'
        'Implements: greeting/greet-by-name\n'
        '"""\n\n\n'
        'def greet(name: str) -> str:\n'
        '    return f"Hello, {name}!"\n'
    )
    (proj / "tests/test_greet.py").write_text(
        '"""Prove that greet greets by name.\n\n'
        'Implements: greeting/greet-by-name\n'
        '"""\n\n'
        'from greeter import greet\n\n\n'
        'def test_greet():\n'
        '    assert greet("Ada") == "Hello, Ada!"\n'
    )
    sh("git add -A && git commit -q -m planned", proj)
    return proj


@pytest.fixture
def proj(planned, tmp_path) -> Path:
    dest = tmp_path / "greeter"
    shutil.copytree(planned, dest, symlinks=True)
    return dest
