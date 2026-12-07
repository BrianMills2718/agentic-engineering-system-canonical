## MODIFIED Requirements

### Requirement: Derived projection targets are read-only at edit time

In a repository with `lockstep.yaml` (with or without a `layout:` section), when an agent edit or shell write targets a tracked/non-ignored file under `generated/`, modifies lines inside a `<!-- lockstep facts: <id> -->` ... `<!-- /lockstep facts: <id> -->` block of a file declared as a `target:` in `projections:`, or modifies lines inside an existing `Requirement text (generated):` docstring block of a `.py` file (while keeping that symbol in the file), the edit hook SHALL refuse (naming the owning source file or `openspec/specs/` and `uv run lockstep refresh` or `uv run lockstep check project`), unless the guard is explicitly turned off (`guard.mode: off`, `guard.derived_targets: off`, or `PCW_MODE=off`). Editing lines outside every `<!-- lockstep facts: ... -->` block in a mixed Markdown file, editing the owning source file itself, or creating/editing normal `.py` code and authored docstring text outside `Requirement text (generated):` blocks in a layout-free `lockstep.yaml` repository SHALL NOT be refused by the edit hook.

Source: Brian, 2026-12-07 ("yeah do it", extending derived-target protection to `Requirement text (generated):` docstring blocks); earlier Brian, 2026-12-02.

#### Scenario: Editing inside a projected fact block is refused naming the source

- **GIVEN** `lockstep.yaml` declaring a projection from `src/mod.py` to `docs/page.md` with id `mod-status` and `PCW_MODE=block`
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

### Requirement: Installed files name no machine and read their settings from lockstep.yaml

Files `lockstep init` writes SHALL contain no absolute path and no `/home/`; the hook commands SHALL install Lockstep from a pinned git address (`@<commit-sha-or-tag>`) with `uvx` by default (resolving the installed package's PEP 610 `direct_url.json` git commit ID when installed from the canonical git repository, else a pinned canonical commit or release tag, with `--source` overriding). `--owner` SHALL set `owner:` in `lockstep.yaml`, else the owner of the git `origin` remote, else a placeholder. `--human-pattern` SHALL set `sources.human_pattern`, else the checks' own default. The checks SHALL read their modes, `owner` and `sources.human_pattern` from `lockstep.yaml`, so a file copied from one repository works in another.

Source: Brian, 2026-12-07 ("yeah do it", pinning `lockstep init` default source to an immutable revision); earlier Brian, 2026-11-11.

#### Scenario: No written file holds an absolute path

- **GIVEN** a fresh repository
- **WHEN** `lockstep init` runs
- **THEN** no file it wrote contains `/home/`, `~/` or a path starting with `/`, and its generated `uvx --from` source pins an `@<ref>` revision

#### Scenario: Owner lands in lockstep.yaml

- **GIVEN** a fresh repository
- **WHEN** `lockstep init --owner Acme` runs
- **THEN** `lockstep.yaml` says `owner: Acme`

#### Scenario: A lockstep.yaml copied to another repository is read there

- **GIVEN** a `lockstep.yaml` from `init` with one check set to `warn`
- **WHEN** it is copied into another repository
- **THEN** that repository's checks read the same modes and owner

### Requirement: Each edit-guard feature is independently configurable as block, warn, or off

`guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and invalid values failing closed as `block` and reported by `side_file_problems`). Retired guard keys (`context_handover`, `reads`) set to `off` SHALL be tolerated without error for backward compatibility, while setting a retired guard key to `warn`, `block`, or another active value SHALL be reported by `side_file_problems` naming its retirement. A set `PCW_MODE` environment variable (`block`, `warn`, or `off`) MUST override `lockstep.yaml` `guard:` settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn` (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*` settings.

Source: Brian, 2026-12-07 ("yeah do it", adding retired guard-key compatibility while keeping active retired keys explicit); earlier Brian, 2026-12-06.

#### Scenario: Context handover can be switched off while derived target protection blocks

- **WHEN** `guard:` sets `derived_targets: block` (with or without retired `context_handover: off`) and an agent edits an implementing source file or a `generated/` file
- **THEN** editing the implementing source file injects no requirement text while editing `generated/` is refused

#### Scenario: Derived targets can be set to warn or off independently

- **WHEN** `guard.derived_targets` is set to `warn` or `off`
- **THEN** editing a `generated/` file warns and allows under `warn`, and is allowed silently under `off`

#### Scenario: Unplanned files and symbols can be switched off mid-turn independently of layout

- **WHEN** a repository has `layout:` and `fixed:` configured and sets `guard.unplanned_files: off` and `guard.symbols: off`
- **THEN** creating an unplanned governed file or adding a public function mid-turn is allowed by the edit hook, while explicit `guard.unplanned_files: warn` still refuses `fixed:` globs and `PCW_MODE=block` overrides a committed `guard.symbols: off`

#### Scenario: Unknown guard sub-key or mode fails closed and is reported

- **WHEN** `guard:` contains an unknown key, an active retired key (`context_handover: block|warn`, `reads: block|warn`), or an invalid mode value for a guard sub-key (while retired keys set to `off` are accepted silently)
- **THEN** `side_file_problems` accepts retired keys set to `off`, reports active retired keys, unknown keys, or invalid values, and the hook treats an invalid sub-key mode as `block`

### Requirement: A copy hands an editing agent the requirement text

A repository made from the template SHALL include `.claude/settings.json` and `.codex/hooks.json` whose PreToolUse hooks resolve `.venv/bin/lockstep-hook` locally, then the git common dir's `../.venv/bin/lockstep-hook` (so git worktrees reuse the main checkout's locked virtualenv without failing open silently), and otherwise fall back to `uv run --quiet lockstep-hook` (the copy's own locked Lockstep) on file edits and shell commands, without `PCW_MODE=block`, and SHALL git-ignore `docs/links.json`. Its first decision record SHALL carry a `- Governs:` line naming a file the copy has.

Source: Brian, 2026-12-07 ("yeah do it", adding git-common-dir `.venv` fallback for worktrees); earlier Brian, 2026-11-23.

#### Scenario: A rendered copy has both hook files

- **GIVEN** the template rendered with its defaults
- **WHEN** its `.claude/settings.json` and `.codex/hooks.json` are read
- **THEN** each resolves `.venv`, git-common-dir `.venv`, and falls back to `uv run --quiet lockstep-hook` on edits, neither sets `PCW_MODE=block`, and `.gitignore` lists `docs/links.json`

#### Scenario: A rendered copy's decision governs a real file

- **GIVEN** the template rendered with its defaults
- **WHEN** its decision records are read
- **THEN** decision 0001's `Governs:` target is `docs/architecture/model.c4`, a file in the copy
