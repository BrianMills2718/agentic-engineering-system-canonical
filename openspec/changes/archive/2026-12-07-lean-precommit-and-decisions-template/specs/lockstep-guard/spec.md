## ADDED Requirements

### Requirement: Commit hooks stay fast without running lockstep-fast or make fast

A repository made from the template SHALL keep `pre-commit` fast (`<3s`) by never putting `lockstep-fast`, `make fast`, or `lockstep check project` in `pre-commit`: with `code2_workspace: false`, `pre-commit` SHALL run only `no-env-file` and `secrets-staged`; with `code2_workspace: true`, `lefthook.yml` SHALL inherit fast shared pre-commit checks from `code2-workspace` (`hooks/base.yml`) without defining a local `pre-commit` `lockstep-fast` job. The template SHALL keep `results-page` (`uv run lockstep check project > /dev/null`) in `post-commit` and `lockstep-fast` (`make fast`) in `pre-push`, and `AGENTS.md` SHALL state that `make fast` runs on push while `ship` runs `make fast` (doc-only) or `make check` at merge time.

Source: Brian, 2026-12-06: "i apprve your recommendation" (Policy `lean-commit-hooks-and-docs-fast-lane`: commit hooks must finish in `<3s`; never put `lockstep-fast` or `make fast` in `pre-commit`).

#### Scenario: Default and workspace copies omit lockstep-fast from pre-commit and keep pre-push

- **GIVEN** the template rendered with `--defaults` (`code2_workspace=false`) and separately with `code2_workspace=true`
- **WHEN** `lefthook.yml` and `AGENTS.md` are read
- **THEN** neither copy has `lockstep-fast`, `make fast`, or `lockstep check project` under `pre-commit`, the default copy keeps `no-env-file` and `secrets-staged` under `pre-commit`, both keep `results-page` under `post-commit` and `lockstep-fast` (`make fast`) under `pre-push`, and `AGENTS.md` does not claim `make fast` runs on commit

### Requirement: Fresh copies ship a portable living DECISIONS.md with a Ruled Out table

A repository made from the template SHALL ship `docs/decisions/DECISIONS.md` (inside the declared `docs/decisions/` document home, containing no machine-bound or owner-specific mentions, and excluded from `copier update` so existing repositories keep their own decision log) containing a compact living decisions summary and an explicit `## Ruled Out (Do Not Re-Propose Without New Evidence)` table. `wiki/index.md`, `docs/index.md`, and `AGENTS.md` SHALL link `docs/decisions/DECISIONS.md` concisely, and `lockstep.decisions.read` SHALL continue to read only numbered `[0-9]*.md` ADRs so `DECISIONS.md` never breaks ADR parsing.

Source: inferred by agent (living `docs/decisions/DECISIONS.md` with an explicit "Ruled Out" table prevents agents from re-proposing rejected architectures across sessions while staying inside the declared `docs/decisions/` home).

#### Scenario: Fresh copy ships portable DECISIONS.md with Ruled Out table

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `docs/decisions/DECISIONS.md`, `wiki/index.md`, `docs/index.md`, `AGENTS.md`, `copier.yml`, `lockstep.decisions.read`, `lockstep.checks.sources.check`, and `misplaced_documents` are inspected
- **THEN** `docs/decisions/DECISIONS.md` exists with zero owner or machine-bound mentions and includes `## Ruled Out (Do Not Re-Propose Without New Evidence)`, `wiki/index.md`, `docs/index.md`, and `AGENTS.md` each link it, `copier.yml` excludes it on `copier update`, `decisions.read` still returns only ADR 0001, `sources.check` reports no missing source, and `misplaced_documents` reports no misplaced document

## MODIFIED Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` except the opt-in `DEFAULT_OFF` checks `layout`, `seams`, and `mutation` set to `off` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` `pre-push` command in `lefthook.yml` (keeping `pre-commit` free of slow Lockstep checks and migrating `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push`), and `.lockstep/` in `.gitignore`. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-06: "i apprve your recommendation" (Policy `lean-commit-hooks-and-docs-fast-lane`: keep `pre-commit` `<3s`, move Lockstep checks to `pre-push`) and "i apprve all yoru recomemdnaitons" (1A, 3A, 4A, 5A, `Q72`: align `lockstep init` with the settled Lean AES v2 starter template including `planning.intent_check: warn`).

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, `lefthook.yml` places `lockstep` under `pre-push` with no `lockstep` command under `pre-commit`, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` except `DEFAULT_OFF` (`layout`, `seams`, `mutation`) set to `off`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`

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

## REMOVED Requirements

### Requirement: The commit check stages rewritten files that git tracks

**Reason**: Policy `lean-commit-hooks-and-docs-fast-lane` (Brian, 2026-12-06: `"i apprve your recommendation"`) requires commit hooks to finish in `<3s` and forbids putting `lockstep-fast` or `make fast` in `pre-commit`; the earlier docs-only bypass still ran `lockstep check project` and `make fast` on every non-doc commit.
**Migration**: `template/lefthook.yml.jinja` keeps only `<3s` secret/env checks in `pre-commit`, keeps `results-page` in `post-commit`, and keeps `lockstep-fast` (`make fast`) in `pre-push`; `ship` runs `make fast` on doc-only branches and `make check` on code/spec branches once at merge time.
