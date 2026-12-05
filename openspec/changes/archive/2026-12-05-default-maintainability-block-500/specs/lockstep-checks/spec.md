## MODIFIED Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams`, `helper-reuse` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise),
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A value
other than those three, or an unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: `maintainability` defaults to `block` across repositories; `seams`, `helper-reuse`, and `mutation` stay `off` by default); earlier Brian, 2026-11-25 and 2026-11-11.

#### Scenario: A missing lockstep.yaml means every check blocks

- **GIVEN** a repository with no `lockstep.yaml` and a spec requirement with no implementer
- **WHEN** `lockstep check trace` runs
- **THEN** it exits 1 and prints `RESULT trace findings=2 exit=1`

#### Scenario: Warn prints a warning and exits zero

- **GIVEN** `checks: {trace: warn}` and a failing trace check
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `warning: trace failed` and exits 0

#### Scenario: Off skips the check and exits zero

- **GIVEN** `checks: {trace: off}`
- **WHEN** `lockstep check trace` runs
- **THEN** it prints `skipped (off)`, runs nothing and exits 0

#### Scenario: Block set explicitly exits one and other checks keep their own mode

- **GIVEN** `checks: {trace: block, docmeta: off}`
- **WHEN** `lockstep check trace` and `lockstep check docmeta` run
- **THEN** trace exits 1 and docmeta is skipped with exit 0

#### Scenario: A bad mode or unknown check is an error

- **GIVEN** `checks: {trace: sometimes}`, or `checks: {nonsense: warn}`
- **WHEN** the settings are read
- **THEN** reading fails naming the value, and `lockstep check trace` exits 2

#### Scenario: Defaults when keys are absent

- **GIVEN** a `lockstep.yaml` with none of `checks`, `sources`, `owner`, `likec4`
- **WHEN** the settings are read
- **THEN** the human pattern is `brian`, the owner is unset and LikeC4 is `likec4@1.60.0`

#### Scenario: LikeC4 pin and owner are read

- **GIVEN** `likec4: 1.70.0` and `owner: Acme`
- **WHEN** the settings are read
- **THEN** LikeC4 is `likec4@1.70.0` and the owner is `Acme`

#### Scenario: Lockstep check without a name still runs the tree check

- **GIVEN** `lockstep check --repo PATH`
- **WHEN** the command runs
- **THEN** the whole-tree plan check runs, as before

#### Scenario: The lockstep command runs a named check

- **GIVEN** an installed Lockstep and a repository failing the trace check
- **WHEN** `lockstep check trace --repo PATH` runs as a process
- **THEN** it prints the trace RESULT line and exits 1

#### Scenario: The three switched-on checks are off when absent

- **GIVEN** a `lockstep.yaml` that does not name `seams`, `helper-reuse` or `mutation`
- **WHEN** the settings are read
- **THEN** those three are `off` and `trace` and `maintainability` are `block`; `mutation: on` reads as `block`, and `mutation.issue_repo` and
  `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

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

## REMOVED Requirements

### Requirement: Maintainability: Off unless switched on

**Reason**: Superseded by `Maintainability: Defaults to block with 500-line file cap and honors warn or off` (Brian, 2026-12-05: "i approve", Policy `anti-sprawl-repo-budgets`).
**Migration**: Any repository wishing to opt out may set `checks: {maintainability: off}` or `warn` in `lockstep.yaml`.

## ADDED Requirements

### Requirement: Maintainability: Defaults to block with 500-line file cap and honors warn or off

`maintainability` SHALL default to `block` when absent from `checks:` in `lockstep.yaml` (using a `500`-line default file-growth cap), and SHALL honor `warn` (warning with exit 0) and `off` (`maintainability: skipped (off)` with exit 0).

Source: Brian, 2026-12-05: "i approve" (Policy `anti-sprawl-repo-budgets`: make diff-ratchet maintainability check default-on across repositories).

#### Scenario: Maintainability blocks by default and skips when set to off

- **GIVEN** a branch adding a blind `except` or growing a file past 500 lines with no `maintainability` setting in `lockstep.yaml`
- **WHEN** `lockstep check maintainability` runs, then runs again after `checks: {maintainability: off}`
- **THEN** the first exits 1 with its RESULT line; the second prints `maintainability: skipped (off)` and exits 0
