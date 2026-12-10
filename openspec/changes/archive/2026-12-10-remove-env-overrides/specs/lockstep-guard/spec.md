## MODIFIED Requirements

### Requirement: Shell commands are judged by the paths they write

The edit hook SHALL find the files a shell command writes the way code2check's guard does: redirect and tee
targets read as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination of a
copy (`cp`, `install`, `rsync`), and the paths named by code in the command (a `python -c`, a heredoc script)
only when that code calls something that writes; a `cd` in the command SHALL be followed. In block mode it
SHALL refuse a command that writes a file under a governed folder that the plan does not declare, and it
SHALL NOT refuse a command that only reads a planned file.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md, slice 3: "Port code2check's shell-target parsing. Done when lifelike replays the four cases from lockstep#111"); edit-time prose handover retired (`2B`, 2026-12-06).

#### Scenario: A heredoc creating an unplanned file is refused

- **GIVEN** a governed root whose plan does not declare `newfile.py` and `guard: {mode: block}` in `lockstep.yaml`
- **WHEN** a shell command is `cat > <governed>/newfile.py <<'EOF' ... EOF`
- **THEN** the hook denies it

#### Scenario: An echo redirect creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `echo 'x = 1' > <governed>/newfile.py`
- **THEN** the hook denies it

#### Scenario: A python one-liner creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `python -c "open('<governed>/newfile.py','w').write('x')"`
- **THEN** the hook denies it

#### Scenario: Copying a planned file out is allowed

- **GIVEN** the same project, with a planned file `<governed>/rule.py`
- **WHEN** a shell command is `cp <governed>/rule.py /tmp/x`
- **THEN** the hook allows it cleanly without injecting plan text at edit time

### Requirement: A refusal lists the files the plan allows

When the edit hook refuses (or warns about) a write to a file the plan does not name, its message SHALL also list the files the plan does allow, read from `lockstep.yaml` `layout:` rows: those in the refused file's folder first, at most 15, then "and N more".

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json; legacy `.aes/target.yaml` retired 2026-12-05 (Policy `anti-sprawl-repo-budgets`).

#### Scenario: A refusal lists the files the plan allows

- **GIVEN** a plan that names `src/greeter/__init__.py` and `guard: {mode: block}` in `lockstep.yaml`
- **WHEN** an agent writes `src/greeter/extra.py`, by an edit or by a shell command
- **THEN** the refusal message lists `src/greeter/__init__.py` under "The plan does allow these files" and no more than 15 paths, with "and N more" for the rest

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write targets a tracked/non-ignored file under `generated/`, modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, or modifies lines inside an existing `Requirement text (generated):` docstring block of a `.py` file (while keeping that symbol in the file), the edit hook SHALL refuse (naming the owning source file or `openspec/specs/` and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off` or `guard.derived_targets: off`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` code and authored docstring text outside `Requirement text (generated):` blocks in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-07 ("yeah do it", extending derived-target protection to `Requirement text (generated):` docstring blocks); earlier Brian, 2026-12-02. Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `guard: {mode: block}`
- **WHEN** an agent edits lines inside `<!-- lockstep facts: mod-status -->` in `docs/page.md`
- **THEN** the hook denies the edit naming `src/mod.py` and `lockstep refresh`

#### Scenario: Editing prose outside a projected fact block is allowed

- **GIVEN** the same `docs/page.md` with prose above `<!-- lockstep facts: mod-status -->`
- **WHEN** an agent edits only the prose outside the fact block
- **THEN** the hook does not refuse the edit

#### Scenario: Editing a generated wiki file directly is refused

- **GIVEN** a repository with `lockstep.yaml` (with or without `layout:`) and `generated/wiki/core.md`
- **WHEN** an agent writes or edits `generated/wiki/core.md` (and separately creates or edits a normal `.py` file when `layout:` is absent)
- **THEN** the hook denies the edit to `generated/wiki/core.md` naming `openspec/specs/` and `lockstep check project`, and allows the normal `.py` edit without blocking

#### Scenario: Editing inside a generated requirement docstring block is refused while normal code edits are allowed

- **GIVEN** a repository with `lockstep.yaml` and a `.py` file holding a `Requirement text (generated):` docstring block
- **WHEN** an agent edits lines inside the `Requirement text (generated):` block, and separately edits authored code or docstring lines outside that block
- **THEN** editing inside `Requirement text (generated):` is denied naming `openspec/specs/` and `lockstep check project`, while editing code or authored docstring text outside the block is allowed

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

## ADDED Requirements

### Requirement: Only lockstep.yaml sets whether an unplanned file is refused or warned about

The edit hook SHALL refuse a write to a file under a governed folder that no `layout:` row names when the
guard mode is `block`, or when it is `warn` and the file matches a `fixed:` glob. In other `warn` cases it
SHALL allow the write with warning context and log `would_block`. In `off` it SHALL skip edit and shell
guard checks, including fixed-file checks. The guard mode SHALL come only from
`guard.mode` in `lockstep.yaml`, then `warn`; no environment variable (including the retired `PCW_MODE`) SHALL change it. Each accepts `block`, `warn` or `off`; bare YAML `true`
means block and `false` means off. The hook SHALL use block on invalid input. The side-file check SHALL name an invalid `guard.mode`. In a fresh template copy (where `layout:` is opt-in and absent by default), the edit hook SHALL refuse direct writes to `generated/` and allow normal `.py` files without blocking mid-turn.

Source: Brian, 2026-12-10 ("i want all fo thee done"): renamed from "An unplanned file is refused where the plan marks it fixed and warned about elsewhere" when the `PCW_MODE` override was removed. Earlier source: Brian, 2026-11-07, decision D7; narrow layout-free template default approved by Brian, 2026-12-02 (`/grill-me` and `/goal`). Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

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
- **WHEN** an agent writes `generated/wiki/core.md` and separately writes `src/demo/extra.py`
- **THEN** the edit hook refuses `generated/wiki/core.md` and allows `src/demo/extra.py` without blocking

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
- **WHEN** an agent writes an unplanned governed file, and `python -m lockstep.unplanned_files` runs
- **THEN** the edit hook refuses the write and the check names `guard.mode` and the value `strict`

#### Scenario: Off skips a fixed-file edit and shell write

- **GIVEN** a governed file covered by a fixed glob and no layout row for it
- **WHEN** the agent tries an edit and a shell write with `guard.mode: off`
- **THEN** the guard returns no decision, context or log for either call

## REMOVED Requirements

### Requirement: An unplanned file is refused where the plan marks it fixed and warned about elsewhere

**Reason**: It let the `PCW_MODE` environment variable override `guard.mode`, and its scenarios required that override.

**Migration**: Replaced by "Only lockstep.yaml sets whether an unplanned file is refused or warned about"; set `guard: {mode: block}` in `lockstep.yaml` instead of `PCW_MODE=block`.
