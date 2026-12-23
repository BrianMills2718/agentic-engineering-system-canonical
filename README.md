# Agentic Engineering System (AES), canonical

AES helps autonomous coding agents deliver software that stays true to its intent.
Every behavior has one specification, one code file, and one test file; Lockstep keeps them, the package boundary diagram, and `docs/INDEX.md` in sync automatically ([DECISIONS.md](docs/decisions/DECISIONS.md), [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md)).

**Normative Specs (`openspec/specs/`) ↔ Code Docstrings (`Implements:` + 1-to-1 `Status:`) ↔ Generated Routing Index (`docs/INDEX.md`)**

Start at the auto-generated [routing index (docs/INDEX.md)](docs/INDEX.md):

- [Goal & thesis (docs/GOAL.md)](docs/GOAL.md): what this system is for, its core loop, and its falsifiable thesis.
- [Architecture & visual diagram (docs/architecture/arc42.md)](docs/architecture/arc42.md#5-building-block-view): constraints, boundaries, Lockstep mechanisms, visual component diagram (auto-projected from editable [model.c4](docs/architecture/model.c4)), and honest risks.
- [Decisions & ruled-out options (docs/decisions/DECISIONS.md)](docs/decisions/DECISIONS.md): single uniform log of settled choices and approaches already ruled out.
- [Review brief (docs/REVIEW_BRIEF.md)](docs/REVIEW_BRIEF.md) & [current state (.project-brain/now.md)](.project-brain/now.md): current-state briefing, verified runs, and active open questions.
- [Complete file catalog (docs/generated/files.md)](docs/generated/files.md) & [per-capability pages (docs/generated/wiki/index.md)](docs/generated/wiki/index.md): auto-generated navigation rebuilt from specs and code.

An earlier 2026 prototype engine was retired to git tag `v0.1.0`; Lockstep in `src/lockstep/` (plus optional add-ons in `src/aes_addons/`) is the current tool.

## Install and test

- Python 3.11 or newer is required ([pyproject.toml](pyproject.toml)).
- Install with uv: `uv venv .venv && uv pip install -e ".[dev,mutation]"` (all extras: Lockstep fails a test that skips without an explicit reason).
- Run all checks natively on Windows or Linux: `uv run --all-extras python -m lockstep.plumbing.verify` (or `make check`). Runs 15 fast checks (doc-facts freshness, `instructions`, `trace`, `arch`, `sources`, `docmeta`, `docs`, `test-first`, `changed`, `suppressions`, `core-model`, `layout`, `prior-art`, `maintainability`, `seams`), `mypy`, and `pytest` without slow tests (optional `mutation` testing is the 16th check and runs via `lockstep check mutation`).
- Full slow end-to-end suite: `uv run --all-extras python -m lockstep.plumbing.verify --step full` (or `make check-full`).

## Make a repository

This repository holds the starter template ([copier.yml](copier.yml) and [template/](template/)). Make a new repository with:

```
uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>
```

It needs `git`, [uv](https://docs.astral.sh/uv/) (Python package runner), [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`openspec`, spec CLI),
[lefthook](https://github.com/evilmartians/lefthook) (git hooks), [gitleaks](https://github.com/gitleaks/gitleaks) (secret scanner), and
[Node.js](https://nodejs.org/) (`npx`, used by LikeC4); `ship` also needs a logged-in GitHub CLI (`gh`). The template also wires `ruff` (linter), `import-linter --no-cache` (architecture import checker), Astral `ty` (fast type checker, `make typecheck-fast`), `ast-grep` (code-pattern rules, `make lint-ast`), and diff-scoped `mutmut` (mutation testing, `make mutation-diff`).

A fresh copy ships:
- A lean `lockstep.yaml` with `generated_wiki: true`, `file_index: true`, `checks.docs: block`, `checks.maintainability: block`, `planning.intent_check: warn`, and standard `document_homes:` (with `layout:`/`governed:` opt-in).
- A greenfield 1-behavior-per-file starter (`openspec/specs/core/spec.md` ↔ `src/<pkg>/core.py` with `Status:` ↔ `tests/test_core.py`) plus shared typed `contracts.py`.
- Standard normative docs (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`, `docs/GUIDE.md`, active-only `docs/planning/open-questions.json`) and auto-generated `docs/INDEX.md` + `docs/generated/files.md` + `docs/generated/wiki/` (no hand-maintained `wiki/` in software repos).
- Native before-edit, after-edit, and session-start hooks across Claude Code, Codex, and Antigravity CLI (`lockstep-hook`, `lockstep refresh`, `lockstep session-start`).

Spec: [starter-template](openspec/specs/starter-template/spec.md); why this stack: [Off-the-shelf documentation and planning stack](docs/decisions/DECISIONS.md#2026-10-15--off-the-shelf-documentation-and-planning-stack).

## Merge a branch safely (`ship`)

A repository made from the template already depends on this package. From any feature worktree, merge cleanly with:

```
uv run ship
```

`ship` runs locally on Windows and Linux without WSL, regenerates stale generated text when safe, verifies checks, privacy, intent receipts, sprawl budgets, and deletion guards, posts the `ship` commit status, and merges via GitHub PR. Spec: [ship-merge](openspec/specs/ship-merge/spec.md). *(Headless spec-driven runs via `uv run lockstep run-plan <change> --agent claude` are implemented and parked for later rollout.)*

## Install Lockstep in an existing repository

In the root of any git repository (needs [uv](https://docs.astral.sh/uv/)):

```
uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical lockstep init
```

It writes only what is missing, never overwrites existing files, pins hook commands to an immutable `@<sha-or-tag>` revision, and prints one line per file (`wrote` or `skipped`):

- `lockstep.yaml`: settings for all 16 commit checks (15 fast checks plus optional `mutation` testing; `seams`, `mutation`, and `docs` default to `off` for existing repos until opted in), `guard:`, `planning:`, `maintainability.max_prod_lines`, and `document_homes:`.
- `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`: before-edit (`lockstep-hook`), after-edit (`lockstep refresh`), and session-start (`lockstep session-start`, preferring `docs/INDEX.md`) hooks.
- `lefthook.yml`: a `lockstep` `pre-push` command (keeping `pre-commit` fast).
- `.gitignore`: `.lockstep/` for older logs (new guard logs live outside the checkout under `~/.local/state/lockstep/<repo>/` or `$LOCKSTEP_LOG_DIR`).

After staging your initial files, run `uv run lockstep check project` once to generate `docs/INDEX.md`, `docs/generated/wiki/index.md`, and `docs/generated/files.md`.

### Commit checks (`lockstep check <name>`)

All 16 checks (15 fast checks + optional `mutation` testing) are configurable in `lockstep.yaml` under `checks:` (`block`, `warn`, or `off`):
`trace`, `arch`, `test-first`, `sources`, `docmeta`, `docs`, `project`, `instructions`, `changed`, `suppressions`, `prior-art`, `layout`, `seams`, `maintainability`, `mutation`, `core-model`.

```yaml
checks:
  docs: block     # enforce standard docs/ files, clean docs/architecture/ & docs/decisions/, no wiki/ in software repos, relative links, governed Status:
  trace: warn     # prints a warning and passes
  docmeta: off    # skipped
```

Other CLI commands: `lockstep status [--parts|--json|--md]`, `lockstep show <file>`, `lockstep layout`, `lockstep seams scaffold`, `lockstep telemetry --days 7`, and `ship-ruleset`.

## Project source-owned facts

Artifact descriptions, lifecycle status, native evidence fields, and Python signatures can be projected statically into Markdown without executing project code:

```yaml
projections:
  - id: public-api
    source: src/api.py
    symbol: greet
    target: docs/architecture/arc42.md
    fields: [description, signature]
```

Wrap the target block in `<!-- lockstep facts: public-api -->` ... `<!-- /lockstep facts: public-api -->`, then run `lockstep refresh` or `lockstep check project`. Spec: [project-facts](openspec/specs/project-facts/spec.md).

## Lineage

Replaced `Inside-Success/agentic-engineering-system` ([canonical AES decision](docs/decisions/DECISIONS.md#2026-09-26--this-repository-is-the-canonical-aes-inside-success-aes-is-archived)) and adopts [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe) ([AGENTS.md](AGENTS.md)).
