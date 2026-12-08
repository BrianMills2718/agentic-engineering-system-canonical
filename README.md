# Agentic Engineering System (AES), canonical

AES helps autonomous coding agents deliver software that stays true to its intent.
As of lean AES v2 ([docs/planning/next.goal.md](docs/planning/next.goal.md)), this repository focuses
on one tool: **Lockstep + OpenSpec + LikeC4 + `ship`**. Machine-wide agent rules live in `code2-workspace`,
Company Planning gates default to `off` (opt-in), and the legacy feedback loop is separate from the core tool. Alignment
between specs, code, tests, and generated views is a means to that goal.

Start at the [navigational wiki](wiki/index.md) or the [documentation reading order](docs/index.md).

- [Repository audit (inconsistencies, concerns, recommendations)](wiki/audit.md): complete current-state map,
  architectural/code inconsistencies, risks, prioritized recommendations, and grouped open questions.
- [AES purpose and thesis](docs/architecture/GOAL.md): the complete system and its boundaries.
- [Lockstep](docs/architecture/LOCKSTEP.md): plan behavior, files, typed interfaces and tests;
  project requirements and observed implementation status; navigate the linked sources.
- [Documentation roles](docs/architecture/DOCUMENTATION.md): normative, research, decisions,
  plans, evidence, generated views, PRDs and wiki navigation.
- [System boundary](docs/architecture/SYSTEM_BOUNDARY.md): active Lockstep clauses and capabilities owned outside this repository (`code2-workspace`, `company-planning`).
- [Current state](.project-brain/now.md) and [discussion ledger](wiki/open-questions.md):
  distinguish intended behavior, implementation, dated observations and open gaps.

Lockstep ships from `src/lockstep/` here. The legacy `aes` / `pcw` / `cog` engine retired
from `main` in Trim Slice 3 (2026-12-05, preserved at tag `v0.1.0`); the earlier retirement
record (`docs/retired/2026-11-12.md`, git `b9c9c714c`) explains this repository's historical
governance.

## Install and test

- Python 3.11 or newer is required ([pyproject.toml:9](pyproject.toml#L9)).
- Install with uv: `uv venv .venv && uv pip install -e ".[dev,mutation]"` (all extras: Lockstep fails a test that skips for a missing tool) ([pyproject.toml:9](pyproject.toml#L9)).
- `make check` runs declared fact freshness, instruction checks, trace/plan-copy/source-order checks, code2 format checks (arch, sources, docmeta, test-first, changed, suppressions, whole-tree, prior-art, md-cap, maintainability, seams), mypy, and pytest without slow tests ([Makefile:39-89](Makefile#L39-L89)).
- `make check-full` adds the slow end-to-end tests ([Makefile:170-172](Makefile#L170-L172)).

## Make a repository

This repository holds the starter template (`copier.yml` and [template/](template/)). Make a new repository with:

```
uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>
```

It needs `git`, [uv](https://docs.astral.sh/uv/), [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`openspec`),
[lefthook](https://github.com/evilmartians/lefthook), [gitleaks](https://github.com/gitleaks/gitleaks) and
[Node.js](https://nodejs.org/) (`npx`); `ship` and `run-plan` also need a logged-in GitHub CLI and Claude Code or
Codex. The template also wires `ruff`, `import-linter --no-cache`, Astral `ty` (`make typecheck-fast`), `ast-grep`
structural rules (`make lint-ast`), and diff-scoped `mutmut` (`make mutation-diff`), auto-resolving `ty`/`ast-grep`
via `uvx` when not on `PATH` and failing closed with install hints when absent. The copy asks for a name and a one-sentence description, and a few questions `--defaults` answers; then it installs
Lockstep and generates its docs. New copies take this repository's `main` as it stands (tag `v0.1.0` preserves the retired legacy v0.1/v0.2 engine).
A new copy ships a lean layout-free `lockstep.yaml` (`generated_wiki: true`, `file_index: true`, `document_homes:`,
with `layout:`, `planning.gate`, and `planning.one_page_plans` opt-in/off by default and `planning.intent_check: warn`): `PreToolUse` (`lockstep-hook`) refuses direct edits to
`generated/` and `<!-- lockstep facts: -->` blocks without blocking normal `.py` edits mid-turn, while `PostToolUse`
(`lockstep refresh`) keeps `generated/wiki/` and `generated/files.md` current automatically. `copier update` of a copy made
before `lockstep.yaml` existed adds no `lockstep.yaml` and leaves its starter files under `src/<package>/` unchanged.
The project and Python package names can differ. The copy's `AGENTS.md` explains how to recover
from the checks its Makefile runs.
Spec: [lockstep-guard](openspec/specs/lockstep-guard/spec.md); why this layout:
[decision 0015](docs/decisions/0015-off-the-shelf-documentation-stack.md).

## Run one plan and merge it

A repository made from the template already depends on this package. To have an agent build one OpenSpec change and
merge it:

```
uv run lockstep run-plan <change> --agent claude    # or --agent codex
cd <the worktree it prints> && uv run ship
```

`run-plan` has a separate session write hidden acceptance tests from the plan, runs the implementer, then runs those
tests, `make check` and a departure report (files changed outside `tasks.md`). `ship` merges only when `make check`
passed on that commit, the newest hidden-test run for the branch passed at that commit, and every OpenSpec change
that adds a requirement carries a decided `## Prior art` section in `proposal.md` or `prior-art.json` (`lockstep check prior-art`). Outside such a repository,
install `ship` with `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical ship`.
It needs `git`, `uv` and a logged-in [GitHub CLI](https://cli.github.com/). `ship` automatically routes `gh` calls
by the repository's `origin` owner (`github_accounts:` in `graph-config.yaml` or a matching `gh-<owner>` wrapper on
`PATH`, unless `GH_CONFIG_DIR` or `SHIP_GH` is explicitly set) and keeps the current lane when invoked from inside it
unless `--sweep-current` is passed. Spec: [ship](openspec/specs/ship/spec.md) (covers `ship`, `plan-run`, and `prior-art-check`).

## Install Lockstep in a repository

In the root of any git repository (needs [uv](https://docs.astral.sh/uv/); the repository is public):

```
uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical lockstep init
```

It writes only what is missing, never overwrites, and prints one line per file (`wrote` or `skipped`):

- `lockstep.yaml`: the one settings file. Sets `generated_wiki: true`, `file_index: true`, `checks:` (`layout: block`, `seams`/`mutation: off`, all others `block`), `maintainability.max_prod_lines`, `owner:` (`--owner NAME`, else git `origin` owner, else placeholder), `sources.human_pattern` (default `brian`, `--human-pattern REGEX` overrides), `planning:` (`gate: off`, `one_page_plans: off`, `intent_check: warn`), `guard: {mode: warn, derived_targets: block}`, and standard 6+9 `document_homes:` (with `governed:`/`layout:` rows opt-in).
- `wiki/index.md`: progressive-disclosure front door linking `generated/wiki/index.md`, `generated/files.md`, `docs/index.md`, and `lockstep.yaml`.
- `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`: PreToolUse (`lockstep-hook`), PostToolUse (`lockstep refresh`), and SessionStart (`lockstep session-start`) hooks for Claude Code, Codex, and Antigravity CLI. Existing files keep their other settings.
- `lefthook.yml`: a `lockstep` `pre-push` command (keeping `pre-commit` fast; migrates an older `init`-generated `pre-commit` command to `pre-push`). Run `lefthook install` once (see [lefthook](https://lefthook.dev/)) so git calls it.
- `.gitignore`: a `.lockstep/` line, for older logs. The guard logs each decision outside the checkout, to `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repository>/hook-<date>.jsonl`, or to `$LOCKSTEP_LOG_DIR` when set.

After staging your initial files, run `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical@<verified-sha-or-tag> lockstep check project` once so `generated/wiki/index.md` and `generated/files.md` exist before your first push.

No written file holds an absolute path: `lockstep init` pins generated hook and `lefthook.yml` `uvx --from` commands to an immutable `@<sha-or-tag>` revision (auto-resolved from PEP 610 `direct_url.json` or overridden with `--source`).

To switch a check, edit `lockstep.yaml`:

```yaml
checks:
  trace: warn     # prints a warning and passes
  docmeta: off    # skipped
```

`lockstep check <name>` runs one check (`trace`, `arch`, `test-first`, `sources`, `docmeta`, `project`, `instructions`, `changed`, `suppressions`, `prior-art`, `layout`, `seams`, `maintainability`, `mutation`), each configurable as `block`, `warn`, or `off` in `checks:` (`seams` and `mutation` are opt-in/`off` by default; `layout` defaults to `block` when `layout:`/`governed:`/`document_homes:` is present and `off` otherwise; `ship` also reads `checks.prior-art` from the default branch). `lockstep check` with no name judges the whole tree against the plan (also honoring `checks.layout`); `lockstep layout` creates planned pointer-only stubs and `lockstep layout sync` proposes (or with `--write`, atomically updates) `exports:` from typed Python AST signatures. For Python-native upfront interface planning without YAML signatures, run `lockstep seams scaffold` to create stub packages and set `checks.seams: block` (or `warn`) with `seams: [pkg.component]` (or `seams: arch`) so `lockstep check seams` verifies static `__all__`, typed functions/class methods/data-shape fields, and no external imports or non-`__all__` attribute access across seam boundaries while keeping intra-package refactors free. Under `guard:`, every edit-hook behavior (`derived_targets`, `unplanned_files`, `document_homes`, `symbols`) can be set independently to `block`, `warn`, or `off` (falling back to `guard.mode`, with `PCW_MODE` winning over `lockstep.yaml`); concise requirement statements live directly in implementing `.py` docstrings (`Requirement text (generated):`, synced by `lockstep check project` and `PostToolUse` `lockstep refresh`, excluded from line budgets, opt-out via `project: {docstring_text: false}`). Copy a `lockstep.yaml` into another repository and change `owner:` and it works there. Design: `proposals/one-planning-tool/DESIGN.md` (git `b9c9c714c`).

## Sync global client rules

`lockstep sync-rules [--config PATH] [--check]` renders one deterministic instruction document across local coding clients (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/config/AGENTS.md` by default) from `~/.config/aes/config.yaml`, falling back to the bundled generic starter (`src/lockstep/defaults/core.md`) when no config or `rules.core` is configured:

```yaml
rules:
  core: /path/to/core.md        # optional; defaults to bundled lockstep/defaults/core.md
  profile: ~/profile/profile.md # optional; expands standalone relative @file lines (e.g. @identity.yaml)
  max_bytes: 12000              # default 12000; fails closed (exit 1) when exceeded
clients:
  claude: ~/.claude/CLAUDE.md
  codex: ~/.codex/AGENTS.md
  antigravity: ~/.gemini/config/AGENTS.md
```

Use `--check` to fail non-zero with unified diffs on drift without writing; default apply mode writes atomically via same-directory temp file + `os.replace` and backs up overwritten differing files to `<target>.prev`.

## Lineage

- This repository replaced `Inside-Success/agentic-engineering-system`, archived on 2026-09-26 ([docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md:44-47](docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md#L44-L47)).
- It adopts project-agnostic architecture from `BrianMills2718/wiki_methodology` at revision `0cddc6b1` ([AGENTS.md:17](AGENTS.md#L17)).

## Project source-owned facts

Artifact descriptions, lifecycle status, native evidence fields and Python
interfaces can be displayed without a second handwritten copy. Declare each
projection in `lockstep.yaml`:

```yaml
projections:
  - id: plan-61
    source: docs/plans/61.md
    target: wiki/index.md
    fields: [description, status]
  - id: public-api
    source: src/api.py
    symbol: greet
    target: docs/reference.md
    fields: [description, signature]
  - id: last-check
    source: docs/evidence/check.json
    target: docs/reference.md
    fields: [result]
# Optional when source files are outside the docs site's published directory:
source_base_url: https://github.com/OWNER/REPO/blob/main/
```

Put each marker pair in its target, preserving the id from the declaration:

```markdown
<!-- lockstep facts: plan-61 -->
<!-- /lockstep facts: plan-61 -->
```

Run `lockstep refresh` to update declared fact blocks plus `generated/wiki/` and `generated/files.md` when enabled, or
`lockstep check project` to update them along with existing requirement/coverage
projections. `lockstep check project --check` writes nothing and exits 1 for a
stale copy. Repositories with no OpenSpec requirements do not get an empty coverage page
or historical-plan rewrites.
Fact blocks can share a plan file with its generated coverage block. In a
repository with OpenSpec requirements, `docs/status.md` belongs to the full-file
coverage renderer; use another fact target.

Markdown fields come from YAML front matter; JSON and YAML fields come from
native mapping keys. Python `description` is its docstring's first paragraph,
`docstring` is the whole docstring, and `signature` is extracted from the named
function or class with the AST. A dotted `symbol` names a class member. Project
code is never imported or run. Source links are relative by default; the
optional HTTP(S) `source_base_url` makes links portable on a docs site. Unknown
fields, missing sources, escaping paths or malformed markers fail with exit 2
before projection writes.

`lockstep init` adds post-edit refresh hooks for Claude Code, Codex, and Antigravity CLI and a
read-only projection check to its lefthook `pre-push` command (keeping `pre-commit` fast). It preserves
existing hooks and can add this post-edit entry to an older installation.
An exact previous generated `lockstep` command (in `pre-commit` or `pre-push`) is migrated/upgraded in place to `pre-push`; a custom
`lockstep` command is preserved and gets a separate `lockstep-project` freshness
command under `pre-push`. A conflicting custom `lockstep-project` name reports an error.
Native client trust/enablement still applies; a generated hook declaration is
not proof the client executed it. The merge command must also run the
read-only check to cover bypassed or unavailable hooks.

Refresh records source/target hashes, selected fact values and changed paths
in one `.lockstep/projection-YYYY-MM-DD.jsonl` file per day. A concrete edit to
an applicable source that fails records its error and declared source identities
when the trace path is contained and writable, without copying raw tool input.
An edit to
an unrelated file is a no-op; unambiguous read-only `Bash` commands are fast-path skipped, while mutating shell events
compare enabled targets conservatively because scripts can write paths not evident from command arguments. When neither
`projections:` nor `generated_wiki`/`file_index` nor enabled OpenSpec docstring syncing (`project.docstring_text` not `false`) applies, refresh is a fast no-op.

This is source-copy freshness, not proof that an authored description is true
of its implementation. Narrative explanation and behavioral adequacy still need
their own source review. The contract is
[lockstep-checks](openspec/specs/lockstep-checks/spec.md).
