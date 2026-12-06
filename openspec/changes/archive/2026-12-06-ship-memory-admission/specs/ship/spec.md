## ADDED Requirements

### Requirement: Gate ship checks on memory admission and cap pytest xdist auto workers

Before running a non-fast repository check inside `ship`, `ship` SHALL wait while Linux reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0` percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure does not clear. Setting `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0` disables the PSI check; missing `/proc` files are treated as clear. When invoking the repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set in the environment.

Source: Brian, 2026-12-06, "do all 4" (closing the gap where concurrent `ship` checks launched unbounded `pytest` workers and exhausted host swap).

#### Scenario: Ship waits under memory pressure until available RAM recovers or times out

- **GIVEN** Linux memory pressure initially exceeds the configured `SHIP_MIN_MEM_GIB` or `SHIP_MAX_MEM_STALL` threshold and then clears on a later poll (or remains pressured past the wait budget)
- **WHEN** `ship` runs its memory admission wait before launching a check
- **THEN** it logs that it is deferring under memory pressure, returns `None` once pressure clears, and returns the pressure reason if the wait budget expires

#### Scenario: Ship check environment caps PYTEST_XDIST_AUTO_NUM_WORKERS without overriding explicit settings

- **GIVEN** an environment without `PYTEST_XDIST_AUTO_NUM_WORKERS` set, and a second environment where `PYTEST_XDIST_AUTO_NUM_WORKERS=6` is explicitly set
- **WHEN** `ship` builds the check subprocess environment
- **THEN** it sets `PYTEST_XDIST_AUTO_NUM_WORKERS` to `2` (or `SHIP_PYTEST_WORKERS`) when unset, and preserves `6` when explicitly set
