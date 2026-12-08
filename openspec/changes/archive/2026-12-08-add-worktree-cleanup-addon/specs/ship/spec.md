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

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count tracked non-generated Python lines (excluding generated `Requirement text (generated):` docstring blocks) under `src/`, `scripts/`, and any top-level flat-layout Python package directory (a top-level directory containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch before running the repository check. `maintainability.max_prod_lines` SHALL be read from the remote default branch when defined there (falling back to `HEAD` when absent on the default branch so initial adoption applies the new budget). When `head_lines > max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing (or print a warning and continue when `checks.maintainability` on the default branch is `warn`). A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even while over budget, and a feature branch SHALL NOT disable or raise the sprawl gate by setting `checks.maintainability: off` or raising or removing `maintainability.max_prod_lines` locally. When `lockstep.yaml` also sets `maintainability.addons: {root: <folder at least two levels deep, such as src/aes_addons>, max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}` (read from the same `lockstep.yaml` as `max_prod_lines`: the default branch's when it sets either budget, else `HEAD`'s at initial adoption, so a feature branch cannot declare its own add-on folder to move core code out of the core budget), files under that root's sub-folders SHALL NOT count toward `max_prod_lines` (files directly in the root still do); each sub-folder of the root (one add-on) SHALL instead be counted alone and refused the same way when its head count exceeds its limit (its `caps` entry, else the add-on `max_prod_lines`) and its base count, naming the add-on folder.

Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1 (`src/aes_addons/` counts outside the core's 15,000-line budget; each add-on folder gets its own cap, default 2,500 production lines, settable).

Source: Brian, 2026-12-07 (approving closing the `max_prod_lines` `HEAD`-override bypass in `ship_sprawl.py`); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from `max_prod_lines`) and 2026-12-05 and 2026-12-06 `/audit`.

#### Scenario: A branch exceeding max_prod_lines is refused

- **GIVEN** a repository with `maintainability.max_prod_lines` set in `lockstep.yaml` and a branch whose `src/` + `scripts/` Python line count exceeds that limit without shrinking below the base commit
- **WHEN** ship runs
- **THEN** it refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A flat-layout package exceeding max_prod_lines is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`, `pkg/app.py`, no `src/` folder) with `maintainability.max_prod_lines` set in `lockstep.yaml` and a branch whose line count exceeds that limit without shrinking
- **WHEN** ship runs
- **THEN** it counts the flat-layout package lines, refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A branch shrinking an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that reduces total `src/` + `scripts/` Python lines
- **WHEN** ship runs
- **THEN** the budget gate passes

#### Scenario: A zero-prod-line branch on an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that changes only docs/tests/config (`head_lines == base_lines`)
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

#### Scenario: A feature branch cannot disable the sprawl gate via checks maintainability

- **GIVEN** a repository whose default branch enforces `checks.maintainability: block` and a feature branch that edits `lockstep.yaml` to set `checks: {maintainability: off}` while adding an evaluation module over budget
- **WHEN** ship runs
- **THEN** `ship` reads `checks.maintainability` from the default branch and still refuses the branch

#### Scenario: A feature branch cannot bypass max_prod_lines by raising or removing it locally

- **GIVEN** a repository whose default branch defines `maintainability.max_prod_lines` and a feature branch that edits `lockstep.yaml` to raise or remove `max_prod_lines`, or to declare its own `maintainability.addons` folder, while growing production Python lines past the default-branch budget (and separately an initial-adoption branch adding `max_prod_lines` when the default branch defines none, or a config-only budget-bump branch with `head_lines == base_lines`)
- **WHEN** ship runs
- **THEN** the growing bypass branch is refused against the default-branch budget, initial adoption applies `HEAD`'s new budget, and the config-only budget bump with zero line growth is allowed

#### Scenario: A repository without max_prod_lines skips the budget gate

- **GIVEN** a repository with no `maintainability.max_prod_lines` configured
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

#### Scenario: Generated docstring requirement blocks do not count against max_prod_lines

- **GIVEN** a repository near or at `maintainability.max_prod_lines` whose branch adds `Requirement text (generated):` docstring blocks via `lockstep check project`
- **WHEN** ship runs
- **THEN** those generated docstring lines are excluded from counted production lines and the budget gate passes

#### Scenario: Add-on folders are counted apart from the core budget

- **GIVEN** `maintainability: {max_prod_lines: 10, addons: {root: src/addons, max_prod_lines: 6}}`, core code of 8 lines, and a branch adding 5 lines under `src/addons/one/`
- **WHEN** ship runs
- **THEN** the budget gate passes; a branch that grows `src/addons/one/` to 7 lines is refused naming `src/addons/one`, and a branch growing core code to 11 lines is refused as before
