# edit-guard Specification

## Purpose

Stops agents from hand-editing generated files, misplaced docs, or unplanned code files before the edit happens.

## Requirements

### Requirement: A refusal lists the files the plan allows

When the edit hook refuses (or warns about) a write to a file the plan does not name, its message SHALL also list the files the plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's folder first, at most 15, then "and N more".

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json; legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: A refusal lists the files the plan allows

- **GIVEN** a plan that names `src/greeter/__init__.py` and `guard: {mode: block}` in `lockstep.yaml`
- **WHEN** an agent writes `src/greeter/extra.py`, by an edit or by a shell command
- **THEN** the refusal message lists `src/greeter/__init__.py` under "The plan does allow these files" and no more than 15 paths, with "and N more" for the rest

### Requirement: Handing over text never approves an edit

When the edit hook lets a call through with only a warning (`warn`-mode guard warning for unplanned files, misplaced documents, symbols, or derived targets), its answer to Claude Code and to Codex SHALL carry that warning without a `permissionDecision`, so the agent's own permission settings still decide whether the edit runs; a refusal SHALL keep `permissionDecision: deny` and its reason.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: edit-time requirement prose handover retired in favor of synced docstrings; warning-only guard messages still omit `permissionDecision`); earlier inferred by agent (2026-11-23).

#### Scenario: A context-only answer carries no decision

- **GIVEN** an edit the hook lets through with a `warn`-mode guard warning
- **WHEN** the hook answers for Claude Code
- **THEN** the answer has `additionalContext` and no `permissionDecision`

### Requirement: The edit hook names the home of a misplaced document

When `lockstep.yaml` declares `document_homes:` and an agent writes a Markdown file via direct file-edit tools (`Edit`, `Write`, or `apply_patch`, in both layout-free and `layout:` repositories) that sits under no home (the same rule as the layout check, for a file no layout row names and git does not ignore), the edit hook SHALL let the write through with a warning that names each home and what belongs there, and log `would_block`, unless the guard mode is `block`, where it SHALL refuse the write. Shell commands (`Bash` / `run_command`) SHALL NOT trigger `document_homes` heuristics at edit time (7-day Q71 telemetry showed 17/17 = 100% false alarms on shell path guessing; `lockstep pre-push` and `ship` still enforce `document_homes` deterministically on committed files).

Source: Brian, 2026-12-29 ("proceed with all high confidnce work in the order you see best", approving Q71 7-day telemetry cut removing 100%-false-alarm Bash heuristics on `document_homes`); earlier Brian, 2026-11-27 19:05.

#### Scenario: Writing a note outside every home is warned about

- **GIVEN** `document_homes:` declaring `research/`, and guard mode `warn` (and `block`)
- **WHEN** an agent writes `notes.md` via direct `Write` (and separately runs a `Bash` shell command referencing a `.md` filename)
- **THEN** direct `Write` goes through with a warning naming `research/` and what belongs there under `warn` and is refused under `block`, writing `research/notes.md` gives no such warning, and `Bash` shell commands do not emit `document_home` warnings or refusals

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when a direct file-edit tool (`Edit`, `Write`, or `apply_patch`) targets `docs/INDEX.md`, a tracked/non-ignored file under `docs/generated/`, `generated/`, or a configured `generated_dir`, modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, or modifies lines inside an existing `Requirement text (generated):` docstring block of a `.py` file (while keeping that symbol in the file), the edit hook SHALL refuse (naming the owning source file or `openspec/specs/` and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off` or `guard.derived_targets: off`). Shell commands (`Bash` / `run_command`) SHALL NOT trigger `derived_targets` heuristics at edit time (7-day Q71 telemetry showed 3/3 = 100% false alarms on `Bash` vs. 4/4 = 100% true catches on direct file edits; `lockstep pre-push` and `ship` still verify generated targets deterministically). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` code and authored docstring text outside `Requirement text (generated):` blocks in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-29 ("proceed with all high confidnce work in the order you see best", approving Q71 7-day telemetry cut keeping `derived_targets` on direct file edits and dropping noisy Bash heuristics); earlier Brian, 2026-12-23, 2026-12-10, 2026-12-07, and 2026-12-02.

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `guard: {mode: block}`
- **WHEN** an agent edits lines inside `<!-- lockstep facts: mod-status -->` in `docs/page.md`
- **THEN** the hook denies the edit naming `src/mod.py` and `lockstep refresh`

#### Scenario: Editing prose outside a projected fact block is allowed

- **GIVEN** the same `docs/page.md` with prose above `<!-- lockstep facts: mod-status -->`
- **WHEN** an agent edits only the prose outside the fact block
- **THEN** the hook does not refuse the edit

#### Scenario: Editing a generated wiki file directly is refused

- **GIVEN** a repository with `lockstep.yaml` (with or without `layout:`), `docs/INDEX.md`, and legacy `docs/generated/wiki/core.md` / `generated/wiki/core.md`
- **WHEN** an agent writes or edits `docs/INDEX.md`, `docs/generated/wiki/core.md`, or `generated/wiki/core.md` (and separately creates or edits a normal `.py` file when `layout:` is absent)
- **THEN** the hook denies direct edits to `docs/INDEX.md` and any generated file under `docs/generated/` or legacy `generated/wiki/` naming `openspec/specs/` and `lockstep check project`, and allows the normal `.py` edit without blocking

#### Scenario: Editing inside a generated requirement docstring block is refused while normal code edits are allowed

- **GIVEN** a repository with `lockstep.yaml` and a `.py` file holding a `Requirement text (generated):` docstring block
- **WHEN** an agent edits lines inside the `Requirement text (generated):` block, and separately edits authored code or docstring lines outside that block
- **THEN** editing inside `Requirement text (generated):` is denied naming `openspec/specs/` and `lockstep check project`, while editing code or authored docstring text outside the block is allowed

### Requirement: The edit guard logs outside the checkout

The edit guard SHALL append its decision log to `hook-<date>.jsonl` in the folder named by `LOCKSTEP_LOG_DIR` when that is set, and otherwise in `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repository name>/`, where the repository name is the main checkout's folder name for every worktree of it; `lockstep-hook --would-block` SHALL count records there and in the project's older `.lockstep/` and `.pcw/` folders.

Source: Brian, 2026-11-11: "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md named `.lockstep/`); moved outside the checkout by issue #974, inferred by agent: logs inside a worktree were deleted with it after merge and a repository without the `.gitignore` line committed them (2026-11-19). Brian, 2026-11-20, "yes" to the local proofs, whose step 1 is this fix (docs/planning/next.goal.md). Brian, 2026-11-23, "i approve" to keeping the log outside the checkout, a departure from DESIGN.md:48 listed in back-on-design slice 3.

#### Scenario: A decision is logged outside the checkout

- **GIVEN** a project with the edit guard installed and `LOCKSTEP_LOG_DIR` unset
- **WHEN** it decides on an edit
- **THEN** `${XDG_STATE_HOME}/lockstep/<repository name>/hook-<date>.jsonl` holds the record, the project gains no `.lockstep/` or `.pcw/` folder, and records already in the project's `.lockstep/` and `.pcw/` are still counted

#### Scenario: A worktree logs under its repository name

- **GIVEN** a worktree whose `.git` file points into `<main>/.git/worktrees/<name>`
- **WHEN** the guard picks its log folder
- **THEN** it is the same folder as the main checkout's, so the log survives the worktree's removal

#### Scenario: An override names the folder

- **GIVEN** `LOCKSTEP_LOG_DIR` names a folder
- **WHEN** the guard decides on an edit
- **THEN** the record is written in that folder and `--would-block` counts it

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec prose at edit time (requirement statements live in synced docstrings). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` via `lockstep session-start --client antigravity` (falling back to `docs/INDEX.md`, then `generated/INDEX.md`, then `wiki/index.md`, then `docs/generated/wiki/index.md`, then `generated/wiki/index.md`).

Source: Brian, 2026-12-23: "ok do that" (Antigravity SessionStart prefers `docs/INDEX.md` before legacy fallbacks); earlier Brian, 2026-12-21, 2026-12-06, and 2026-12-04.

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow"}` without injecting requirement prose, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes generated index/catalog files (and implementing docstrings when enabled), and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs with `docs/INDEX.md` present and then removed (leaving `docs/generated/wiki/index.md`)
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `docs/INDEX.md` first and falls back to `docs/generated/wiki/index.md`

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). Retired guard keys (`context_handover`, `reads`) set to `off` SHALL be tolerated without error for backward compatibility, while setting a retired guard key to `warn`, `block`, or another active value SHALL be reported by `side_file_problems` naming its retirement. No environment variable (including the retired `PCW_MODE`) SHALL override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-07 ("yeah do it", adding retired guard-key compatibility while keeping active retired keys explicit); earlier Brian, 2026-12-06. Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `derived_targets: block` (with or without retired `context_handover: off`) and an agent edits an implementing source file or a `generated/` file
- **THEN** editing the implementing source file injects no requirement text while editing `generated/` is refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and a set `PCW_MODE=block` environment variable does not override a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key, an active retired key (`context_handover: block|warn`, `reads: block|warn`), or an invalid mode value for a guard sub-key (while retired keys set to `off` are accepted silently)
- **THEN** `side_file_problems` accepts retired keys set to `off`, reports active retired keys, unknown keys, or invalid values, and the hook treats an invalid sub-key mode as `block`

### Requirement: Only lockstep.yaml sets whether an unplanned file is refused or warned about

The edit hook SHALL refuse a write to a file under a governed folder that no `layout:` row names when the
guard mode is `block`, or when it is `warn` and the file matches a `fixed:` glob. In other `warn` cases it
SHALL allow the write with warning context and log `would_block`. In `off` it SHALL skip edit and shell
guard checks, including fixed-file checks. The guard mode SHALL come only from
`guard.mode` in `lockstep.yaml`, then `warn`; no environment variable (including the retired `PCW_MODE`) SHALL change it. Each accepts `block`, `warn` or `off`; bare YAML `true`
means block and `false` means off. The hook SHALL use block on invalid input. The side-file check SHALL name an invalid `guard.mode`. In a fresh template copy (where `layout:` is opt-in and absent by default), the edit hook SHALL refuse direct writes to `docs/INDEX.md`, `docs/generated/`, and `generated/` and allow normal `.py` files without blocking mid-turn.

Source: Brian, 2026-12-23: "ok do that" (guard `docs/INDEX.md` and `docs/generated/` in fresh template copies); earlier Brian, 2026-12-10, 2026-12-02, and 2026-11-07.

#### Scenario: A governed file outside every fixed glob is warned about

- **GIVEN** a governed folder with no `fixed:` glob over it and no `guard.mode`
- **WHEN** an agent writes a file there that no layout row names
- **THEN** the write goes through with the refusal text as a warning and the hook log records `would_block`

#### Scenario: A file under a fixed glob is refused

- **GIVEN** a file matching a `fixed:` glob
- **WHEN** an agent writes it without a plan entry
- **THEN** the edit hook refuses the write

#### Scenario: A fresh template copy refuses an unplanned source file

- **GIVEN** a fresh copy of the template (no `layout:` section by default)
- **WHEN** an agent writes `docs/generated/wiki/core.md` and separately writes `src/demo/extra.py`
- **THEN** the edit hook refuses `docs/generated/wiki/core.md` and allows `src/demo/extra.py` without blocking

#### Scenario: guard.mode block refuses an unplanned governed file

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}` and no `fixed:` glob
- **WHEN** an agent writes a governed file no layout row names
- **THEN** the edit hook refuses it, and with `guard: {mode: warn}` instead the write goes through with the warning

#### Scenario: An environment variable does not change the guard mode

- **GIVEN** `lockstep.yaml` with `guard: {mode: block}` and a `PCW_MODE` environment variable set to `off`, `warn`, `block` or another value
- **WHEN** an agent writes an unplanned governed file by an edit or a shell command
- **THEN** the edit hook refuses it, and with `guard: {mode: warn}` instead the write goes through with the warning, whatever `PCW_MODE` says

#### Scenario: An unknown guard mode refuses and is reported

- **GIVEN** `lockstep.yaml` with `guard: {mode: strict}`
- **WHEN** an agent writes an unplanned governed file, and `lockstep check layout` (`check_layout.py:unplanned_reason`) runs
- **THEN** the edit hook refuses the write and the check names `guard.mode` and the value `strict`

#### Scenario: Off skips a fixed-file edit and shell write

- **GIVEN** a governed file covered by a fixed glob and no layout row for it
- **WHEN** the agent tries an edit and a shell write with `guard.mode: off`
- **THEN** the guard returns no decision, context or log for either call

### Requirement: Opt-in spec-first guard blocks creating new governed behaviors before an approved spec exists

When `guard.spec_first` in `lockstep.yaml` is set to `block` or `warn` (default `off`, never overridden by environment variables), creating a non-existent `.py` file (excluding `__init__.py` and `__main__.py`) inside any `governed:` folder via Edit/Write or shell redirection/commands SHALL verify that `openspec/specs/<kebab-stem>/spec.md` exists and contains at least one requirement with a stakeholder-approved `Source:` line (matching `sources.human_pattern`, never `inferred` or missing). When absent or unapproved, the guard SHALL refuse (in `block` mode or when matched by `fixed:`) or warn (in `warn` mode) naming `lockstep.yaml`, the expected spec path, and `uv run lockstep planning status` / `uv run lockstep planning check --render`. Edits to existing files, files outside `governed:`, and repositories with `guard.spec_first` unset (`off`) SHALL NOT be affected.

Source: Brian, 2026-12-28: "yes" (approved pre-code enforcement so agents cannot create new governed behaviors before the AES planning spec is approved).

#### Scenario: Opt-in spec-first guard blocks new governed behavior until approved spec exists

- **GIVEN** a repository with `governed: [src/pkg/]` and `guard: {mode: warn, derived_targets: block, spec_first: block}`
- **WHEN** an agent (1) writes a brand-new `src/pkg/billing.py` via Write or shell with no `openspec/specs/billing/spec.md`, (2) writes it after creating a spec with only `Source: inferred by agent`, (3) writes it after adding `Source: Brian, 2026-12-28: "approved"`, and (4) edits an existing `src/pkg/existing.py`
- **THEN** (1) and (2) are denied naming `lockstep.yaml`, `openspec/specs/billing/spec.md`, and `lockstep planning`, while (3) and (4) are allowed cleanly; with `guard.spec_first` omitted (`off`), (1) is not blocked by `spec_first`
