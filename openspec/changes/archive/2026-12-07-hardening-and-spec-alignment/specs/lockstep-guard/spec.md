## MODIFIED Requirements

### Requirement: The edit hook names the home of a misplaced document

When `lockstep.yaml` declares `document_homes:` and an agent writes a Markdown file (via Edit/Write tools or shell redirection/commands, in both layout-free and `layout:` repositories) that sits under no home (the same rule as the layout check, for a file no layout row names and git does not ignore), the edit hook SHALL let the write through with a warning that names each home and what belongs there, and log `would_block`, unless the guard mode is `block`, where it SHALL refuse the write.

Source: Brian, 2026-11-27 19:05; shell parity in `layout:` repositories fixed after cold-start review, 2026-12-07.

#### Scenario: Writing a note outside every home is warned about

- **GIVEN** `document_homes:` declaring `research/`, and guard mode `warn` (and `block`)
- **WHEN** an agent writes `notes.md` via Write or via a shell command in a layout repository
- **THEN** the write goes through with a warning naming `research/` and what belongs there under `warn` and is refused under `block`; writing `research/notes.md` gives no such warning

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` — including `layout: block` so its `document_homes:` and `research/` wall are enforced immediately — except the opt-in checks `seams` and `mutation` set to `off` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` pre-commit command in `lefthook.yml`, and `.lockstep/` in `.gitignore`. When git's `core.hooksPath` is configured to a folder that overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons"); activating `checks.layout: block` and `core.hooksPath` warning (`Q27`) added after cold-start review, 2026-12-07.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` (including `layout`) except `seams` and `mutation` set to `off`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder, `init` prints a note warning about it

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once
