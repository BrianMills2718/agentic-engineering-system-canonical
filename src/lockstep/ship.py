"""Backward-compatible module alias to `lockstep.ship_domain.ship_merge`."""

from __future__ import annotations

import sys

from lockstep.ship_domain import ship_merge as _ship_merge

if __name__ == "__main__":
    raise SystemExit(_ship_merge.main())
sys.modules[__name__] = _ship_merge
