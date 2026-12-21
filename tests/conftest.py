"""Every test runs as on a clean machine: no machine-wide Git config, so no machine-wide hooks.

The tests create throwaway repositories and make real commits. On a machine whose global
`core.hooksPath` installs hooks (a disk-space guard that pauses `git worktree add`, for example),
those hooks ran inside the tests' repositories too: on 2026-10-07 the
guard refused `git worktree add` in two linked-worktree tests while C: was near its reserve, and
`make aes-check` failed for a reason that had nothing to do with AES. Pointing GIT_CONFIG_GLOBAL at a
file holding only a test identity, and setting GIT_CONFIG_NOSYSTEM, removes that dependence for every
subprocess the tests start.

Tests marked `slow` (end-to-end installs and whole-repository runs) are left out of `make check`
and run by `make check-full`.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_CLEAN = Path(tempfile.mkdtemp(prefix="aes-tests-git-")) / "gitconfig"
_CLEAN.write_text("[user]\n\tname = AES tests\n\temail = aes-tests@example.invalid\n", encoding="utf-8")
_STATE = Path(tempfile.mkdtemp(prefix="aes-tests-state-"))


def pytest_configure(config: object) -> None:
    os.environ["GIT_CONFIG_GLOBAL"] = str(_CLEAN)
    os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
    os.environ["XDG_STATE_HOME"] = str(_STATE)


import pytest  # noqa: E402  # after the module-level setup above


@pytest.fixture(autouse=True)
def flag_checks_warn_when_absent(monkeypatch):
    """Most ship tests pass `--check true` in a throwaway repository with no committed check; they test other gates, so
    an absent `ship.check_override` means `warn` in them. The real default (`block`, Brian 2026-12-10) has its own
    tests, which undo this (tests/test_ship.py, `real_override_default`)."""
    import lockstep.ship_domain.ship_check_choice as choice
    monkeypatch.setattr(choice, "DEFAULT_OVERRIDE", "warn")
