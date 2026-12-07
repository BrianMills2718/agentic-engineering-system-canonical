## MODIFIED Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise),
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A value
other than those three, or an unknown check name (including retired `helper-reuse`), SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (retiring unused `helper-reuse` in 6A to reclaim prod-line budget; `seams` and `mutation` remain `off` by default); earlier Brian, 2026-12-05, 2026-11-25, and 2026-11-11.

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

- **GIVEN** a `lockstep.yaml` that does not name `layout`, `seams`, or `mutation` (and has no `layout:`/`governed:`/`document_homes:`)
- **WHEN** the settings are read
- **THEN** `layout`, `seams`, and `mutation` are `off`, `trace` and `maintainability` are `block`, `helper-reuse` is rejected as an unknown check, `mutation: on` reads as `block`, and `mutation.issue_repo` and `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

### Requirement: Status lists each part with its mode and last gate result

`lockstep status --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`' check list
with its mode (`block`, `warn` or `off`, defaults as the commit checks apply them), `planning.gate` and
`planning.one_page_plans` (default `off`), `planning.validator` only when `lockstep.yaml` sets
it, `guard.mode` (`warn (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and `feedback` as `per-repository control unavailable`. Modes SHALL be read from
`lockstep.yaml` in the working tree with the same mode normalization as the hook, and the output SHALL say that ship reads the planning and `prior-art` settings from the default
branch at origin. For `planning.gate`, `planning.one_page_plans`, and `prior-art` the last result SHALL be the outcome, time and short
head of the newest record (by its `time`) among `planning-verdicts/*.jsonl` in ship's log folder (`$SHIP_LOG_DIR`, else
`~/code2/.ship-logs` where `~/code2` exists, else the XDG state folder) whose `repo` is this repository's owner/name from
origin, gate `planning gate`, `one-page plans`, or `prior-art`; every other row, and a gate with no matching record, SHALL say
`no record`. A record line that is not JSON SHALL be skipped. `--json` SHALL print the rows as a JSON list. The command
SHALL exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value the commit checks reject.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (retiring unused `planning.skills` and `helper-reuse` in 6A); earlier Brian, 2026-11-25 (`docs/planning/next.goal.md`).

#### Scenario: Each part's mode comes from the working tree's settings

- **GIVEN** a repository whose `lockstep.yaml` sets `checks: {trace: warn}` and `planning: {gate: block}` and no guard
- **WHEN** `lockstep status --parts --json` runs
- **THEN** trace is `warn`, mutation is `off`, arch is `block`, `planning.gate` is `block`, `planning.one_page_plans` is `off`, `guard.mode` is `warn (default)`, rules and feedback are `per-repository control unavailable`, and no `helper-reuse`, `planning.skills`, or validator row is listed

#### Scenario: The newest planning-gate record for this repository is shown

- **GIVEN** ship's log folder holding records for this repository's planning gate on two days and a newer record for another repository
- **WHEN** `lockstep status --parts` runs
- **THEN** the planning gate row shows the outcome and head of this repository's newer record, and `planning.one_page_plans` says `no record`

#### Scenario: Unreadable settings exit 2

- **GIVEN** a `lockstep.yaml` whose check mode is not block, warn or off
- **WHEN** `lockstep status --parts` runs
- **THEN** it exits 2 naming the problem

## REMOVED Requirements

### Requirement: Helper reuse: Flags a rewrite of an existing function

**Reason**: Zero repositories enable `helper-reuse`; retired in 6A (Brian, 2026-12-06) to reclaim production line headroom under `15,000`.
**Migration**: Git history preserves `src/lockstep/checks/helper_reuse.py` if ever needed again.

### Requirement: Helper reuse: Off unless switched on and needs llm_client

**Reason**: Retired alongside `src/lockstep/checks/helper_reuse.py` in 6A (Brian, 2026-12-06).
**Migration**: Remove any `helper-reuse` entry from `checks:` in `lockstep.yaml`.

### Requirement: Python m lockstep wiki prints the layout wiki

**Reason**: Zero external callers invoke `python -m lockstep.wiki`; `python -m lockstep.wiki_reach` remains supported under `project-check-fails-on-stale-or-unreachable-wiki-pages`.
**Migration**: Read `generated/wiki/index.md` directly or run `uv run lockstep check project`.

### Requirement: The project check reports Company Planning plugin drift

**Reason**: Zero repositories enable `planning.skills`; retired alongside `src/lockstep/checks/plugin_settings.py` in 6A (Brian, 2026-12-06).
**Migration**: Manage Claude/Codex plugins directly in client settings; remove any `planning.skills` key from `lockstep.yaml`.
