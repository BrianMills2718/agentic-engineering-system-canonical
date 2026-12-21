"""Compatibility fixture/helper re-exports for `tests/test_user_contract_ship_regen.py`."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("_ship_merge_tests", Path(__file__).parent / "ship" / "test_ship_merge.py")
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

git = _MOD.git
on_remote = _MOD.on_remote
regen_setting = _MOD.regen_setting
repo = _MOD.repo
ship = _MOD.ship
