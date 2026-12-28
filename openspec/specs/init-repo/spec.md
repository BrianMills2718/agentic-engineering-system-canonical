# init-repo Specification

## Purpose

Sets up Lockstep (`lockstep.yaml`, git hooks, and editor hooks) in an existing repository without overwriting your files.

## Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `profile: lean`, `generated_wiki: true`, `file_index: true`, `session_start: {specs: false}`, `checks: {docs: off}` — so `project`, `arch`, and `layout` run at `block` while `docs` and stricter checks stay opt-in until ready — `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a native cross-platform `.githooks/pre-push` script invoking `lockstep pre-push` and `lockstep check project --check` without requiring `lefthook` or POSIX-only shell loops (keeping `pre-commit` free of slow Lockstep checks and never overwriting an existing custom `.githooks/pre-push`), `.githooks/* text eol=lf` in `.gitattributes` (preserving any existing `.gitattributes` rules so Windows checkouts never rewrite hooks to CRLF), and `.lockstep/` in `.gitignore`. When `.githooks/pre-push` is already tracked in git with mode `100644`, `lockstep init` SHALL fix the git index mode to `100755` via `git update-index --chmod=+x .githooks/pre-push`; when untracked, it SHALL print an explicit `+x` (`100755`) git-index staging hint for Windows users. When inside a git repository whose `core.hooksPath` is unset and its git hooks directory has no custom non-sample hooks, `lockstep init` SHALL set `git config --local core.hooksPath .githooks` automatically so `.githooks/pre-push` is active immediately and print a concise worktree `core.hooksPath` note; when `core.hooksPath` is already set to another folder or custom `.git/hooks/` files exist, `lockstep init` SHALL leave them untouched and print an explicit note warning how to reconcile them. `lockstep init` SHALL NOT create `wiki/index.md` by default (keeping `wiki/` strictly optional for research/knowledge-synthesis repositories; software repositories use `docs/INDEX.md` created by `lockstep check project`). It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-28: `/goal` Track 1(b) ("Update `lockstep init` so Windows repos automatically get `.githooks/* text eol=lf` in `.gitattributes` (preserving existing rules), a `+x` (`100755`) git-index fix/hint, and a worktree `core.hooksPath` note"); Brian, 2026-12-27: "i approve step 1 then lets discuss step 2" (replace required `lefthook` with native `.githooks/pre-push` and automatic `core.hooksPath .githooks`); earlier Brian, 2026-12-23, 2026-12-21, 2026-12-07, and 2026-12-06.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `.githooks/pre-push` exist and each names Lockstep (without requiring `lefthook.yml`), `wiki/index.md` is not created by default, stdout guides running `lockstep check project` to write `docs/INDEX.md` (without mentioning retired `docs/generated/wiki/index.md`), git `core.hooksPath` is configured to `.githooks` when safe, `.githooks/pre-push` runs `lockstep pre-push` and `lockstep check project --check` with no `pre-commit` Lockstep check, `lockstep.yaml` sets `profile: lean`, `generated_wiki: true`, `file_index: true`, `session_start: {specs: false}`, `checks: {docs: off}` (`project`, `arch`, and `layout` default to `block`; `planning.intent_check` defaults to `off`), `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder or custom `.git/hooks/` scripts exist, `init` leaves them intact and prints a note warning about it

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook, or an existing custom `.githooks/pre-push`
- **WHEN** `lockstep init` runs
- **THEN** existing keys and custom `.githooks/pre-push` remain untouched, Lockstep hooks are added once, and a custom `.githooks/pre-push` lacking Lockstep prints a clear guidance note

#### Scenario: Init writes a cross-platform pre-push hook without POSIX shell loops

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `.githooks/pre-push` invokes `lockstep pre-push` and `lockstep check project --check` with no `for c in`, `>/dev/null`, `[ -z`, or `lefthook` dependency, sets `core.hooksPath .githooks`, and `lockstep pre-push --repo` runs cleanly on Windows and Linux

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

`lockstep init` (`src/lockstep/guard_domain/init_repo.py`) SHALL write an active `maintainability.max_prod_lines` setting into a newly created `lockstep.yaml` (defaulting to `3000` for an empty repository, or existing production Python lines plus 5% headroom rounded up to the nearest `500` when `lockstep init` runs on a repository that already has production Python code), while `template/lockstep.yaml.jinja` keeps `maintainability.max_prod_lines` opt-in so fresh template copies are not capped prematurely at `3000` lines.

Source: Brian, 2026-12-26: "yeah, and make sure you have docuemtned our deicsions which i assuemd would be the first part" (remove default `3000`-line cap from `template/lockstep.yaml.jinja` while keeping `lockstep init` adaptive budget); earlier Brian, 2026-12-05.

#### Scenario: Lockstep init writes a default max_prod_lines budget

- **GIVEN** a repository without `lockstep.yaml`
- **WHEN** `lockstep init` runs
- **THEN** the newly created `lockstep.yaml` includes an active `maintainability.max_prod_lines` integer (at least `3000`, and above any existing production Python line count)

### Requirement: Fresh template AGENTS.md seeds Core Model and auto-synced OpenSpec index

`template/AGENTS.md.jinja` SHALL include a compact `## Core Model` section (10–25 lines covering core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start -->` ... `<!-- lockstep:specs:end -->` markers for the auto-synced OpenSpec capability index) directly above a `## UI Object Model` section, containing zero owner-specific references when `code2_workspace` is `false` and keeping the rendered `AGENTS.md` within the `12,000`-byte root instruction budget (`lockstep check instructions`), and `template/Makefile.jinja` SHALL run `lockstep pre-push` (which executes `core-model` automatically whenever enabled in `lockstep.yaml`).

Source: Brian, 2026-12-26: "yeah, and make sure you have docuemtned our deicsions which i assuemd would be the first part" (unify template checks behind cross-platform `lockstep pre-push`); earlier Brian, 2026-12-07.

#### Scenario: Fresh copy AGENTS.md includes Core Model above UI Object Model and lockstep specs markers

- **GIVEN** the Copier starter template rendered with its defaults
- **WHEN** `AGENTS.md` and `Makefile` are read and `lockstep check instructions` and `lockstep check project --check` run on the copy
- **THEN** `AGENTS.md` contains `## Core Model` directly above `## UI Object Model`, contains `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` enclosing the starter `core` spec entry, has no machine-bound owner mentions, stays under 12,000 bytes, passes `lockstep check instructions`, and `Makefile` runs `lockstep pre-push`
