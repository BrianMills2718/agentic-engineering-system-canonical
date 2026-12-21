"""Backward-compatible `__main__`-runnable alias to `lockstep.guard_domain.edit_guard`."""

from __future__ import annotations

import sys

from lockstep.guard_domain import edit_guard as _edit_guard

if __name__ == "__main__":
    raise SystemExit(_edit_guard.main())
sys.modules[__name__] = _edit_guard
