"""Backward-compatibility CLI shim delegating `python -m lockstep.plumbing.verify` to `python -m lockstep.verify`."""

from __future__ import annotations

import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    """Delegate CLI arguments to `python -m lockstep.verify` without importing CLI or domain modules from plumbing."""
    args = sys.argv[1:] if argv is None else argv
    return subprocess.run([sys.executable, "-m", "lockstep.verify", *args], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
