"""Lockstep installs from AES canonical."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep_support import ENV

BIN = Path(sys.executable).parent


@pytest.mark.req("check-layout/the-check-runs-from-an-install", existing=True)
def test_the_lockstep_command_runs_the_check():
    p = subprocess.run([sys.executable, "-m", "lockstep.cli", "check", "--help"], capture_output=True, text=True, env=ENV)
    assert p.returncode == 0 and "--repo" in p.stdout
    assert shutil.which("lockstep", path=str(BIN)) and shutil.which("lockstep-hook", path=str(BIN))
