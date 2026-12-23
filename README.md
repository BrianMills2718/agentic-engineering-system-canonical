# Agentic Engineering System (AES), canonical

AES helps autonomous coding agents deliver software that stays true to its intent.
Under the settled core design ([DECISIONS.md](docs/decisions/DECISIONS.md), [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md)), this repository focuses on one coherent tool — **Lockstep + OpenSpec + LikeC4 + `ship`** — organized around a **3-part core loop** and a **1-behavior = 1-spec = 1-code-file = 1-test-file** (+ shared typed `contracts.py`) structure:

**Normative Specs (`openspec/specs/`) ↔ Code Docstrings (`Implements:` + 1-to-1 `Status:`) ↔ Generated Routing Index (`docs/INDEX.md`)**

Start at the auto-generated [routing index (docs/INDEX.md)](docs/INDEX.md):

- [Goal & thesis (docs/GOAL.md)](docs/GOAL.md): what this system is for, its core loop, and its falsifiable thesis.
- [Architecture (docs/architecture/arc42.md)](docs/architecture/arc42.md) & [component diagram (docs/architecture/model.c4)](docs/architecture/model.c4): constraints, boundaries, Lockstep mechanisms, enforceable package imports, and honest risks.
- [Decisions & ruled-out options (docs/decisions/DECISIONS.md)](docs/decisions/DECISIONS.md): settled choices and approaches already ruled out.
- [Review brief (docs/REVIEW_BRIEF.md)](docs/REVIEW_BRIEF.md) & [current state (.project-brain/now.md)](.project-brain/now.md): current-state briefing, verified runs, and active open questions.
- [Complete file catalog (docs/generated/files.md)](docs/generated/files.md) & [per-capability pages (docs/generated/wiki/index.md)](docs/generated/wiki/index.md): auto-generated navigation rebuilt from specs and code.

Lockstep ships from `src/lockstep/` (plus switchable add-ons in `src/aes_addons/`). The legacy `aes` / `pcw` / `cog` engine retired from `main` in Trim Slice 3 (2026-12-05, preserved at tag `v0.1.0`).

## Install and test

- Python 3.11 or newer is required ([pyproject.toml](pyproject.toml)).
- Install with uv: `uv venv .venv && uv pip install -e ".[dev,mutation]"` (all extras: Lockstep fails a test that skips for a missing tool).
- Run all checks natively on Windows or Linux: `uv run --all-extras python -m lockstep.plumbing.verify` (or `make check`). Runs declared fact freshness, instruction checks, trace/plan-copy/source-order checks, all commit format checks (`arch`, `sources`, `docmeta`, `docs`, `test-first`, `changed`, `suppressions`, `core-model`, whole-tree `layout`, `prior-art`, `maintainability`, `seams`), `mypy`, and `pytest` without slow tests.
- `make check-full` adds the slow end-to-end tests.

## Make a repository

This repository holds the starter template ([copier.yml](copier.yml) and [template/](template/)). Make a new repository with:

```
uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>
```

It needs `git`, [uv](https://docs.astral.sh/uv/), [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`openspec`),
[lefthook](https://github.com/evilmartians/lefthook), [gitleaks](https://github.com/gitleaks/gitleaks), and
[Node.js](https://nodejs.org/) (`npx`); `ship` and `run-plan` also need a logged-in GitHub CLI and Claude Code or
Codex. The template also wires `ruff`, `import-linter --no-cache`, Astral `ty` (`make typecheck-fast`), `ast-grep`
structural rules (`make lint-ast`), and diff-scoped `mutmut` (`make mutation-diff`).

A fresh copy ships:
- A lean `lockstep.yaml` with `generated_wiki: true`, `file_index: true`, `checks.docs: block`, `checks.maintainability: block`, `planning.intent_check: warn`, and standard `document_homes:` (with `layout:`/`governed:` opt-in).
- A greenfield 1-behavior-per-file starter (`openspec/specs/core/spec.md` ↔ `src/<pkg>/core.py` with `Status:` ↔ `tests/test_core.py`) plus shared typed `contracts.py`.
- Standard normative docs (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`, `docs/GUIDE.md`, active-only `docs/planning/open-questions.json`) and auto-generated `docs/INDEX.md` + `docs/generated/files.md` + `docs/generated/wiki/` (no hand-maintained `wiki/` in software repos).
- Native `PreToolUse`, `PostToolUse`, and `SessionStart` hooks across Claude Code, Codex, and Antigravity CLI (`lockstep-hook`, `lockstep refresh`, `lockstep session-start`).

Spec: [starter-template](openspec/specs/starter-template/spec.md); why this stack: [Decision 0015](docs/decisions/0015-off-the-shelf-documentation-stack.md).

## Run one plan and merge it

A repository made from the template already depends on this package. To run a headless plan or merge a branch:

```
uv run lockstep run-plan <change> --agent claude    # or --agent codex
cd <the worktree it prints> && uv run ship
```

`ship` runs locally on Windows and Linux without WSL, regenerates stale generated text when safe, verifies checks, privacy, intent receipts, sprawl budgets, and deletion guards, posts the `ship` commit status, and merges via GitHub PR. Spec: [ship-merge](openspec/specs/ship-merge/spec.md).

## Install Lockstep in an existing repository

In the root of any git repository (needs [uv](https://docs.astral.sh/uv/)):

```
uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical lockstep init
```

It writes only what is missing, never overwrites existing files, pins hook commands to an immutable `@<sha-or-tag>` revision, and prints one line per file (`wrote` or `skipped`):

- `lockstep.yaml`: settings for all 16 commit checks (`block`, `warn`, or `off`; `seams`, `mutation`, and `docs` default to `off` for existing repos until opted in), `guard:`, `planning:`, `maintainability.max_prod_lines`, and `document_homes:`.
- `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`: PreToolUse (`lockstep-hook`), PostToolUse (`lockstep refresh`), and SessionStart (`lockstep session-start`, preferring `docs/INDEX.md`) hooks.
- `lefthook.yml`: a `lockstep` `pre-push` command (keeping `pre-commit` fast).
- `.gitignore`: `.lockstep/` for older logs (new guard logs live outside the checkout in `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repo>/`).

After staging your initial files, run `uv run lockstep check project` once to generate `docs/INDEX.md`, `docs/generated/wiki/index.md`, and `docs/generated/files.md`.

### Commit checks (`lockstep check <name>`)

All 16 checks are configurable in `lockstep.yaml` under `checks:` (`block`, `warn`, or `off`):
`trace`, `arch`, `test-first`, `sources`, `docmeta`, `docs`, `project`, `instructions`, `changed`, `suppressions`, `prior-art`, `layout`, `seams`, `maintainability`, `mutation`, `core-model`.

```yaml
checks:
  docs: block     # enforce standard docs/ files, clean docs/architecture/, no wiki/ in software repos, relative links, governed Status:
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

Replaced `Inside-Success/agentic-engineering-system` ([Decision 0011](docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md)) and adopts `BrianMills2718/wiki_methodology@0cddc6b1` ([AGENTS.md](AGENTS.md)).
