## MODIFIED Requirements

### Requirement: Run fast checks on a separate lane for doc-only branches

When `ship` runs with the default check command (`make check`), `SHIP_DOC_FAST` is not `0`, and every file changed between the default branch merge-base and `HEAD` is a doc-only path — a retired OpenSpec archive path (`openspec/changes/archive/...`), an immutable note or source record (`raw/sources/...` or `notes/...`), or a `.md`, `.txt`, or `.rst` file outside `tests/`, `template/`, and `openspec/` — `ship` SHALL route the check onto the separate lightweight check-slot pool (`check-slots-fast`, capacity `$SHIP_FAST_SLOTS`, default `4`, skipping the heavy `check-slots` queue and memory admission wait), running `make fast` when the repository `Makefile` defines a `fast:` target or keeping `make check` on the fast lane when no `fast:` target exists. Explicit `--check` commands, non-doc changes (including `openspec/specs/...`, active `openspec/changes/<name>/...`, `tests/...`, `template/...`, and code or config files outside `raw/sources/`, `notes/`, and `openspec/changes/archive/`), or `SHIP_DOC_FAST=0` SHALL run on the normal check path.

Source: Brian, 2026-12-06, "fix ship now" (solving multi-minute doc-only merge delays across repositories); updated Brian, 2026-12-06, "i apprve your recommendation" (broadening doc-only paths to retired OpenSpec archives, `raw/sources/`, `notes/`, `.txt`, `.rst`, and using the fast lane even without a `Makefile` `fast:` target).

#### Scenario: A doc-only branch with a Makefile fast target uses make fast on the fast slot lane

- **GIVEN** a clean branch changing only `.md` files outside `tests/` and `template/` in a repository whose `Makefile` declares `fast:`
- **WHEN** `ship` resolves the check command and runs the tree check
- **THEN** it selects `make fast` on the `check-slots-fast` lane without waiting on occupied heavy `check-slots`

#### Scenario: A branch changing a Python file or setting SHIP_DOC_FAST=0 uses the normal check

- **GIVEN** a branch that changes any non-`.md` file (or a `.md` file under `tests/` or `template/`), or a run with `SHIP_DOC_FAST=0` or a custom `--check`
- **WHEN** `ship` resolves the check command
- **THEN** it keeps the requested check command on the standard `check-slots` lane

#### Scenario: Doc-only archives, notes, raw sources, and repos without a fast target use the fast lane

- **GIVEN** a branch changing only `openspec/changes/archive/...`, `raw/sources/...`, `notes/...`, `.txt`, `.rst`, or `.md` files (including in a repository whose `Makefile` has no `fast:` target)
- **WHEN** `ship` resolves the check command
- **THEN** it routes to the `check-slots-fast` lane (using `make fast` when `fast:` exists and `make check` on the fast lane when `fast:` is absent), while active `openspec/changes/<name>/...`, `openspec/specs/...`, `tests/...`, `template/...`, and code or config files outside `openspec/changes/archive/`, `raw/sources/`, and `notes/` remain on the standard lane

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include both `lockstep-fast` and `lockstep-full` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes `lane_sweep.py` after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so `lane_sweep.py` can import `lockstep` modules without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup); updated Brian, 2026-12-06, "i apprve your recommendation" (excluding `lockstep-full` in addition to `lockstep-fast` so pre-push hooks never re-run `make check`).

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast,lockstep-full` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so `lane_sweep.py` imports `lockstep` cleanly

### Requirement: Gate ship checks on memory admission and cap pytest xdist auto workers

Before acquiring a check slot for a non-fast repository check inside `ship`, `ship` SHALL wait while Linux reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0` percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure does not clear, so processes sleeping on memory pressure never hold a check slot. Setting `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0` disables the PSI check; missing `/proc` files are treated as clear. When invoking the repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set in the environment.

Source: Brian, 2026-12-06, "do all 4" (closing the gap where concurrent `ship` checks launched unbounded `pytest` workers and exhausted host swap); updated Brian, 2026-12-06, "i apprve your recommendation" (running memory admission before acquiring a check slot to eliminate slot deadlocks).

#### Scenario: Ship waits under memory pressure until available RAM recovers or times out

- **GIVEN** Linux memory pressure initially exceeds the configured `SHIP_MIN_MEM_GIB` or `SHIP_MAX_MEM_STALL` threshold and then clears on a later poll (or remains pressured past the wait budget)
- **WHEN** `ship` runs its memory admission wait before launching a check
- **THEN** it logs that it is deferring under memory pressure, returns `None` once pressure clears, and returns the pressure reason if the wait budget expires

#### Scenario: Ship check environment caps PYTEST_XDIST_AUTO_NUM_WORKERS without overriding explicit settings

- **GIVEN** an environment without `PYTEST_XDIST_AUTO_NUM_WORKERS` set, and a second environment where `PYTEST_XDIST_AUTO_NUM_WORKERS=6` is explicitly set
- **WHEN** `ship` builds the check subprocess environment
- **THEN** it sets `PYTEST_XDIST_AUTO_NUM_WORKERS` to `2` (or `SHIP_PYTEST_WORKERS`) when unset, and preserves `6` when explicitly set

#### Scenario: Memory pressure wait runs before acquiring a check slot

- **GIVEN** a non-fast tree check where `wait_for_memory` runs with `SHIP_CHECK_SLOTS=1`
- **WHEN** `ship` executes `_run_tree_check`
- **THEN** no `check-slots` lock file is held while `wait_for_memory` is executing, and the check slot is acquired only after memory admission clears
