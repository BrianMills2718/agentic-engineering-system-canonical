## MODIFIED Requirements

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count tracked non-generated Python lines (excluding generated `Requirement text (generated):` docstring blocks) under `src/`, `scripts/`, and any top-level flat-layout Python package directory (a top-level directory containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch before running the repository check. `maintainability.max_prod_lines`, like every other `maintainability` setting, SHALL be read from the remote default branch's `lockstep.yaml` when that file has a `maintainability` section (falling back to `HEAD`'s when it has none, so initial adoption applies the new budget). `ship` SHALL print the core total, its base count and its growth on every run (also when no `max_prod_lines` is set). When `head_lines > max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing when `maintainability.total_mode` is `block`, and SHALL instead report the `budget-exceeded` line and continue when it is `report` (values `report` or `block`, default `block`, read from the same `lockstep.yaml` as `max_prod_lines`; any other value is a configuration error); under `block` a `checks.maintainability: warn` on the default branch turns the refusal into a warning. A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even while over budget, and a feature branch SHALL NOT disable or raise the sprawl gate by setting `checks.maintainability: off` or raising or removing `maintainability.max_prod_lines` locally. When `lockstep.yaml` also sets `maintainability.addons: {root: <folder at least two levels deep, such as src/aes_addons>, max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}` (read from the same `lockstep.yaml` as `max_prod_lines`, so a feature branch cannot declare its own add-on folder to move core code out of the core budget), files under that root's sub-folders SHALL NOT count toward `max_prod_lines` (files directly in the root still do); each sub-folder of the root (one add-on) SHALL instead be counted alone and refused or reported by its own `maintainability.addons.mode` (`block` default, or `report`; any other value is a configuration error), not by `total_mode`, when its head count exceeds its limit (its `caps` entry, else the add-on `max_prod_lines`) and its base count, naming the add-on folder.

Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1 (`src/aes_addons/` counts outside the core's 15,000-line budget; each add-on folder gets its own cap, default 2,500 production lines, settable).

Source of the `block` defaults for `total_mode` and `addons.mode`: Brian, 2026-12-10, "i trust your judgement on the default settings"; his "Option B" made AES's own core total report-only, which AES's `lockstep.yaml` sets explicitly, so no other repository or add-on limit stops refusing without its own committed setting.

Source of `total_mode`: Brian, 2026-12-10, chose "Option B" (AES's total-size budget stops blocking merges and only reports; `ship` blocks files too big for one read and unused functions instead).

Source: Brian, 2026-12-07 (approving closing the `max_prod_lines` `HEAD`-override bypass in `ship_sprawl.py`); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from `max_prod_lines`) and 2026-12-05 and 2026-12-06 `/audit`.

#### Scenario: A branch exceeding max_prod_lines is refused

- **GIVEN** a repository with `maintainability.max_prod_lines` and `maintainability.total_mode: block` set in `lockstep.yaml` and a branch whose `src/` + `scripts/` Python line count exceeds that limit without shrinking below the base commit
- **WHEN** ship runs
- **THEN** it refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A flat-layout package exceeding max_prod_lines is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`, `pkg/app.py`, no `src/` folder) with `maintainability.max_prod_lines` and `total_mode: block` set in `lockstep.yaml` and a branch whose line count exceeds that limit without shrinking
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

- **GIVEN** a repository whose default branch defines `maintainability.max_prod_lines` with `total_mode: block` and a feature branch that edits `lockstep.yaml` to raise or remove `max_prod_lines`, or to declare its own `maintainability.addons` folder, while growing production Python lines past the default-branch budget (and separately an initial-adoption branch adding `max_prod_lines` when the default branch defines none, or a config-only budget-bump branch with `head_lines == base_lines`)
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

- **GIVEN** `maintainability: {max_prod_lines: 10, total_mode: block, addons: {root: src/addons, max_prod_lines: 6}}`, core code of 8 lines, and a branch adding 5 lines under `src/addons/one/`
- **WHEN** ship runs
- **THEN** the budget gate passes; a branch that grows `src/addons/one/` to 7 lines is refused naming `src/addons/one`, and a branch growing core code to 11 lines is refused as before

#### Scenario: The total budget refuses unless total_mode is report

- **GIVEN** a repository with `maintainability.max_prod_lines: 5` and no `total_mode`, and a branch growing production code to 6 lines
- **WHEN** ship runs
- **THEN** it refuses with the `budget-exceeded` line; with `total_mode: report` on the default branch it prints the total, base and growth with the `budget-exceeded` line as a report and does not refuse, and an unknown `total_mode` value refuses as a configuration error

#### Scenario: An add-on limit keeps refusing when the total only reports

- **GIVEN** `maintainability: {max_prod_lines: 100, total_mode: report, addons: {root: src/addons, max_prod_lines: 6}}` and a branch growing `src/addons/one/` to 7 lines
- **WHEN** ship runs
- **THEN** it refuses naming `src/addons/one`; with `addons.mode: report` it reports the same line and does not refuse, and an unknown `addons.mode` refuses as a configuration error

#### Scenario: A feature branch cannot switch the total budget to report-only

- **GIVEN** a default branch whose `lockstep.yaml` sets `maintainability: {max_prod_lines: 5, total_mode: block}` and a feature branch that sets `total_mode: report` while growing production code to 6 lines
- **WHEN** ship runs
- **THEN** it reads `total_mode` from the default branch's `maintainability` section and refuses the branch
