# ship-sprawl Specification

## Purpose

Enforces file size caps, unused-code blocks, and total production line budgets before merging.

## Requirements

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

### Requirement: Refuse newly added evaluation or benchmark harnesses under src

Unless `checks.maintainability` on the remote default branch is `off` in `lockstep.yaml`, `ship` SHALL inspect newly added or renamed `.py` files (`--no-renames`) under `src/` and any top-level flat-layout Python package directory relative to the merge base with the remote default branch and SHALL refuse any newly added or renamed module whose stem matches `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` (or print a warning and continue when `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL NOT be refused.

Source: Brian, 2026-12-05, "yes" (banning new benchmark/evaluation harnesses from `src/` mechanically in `ship`); hardened 2026-12-06 via `/audit` (unprefixed stems and `--no-renames`).

#### Scenario: A newly added evaluation module under src is refused

- **GIVEN** a branch that adds `src/pkg/foo_evaluation_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: A newly added evaluation module under a flat-layout package is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`) and a branch that adds `pkg/foo_benchmark_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: Unprefixed and renamed evaluation modules under src are refused

- **GIVEN** a branch that adds `src/pkg/evaluation.py` and `src/pkg/benchmark_runner.py` and renames `src/pkg/helper.py` to `src/pkg/helper_evaluation.py`
- **WHEN** ship runs
- **THEN** all three offending paths are refused before running the check, nothing is pushed, and ship exits 1

#### Scenario: A pre-existing evaluation module under src is not refused

- **GIVEN** a repository that already had `src/pkg/foo_evaluation_runner.py` on the base commit and a branch that edits another file
- **WHEN** ship runs
- **THEN** the eval-in-src gate passes

### Requirement: Refuse a production file too big for one read

When `lockstep.yaml` sets `maintainability.max_file_bytes: <positive int>` (read from the same `lockstep.yaml` as `max_prod_lines`: the default branch's when it has a `maintainability` section, else `HEAD`'s) and `checks.maintainability` on the default branch is not `off`, `ship` SHALL compare the byte size of every tracked production `.py` file (the same file set the line counter reads: `src/`, `scripts/` and top-level flat-layout packages, add-on folders included) on `HEAD` with its size at the merge base. A file larger than `max_file_bytes` on `HEAD` and larger than at the base (a new file has base size 0) SHALL refuse the merge, naming the file, its size and the limit, with the remedy "split it by behavior". A file already over the limit at the base that the branch did not grow SHALL be reported, not refused. `maintainability.file_mode` (`block` default, `report`, `off`) SHALL make the refusal a report or skip the check; `checks.maintainability: warn` turns a refusal into a warning. A non-positive or non-integer `max_file_bytes`, or an unknown `file_mode`, SHALL be a configuration error. AES's own `lockstep.yaml` sets `max_file_bytes: 80000`: the Claude Code read tool returns at most 25,000 tokens, which at about 4 bytes per token is about 100,000 bytes, less headroom (worked out, not measured on agents).

Source: Brian, 2026-12-10, "Option B" (`ship` blocks any core file too big for one read by a coding agent); the limit follows `aes-config/docs/plans/aes-direction.md` ("Size limits come from the tools ... a file must fit one read (the read tool's 25,000-token cap, so a file stays under about 80 KB)").

#### Scenario: A branch growing a file past max_file_bytes is refused

- **GIVEN** `maintainability.max_file_bytes: 200` on the default branch and a branch that grows `src/pkg/big.py` from 100 to 300 bytes
- **WHEN** ship runs
- **THEN** it refuses naming `src/pkg/big.py`, its size and "split it by behavior", and pushes nothing; with `file_mode: report` on the default branch the same branch is reported and not refused

#### Scenario: A file already over max_file_bytes that the branch did not grow is only reported

- **GIVEN** `maintainability.max_file_bytes: 200` and `src/pkg/big.py` of 300 bytes on the base, and a branch that changes another file
- **WHEN** ship runs
- **THEN** it reports `src/pkg/big.py` as over the read limit and does not refuse

### Requirement: Refuse functions nothing uses

When `maintainability.unused_mode` (read from the same `lockstep.yaml` as `max_prod_lines`; values `block`, `report`, `off`, default `report`) is not `off` and `checks.maintainability` on the default branch is not `off`, `ship` SHALL list every top-level function or class defined in a tracked production `.py` file (the line counter's file set) whose name appears as a word nowhere in the tracked files under `src/`, `scripts/` and `template/` or in `pyproject.toml` outside the lines of its own definition (so a recursive call is not a use). Tests SHALL NOT count as a use. Dunder names and names starting with `pytest_` SHALL be exempt; an entry point named in `pyproject.toml` counts as used because its name appears there. Names are compared by bare name between `HEAD` and the merge base: a name unused on `HEAD` that was unused on the base too SHALL be reported only; a name unused on `HEAD` that the branch added, or that was used on the base (the branch removed its last use), SHALL refuse the merge under `block`, naming the file and the name, and be reported under `report`; `checks.maintainability: warn` turns a refusal into a warning. A name that appears only in a comment, a docstring or as another file's same-named definition counts as used: the check errs toward letting a merge through. AES's own `lockstep.yaml` sets `unused_mode: block`.

Source: Brian, 2026-12-10, "Option B" (`ship` blocks functions nothing uses). Default `report` for other repositories: inferred by agent, so a pin bump never starts blocking a consumer without its own committed setting.

#### Scenario: A branch adding a function nothing uses is refused

- **GIVEN** `maintainability.unused_mode: block` on the default branch and a branch that adds `def orphan()` to `src/pkg/app.py`, called only from `tests/`
- **WHEN** ship runs
- **THEN** it refuses naming `src/pkg/app.py` and `orphan`, and pushes nothing; with `unused_mode: report` on the default branch the same branch is reported and not refused

#### Scenario: Removing the last caller of a function is refused

- **GIVEN** `maintainability.unused_mode: block` and a base where `src/pkg/app.py` calls `helper()` defined in `src/pkg/util.py`, and a branch that removes the call
- **WHEN** ship runs
- **THEN** it refuses naming `helper`

#### Scenario: A function already unused on the base is only reported

- **GIVEN** `maintainability.unused_mode: block` and a base where `def stale()` is already unused, and a branch that changes another file
- **WHEN** ship runs
- **THEN** it reports `stale` and does not refuse

#### Scenario: A feature branch cannot turn the new size rules off

- **GIVEN** a default branch with `maintainability: {max_prod_lines: 100, unused_mode: block, max_file_bytes: 200}` and a feature branch whose `lockstep.yaml` sets `unused_mode: off` and removes `max_file_bytes` while adding an unused function and growing a file past 200 bytes
- **WHEN** ship runs
- **THEN** it reads the settings from the default branch and refuses both

### Requirement: Report files over their size estimate

A `layout:` row in `lockstep.yaml` MAY carry `size_estimate: <positive int>`, the number of counted production lines the file is expected to hold (a non-positive or non-integer value SHALL be a configuration error). On every run where `checks.maintainability` is not `off`, `ship` SHALL print the sum of all rows' `size_estimate` next to the actual total. For each file the branch changed whose row has an estimate, `ship` SHALL report (never refuse) a file whose counted lines exceed `maintainability.estimate_ratio` (a positive number, default 1.5) times its estimate, and SHALL report a row whose estimate times 60 bytes per line (worked out from the repository's average line length) exceeds `max_file_bytes` as "plan a split". Rows are read from `HEAD`'s `lockstep.yaml`, since nothing here refuses.

Source: Brian, 2026-12-10: "estimating up front for each file/behavior how many lines of code it will be ... valuable for properly splitting behaviors into sizes that a coding agent can read in one read tool call and would provide an approximate for the amount of code the repo should have when done which could help flag when the repo was sprawling". Ratio 1.5 and 60 bytes per line: inferred by agent.

#### Scenario: A file over its estimate is reported and the estimates are summed

- **GIVEN** layout rows `src/pkg/app.py` with `size_estimate: 2` and `src/pkg/util.py` with `size_estimate: 10`, and a branch that grows `src/pkg/app.py` to 4 lines
- **WHEN** ship runs
- **THEN** it prints the estimate sum 12 next to the actual total, reports `src/pkg/app.py` as over its estimate, and does not refuse

#### Scenario: An estimate too big for one read is reported as plan a split

- **GIVEN** `maintainability.max_file_bytes: 600` and a layout row with `size_estimate: 20` for a file the branch changed
- **WHEN** ship runs
- **THEN** it reports the row with "plan a split" and does not refuse

### Requirement: Enforce subsystem sprawl contract and simplification checkpoints

When `lockstep.yaml` configures `maintainability.subsystems` (a list of entries `{path, contract, max_commits_since_simplification, max_net_lines_since_simplification}`, read from the remote default branch's `maintainability` section when present, else `HEAD`'s) and `checks.maintainability` on the default branch is not `off`, `ship` SHALL inspect each configured subsystem touched by the branch (unless `maintainability.subsystem_mode` is `off`; values `block`, `report`, `off`, default `block`). Each subsystem's `contract` YAML file (for example `SYSTEM.yaml`) SHALL declare `store`, `brain`, and `sender` path-prefix lists (and optional `last_simplification_sha`). On any branch touching files under `path`, `ship` SHALL flag: (1) a missing or malformed contract file; (2) any newly added scheduler/daemon file (`.service`, `.timer`, `.plist`) under `path` not declared in `sender`; (3) any newly added state store file (`.json`, `.jsonl`, `.db`, `.sqlite`, `.sqlite3`) under `path` not declared in `store`; (4) any newly added Python module under `path` importing or invoking an LLM/agent framework (`llm_client`, `FastMCP`, `openai`, `anthropic`, `openrouter`) outside `brain`; and (5) a simplification checkpoint breach when `last_simplification_sha` is a valid ancestor commit, the branch adds net lines under `path`, and either `commits > max_commits_since_simplification` or `net_lines > max_net_lines_since_simplification` since `last_simplification_sha`. Findings SHALL refuse the merge when `subsystem_mode` is `block` (downgraded to a warning when `checks.maintainability` is `warn`) and SHALL report without refusing when `subsystem_mode` is `report`. A branch that reduces or does not increase net lines under `path` SHALL NOT be blocked by the simplification checkpoint.

Source: Brian, 2026-12-30 ("if we could figure out the root problem and how to prevent it (presumably through aes) it would be the most valuable thing we could do", approving the 15-line One Store / One Brain / One Sender subsystem contract and simplification checkpoint trigger in `ship`).

#### Scenario: An undeclared new scheduler, state file, or LLM brain under a contracted subsystem is refused

- **GIVEN** `maintainability.subsystems` covering `tools/foia` with `tools/foia/SYSTEM.yaml` declaring `store`, `brain`, and `sender`, and a branch that adds an undeclared `.timer`, an undeclared `.json` store, or an undeclared `.py` module importing `llm_client` under `tools/foia`
- **WHEN** ship runs
- **THEN** it refuses naming the undeclared scheduler, store, and brain paths, pushes nothing, and exits 1

#### Scenario: Exceeding the simplification checkpoint commits or net lines refuses growing branches

- **GIVEN** a contracted subsystem with `max_commits_since_simplification: 2` and `last_simplification_sha` pointing to an earlier commit, and a branch that makes a third commit adding lines under `path`
- **WHEN** ship runs
- **THEN** it refuses with `simplification-checkpoint` instructing a `/code-vs-agent` pass and `last_simplification_sha` update; a branch that shrinks lines under `path` passes

#### Scenario: Declared subsystem changes and report or off modes pass

- **GIVEN** a branch that updates `SYSTEM.yaml` alongside a new component or sets `maintainability.subsystem_mode: report` (or `off`) on the default branch
- **WHEN** ship runs
- **THEN** it does not refuse the merge
