#!/usr/bin/env python3
"""Run the add-on: `python -m aes_addons.worktree_cleanup`, or this file (`~/.local/bin/aes-worktree-cleanup` links here).

Run as a file it puts src/ first on the path (in place of this folder), so a checkout runs without an install.
"""
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path[0] = str(Path(__file__).resolve().parents[2])
from aes_addons.worktree_cleanup.worktree_sweep import main

sys.exit(main())
