"""Missing planned Python files are scaffolded with pointer-only Implements: docstrings; existing files stay untouched."""

import subprocess
import sys

from lockstep_support import ENV


def test_missing_planned_file_is_created_and_others_left_alone(proj):
    code, test = proj / "src/greeter/__init__.py", proj / "tests/test_greet.py"
    before = test.read_bytes()
    code.unlink()
    p = subprocess.run([sys.executable, "-m", "lockstep.checks_domain.layout_scaffold"], cwd=proj, env=ENV, capture_output=True, text=True)
    assert p.returncode == 0 and "src/greeter/__init__.py" in p.stdout, p.stdout + p.stderr
    assert "Implements: greeting/greet-by-name" in code.read_text()
    assert "def greet(name: str) -> str:" in code.read_text()
    assert test.read_bytes() == before
