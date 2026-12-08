#!/usr/bin/env python3
"""Run the worktree-cleanup add-on from a checkout (`~/.local/bin/aes-worktree-cleanup` links here).

The add-on lives in src/aes_addons/worktree_cleanup/; this launcher puts src/ on the path so the checkout that the
daily refresh of ~/.hive-brain/aes keeps current runs without an install.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aes_addons.worktree_cleanup.sweep import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
