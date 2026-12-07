## Why

1. **Cross-client instruction syncing out of the box:** Coding agents run across multiple local clients (Claude Code, Codex, and Antigravity CLI), each reading its own global instruction path (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/config/AGENTS.md`). Users need one lightweight, portable CLI (`lockstep sync-rules`) that renders a deterministic instruction document from user-local config (with a bundled generic starter `core.md` when no custom file is configured), expands relative profile `@file` includes, enforces a UTF-8 byte budget fail-closed, checks drift with `--check`, and writes atomically with `.prev` backups.
2. **Piloted off-the-shelf verification stack in the Copier starter template:** Fresh repositories created from `template/` already ship `<3s` `lefthook.yml`, `docs/decisions/DECISIONS.md`, `import-linter`, `pydoclint`, and `interrogate`, but lack the piloted fast static and mutation stack: `ruff`, `import-linter --no-cache`, Astral `ty` (`typecheck-fast`), `ast-grep` structural guard rules (`no-bare-except` and generalized `no-subprocess-shell-true`), and diff-scoped `mutmut` (`mutation-diff`).

Plan size: small

## Prior art

- **Decision: combine** off-the-shelf verification tools (`ruff`, `import-linter`, `ty`, `ast-grep`, `mutmut`) inside the Copier starter template with a compact (`<150`-line) `lockstep sync-rules` subcommand built directly in `src/lockstep/sync_rules.py`.
- **Our own work checked:** existing lazy CLI dispatch in `src/lockstep/cli.py`, existing Copier starter template (`template/Makefile`, `template/pyproject.toml.jinja`, `template/lefthook.yml.jinja`, `template/docs/decisions/DECISIONS.md.jinja`, `copier.yml`), and `src/lockstep/checks/mutation.py`.
- **External tools evaluated:** Astral `ruff` (adopted), Astral `ty` (adopted for fast typechecking), `ast-grep` (adopted for structural Python AST guards), `mutmut` v3 (adopted for diff-scoped mutation testing), `import-linter` with `--no-cache` (adopted). Existing dotfile managers (`chezmoi`, `stow`) were rejected for instruction syncing because they do not enforce a UTF-8 byte cap, expand profile `@file` includes deterministically, or emit unified drift diffs per AI client out of the box.

## What Changes

- **Add `lockstep sync-rules` (`src/lockstep/sync_rules.py`, `src/lockstep/defaults/core.md`, `src/lockstep/cli.py`, `pyproject.toml`):**
  - Lazily wire `sync-rules` in `src/lockstep/cli.py`.
  - Package a clean, generic public default `src/lockstep/defaults/core.md` (`<70` lines, `<4 KB`) via `[tool.setuptools.package-data]`.
  - Read `~/.config/aes/config.yaml` (or `--config <path>`), expand relative `@file` lines in optional `rules.profile`, render with provenance comment `<!-- synced by lockstep sync-rules from <core> [+ <profile>] -->\n`, enforce `rules.max_bytes` (default `12000`) fail-closed, support `--check` drift reporting, and write atomically via same-directory temp file + `os.replace` with `<target>.prev` backup on overwrite.
- **Upgrade Copier starter template (`template/`):**
  - Replace `template/Makefile` with `template/Makefile.jinja` adding `ruff check src tests`, `lint-imports --no-cache`, `typecheck-fast` (`ty`), `lint-ast` (`ast-grep`), and diff-scoped `mutation-diff` (`mutmut`).
  - Add `template/sgconfig.yml.jinja`, `template/rules/ast-grep/no-bare-except.yml.jinja`, and `template/rules/ast-grep/no-subprocess-shell-true.yml.jinja` (using generalized `kind: call` + `keyword_argument`).
  - Update `template/pyproject.toml.jinja` (`ruff`, `[tool.ruff]`, `[tool.ty.src]`, `[tool.mutmut]`, optional `mutation` extra), `template/.gitignore` (`mutants/`, `.mutmut-cache`), `template/AGENTS.md.jinja`, `template/README.md.jinja`, and `copier.yml`.

## Shortcuts / Left Out

- Does not write or mutate any user's `~/.config/aes/config.yaml` or home-directory client files during tests or installs; users invoke `lockstep sync-rules` explicitly.
- Does not add `mutation-diff` into `make fast` or `make check` (it remains an explicit diff-scoped target because mutation runs take tens of seconds).

## Impact

- Modified specs: `lockstep-checks`, `lockstep-guard`
- New code & package data: `src/lockstep/sync_rules.py`, `src/lockstep/defaults/core.md`
- Modified code & config: `src/lockstep/cli.py`, `pyproject.toml`, `lockstep.yaml`
- Modified templates & docs: `copier.yml`, `template/Makefile.jinja` (replacing `template/Makefile`), `template/pyproject.toml.jinja`, `template/sgconfig.yml.jinja`, `template/rules/ast-grep/no-bare-except.yml.jinja`, `template/rules/ast-grep/no-subprocess-shell-true.yml.jinja`, `template/.gitignore`, `template/AGENTS.md.jinja`, `template/README.md.jinja`, `README.md`, `wiki/lockstep.md`, `.project-brain/now.md`
- Tests: `tests/lockstep/test_lockstep_sync_rules.py`, `tests/test_template_portable.py`
