## MODIFIED Requirements

### Requirement: Init installs Lockstep in a repository without overwriting

`lockstep init` SHALL write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`, `file_index: true`, a `checks:` map setting every commit check to `block` except the opt-in `DEFAULT_OFF` checks `layout`, `seams`, and `mutation` set to `off` with a comment saying what each does, `maintainability.max_prod_lines`, `owner`, `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off` with a comment saying what each does, a `guard:` section setting `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` pre-commit command in `lefthook.yml`, and `.lockstep/` in `.gitignore`. It SHALL print one line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without removing other keys, and a second run SHALL change nothing.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (align `lockstep init` with the settled Lean AES v2 starter template: 1A, 3A, 4A, `Q72`).

#### Scenario: Fresh repository gets all four

- **GIVEN** an empty git repository
- **WHEN** `lockstep init` runs
- **THEN** `lockstep.yaml`, `wiki/index.md`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, and `lefthook.yml` exist and each names Lockstep, and `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, every check to `block` except `DEFAULT_OFF` (`layout`, `seams`, `mutation`) set to `off`, `planning:` sets `gate` and `one_page_plans` to `off`, `guard:` sets `mode: warn` and `derived_targets: block`, `document_homes:` lists the standard concern roots, and no hook command holds `PCW_MODE`

#### Scenario: A second run changes nothing

- **GIVEN** a repository `lockstep init` already ran in
- **WHEN** it runs again
- **THEN** every file is byte-identical and each is reported as skipped

#### Scenario: Existing settings keep their other keys

- **GIVEN** a `.claude/settings.json` with other keys and another PreToolUse hook
- **WHEN** `lockstep init` runs
- **THEN** those remain and the Lockstep hook is added once

### Requirement: A fresh copy generates and checks its wiki

A repository made with `copier copy` SHALL set `generated_wiki: true` and `file_index: true` in its `lockstep.yaml`, ship `wiki/index.md` as its single progressive-disclosure front door (excluded from `copier update` so existing repositories keep their own index), hold committed `generated/wiki/` pages written by its `lockstep check project`, and run `lockstep check project --check`, `python -m lockstep.wiki_reach` and `lockstep check docmeta` in its `make check`. Its `AGENTS.md` SHALL tell the agent to read `wiki/index.md` first (linking `generated/wiki/index.md` and `docs/index.md`), and its `docs/index.md` SHALL name both `wiki/index.md` and `generated/wiki/index.md`.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: single navigational front door at `wiki/index.md`).

#### Scenario: A fresh copy has the wiki and checks it

- **GIVEN** the template rendered with its defaults
- **WHEN** its files are read
- **THEN** its `lockstep.yaml` sets `generated_wiki: true`, `wiki/index.md` exists and links `generated/wiki/index.md`, its Makefile runs `python -m lockstep.wiki_reach` and `lockstep check docmeta`, and its `AGENTS.md` and `docs/index.md` name `wiki/index.md` and `generated/wiki/index.md`

### Requirement: A fresh copy starts each session with the wiki index

A repository made with `copier copy` SHALL have a `SessionStart` hook in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json` that runs `lockstep session-start --client <client>` when available and falls back to printing `wiki/index.md` when present else `generated/wiki/index.md` as the session's added context (`hookSpecificOutput.additionalContext` with `hookEventName` `SessionStart` for Claude Code and Codex; `injectSteps` for Antigravity), and prints nothing (`""` or `"{}"`) when neither file exists.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: SessionStart prefers `wiki/index.md`, falling back to `generated/wiki/index.md`).

#### Scenario: Both clients get the index at session start

- **GIVEN** the template rendered with its defaults
- **WHEN** the `SessionStart` hook command of `.claude/settings.json` and of `.codex/hooks.json` runs with `wiki/index.md` present, and again after `wiki/index.md` is removed with `generated/wiki/index.md` present
- **THEN** each prints JSON whose `hookSpecificOutput.additionalContext` holds the text of `wiki/index.md` first, and falls back to `generated/wiki/index.md` when `wiki/index.md` is absent

### Requirement: A fresh copy declares where each kind of document lives

A fresh copy of the template SHALL declare `document_homes:` in its `lockstep.yaml` covering the standard `wiki_methodology` concern roots (`wiki/`, `docs/index.md`, `docs/GOAL.md`, `docs/REVIEW_BRIEF.md`, `docs/UI_MODEL.md`, `docs/architecture/`, `docs/decisions/`, `docs/model/`, `docs/planning/`, `docs/reference/`, `docs/specs/`, `openspec/`, `generated/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`), ship a 1-page forward-intent `docs/GOAL.md` (with no `GOAL.sources.json` sidecar or mandatory `goal_provenance.py` instructions), ship `docs/planning/open-questions.json` (excluded on `copier update`), ship `research/raw/.gitkeep` and `research/README.md` explaining the human-promotion wall into `openspec/specs/`, and list the homes and synced-docstring workflow in its `AGENTS.md`, so that its own `make check` reports no misplaced document when it is created.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (3A + 4A: crisp 1-page GOAL.md, standard concern roots, and non-normative upstream research/ scaffold).

#### Scenario: A fresh copy has its homes and no misplaced document

- **GIVEN** a fresh copy of the template
- **WHEN** its layout is checked
- **THEN** `lockstep.yaml` declares the standard concern roots (`wiki/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`, `generated/`), `research/raw/.gitkeep`, `research/README.md`, and `docs/planning/open-questions.json` exist, `docs/GOAL.sources.json` does not exist, `docs/GOAL.md` is a 1-page forward-intent contract without `goal_provenance.py`, and no document is reported outside its home

### Requirement: Antigravity CLI hooks run lockstep guard, refresh, and session start

`lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`). Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec prose at edit time (requirement statements live in synced docstrings). `lockstep init` and the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook entry (running from the repository root via `cd ..` because Antigravity runs commands in `.agents/`) while preserving other named hooks, and the template SHALL include a flat `SessionStart` handler returning `injectSteps` via `lockstep session-start --client antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: Antigravity SessionStart prefers `wiki/index.md` with fallback to `generated/wiki/index.md`; 2B: synced docstrings); earlier Brian, 2026-12-04.

#### Scenario: Antigravity PreToolUse logs and enforces derived targets and requirement handovers

- **GIVEN** a layout-free repository with `generated_wiki: true` and an implementing source file
- **WHEN** `lockstep-hook --client antigravity` receives Antigravity `toolCall` JSON for editing `generated/wiki/core.md` and for editing the implementing source file
- **THEN** the `generated/wiki/core.md` edit returns `{"decision": "deny", "reason": ...}`, the source edit returns `{"decision": "allow"}` without injecting requirement prose, and both decisions are logged

#### Scenario: Antigravity PostToolUse refreshes generated wiki and prints valid JSON

- **GIVEN** a repository with `generated_wiki: true` and an edited source file
- **WHEN** `lockstep refresh --client antigravity` receives Antigravity `toolCall` JSON for `edit_file` and for a read-only `run_command`
- **THEN** stdout is valid JSON `{}` in both cases, `edit_file` refreshes `generated/wiki/` and implementing docstrings, and the read-only `run_command` skips refresh

#### Scenario: Lockstep init and the starter template install Antigravity hooks without overwriting others

- **GIVEN** a repository with an existing named hook in `.agents/hooks.json` and a rendered Copier template copy
- **WHEN** `lockstep init` runs twice on the repository and the template copy's `.agents/hooks.json` is read and its `SessionStart` handler runs with `wiki/index.md` present and then removed
- **THEN** `lockstep init` merges `"lockstep"` into `.agents/hooks.json` preserving the existing hook and is idempotent on the second run, and the template copy's `SessionStart` returns `injectSteps` containing `wiki/index.md` first and falls back to `generated/wiki/index.md`

### Requirement: SessionStart hook provides configurable orientation and stale-checkout warning

`lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short, deterministic orientation block formatted for the chosen client (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode: on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`, `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled, it SHALL include active `openspec/specs/` capability summaries, any configured `baseline_docs` paths, `wiki/index.md` when present (falling back to `generated/wiki/index.md` when `wiki/index.md` is absent), and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving existing hooks.

Source: Brian, 2026-12-06: "i apprve all yoru recomemdnaitons" (1A: SessionStart prefers `wiki/index.md` with fallback to `generated/wiki/index.md`); earlier Brian, 2026-12-05.

#### Scenario: SessionStart emits active specs, baseline docs, wiki index, and stale-checkout warning per client

- **GIVEN** a git repository behind `origin/main` by 2 commits, with `openspec/specs/core/spec.md`, `generated/wiki/index.md`, and `session_start: {baseline_docs: [docs/index.md]}` in `lockstep.yaml`
- **WHEN** `lockstep session-start --client claude` and `--client antigravity` run, and then again with `session_start: {mode: off}`
- **THEN** Claude receives `hookSpecificOutput.additionalContext` and Antigravity receives `injectSteps` containing the `core` capability, `docs/index.md`, the wiki index, and a 2-commit stale-checkout warning; with `mode: off`, Claude prints empty output and Antigravity prints `{}`

#### Scenario: SessionStart prefers wiki/index.md over generated/wiki/index.md when both exist

- **GIVEN** a repository with both `wiki/index.md` and `generated/wiki/index.md`
- **WHEN** `lockstep session-start --client claude` runs, and again after `wiki/index.md` is removed
- **THEN** the first run includes `wiki/index.md` (and not `generated/wiki/index.md` verbatim), and the second run falls back to `generated/wiki/index.md`

#### Scenario: Lockstep init installs SessionStart hooks across Claude, Codex, and Antigravity

- **GIVEN** a repository with existing hooks in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`
- **WHEN** `lockstep init` runs twice
- **THEN** all three files gain a `SessionStart` hook running `lockstep session-start --client <client>` without removing existing hooks, and the second run makes no changes
