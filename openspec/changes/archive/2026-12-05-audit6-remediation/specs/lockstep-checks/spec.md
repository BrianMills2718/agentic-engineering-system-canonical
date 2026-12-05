## MODIFIED Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams`, `maintainability`, `helper-reuse` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise),
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A value
other than those three, or an unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-11-25: "ia prpove yourr ecommednations" (the three checks become Lockstep checks each repository switches on itself, off by default); earlier Brian, 2026-11-11, approving the one-tool design ("i approve single tool desing re d4"; `proposals/one-planning-tool/DESIGN.md`, slice 4: the checks are Lockstep's, each switchable so another repository can adopt them one at a time).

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

- **GIVEN** a `lockstep.yaml` that does not name `maintainability`, `helper-reuse` or `mutation`
- **WHEN** the settings are read
- **THEN** those three are `off` and `trace` is `block`; `mutation: on` reads as `block`, and `mutation.issue_repo` and
  `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

### Requirement: Status lists each part with its mode and last gate result

`lockstep status --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`' check list
with its mode (`block`, `warn` or `off`, defaults as the commit checks apply them), `planning.gate` and
`planning.one_page_plans` (default `off`), `planning.validator` and `planning.skills` only when `lockstep.yaml` sets
them, `guard.mode` (`warn (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and `feedback` as `per-repository control unavailable`. Modes SHALL be read from
`lockstep.yaml` in the working tree with the same mode normalization as the hook and plugin settings, and the output SHALL say that ship reads the planning and `prior-art` settings from the default
branch at origin. For `planning.gate`, `planning.one_page_plans`, and `prior-art` the last result SHALL be the outcome, time and short
head of the newest record (by its `time`) among `planning-verdicts/*.jsonl` in ship's log folder (`$SHIP_LOG_DIR`, else
`~/code2/.ship-logs` where `~/code2` exists, else the XDG state folder) whose `repo` is this repository's owner/name from
origin, gate `planning gate`, `one-page plans`, or `prior-art`; every other row, and a gate with no matching record, SHALL say
`no record`. A record line that is not JSON SHALL be skipped. `--json` SHALL print the rows as a JSON list. The command
SHALL exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value the commit checks reject.

Source: Brian, 2026-11-25: "the whole systm should be configurable so you can congfigure what is on or off or any other settings. for any piece" (docs/planning/next.goal.md, parking item "`lockstep status` prints each part's mode and last result"). Inferred by agent: the parts table is a `--parts` flag on the existing `lockstep status` (already the requirement report), the row list, and showing a record's outcome rather than its mode text.

#### Scenario: Each part's mode comes from the working tree's settings

- **GIVEN** a repository whose `lockstep.yaml` sets `checks: {trace: warn}` and `planning: {gate: block}` and no guard
- **WHEN** `lockstep status --parts --json` runs
- **THEN** trace is `warn`, mutation is `off`, arch is `block`, `planning.gate` is `block`, `planning.one_page_plans` is `off`, `guard.mode` is `warn (default)`, rules and feedback are `per-repository control unavailable`, and no validator row is listed

#### Scenario: The newest planning-gate record for this repository is shown

- **GIVEN** ship's log folder holding records for this repository's planning gate on two days and a newer record for another repository
- **WHEN** `lockstep status --parts` runs
- **THEN** the planning gate row shows the outcome and head of this repository's newer record, and `planning.one_page_plans` says `no record`

#### Scenario: Unreadable settings exit 2

- **GIVEN** a `lockstep.yaml` whose check mode is not block, warn or off
- **WHEN** `lockstep status --parts` runs
- **THEN** it exits 2 naming the problem

### Requirement: Prior-art and layout checks obey lockstep.yaml modes

`lockstep check prior-art` and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:` in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the repository has a `layout:`/`governed:`/`document_homes:`/`.aes/target.yaml` plan and `off` otherwise), and `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.

Source: Brian, 2026-12-04: "i approve all of these" (fixing Opus review defects on uniform defaults and YAML exit 2).

#### Scenario: Prior-art check honors warn and off in lockstep.yaml

- **WHEN** `checks.prior-art` is set to `off` or `warn` in `lockstep.yaml` and a change lacks a prior-art record
- **THEN** `lockstep check prior-art` skips with exit 0 under `off`, prints a warning and exits 0 under `warn`, and exits 1 under `block`

#### Scenario: Layout check defaults to off and honors block warn and off

- **WHEN** `lockstep check layout` runs on a repository without a layout plan, or with `checks.layout` set to `off`, `warn`, or `block`
- **THEN** it defaults to `off` without a layout plan and `block` with one, skips with exit 0 under `off`, warns with exit 0 under `warn`, and fails with exit 1 under `block`

#### Scenario: Whole-tree check honors explicit checks.layout mode

- **WHEN** `lockstep check --repo` runs on a repository with a layout problem and `checks.layout` is `off` or `warn`, or when `lockstep.yaml` is malformed YAML
- **THEN** it exits 0 under `off` (skipping), exits 0 with a warning under `warn` while printing an `OUTCOME` line, and exits 2 on malformed YAML
