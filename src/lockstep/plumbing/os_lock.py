"""Cross-platform non-blocking exclusive file lock (`msvcrt` on Windows, `fcntl` on POSIX)."""

from __future__ import annotations

import sys
from typing import IO

_WIN_LOCK_OFFSET = 1024  # Lock past the small lock-holder label so readers on Windows can still read who holds the slot.


def try_lock_exclusive(handle: IO[str]) -> None:
    """Acquire a non-blocking exclusive lock on `handle`, raising `BlockingIOError` when another process holds it."""
    if sys.platform == "win32":
        import msvcrt

        handle.seek(_WIN_LOCK_OFFSET)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise BlockingIOError("file lock is held by another process") from exc
        handle.seek(0)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
