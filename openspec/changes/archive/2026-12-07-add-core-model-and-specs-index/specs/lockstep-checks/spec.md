## ADDED Requirements

### Requirement: Project syncs OpenSpec capability index into AGENTS.md markers

When a repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL write the sorted list of capabilities as `- [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `## Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Project syncs OpenSpec capability index into AGENTS.md markers and detects staleness

- **GIVEN** a repository with `openspec/specs/alpha/spec.md` and `openspec/specs/beta/spec.md` and an `AGENTS.md` containing `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers with outdated content
- **WHEN** `lockstep check project --check`, then `lockstep check project`, then `lockstep check project --check` run
- **THEN** the first exits 1 reporting `stale` for `AGENTS.md` without writing it, the second atomically writes the sorted capability links and 1-line purposes between the markers preserving unrelated prose, and the third exits 0

#### Scenario: Project skips placeholder TBD purpose and warns when AGENTS.md omits openspec specs

- **GIVEN** a repository with `openspec/specs/draft/spec.md` whose `## Purpose` starts with `TBD`, and separately a repository whose `AGENTS.md` has neither `lockstep:specs` markers nor any `openspec/specs` reference
- **WHEN** `lockstep check project` runs on each repository
- **THEN** the first renders `- [draft](openspec/specs/draft/spec.md)` without copying `TBD` placeholder text, malformed markers exit 2 without writing, and the second emits a non-breaking `warning:` guiding the author to add `<!-- lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/` while exiting 0

### Requirement: Core model: Spec changes check for Core Model in AGENTS.md

`lockstep check core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:` so existing consumer repositories receive a non-breaking adopt-when-changed warning until they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>` (including untracked spec files). When no `AGENTS.md` exists at the repository root, or `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0` and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.

Source: Brian, 2026-12-07 (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3; adopt-when-changed and Policy `prototype-exempt-before-v1`).

#### Scenario: Core model check flags missing section when specs change and honors block warn and off

- **GIVEN** a git repository with `AGENTS.md` lacking `## Core Model` (or holding it only inside a fenced code block) and a branch that adds or edits `openspec/specs/core/spec.md`
- **WHEN** `lockstep check core-model --base main` runs with `checks.core-model` unset (default `warn`), set to `block`, and set to `off`
- **THEN** default `warn` prints `missing-core-model AGENTS.md` with a warning and exits 0, `block` prints `missing-core-model AGENTS.md` and exits 1, and `off` prints `skipped (off)` and exits 0

#### Scenario: Core model check passes when Core Model or Current Working Baseline exists or no specs changed

- **GIVEN** a git repository whose branch edits `openspec/specs/core/spec.md` with `## Core Model` (or `## Current Working Baseline`) in `AGENTS.md`, and a branch that changes only Python code without touching `openspec/specs/`
- **WHEN** `lockstep check core-model --base main` runs under `checks.core-model: block`
- **THEN** both pass with exit 0

#### Scenario: Core model check skips prototype exempt repos and repos without AGENTS.md

- **GIVEN** a git repository with `prototype_exempt: true` in `lockstep.yaml` (even with `checks.core-model: block` and `AGENTS.md` lacking `## Core Model`), a repository without `AGENTS.md`, and a repository with an invalid non-boolean `prototype_exempt`
- **WHEN** `lockstep check core-model --base main` runs on each after modifying `openspec/specs/core/spec.md`
- **THEN** the `prototype_exempt` repository and the repository without `AGENTS.md` both pass with exit 0, and the invalid `prototype_exempt` value exits 2

## MODIFIED Requirements

### Requirement: Each check can be set to block, warn or off in lockstep.yaml

`lockstep check <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read `checks:` in
`lockstep.yaml` at the repository root, where each check is `block` (the default when absent or when there
is no file), `warn` or `off`; `seams` and `mutation` SHALL instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan exists and `off` otherwise), `core-model` SHALL be `warn` when absent,
and a bare YAML `on` SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print a
`warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored for backward compatibility, while setting a retired check name to `warn`, `block`, or any other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it. The file's `sources.human_pattern`
(default `brian`), `owner` (no default) and `likec4` (default `1.60.0`) settings SHALL be read from the
same file. `lockstep check` with no name, or only `--repo`, `--base` and `--json`, SHALL keep running the
whole-tree plan check.

Source: Brian, 2026-12-07 (Option A Phase 3: `core-model` defaults to `warn` for adopt-when-changed compatibility); earlier Brian, 2026-12-07, 2026-12-06, 2026-12-05, 2026-11-25, and 2026-11-11.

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
- **THEN** `layout`, `seams`, and `mutation` are `off`, `trace` and `maintainability` are `block`, retired `helper-reuse: off` is ignored while `helper-reuse: warn` or `block` exits 2 naming retirement, `mutation: on` reads as `block`, and `mutation.issue_repo` and `mutation.name` are read (an `issue_repo` that is not `OWNER/NAME` is an error)

#### Scenario: Core model defaults to warn when absent

- **GIVEN** a `lockstep.yaml` that does not name `core-model` (and one that sets `checks: {core-model: block}` or `off`)
- **WHEN** the settings are read
- **THEN** `core-model` defaults to `warn` when absent and honors explicit `block` and `off`
