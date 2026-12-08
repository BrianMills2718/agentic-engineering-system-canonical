## MODIFIED Requirements

### Requirement: Keep its own lane when the caller still needs it

When given `--keep-lane`, or when the environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL,
after the pull request reads back MERGED, run the worktree-cleanup add-on (resolved via
`SHIP_LANE_SWEEP` or `aes-worktree-cleanup` on `PATH`, skipping cleanly when absent) for its repository
without removing its own lane (passing `--keep-lane`, which keeps that lane with the reason
`kept by --keep-lane`), and SHALL print and log
`ship: kept this lane (--keep-lane); the periodic sweep removes it once idle`. The repository's other
finished lanes SHALL still be removed. Without the flag, ship SHALL remove its own lane as before.

Source: inferred by agent from BrianMills2718/dodaf#563; updated 2026-12-06 (audit of PR #1197) to remove hardcoded machine path fallback; updated 2026-12-08 (Brian, harness plan step 1: the worktree cleanup returns to AES as the add-on `aes-worktree-cleanup`, and ship's post-merge sweep calls it).

#### Scenario: Keep-lane leaves this lane and sweeps the others

- **GIVEN** a clean lane being shipped and another clean lane whose work is already on main
- **WHEN** ship runs with `--keep-lane` and the merge reads back MERGED
- **THEN** it prints `kept this lane (--keep-lane)`, exits 0, this lane and its branch remain, and the other lane is removed

#### Scenario: The lane sweep is resolved from PATH or skips cleanly when absent

- **GIVEN** the worktree-cleanup add-on installed as `aes-worktree-cleanup`
- **WHEN** `ship.sweep_script()` resolves the sweep executable via `SHIP_LANE_SWEEP` or `PATH` (`aes-worktree-cleanup`) without hardcoded home-directory fallbacks
- **THEN** it returns the resolved executable path when configured or on `PATH`, and `None` when absent

#### Scenario: The environment variable keeps the lane too

- **GIVEN** a clean lane being shipped
- **WHEN** ship runs with `SHIP_KEEP_LANE=1` and no flag
- **THEN** the lane and its branch remain after the merge

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include `lockstep-fast`, `lockstep-full`, `lockstep`, and `lockstep-project` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes the worktree-cleanup add-on after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so the add-on's launcher imports `aes_addons` from the same source tree as `ship` without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup); updated Brian, 2026-12-06, "i apprve your recommendation" (excluding `lockstep-full` in addition to `lockstep-fast`); extended 2026-12-07 to `lockstep` and `lockstep-project` after PR `#1227` moved `lockstep init`'s hooks to `pre-push`.

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast,lockstep-full,lockstep,lockstep-project` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so the add-on imports cleanly
