# Change: Gate ship checks on memory admission and cap pytest xdist auto workers

Plan size: small

## Why

Concurrent `ship` checks across repositories can spawn dozens of parallel `pytest -n auto` workers at once, saturating host memory and swap and triggering OOM terminations across concurrent sessions and background jobs. `ship` checks hold a 3-slot lock, but previously lacked a memory admission gate and default worker cap.

## What Changes

- Add a stdlib-only memory admission check (`memory_pressure` and `wait_for_memory`) to `lockstep.ship_fast` using Linux `MemAvailable` (`>= 2.0 GiB` via `SHIP_MIN_MEM_GIB`) and PSI `full avg10` (`< 5.0%` via `SHIP_MAX_MEM_STALL`).
- Gate non-fast tree checks in `lockstep.ship._run_tree_check` on `wait_for_memory` before launching the repository check.
- Pass `check_env()` to the check subprocess, setting `PYTEST_XDIST_AUTO_NUM_WORKERS=2` (configurable via `SHIP_PYTEST_WORKERS`) when the caller has not explicitly set `PYTEST_XDIST_AUTO_NUM_WORKERS`.

## Prior art

Decision: modify

- Reuses standard Linux kernel `/proc/meminfo` (`MemAvailable >= 2 GiB`) and `/proc/pressure/memory` (`full avg10 < 5.0%`) admission thresholds.
- Uses `pytest-xdist`'s built-in `PYTEST_XDIST_AUTO_NUM_WORKERS` environment variable rather than injecting `PYTEST_ADDOPTS` flags, so repositories without `pytest-xdist` are unaffected.
