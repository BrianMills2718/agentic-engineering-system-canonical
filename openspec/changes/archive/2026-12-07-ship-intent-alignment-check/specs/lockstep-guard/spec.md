## MODIFIED Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` except the opt-in `DEFAULT_OFF` checks `layout`, `seams`, and `mutation` set to `off` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` pre-commit command in `lefthook.yml`, and `.lockstep/` in `.gitignore`. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (5A: default `planning.intent_check: warn` on fresh initialized repositories while keeping legacy repos `off`).

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` except `DEFAULT_OFF` (`layout`, `seams`, `mutation`) set to `off`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once
