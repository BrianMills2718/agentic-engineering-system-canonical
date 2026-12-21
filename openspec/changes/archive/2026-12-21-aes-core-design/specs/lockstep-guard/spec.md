# Delta for lockstep-guard

## MODIFIED Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` — including `layout: block` so its `document_homes:` and `research/` wall are enforced immediately — except the opt-in checks `seams` and `mutation` set to `off` and `core-model` set to `warn` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` `pre-push` command in `lefthook.yml` (keeping `pre-commit` free of slow Lockstep checks and migrating `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push`), and `.lockstep/` in `.gitignore`. `lockstep init` SHALL NOT create `wiki/index.md` by default (keeping `wiki/` strictly optional for research/knowledge-synthesis repositories; software repositories use `generated/INDEX.md` created by `lockstep check project`). When git's `core.hooksPath` is configured to a folder that overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (software repos use `generated/INDEX.md` front door; `wiki/` is optional for research repos only); earlier Brian, 2026-12-07 and 2026-12-06.

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, `wiki/index.md` is not created by default, stdout guides running `lockstep check project` to write `generated/INDEX.md`, `lefthook.yml` places `lockstep` under `pre-push` with no `lockstep` command under `pre-commit`, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` (including `layout`) except `seams` and `mutation` set to `off` and `core-model` set to `warn`, `planning:` sets `gate` and `one_page_plans` to `off` and `intent_check` to `warn`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`; if `core.hooksPath` is set to another folder, `init` prints a note warning about it

### Requirement: A copy hands an editing agent the requirement text

A repository made from the template SHALL include `.claude/settings.json` and `.codex/hooks.json` whose PreToolUse hooks resolve `.venv/bin/lockstep-hook` locally, then the git common dir's `../.venv/bin/lockstep-hook` (so git worktrees reuse the main checkout's locked virtualenv without failing open silently), and otherwise fall back to `uv run --quiet lockstep-hook` (the copy's own locked Lockstep) on file edits and shell commands, without `PCW_MODE=block`, and SHALL git-ignore `docs/links.json`. Its living `docs/decisions/DECISIONS.md` SHALL carry a `Governs:` line naming a file the copy has (`docs/architecture/model.c4`).

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (standardize fresh template on `docs/decisions/DECISIONS.md` with real `Governs:` parsing); earlier Brian, 2026-12-07 and 2026-11-23.

#### Scenario: A rendered copy's decision governs a real file

- **GIVEN** the template rendered with its defaults
- **WHEN** its decisions are read via `lockstep.decisions.read`
- **THEN** the starter decision in `docs/decisions/DECISIONS.md` governs `docs/architecture/model.c4`, a file in the copy, and no duplicate `0001-*.md` ADR file is shipped

### Requirement: A fresh copy ships its planned file layout

A repository made with `copier copy` SHALL include a lean `lockstep.yaml` setting `generated_wiki: true`, `file_index: true`, and `document_homes:`, without requiring `layout:` rows, `governed:`, or `fixed:` by default (`layout:` and `planning:` are opt-in). Its greenfield starter package SHALL follow the 1-behavior = 1-spec = 1-code-file = 1-test-file pattern with shared typed data contracts in `src/<package>/contracts.py`: `openspec/specs/core/spec.md` ↔ `src/<package>/core.py` (holding a concise docstring, `Implements: core/reports-its-version`, and a `Status:` line projected upward into `generated/INDEX.md`, with no cog block) ↔ `tests/test_core.py`, plus `src/<package>/cli.py` and `docs/architecture/model.c4` allowing `cli -> core`, `cli -> contracts`, and `core -> contracts`. Its edit hook SHALL refuse direct edits to `generated/` (including `generated/INDEX.md` and `generated/wiki/`) while allowing new or edited `.py` files without blocking mid-turn, its `PostToolUse` hook SHALL run `lockstep refresh`, and its `make check` SHALL enforce OpenSpec `trace`, `sources`, `project --check`, LikeC4 `arch` (`lint-imports` and `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, and `zensical build --strict`.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (greenfield 1-behavior-per-file + shared typed `contracts.py` + `Status:` starter); earlier Brian, 2026-12-02.

#### Scenario: A fresh copy refuses an unplanned source file

- **GIVEN** the template rendered with its defaults
- **WHEN** its `lockstep.yaml` and starter package are read and the edit hook is asked about writing `generated/INDEX.md`, `generated/wiki/core.md`, and `src/demo/extra.py`
- **THEN** `lockstep.yaml` sets `generated_wiki: true` and `file_index: true` with no `layout:` section, `src/demo/contracts.py` defines the shared typed contract, starter files carry no cog block, `src/demo/core.py` carries `Implements: core/reports-its-version` and a `Status:` line, the edit hook denies direct writes to `generated/INDEX.md` and `generated/wiki/core.md`, and allows writing `src/demo/extra.py` without blocking

### Requirement: A fresh copy generates and checks its wiki

A repository made with `copier copy` SHALL set `generated_wiki: true` and `file_index: true` in its `lockstep.yaml`, use `generated/INDEX.md` as its single auto-generated routing front door (NOT shipping a default `wiki/index.md`, leaving `wiki/` strictly optional for research/knowledge-synthesis repositories), hold committed `generated/INDEX.md`, `generated/wiki/` pages, and `generated/files.md` written by its `lockstep check project`, and run `lockstep check project --check`, `python -m lockstep.wiki_reach` and `lockstep check docmeta` in its `make check`. Its `AGENTS.md`, `README.md`, and `docs/index.md` SHALL point to `generated/INDEX.md` as the primary front door (alongside `generated/files.md` and `generated/wiki/index.md`).

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (replace default `wiki/index.md` in software repos with auto-generated `generated/INDEX.md`; keep `wiki/` optional for research repos); earlier Brian, 2026-12-06.

#### Scenario: A fresh copy has the wiki and checks it

- **GIVEN** the template rendered with its defaults
- **WHEN** its files are read
- **THEN** its `lockstep.yaml` sets `generated_wiki: true`, `wiki/index.md` is not created by default, its Makefile runs `python -m lockstep.wiki_reach` and `lockstep check docmeta`, and its `AGENTS.md`, `README.md`, and `docs/index.md` point to `generated/INDEX.md` and `generated/files.md`

### Requirement: A fresh copy starts each session with the wiki index

A repository made with `copier copy` SHALL have a `SessionStart` hook in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json` that runs `lockstep session-start --client <client>` when available and falls back to printing `generated/INDEX.md` first, else `wiki/index.md`, else `generated/wiki/index.md` as the session's added context (`hookSpecificOutput.additionalContext` with `hookEventName` `SessionStart` for Claude Code and Codex; `injectSteps` for Antigravity), and prints nothing (`""` or `"{}"`) when none exists.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (`SessionStart` prefers `generated/INDEX.md`, then `wiki/index.md`, then `generated/wiki/index.md`); earlier Brian, 2026-12-06.

#### Scenario: Both clients get the index at session start

- **GIVEN** the template rendered with its defaults
- **WHEN** the `SessionStart` hook command of `.claude/settings.json` and of `.codex/hooks.json` runs with `generated/INDEX.md` present, and again after `generated/INDEX.md` is removed with `generated/wiki/index.md` present
- **THEN** each prints JSON whose `hookSpecificOutput.additionalContext` holds the text of `generated/INDEX.md` first, and falls back to `generated/wiki/index.md` when `generated/INDEX.md` is absent

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec prose at edit time (requirement statements live in synced docstrings). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` via `lockstep session-start --client antigravity` (falling back to `generated/INDEX.md`, then `wiki/index.md`, then `generated/wiki/index.md`).

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (Antigravity SessionStart prefers `generated/INDEX.md`); earlier Brian, 2026-12-06 and 2026-12-04.

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs with `generated/INDEX.md` present and then removed (leaving `generated/wiki/index.md`)
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `generated/INDEX.md` first and falls back to `generated/wiki/index.md`

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning

`lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short, deterministic orientation block formatted for the chosen client (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode: on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`, `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled, it SHALL include active `openspec/specs/` capability summaries, any configured `baseline_docs` paths, `generated/INDEX.md` when present (falling back to `wiki/index.md`, then `generated/wiki/index.md`), and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving existing hooks.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (`SessionStart` prefers `generated/INDEX.md` before `wiki/index.md` and `generated/wiki/index.md`); earlier Brian, 2026-12-06 and 2026-12-05.

#### Scenario: SessionStart prefers wiki/index.md over generated/wiki/index.md when both exist

- **GIVEN** a repository with `generated/INDEX.md`, `wiki/index.md`, and `generated/wiki/index.md`
- **WHEN** `lockstep session-start --client claude` runs with all three present, again after `generated/INDEX.md` is removed, and again after `wiki/index.md` is removed
- **THEN** the first run includes `generated/INDEX.md`, the second run falls back to `wiki/index.md`, and the third run falls back to `generated/wiki/index.md`

### Requirement: Fresh copies ship a portable living DECISIONS.md with a Ruled Out table

A repository made from the template SHALL ship `docs/decisions/DECISIONS.md` as its single living decisions file (inside the declared `docs/decisions/` document home, containing no machine-bound or owner-specific mentions, no duplicate numbered `0001-*.md` starter ADR, and excluded from `copier update` so existing repositories keep their own decision log) containing accepted decisions (each carrying a `Source:` attribution and `Governs:` where applicable) and an explicit `## Ruled Out (Do Not Re-Propose Without New Evidence)` table. `docs/index.md`, `AGENTS.md`, and `generated/INDEX.md` SHALL link `docs/decisions/DECISIONS.md` concisely, and `lockstep.decisions.read` and `lockstep.checks.sources.check` SHALL parse `DECISIONS.md` entries directly alongside legacy numbered `[0-9]*.md` ADRs.

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (standardize fresh copies on single `docs/decisions/DECISIONS.md` with real `decisions.read` and `sources` parsing); earlier inferred by agent.

#### Scenario: Fresh copy ships portable DECISIONS.md with Ruled Out table

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `docs/decisions/DECISIONS.md`, `docs/index.md`, `AGENTS.md`, `copier.yml`, `lockstep.decisions.read`, `lockstep.checks.sources.check`, and `misplaced_documents` are inspected
- **THEN** `docs/decisions/DECISIONS.md` exists with zero owner or machine-bound mentions and includes `## Ruled Out (Do Not Re-Propose Without New Evidence)`, no `docs/decisions/0001-*.md` starter file is shipped, `docs/index.md` and `AGENTS.md` each link `DECISIONS.md`, `copier.yml` excludes it on `copier update`, `decisions.read` returns the starter entry from `DECISIONS.md` governing `docs/architecture/model.c4`, `sources.check` reports no missing source, and `misplaced_documents` reports no misplaced document
