## MODIFIED Requirements

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count tracked non-generated Python lines (excluding generated `Requirement text (generated):` docstring blocks) under `src/`, `scripts/`, and any top-level flat-layout Python package directory (a top-level directory containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch before running the repository check. `maintainability.max_prod_lines` SHALL be read from the remote default branch when defined there (falling back to `HEAD` when absent on the default branch so initial adoption applies the new budget). When `head_lines > max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing (or print a warning and continue when `checks.maintainability` on the default branch is `warn`). A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even while over budget, and a feature branch SHALL NOT disable or raise the sprawl gate by setting `checks.maintainability: off` or raising or removing `maintainability.max_prod_lines` locally.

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

- **GIVEN** a repository whose default branch defines `maintainability.max_prod_lines` and a feature branch that edits `lockstep.yaml` to raise or remove `max_prod_lines` while growing production Python lines past the default-branch budget (and separately an initial-adoption branch adding `max_prod_lines` when the default branch defines none, or a config-only budget-bump branch with `head_lines == base_lines`)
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

### Requirement: Enforce criteria delivery evidence and report row counts in ship

When a repository contains `criteria-list.json` at its root, `ship` SHALL read every declared criteria list (top-level `files` and each entry of `lists`), print one status summary line (`ship: criteria <built> built, <partly> partly, <not_built> not built[, <cut> cut]`), and SHALL refuse before running the check with nothing pushed if any active (non-`cut`) row whose status starts with `built` or `accepted` lacks a non-empty `surface_link` or lacks an independent `judged_by` (non-empty and not `self`, `builder`, or `author`). When the branch adds or updates any active row to `built` or `accepted` relative to the default branch merge base, `ship` SHALL also require a recorded cold-delivery audit receipt in `$SHIP_STATE_DIR/delivery.jsonl` (default `~/.local/state/ship/delivery.jsonl`) keyed on the SHA-256 of the declared criteria files at `HEAD`, recorded via `ship --record-delivery-check <sha> --by <auditor>` (or bypassed with `--delivery-override <reason>`, which logs the override). Repositories without `criteria-list.json`, or branches with no newly-`built` or newly-`accepted` rows and no unverified `built` or `accepted` rows, SHALL pass without requiring a receipt.

Source: Brian, 2026-12-07 (approving closing the `"accepted"` bypass in `delivery_gate.py`); earlier Brian, 2026-12-06 (`"proceed"`, wiring mechanical `criteria-list.json` delivery evidence and content-hashed cold-auditor receipts into AES canonical `ship`).

#### Scenario: Ship prints criteria counts and refuses built rows missing surface link or independent judge

- **GIVEN** a repository with `criteria-list.json` declaring a list containing a `built` row with no `surface_link` or with `judged_by: "self"`
- **WHEN** `ship` runs on the branch
- **THEN** it prints the criteria status counts, refuses before running the check naming the offending row ID, pushes nothing, and exits 1

#### Scenario: Ship refuses newly built rows until a content-hashed delivery check receipt is recorded

- **GIVEN** a branch that updates a criteria row to `built` with a valid `surface_link` and `judged_by: "delivery-auditor"`
- **WHEN** `ship` runs without a recorded delivery receipt, then `ship --record-delivery-check <head> --by delivery-auditor` runs, then `ship` runs again
- **THEN** the first `ship` exits 1 naming the record command, recording the check exits 0, and the second `ship` passes the delivery gate (and `--delivery-override` logs and proceeds)

#### Scenario: Accepted status rows require the same delivery evidence and receipt as built rows

- **GIVEN** a repository with `criteria-list.json` declaring a list containing an active `"accepted"` row missing `surface_link` or independent `judged_by`, and separately an `"accepted"` row with valid evidence before and after recording a cold-delivery receipt
- **WHEN** `ship` runs on the branch
- **THEN** missing evidence refuses before running the check, valid evidence without a receipt refuses until `ship --record-delivery-check <head> --by <auditor>` runs, and after recording the receipt `ship` passes the delivery gate

#### Scenario: Repositories without criteria-list.json or without built rows skip receipt enforcement

- **GIVEN** a repository without `criteria-list.json`, or a branch whose `criteria-list.json` rows are only `not built`, `unproven`, `partly`, or `cut`
- **WHEN** `ship` runs
- **THEN** the delivery gate passes without requiring a delivery check receipt
