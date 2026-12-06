# ship Specification

## MODIFIED Requirements

### Requirement: Keep its own lane when the caller still needs it

When given `--keep-lane`, or when the environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL,
after the pull request reads back MERGED, run the configured lane-sweep tool (resolved via
`SHIP_LANE_SWEEP`, `lane-sweep` on `PATH`, or `~/code2/workspace/scripts/lane_sweep.py`, skipping
cleanly when absent) for its repository without removing its own lane (passing `--keep-lane`, which
keeps that lane with the reason `kept by --keep-lane`), and SHALL print and log
`ship: kept this lane (--keep-lane); the periodic sweep removes it once idle`. The repository's other
finished lanes SHALL still be removed. Without the flag, ship SHALL remove its own lane as before.

Source: inferred by agent from BrianMills2718/dodaf#563; updated 2026-12-06 (AES Trim Slice 2, Brian: approved lean-core trim) after `lane_sweep.py` moved to `code2-workspace`.

#### Scenario: Keep-lane leaves this lane and sweeps the others

- **GIVEN** a clean lane being shipped and another clean lane whose work is already on main
- **WHEN** ship runs with `--keep-lane` and the merge reads back MERGED
- **THEN** it prints `kept this lane (--keep-lane)`, exits 0, this lane and its branch remain, and the other lane is removed

#### Scenario: The lane sweep is resolved from PATH or skips cleanly when absent

- **GIVEN** `lane_sweep.py` moved out of AES into `code2-workspace`
- **WHEN** `ship.sweep_script()` resolves the sweep executable via `SHIP_LANE_SWEEP`, `PATH` (`lane-sweep`), or absent installation
- **THEN** it returns the resolved executable path when present and `None` when absent

#### Scenario: The environment variable keeps the lane too

- **GIVEN** a clean lane being shipped
- **WHEN** ship runs with `SHIP_KEEP_LANE=1` and no flag
- **THEN** the lane and its branch remain after the merge

### Requirement: Install ship as a command from the public repository

The package SHALL install a `ship` command (`lockstep.ship:main`), so `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical ship` runs it on any machine with `uv`, `git` and `gh`. The file `scripts/ship.py` SHALL keep working as before, run as a file or imported from `scripts/`, by loading the module in `src/lockstep/`.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; updated 2026-12-06 (AES Trim Slice 2) after `lane_sweep.py` moved to `code2-workspace`.

#### Scenario: The command and the old file both run

- **GIVEN** the package installed, and the file `scripts/ship.py`
- **WHEN** `python -m lockstep.ship --help` and `python scripts/ship.py --help` run
- **THEN** both exit 0 and print ship's usage

#### Scenario: The old import path is the moved module

- **GIVEN** `scripts/` on the import path
- **WHEN** `import ship` runs
- **THEN** the module is `lockstep.ship`
