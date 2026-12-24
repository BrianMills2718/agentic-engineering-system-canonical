"""Checks-domain tests: reuse Lockstep shared project fixtures and isolate edit-guard logs."""

from lockstep_support import planned, proj  # noqa: F401  # re-exported as pytest fixtures

import pytest


@pytest.fixture(autouse=True)
def _guard_log_in_tmp(tmp_path_factory, monkeypatch):
    """Keep telemetry logs isolated per-test outside `tmp_path` so repos created at `tmp_path` stay clean."""
    monkeypatch.delenv("LOCKSTEP_LOG_DIR", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path_factory.mktemp("state")))
