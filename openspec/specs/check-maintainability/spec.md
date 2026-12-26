# Diff-Scoped Maintainability Check

## Purpose

Blocks new code bloat, duplicated blocks, overly complex functions, files over 500 lines, and repo line-budget overruns.

## Requirements

### Requirement: Maintainability: Only findings the branch adds fail

`lockstep check maintainability --base <rev>` SHALL compare the merge base with the working tree over the Python
files under `--folders` (default `src,scripts`) and exit 1 only on a finding the branch adds: a blind `except` or
`try/except/pass` (ruff BLE, S110, S112), a function over the complexity limit more complex than on the base (C901),
more repeated 6-line windows of code, or a file over `--max-lines` (default 500) that grew. It SHALL end with
`RESULT maintainability new=<n> base_findings=<n> head_findings=<n> exit=<0|1>`, SHALL exit 0 with a `skipped=` line
when the base is missing or no Python file changed, and SHALL exit 2 when a tool fails.

Source: Brian, 2026-11-24 (Reddit-ideas plan, slice 3), Brian, 2026-11-25 (moved into Lockstep), and Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: lowered default `--max-lines` file-growth cap from 800 to 500).

#### Scenario: Maintainability: Only findings the branch adds fail

- **GIVEN** a branch that adds a blind `except`, raises a function's complexity, adds a third copy of a block, or
  grows a large file
- **WHEN** `lockstep check maintainability --base main` runs
- **THEN** it exits 1 naming the finding; a finding already on the base, moved or renamed, passes

### Requirement: Maintainability enforces an opt-in max_prod_lines repository budget

When `lockstep.yaml` sets `maintainability: {max_prod_lines: <positive int>}` and `checks.maintainability` is enabled (`block` or `warn`), `lockstep check maintainability` SHALL sum the non-generated line counts of all Python files under its checked production folders (`src`, `scripts` by default) — excluding `Requirement text (generated):` docstring blocks from both `max_prod_lines` and the 500-line per-file growth cap — and report a `budget-exceeded` finding whenever the working tree exceeds `max_prod_lines` and grows above the merge base (`head > base`). That finding SHALL count toward the exit code when `maintainability.total_mode` is `block` (the default); under `report` it SHALL be printed prefixed `report:` and SHALL NOT change the exit code. A `total_mode` other than `report` or `block` SHALL exit 2 as a configuration error. When `maintainability.addons: {root: <folder at least two levels deep>, max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}` is set, files under the root's sub-folders SHALL be left out of that sum and each sub-folder SHALL be checked alone against its limit (its `caps` entry, else the add-on `max_prod_lines`), its finding naming the folder and counting or only reporting by its own `maintainability.addons.mode` (`block` default, or `report`), not by `total_mode`. Invalid (non-integer or non-positive) `maintainability.max_prod_lines` values, and an `addons` value that is not a mapping with a repository-relative `root` at least two levels deep and positive integer limits, SHALL exit 2 as a configuration error.

Source of `total_mode`: Brian, 2026-12-10, chose "Option B" (AES's total-size budget stops blocking merges and only reports, set in AES's `lockstep.yaml`); the `block` defaults for `total_mode` and `addons.mode`: Brian, 2026-12-10, "i trust your judgement on the default settings".

Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1 (add-ons count outside the core budget, each with its own cap, default 2,500 lines).

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from line budgets); earlier Brian, 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: Max prod lines blocks growth over budget and allows trimming

- **WHEN** `lockstep.yaml` sets `checks: {maintainability: block}` and `maintainability: {max_prod_lines: 4, total_mode: block}` on a repository whose base Python total is 6 lines
- **THEN** a branch that grows to 7 lines fails with a `budget-exceeded` finding and exit 1, while a branch that trims to 5 lines exits 0; without `total_mode` the growing branch also fails, and with `total_mode: report` it prints `report: budget-exceeded` and exits 0

#### Scenario: Generated docstring requirement blocks do not consume line budgets

- **WHEN** `lockstep check project` inserts a `Requirement text (generated):` block into a Python module near or above `--max-lines` or `max_prod_lines`
- **THEN** `lockstep check maintainability` reports zero `file-growth` and zero `budget-exceeded` findings from the generated block

#### Scenario: Add-on folders get their own budget

- **WHEN** `lockstep.yaml` sets `maintainability: {max_prod_lines: 4, total_mode: block, addons: {root: src/addons, max_prod_lines: 3}}` on a repository whose base core total is 4 lines
- **THEN** a branch adding a 3-line add-on under `src/addons/one/` exits 0, and a branch growing it to 4 lines fails with a `budget-exceeded` finding naming `src/addons/one`, also when `total_mode` is `report`; with `addons.mode: report` it prints `report: budget-exceeded add-on src/addons/one` and exits 0

### Requirement: Maintainability: Defaults to block with 500-line file cap and honors warn or off

`maintainability` SHALL default to `block` when absent from `checks:` in `lockstep.yaml` (using a `500`-line default file-growth cap), and SHALL honor `warn` (warning with exit 0) and `off` (`maintainability: skipped (off)` with exit 0).

Source: Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: make diff-ratchet maintainability check default-on across repositories).

#### Scenario: Maintainability blocks by default and skips when set to off

- **GIVEN** a branch adding a blind `except` or growing a file past 500 lines with no `maintainability` setting in `lockstep.yaml`
- **WHEN** `lockstep check maintainability` runs, then runs again after `checks: {maintainability: off}`
- **THEN** the first exits 1 with its RESULT line; the second prints `maintainability: skipped (off)` and exits 0

### Requirement: Maintainability enforces configurable banned_imports rules

When `lockstep.yaml` sets `maintainability.banned_imports` to a list of rule mappings (`folders`, `modules`, optional `allow`, optional `reason`), `lockstep check maintainability` SHALL inspect Python files under each rule's `folders` (skipping files listed in `allow`) via AST and report a `banned-import` finding (failing with exit 1 under `block`) whenever a file imports a banned module or any submodule of it — including when only `lockstep.yaml` tightened `allow`. Invalid `banned_imports` configurations (non-list, unknown rule keys, non-relative `folders`/`allow`, empty `folders`/`modules`, or non-identifier module names) SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-26: approved enforcing single-owner shared plumbing mechanically (`DECISIONS.md` 2026-12-26, Refactor PR 2).

#### Scenario: Banned imports blocks unallowlisted domain imports and rejects invalid config

- **GIVEN** a repository with `maintainability.banned_imports` banning `yaml` under `src/domain` with `allow: [src/domain/legacy.py]`
- **WHEN** `src/domain/new_mod.py` adds `import yaml` (and separately when `banned_imports` holds an invalid key)
- **THEN** `lockstep check maintainability` exits 1 reporting `banned-import src/domain/new_mod.py imports yaml`, allows `src/domain/legacy.py`, and exits 2 on invalid `banned_imports` config
