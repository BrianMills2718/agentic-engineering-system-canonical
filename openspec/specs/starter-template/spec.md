# starter-template Specification

## Purpose

Copier starter template that creates a new Python repository pre-wired with 1-behavior layout, `docs/`, and Lockstep checks.

## Requirements

### Requirement: A repository made with the defaults works for anyone

A repository made with `copier copy --defaults` SHALL have a `lefthook.yml` with no `remotes:` block, whose cross-platform pre-commit jobs refuse a staged `.env` file without POSIX-only `grep`/`[ -z` syntax and run `gitleaks` on the staged changes, and whose `docs/architecture/arc42.md` §5 includes `<!-- lockstep arch-diagram -->` markers pre-populated from `model.c4`; an `AGENTS.md`, `pyproject.toml` and `lefthook.yml` that name no home-folder path (`~/`), SSH alias, person or e-mail address of the template's owner, other than the public URL Lockstep installs from; no `authors` line when `author` is empty; no local git `user.name` or `user.email` unless `git_user_name` and `git_user_email` were answered; and `.copier-answers.yml` with `code2_workspace: false`. Its `make check` SHALL exit 0.

Source: Brian, 2026-12-23: "Yes proceed" (make template `lefthook.yml` cross-platform and include `<!-- lockstep arch-diagram -->` in `template/docs/architecture/arc42.md.jinja`); earlier Brian, 2026-11-20 and 2026-12-18.

#### Scenario: Default copy has no machine-bound parts

- **GIVEN** the template rendered with `--defaults`, a project name and a description
- **WHEN** its files are read
- **THEN** `lefthook.yml` has no `remotes:` and has the jobs `no-env-file` and `secrets-staged`, `AGENTS.md`, `pyproject.toml` and `lefthook.yml` contain no `~/`, `github-personal`, `Brian` (outside the Lockstep URL) or e-mail address, the local git config has no `user.name`, the answers file has `code2_workspace: false`, and `make check` exits 0

#### Scenario: Default copy uses cross-platform hooks and embeds the arch-diagram markers

- **GIVEN** the template rendered with `--defaults`, a project name, and a description
- **WHEN** `lefthook.yml`, `docs/architecture/arc42.md`, `lockstep.yaml`, and `.agents/hooks.json` are read
- **THEN** `lefthook.yml` contains no POSIX-only `grep -E` or `> /dev/null`, `docs/architecture/arc42.md` holds `<!-- lockstep arch-diagram -->` enclosing a Mermaid `flowchart TD` for `model.c4`, and `lockstep.yaml` and `.agents/hooks.json` omit retired `docs/index.md` / `wiki/index.md` / `generated/INDEX.md` references

### Requirement: A workspace repository keeps the shared hooks

With `code2_workspace: true`, the template SHALL write today's `lefthook.yml` (the `code2-workspace` remote with `hooks/base.yml`) an `AGENTS.md` that links the workspace rules, and set the local git identity to Brian's GitHub name and no-reply address unless other values are answered.

Source: inferred by agent: Brian's own repositories keep the shared hooks and rules they use today (code2-workspace AGENTS.md, "Checks").

#### Scenario: Workspace copy keeps the remote

- **GIVEN** the template rendered with `code2_workspace=true`
- **WHEN** `lefthook.yml` and `AGENTS.md` are read
- **THEN** `lefthook.yml` names the `code2-workspace` remote and `hooks/base.yml`, `AGENTS.md` links `~/code2/AGENTS.md`, and a commit succeeds on a machine with no global git identity

### Requirement: Make a repository from this repository

This repository SHALL hold the template, so `copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>` makes a repository: `copier.yml` at the root with `_subdirectory: template`, and the README naming that command.

Source: Brian, 2026-11-21: "i thoguht as canoncial was one repo that contained all this stuff?", then "yes" to moving code2-template into this repository (session 5651a525).

#### Scenario: The template is served from here

- **GIVEN** this repository
- **WHEN** `copier.yml` and `README.md` are read
- **THEN** `copier.yml` sets `_subdirectory: template` and names `gh:BrianMills2718/agentic-engineering-system-canonical`, and the README gives the `copier copy` command with that address

### Requirement: A copy runs its commit checks after a move and in every worktree

A repository made from the template SHALL hold tracked, executable `.githooks/pre-commit` and `.githooks/pre-push`
scripts that each run `lefthook run` for their hook and name no machine path, and the copier tasks SHALL set the local
`core.hooksPath` to the relative path `.githooks`, so a commit in a moved copy or in any worktree runs the
`lefthook.yml` jobs.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; inferred by agent from the
2026-11-21 milestone run, where a moved copy committed with no hooks because `core.hooksPath` held an absolute path.

#### Scenario: A moved copy and a worktree still run the hooks

- **GIVEN** a rendered copy with `core.hooksPath` set as the copier task sets it and a `lefthook.yml` job that prints a marker
- **WHEN** the copy's folder is moved and a commit is made there, and a commit is made in a new worktree of it
- **THEN** both commits print the marker, and the hook scripts contain no home-folder path

### Requirement: A copy hands an editing agent the requirement text

A repository made from the template SHALL include `.claude/settings.json` and `.codex/hooks.json` whose PreToolUse hooks resolve `.venv/bin/lockstep-hook` locally, then the git common dir's `../.venv/bin/lockstep-hook` (so git worktrees reuse the main checkout's locked virtualenv without failing open silently), and otherwise fall back to `uv run --quiet lockstep-hook` (the copy's own locked Lockstep) on file edits and shell commands, without `PCW_MODE=block`, and SHALL git-ignore `docs/links.json`. Its living `docs/decisions/DECISIONS.md` SHALL carry a `Governs:` line naming a file the copy has (`docs/architecture/model.c4`).

Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding" (standardize fresh template on `docs/decisions/DECISIONS.md` with real `Governs:` parsing); earlier Brian, 2026-12-07 and 2026-11-23.

#### Scenario: A rendered copy has both hook files

- **GIVEN** the template rendered with its defaults
- **WHEN** its `.claude/settings.json` and `.codex/hooks.json` are read
- **THEN** each resolves `.venv`, git-common-dir `.venv`, and falls back to `uv run --quiet lockstep-hook` on edits, neither sets `PCW_MODE=block`, and `.gitignore` lists `docs/links.json`

#### Scenario: A rendered copy's decision governs a real file

- **GIVEN** the template rendered with its defaults
- **WHEN** its decisions are read via `lockstep.decisions.read`
- **THEN** the starter decision in `docs/decisions/DECISIONS.md` governs `docs/architecture/model.c4`, a file in the copy, and no duplicate `0001-*.md` ADR file is shipped

### Requirement: A fresh copy ships its planned file layout

A repository made with `copier copy` SHALL include a lean `lockstep.yaml` setting `generated_wiki: true`, `file_index: true`, `checks.docs: block`, and `document_homes:`, without requiring `layout:` rows, `governed:`, or `fixed:` by default (`layout:` and `planning:` are opt-in). Its greenfield starter package SHALL follow the 1-behavior = 1-spec = 1-code-file = 1-test-file pattern with shared typed data contracts in `src/<package>/contracts.py`: `openspec/specs/core/spec.md` ↔ `src/<package>/core.py` (holding a concise docstring, `Implements: core/reports-its-version`, and a `Status:` line projected upward into `docs/INDEX.md`, with no cog block) ↔ `tests/test_core.py`, plus `src/<package>/cli.py` and `docs/architecture/model.c4` allowing `cli -> core`, `cli -> contracts`, and `core -> contracts`. Its edit hook SHALL refuse direct edits to `docs/INDEX.md` and `docs/generated/` (including `docs/generated/wiki/`) while allowing new or edited `.py` files without blocking mid-turn, its `PostToolUse` hook SHALL run `lockstep refresh`, and its `make check` SHALL enforce OpenSpec `trace`, `sources`, `project --check`, `docs`, LikeC4 `arch` (`lint-imports` and `arch check`), `test-first`, `changed`, `suppressions`, `maintainability`, `wiki_reach`, `docmeta`, and `zensical build --strict`.

Source: Brian, 2026-12-23: "ok do that" (new template copies enable `checks.docs: block` and use `docs/INDEX.md` + `docs/generated/`); earlier Brian, 2026-12-21 and 2026-12-02.

#### Scenario: A fresh copy refuses an unplanned source file

- **GIVEN** the template rendered with its defaults
- **WHEN** its `lockstep.yaml` and starter package are read and the edit hook is asked about writing `docs/INDEX.md`, `docs/generated/wiki/core.md`, and `src/demo/extra.py`
- **THEN** `lockstep.yaml` sets `generated_wiki: true`, `file_index: true`, and `checks.docs: block` with no `layout:` section, `src/demo/contracts.py` defines the shared typed contract, starter files carry no cog block, `src/demo/core.py` carries `Implements: core/reports-its-version` and a `Status:` line, the edit hook denies direct writes to `docs/INDEX.md` and `docs/generated/wiki/core.md`, and allows writing `src/demo/extra.py` without blocking

#### Scenario: A default copy with no remote passes make check

- **GIVEN** a copy made with its defaults and tasks, with one commit and no remote
- **WHEN** `make check` runs
- **THEN** it exits 0 and its output shows the checks allowing the tree

### Requirement: Updating an older copy adds no layout plan

`copier update` of a copy made before the template shipped `lockstep.yaml` SHALL NOT add `lockstep.yaml` and SHALL
leave the copy's starter source files under `src/<package>/` unchanged, while adding or updating the template's other
files.

Source: inferred by agent (cold review finding 1 of https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md: a plan added to an older copy's existing files would refuse them; `_skip_if_exists` protects only a file that already exists; and the 2026-11-23 advisor finding that an update of a copy made from template `2e8791447` replaced `core.py`'s `Implements:` line with a cog block naming a missing row, failing `lockstep check trace`)

#### Scenario: An update of an older copy keeps it without a plan

- **GIVEN** a committed copy made from template version `2e8791447`, which had no `lockstep.yaml`
- **WHEN** it is updated to the current template
- **THEN** it has no `lockstep.yaml`, its starter source files are unchanged, `lockstep check trace` exits 0 in it,
  and its `AGENTS.md` names `lockstep check project`

### Requirement: A fresh copy generates and checks its wiki

A repository made with `copier copy` SHALL set `profile: lean`, `generated_wiki: true`, `file_index: true`, `session_start: {specs: false}`, and `checks.docs: block` in its `lockstep.yaml`, pin `agentic-engineering-system` to an immutable `rev` (tag or commit SHA, never floating `branch = "main"`), use `docs/INDEX.md` as its single auto-generated routing front door (NOT shipping a default `wiki/index.md`, colliding lowercase `docs/index.md`, or redundant per-capability `docs/generated/wiki/*.md` pages, leaving `wiki/` strictly optional for research/knowledge-synthesis repositories and placing workflow notes in `docs/GUIDE.md`), hold committed `docs/INDEX.md` and `docs/generated/files.md` written by its `lockstep check project`, and run `lockstep check project --check`, `lockstep check docs`, `python -m lockstep.checks_domain.project_wiki` and `lockstep check docmeta` in its `make check`. Its `AGENTS.md`, `README.md`, and `docs/GUIDE.md` SHALL point to `docs/INDEX.md` as the primary front door alongside `docs/generated/files.md`.

Source: Brian, 2026-12-23: "ok do that" (move generated docs to `docs/INDEX.md` + `docs/generated/`, rename `docs/index.md` to `docs/GUIDE.md` to prevent Windows/macOS case collisions, and enforce `checks.docs: block` in template); earlier Brian, 2026-12-21 and 2026-12-06.

#### Scenario: A fresh copy has the wiki and checks it

- **GIVEN** the template rendered with its defaults
- **WHEN** its files are read
- **THEN** its `lockstep.yaml` sets `generated_wiki: true` and `checks.docs: block`, neither `wiki/index.md` nor lowercase `docs/index.md` is created by default, its Makefile runs `lockstep check docs`, `python -m lockstep.checks_domain.project_wiki` and `lockstep check docmeta`, and its `AGENTS.md`, `README.md`, and `docs/GUIDE.md` point to `docs/INDEX.md` and `docs/generated/files.md`

### Requirement: A fresh copy starts each session with the wiki index

A repository made with `copier copy` SHALL have a `SessionStart` hook in `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json` that runs `lockstep session-start --client <client>` when available and falls back to printing `docs/INDEX.md` first, else `generated/INDEX.md`, else `wiki/index.md`, else `docs/generated/wiki/index.md`, else `generated/wiki/index.md` as the session's added context (`hookSpecificOutput.additionalContext` with `hookEventName` `SessionStart` for Claude Code and Codex; `injectSteps` for Antigravity), and prints nothing (`""` or `"{}"`) when none exists.

Source: Brian, 2026-12-23: "ok do that" (`SessionStart` prefers `docs/INDEX.md` before legacy fallbacks); earlier Brian, 2026-12-21 and 2026-12-06.

#### Scenario: Both clients get the index at session start

- **GIVEN** the template rendered with its defaults
- **WHEN** the `SessionStart` hook command of `.claude/settings.json` and of `.codex/hooks.json` runs with `docs/INDEX.md` present, and again after `docs/INDEX.md` is removed with `docs/generated/wiki/index.md` present
- **THEN** each prints JSON whose `hookSpecificOutput.additionalContext` holds the text of `docs/INDEX.md` first, and falls back to `docs/generated/wiki/index.md` when `docs/INDEX.md` is absent

### Requirement: A fresh copy declares where each kind of document lives

A fresh copy of the template SHALL declare `document_homes:` in its `lockstep.yaml` covering the standard `wiki_methodology` concern roots (`docs/INDEX.md`, `docs/generated/`, `docs/GUIDE.md`, `docs/GOAL.md`, `docs/REVIEW_BRIEF.md`, `docs/UI_MODEL.md`, `docs/architecture/`, `docs/decisions/`, `docs/model/`, `docs/planning/`, `docs/reference/`, `docs/specs/`, `openspec/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`), ship a 1-page forward-intent `docs/GOAL.md` (with no `GOAL.sources.json` sidecar or mandatory `goal_provenance.py` instructions), ship `docs/planning/open-questions.json` (excluded on `copier update`), ship `research/raw/.gitkeep` and `research/README.md` explaining the human-promotion wall into `openspec/specs/`, and list the homes and synced-docstring workflow in its `AGENTS.md`, so that its own `make check` reports no misplaced document and passes `lockstep check docs` when it is created.

Source: Brian, 2026-12-23: "ok do that" (fresh software template declares `docs/INDEX.md` and `docs/generated/` homes and passes `lockstep check docs`); earlier Brian, 2026-12-06.

#### Scenario: A fresh copy has its homes and no misplaced document

- **GIVEN** a fresh copy of the template
- **WHEN** its layout and docs checks run
- **THEN** `lockstep.yaml` declares the standard concern roots (`docs/INDEX.md`, `docs/generated/`, `research/`, `proposals/`, `experiments/`, `evidence/`, `evals/`, `human-facing/`, `deployment/`, `operations/`, `datasets/`), `research/raw/.gitkeep`, `research/README.md`, and `docs/planning/open-questions.json` exist, `docs/GOAL.sources.json` does not exist, `docs/GOAL.md` is a 1-page forward-intent contract without `goal_provenance.py`, and neither `misplaced_documents` nor `lockstep check docs` reports a problem

### Requirement: Commit hooks stay fast without running lockstep-fast or make fast

A repository made from the template SHALL keep `pre-commit` fast (`<3s`) by never putting `lockstep-fast`, `make fast`, or `lockstep check project` in `pre-commit`: with `code2_workspace: false`, `pre-commit` SHALL run only `no-env-file` and `secrets-staged`; with `code2_workspace: true`, `lefthook.yml` SHALL inherit fast shared pre-commit checks from `code2-workspace` (`hooks/base.yml`) without defining a local `pre-commit` `lockstep-fast` job. The template SHALL keep `results-page` (`uv run lockstep check project > /dev/null`) in `post-commit` and `lockstep-fast` (`make fast`) in `pre-push`, and `AGENTS.md` SHALL state that `make fast` runs on push while `ship` runs `make fast` (doc-only) or `make check` at merge time.

Source: Brian, 2026-12-06: "i apprve your recommendation" (Policy `lean-commit-hooks-and-docs-fast-lane`: commit hooks must finish in `<3s`; never put `lockstep-fast` or `make fast` in `pre-commit`).

#### Scenario: Default and workspace copies omit lockstep-fast from pre-commit and keep pre-push

- **GIVEN** the template rendered with `--defaults` (`code2_workspace=false`) and separately with `code2_workspace=true`
- **WHEN** `lefthook.yml` and `AGENTS.md` are read
- **THEN** neither copy has `lockstep-fast`, `make fast`, or `lockstep check project` under `pre-commit`, the default copy keeps `no-env-file` and `secrets-staged` under `pre-commit`, both keep `results-page` under `post-commit` and `lockstep-fast` (`make fast`) under `pre-push`, and `AGENTS.md` does not claim `make fast` runs on commit

### Requirement: Fresh copies ship a portable living DECISIONS.md with a Ruled Out table

A repository made from the template SHALL ship `docs/decisions/DECISIONS.md` as its single living decisions file (inside the declared `docs/decisions/` document home, containing no machine-bound or owner-specific mentions, no duplicate numbered `0001-*.md` starter ADR, and excluded from `copier update` so existing repositories keep their own decision log) containing accepted decisions (each carrying a `Source:` attribution and `Governs:` where applicable) and an explicit `## Ruled Out (Do Not Re-Propose Without New Evidence)` table. `docs/GUIDE.md`, `AGENTS.md`, and `docs/INDEX.md` SHALL link `docs/decisions/DECISIONS.md` concisely, and `lockstep.decisions.read` and `lockstep.checks.sources.check` SHALL parse `DECISIONS.md` entries directly alongside legacy numbered `[0-9]*.md` ADRs.

Source: Brian, 2026-12-23: "ok do that" (rename `docs/index.md` to `docs/GUIDE.md` and `generated/INDEX.md` to `docs/INDEX.md`); earlier Brian, 2026-12-21.

#### Scenario: Fresh copy ships portable DECISIONS.md with Ruled Out table

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `docs/decisions/DECISIONS.md`, `docs/GUIDE.md`, `AGENTS.md`, `copier.yml`, `lockstep.decisions.read`, `lockstep.checks.sources.check`, and `misplaced_documents` are inspected
- **THEN** `docs/decisions/DECISIONS.md` exists with zero owner or machine-bound mentions and includes `## Ruled Out (Do Not Re-Propose Without New Evidence)`, no `docs/decisions/0001-*.md` starter file is shipped, `docs/GUIDE.md` and `AGENTS.md` each link `DECISIONS.md`, `copier.yml` excludes it on `copier update`, `decisions.read` returns the starter entry from `DECISIONS.md` governing `docs/architecture/model.c4`, `sources.check` reports no missing source, and `misplaced_documents` reports no misplaced document

### Requirement: Fresh copies ship the piloted off-the-shelf verification stack

A repository made from the Copier starter template (`template/`) SHALL ship the portable off-the-shelf verification stack alongside its `<3s` `lefthook.yml`, `docs/decisions/DECISIONS.md`, and `lockstep.yaml`: `ruff` (`ruff>=0.11` in dev dependencies and `[tool.ruff]` in `pyproject.toml`), `import-linter` invoked with `--no-cache`, Astral `ty` (`[tool.ty.src]` and `typecheck-fast` Makefile target failing closed with an install hint when neither `ty` nor `uvx` is available), `ast-grep` (`sgconfig.yml`, `rules/ast-grep/no-bare-except.yml`, `rules/ast-grep/no-subprocess-shell-true.yml` using the generalized AST `kind: call` + `keyword_argument` matcher, and `lint-ast` Makefile target failing closed with an install hint when neither `ast-grep` nor `uvx` is available), and diff-scoped `mutmut` (`[tool.mutmut]` plus optional `mutation` extra in `pyproject.toml`, `mutation-diff` Makefile target, and `mutants/` + `.mutmut-cache` in `.gitignore`), with zero owner-specific or machine-bound strings when rendered with defaults.

Source: inferred by agent (consolidates the piloted off-the-shelf verification stack — ruff, import-linter --no-cache, ty, ast-grep, and diff-scoped mutmut — into the portable Copier starter template).

#### Scenario: Fresh copy includes ty, ast-grep rules, ruff, import-linter no-cache, and diff-scoped mutmut

- **GIVEN** a fresh repository rendered from `template/` with default copier answers
- **WHEN** `Makefile`, `pyproject.toml`, `sgconfig.yml`, `rules/ast-grep/`, `.gitignore`, `lefthook.yml`, and `docs/decisions/DECISIONS.md` are inspected
- **THEN** `Makefile` wires `ruff check`, `lint-imports --no-cache`, `typecheck-fast`, `lint-ast`, and diff-scoped `mutation-diff`, `pyproject.toml` configures `ruff`, `[tool.ty.src]`, and `[tool.mutmut]`, `sgconfig.yml` points to `rules/ast-grep`, both `ast-grep` rules exist with generalized `kind: call` + `keyword_argument` matching for `shell=True`, `.gitignore` ignores `mutants/` and `.mutmut-cache`, `<3s` `lefthook.yml` and `DECISIONS.md` remain intact, and zero owner-specific or machine-bound strings appear

#### Scenario: Rendered ast-grep rules flag bare except and generalized shell-true calls

- **GIVEN** a fresh repository rendered from `template/` with `ast-grep` available
- **WHEN** `ast-grep scan` runs on the clean starter package and then on a module containing bare `except:` and an aliased `run("echo hi", shell=True)` call
- **THEN** the clean starter passes with exit 0 and the violating module fails non-zero reporting both `no-bare-except` and `no-subprocess-shell-true`

#### Scenario: Typecheck-fast and lint-ast fail closed with install hints when tools are absent

- **GIVEN** a fresh repository rendered from `template/` invoked with a `PATH` lacking `ty`, `ast-grep`, and `uvx`
- **WHEN** `make typecheck-fast` and `make lint-ast` run
- **THEN** both fail closed with non-zero exit status and print clear install instructions naming `uv tool install ty` and `uv tool install ast-grep-cli`

### Requirement: A fresh copy rewrites its results page after each commit

A fresh copy of the template SHALL run `lockstep check project` from a tracked `post-commit` hook (`.githooks/post-commit`, a lefthook `post-commit` job), so that its git-ignored `docs/generated/wiki/results.md` gives pass or fail for the new commit when the commit holds the files `make check` tested.

Source: Brian, 2026-12-23: "ok do that" (move git-ignored results page to `docs/generated/wiki/results.md`); earlier Brian, 2026-11-27.

#### Scenario: A commit in a fresh copy rewrites the results page

- **GIVEN** a fresh copy of the template
- **WHEN** its hooks and `.gitignore` are read
- **THEN** `.githooks/post-commit` is executable and runs lefthook's `post-commit` jobs, `lefthook.yml` has a `post-commit` job that runs `lockstep check project`, and `.gitignore` ignores `docs/generated/wiki/results.md`
