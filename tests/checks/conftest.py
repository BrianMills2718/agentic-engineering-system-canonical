"""Checks-domain tests: reuse Lockstep shared project fixtures and isolate edit-guard logs."""

from lockstep_support import planned, proj  # noqa: F401  # re-exported as pytest fixtures

import pytest


@pytest.fixture(autouse=True)
def _guard_log_in_tmp(tmp_path, monkeypatch):
    """Keep edit-guard logs isolated inside tmp_path during checks tests."""
    monkeypatch.delenv("LOCKSTEP_LOG_DIR", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
