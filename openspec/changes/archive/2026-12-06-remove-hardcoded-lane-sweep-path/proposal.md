# Remove hardcoded ~/code2 lane-sweep fallback from ship.py

Plan size: small
Closes: ship/keep-its-own-lane-when-the-caller-still-needs-it

## Why

Audit of PR #1197 flagged the newly added hardcoded machine path `~/code2/workspace/scripts/lane_sweep.py` in `src/lockstep/ship.py`. Relying strictly on `SHIP_LANE_SWEEP` or `lane-sweep` on `PATH` keeps `ship` portable across machines.

## Prior art

`shutil.which("lane-sweep")` and `SHIP_LANE_SWEEP` already resolve `~/.local/bin/lane-sweep` on Brian's machine and any standard installation.

## What Changes

- Remove the `~/code2/workspace/scripts/lane_sweep.py` fallback from `src/lockstep/ship.py`.
- Update `openspec/specs/ship/spec.md` and `tests/test_ship.py`.
