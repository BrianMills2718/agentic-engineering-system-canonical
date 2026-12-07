## ADDED Requirements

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
