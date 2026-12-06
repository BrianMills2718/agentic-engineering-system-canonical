# ship Specification

## MODIFIED Requirements

### Requirement: Keep its own lane when the caller still needs it

When given `--keep-lane`, or when the environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL,
after the pull request reads back MERGED, run the configured lane-sweep tool (resolved via
`SHIP_LANE_SWEEP` or `lane-sweep` on `PATH`, skipping cleanly when absent) for its repository
without removing its own lane (passing `--keep-lane`, which keeps that lane with the reason
`kept by --keep-lane`), and SHALL print and log
`ship: kept this lane (--keep-lane); the periodic sweep removes it once idle`. The repository's other
finished lanes SHALL still be removed. Without the flag, ship SHALL remove its own lane as before.

Source: inferred by agent from BrianMills2718/dodaf#563; updated 2026-12-06 (audit of PR #1197) to remove hardcoded machine path fallback.

#### Scenario: Keep-lane leaves this lane and sweeps the others

- **GIVEN** a clean lane being shipped and another clean lane whose work is already on main
- **WHEN** ship runs with `--keep-lane` and the merge reads back MERGED
- **THEN** it prints `kept this lane (--keep-lane)`, exits 0, this lane and its branch remain, and the other lane is removed

#### Scenario: The lane sweep is resolved from PATH or skips cleanly when absent

- **GIVEN** `lane_sweep.py` moved out of AES into `code2-workspace`
- **WHEN** `ship.sweep_script()` resolves the sweep executable via `SHIP_LANE_SWEEP` or `PATH` (`lane-sweep`) without hardcoded home-directory fallbacks
- **THEN** it returns the resolved executable path when configured or on `PATH`, and `None` when absent

#### Scenario: The environment variable keeps the lane too

- **GIVEN** a clean lane being shipped
- **WHEN** ship runs with `SHIP_KEEP_LANE=1` and no flag
- **THEN** the lane and its branch remain after the merge
