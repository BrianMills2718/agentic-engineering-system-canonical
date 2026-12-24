# init-repo Specification

## Purpose

Sets up Lockstep (`lockstep.yaml`, git hooks, and editor hooks) in an existing repository without overwriting your files.

## Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` — including `layout: block` so its `document_homes:` and `research/` wall are enforced immediately — except the opt-in checks `seams`, `mutation`, and `docs` set to `off` and `core-model` set to `warn` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a cross-platform `lockstep` `pre-push` command in `lefthook.yml` invoking `lockstep pre-push` and `lockstep check project --check` without POSIX-only shell loops (keeping `pre-commit` free of slow Lockstep checks and migrating `init`'s own exact earlier generated `pre-commit` and bash-loop `pre-push` `lockstep` commands), and `.lockstep/` in `.gitignore`. `lockstep init` SHALL NOT create `wiki/index.md` by default (keeping `wiki/` strictly optional for research/knowledge-synthesis repositories; software repositories use `docs/INDEX.md` created by `lockstep check project`). When git's `core.hooksPath` is configured to a folder that overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-23: "Yes proceed" (replace POSIX-only `for c in` bash loop in `init_repo.py` with cross-platform `lockstep pre-push` subcommand); earlier Brian, 2026-12-23 ("ok do that"), 2026-12-21, 2026-12-07, and 2026-12-06.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, `wiki/index.md` is not created by default, stdout guides running `lockstep check project` to write `docs/INDEX.md`, `lefthook.yml` places `lockstep` under `pre-push` with no `lockstep` command under `pre-commit`, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` (including `layout`) except `seams`, `mutation`, and `docs` set to `off` and `core-model` set to `warn`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder, `init` prints a note warning about it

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

#### Scenario: Init writes a cross-platform pre-push hook without POSIX shell loops

- **GIVEN** an empty git repository and a repository holding `lockstep init`'s earlier bash `for c in` `pre-push` command
- **WHEN** `lockstep init` runs
- **THEN** `lefthook.yml` invokes `lockstep pre-push` and `lockstep check project --check` with no `for c in`, `>/dev/null`, or `[ -z` bash syntax, upgrades the earlier bash loop in place, and `lockstep pre-push --repo` runs cleanly on Windows and Linux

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

### Requirement: Init upgrades its own old hook command only where lockstep.yaml sets the guard

When a settings or hooks file holds the edit-guard command an earlier `lockstep init` wrote (exactly `PCW_MODE=block uvx --from <source> lockstep-hook`, with its client prefix or suffix), `lockstep init` SHALL rewrite that command to the current one when the repository's `lockstep.yaml` has a `guard:` section that sets `mode`, and SHALL otherwise leave it unchanged and print a line saying to add `guard: {mode: block}` to `lockstep.yaml` and run `lockstep init` again. Any other Lockstep hook command SHALL be left unchanged.

Source: inferred by agent: dropping the hardcode without this would leave installed repositories with `PCW_MODE=block`, which wins over `guard.mode`, while rewriting it in a repository whose `lockstep.yaml` has no `guard:` would silently turn its refusals into warnings; the same exact-match rule `lockstep init` already uses for its lefthook command. Requiring `mode`, not the bare key, is inferred by agent (audit 2026-11-27, R2): an empty `guard:` line reads as no mode, so the hook falls back to `warn`, and rewriting the command there turned refusing into warning.

#### Scenario: An old hook command is upgraded where guard is set

- **GIVEN** `.claude/settings.json` holding the old `PCW_MODE=block` command and `lockstep.yaml` with `guard: {mode: block}`
- **WHEN** `lockstep init` runs
- **THEN** the command no longer holds `PCW_MODE`, the file is reported as written, and a second run reports it skipped

#### Scenario: An old hook command stays where guard is not set

- **GIVEN** `.claude/settings.json` holding the old `PCW_MODE=block` command and `lockstep.yaml` with no `guard:` section, or a `guard:` line with nothing under it
- **WHEN** `lockstep init` runs
- **THEN** the command is unchanged and the output says to add `guard: {mode: block}`

#### Scenario: A custom hook command is left alone

- **GIVEN** `.claude/settings.json` holding a `lockstep-hook` command init did not write and `lockstep.yaml` with `guard:`
- **WHEN** `lockstep init` runs
- **THEN** the command is unchanged

### Requirement: Fresh and initialized repositories start with a default max_prod_lines budget

`template/lockstep.yaml.jinja` and `lockstep init` (`src/lockstep/init_repo.py`) SHALL write an active `maintainability.max_prod_lines` setting into a newly created `lockstep.yaml` (defaulting to `3000` for an empty repository, or existing production Python lines plus 5% headroom rounded up to the nearest `500` when `lockstep init` runs on a repository that already has production Python code).

Source: Brian, 2026-12-05: "but on 2 shouldnt that be part of aes canonical?" and "do all hihg condience work then we will discuss the rest".

#### Scenario: Lockstep init writes a default max_prod_lines budget

- **GIVEN** a repository without `lockstep.yaml`
- **WHEN** `lockstep init` runs
- **THEN** the newly created `lockstep.yaml` includes an active `maintainability.max_prod_lines` integer (at least `3000`, and above any existing production Python line count)

### Requirement: Fresh template AGENTS.md seeds Core Model and auto-synced OpenSpec index

`template/AGENTS.md.jinja` SHALL include a compact `## Core Model` section (10–25 lines covering core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start -->` ... `<!-- lockstep:specs:end -->` markers for the auto-synced OpenSpec capability index) directly above a `## UI Object Model` section, containing zero owner-specific references when `code2_workspace` is `false` and keeping the rendered `AGENTS.md` within the `12,000`-byte root instruction budget (`lockstep check instructions`), and `template/Makefile.jinja` SHALL run `lockstep check core-model --base origin/main` in its `check` target.

Source: Brian, 2026-12-07: "ok i guess i am very concenre dhtat i had to clairfy this across multipel chat turns ... i want a gnerlaized solution to the root failure mode that works for all isntances in all repos/proejcts" (Option A approved 2026-12-07, `code2-workspace/docs/analysis/repo-orientation-and-core-model-enforcement-20261207.md`, Phase 3).

#### Scenario: Fresh copy AGENTS.md includes Core Model above UI Object Model and lockstep specs markers

- **GIVEN** the Copier starter template rendered with its defaults
- **WHEN** `AGENTS.md` and `Makefile` are read and `lockstep check instructions` and `lockstep check project --check` run on the copy
- **THEN** `AGENTS.md` contains `## Core Model` directly above `## UI Object Model`, contains `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` enclosing the starter `core` spec entry, has no machine-bound owner mentions, stays under 12,000 bytes, passes `lockstep check instructions`, and `Makefile` runs `lockstep check core-model --base origin/main`
