## ADDED Requirements

### Requirement: Fresh template AGENTS.md seeds Core Model and auto-synced OpenSpec index

`template/AGENTS.md.jinja` SHALL include a compact `## Core Model` section (10–25 lines covering core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start -->` ... `<!-- lockstep:specs:end -->` markers for the auto-synced OpenSpec capability index) directly above a `## UI Object Model` section, containing zero owner-specific references when `code2_workspace` is `false` and keeping the rendered `AGENTS.md` within the `12,000`-byte root instruction budget (`lockstep check instructions`), and `template/Makefile.jinja` SHALL run `lockstep check core-model --base origin/main` in its `check` target.

Source: Brian, 2026-12-07: "ok i guess i am very concenre dhtat i had to clairfy this across multipel chat turns ... i want a gnerlaized solution to the root failure mode that works for all isntances in all repos/proejcts" (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Fresh copy AGENTS.md includes Core Model above UI Object Model and lockstep specs markers

- **GIVEN** the Copier starter template rendered with its defaults
- **WHEN** `AGENTS.md` and `Makefile` are read and `lockstep check instructions` and `lockstep check project --check` run on the copy
- **THEN** `AGENTS.md` contains `## Core Model` directly above `## UI Object Model`, contains `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` enclosing the starter `core` spec entry, has no machine-bound owner mentions, stays under 12,000 bytes, passes `lockstep check instructions`, and `Makefile` runs `lockstep check core-model --base origin/main`

## MODIFIED Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` — including `layout: block` so its `document_homes:` and `research/` wall are enforced immediately — except the opt-in checks `seams` and `mutation` set to `off` and `core-model` set to `warn` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` `pre-push` command in `lefthook.yml` (keeping `pre-commit` free of slow Lockstep checks and migrating `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push`), and `.lockstep/` in `.gitignore`. When git's `core.hooksPath` is configured to a folder that overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-07 (Option A Phase 3: default `core-model` check to `warn` so existing repositories adopt when changed without breaking); earlier Brian, 2026-12-06 and cold-start review 2026-12-07.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, `lefthook.yml` places `lockstep` under `pre-push` with no `lockstep` command under `pre-commit`, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` (including `layout`) except `seams` and `mutation` set to `off` and `core-model` set to `warn`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder, `init` prints a note warning about it

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once

#### Scenario: Init migrates its own old pre-commit lockstep command to pre-push

- **GIVEN** a repository whose `lefthook.yml` holds `lockstep init`'s exact earlier generated `lockstep` command under `pre-commit` (with or without `project --check`) alongside another `pre-commit` command `lint`
- **WHEN** `lockstep init` runs twice
- **THEN** the first run removes the generated `lockstep` entry from `pre-commit`, keeps `lint` under `pre-commit`, writes `lockstep` (including `project --check`) under `pre-push`, and the second run changes nothing
