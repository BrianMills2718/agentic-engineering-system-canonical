# Declared Document Fact Projections

## Purpose

Document fact projection (`lockstep refresh` and `lockstep check project`): projects structured YAML/JSON facts and record tables (including sibling repositories) into `<!-- lockstep facts: -->` Markdown blocks.

## Requirements

### Requirement: Declared source facts have one authority

`lockstep check project` SHALL generate Markdown fact blocks declared by
`projections` in `lockstep.yaml`, each with id, source, target and fields,
with an optional Python symbol. It SHALL read Markdown YAML front matter,
JSON/YAML mapping fields and Python AST descriptions and signatures without
importing or executing source. `--check` SHALL report stale target paths and
exit 1 without writing. Generation SHALL preserve unrelated target content,
include a relative source link (or an HTTP(S) source_base_url link when configured), escape HTML and table delimiters in projected scalar values, and remain idempotent. Consumers with no recognized OpenSpec requirement text SHALL project only
declared facts, without creating an empty coverage page or rewriting historical plans.

Source: Brian, 2026-11-12, "its not jsut a status tag ... ther should be hooks and stuff that automatically keep this all up to date", followed by "ok proceed"; AES-CTX-004 and accepted Decision 0013.

#### Scenario: Markdown facts regenerate and stale check is read only

- **GIVEN** a declared wiki block for a plan's description and status
- **WHEN** the source changes from active to done
- **THEN** check mode exits 1 without writes and generation updates both facts while preserving other prose

#### Scenario: Python description and interface are static

- **GIVEN** a source module that would fail if imported, with a documented function
- **WHEN** its description or signature changes
- **THEN** the AST projection detects and repairs the stale block without executing the module

#### Scenario: Evidence fields are read from native records

- **GIVEN** a JSON or YAML evidence record's result is projected
- **WHEN** that native result changes
- **THEN** the target is stale until regenerated from that record

### Requirement: Invalid input is not a pass

Projection SHALL reject missing sources or fields, invalid or duplicate marker
pairs and paths escaping the repository, including symlinks. It SHALL validate
all declared fact projections before any projection write and report invalid
input with exit 2. Targets SHALL NOT also be sources.

Source: inferred by agent from AES-POL-002, source-local authority and the read-only untrusted-tree boundary.

#### Scenario: Invalid projection input fails before writing

- **GIVEN** a missing field/source/marker, duplicate marker or escaping path
- **WHEN** generation or checking is requested
- **THEN** it exits 2, names the problem and leaves every target unchanged

### Requirement: Installed edit and merge paths maintain facts

`lockstep refresh` SHALL refresh declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated Markdown files are edited, as well as keeping implementing `.py` `Requirement text (generated):` docstring blocks current unless `project.docstring_text` is `false`. `lockstep init` and the starter template SHALL install it as a PostToolUse hook for Claude Code, Codex, and Antigravity CLI while preserving existing hooks. It SHALL include `lockstep check project --check` in the `pre-push` command (migrating any exact earlier generated `pre-commit` `lockstep` command to `pre-push` so commit hooks stay fast) so edits bypassing hooks are still checked. Refresh SHALL append one trace per run to a daily projection log with source/target hashes and rewritten paths. When neither `projections:` nor `generated_wiki` nor `file_index` nor OpenSpec specs apply, refresh SHALL be a fast no-op.

Source: Brian, 2026-11-12, "ther should be hooks and stuff that automatically keep this all up to date"; extending PostToolUse refresh to `generated/wiki/` and `generated/files.md` approved by Brian, 2026-12-02; synced requirement docstrings (`2B`, 2026-12-06); moving the lefthook command from `pre-commit` to `pre-push` per Brian, 2026-12-06 ("i apprve your recommendation", Policy `lean-commit-hooks-and-docs-fast-lane`).

#### Scenario: Refresh only updates declared facts

- **GIVEN** a consumer with declared fact blocks and a docs directory (and neither `generated_wiki` nor `file_index` enabled)
- **WHEN** refresh runs
- **THEN** only those blocks change and no empty coverage page is created

#### Scenario: Installed post edit hook refreshes and precommit rejects stale

- **GIVEN** fresh initialization or a repository with `generated_wiki: true` and `file_index: true`
- **WHEN** the installed refresh command receives a source edit event
- **THEN** it updates declared fact targets as well as `generated/wiki/` and `generated/files.md` and records the rewrite in the trace; `lefthook.yml` places `lockstep check project --check` under `pre-push` (not `pre-commit`) and a source edit bypassing the hook fails the read-only freshness check

### Requirement: Declared record arrays project as rows

A projection MAY declare `items` as the name of a top-level JSON or YAML array. It MAY declare `key`, the name of the field that identifies each record (default `id`). It MAY declare `link`, one of its fields whose values are repository-relative paths; that column SHALL render as a relative Markdown link from the target to the path, and a path that is absolute or climbs out with `..` SHALL fail. Its `fields` SHALL include that key and identify scalar fields in each record. The projector SHALL render one escaped Markdown table row per source record in source order and preserve the source link and markers. Each record SHALL have a distinct nonempty string key and each selected field SHALL be a non-null scalar. Missing arrays, invalid records, missing fields and duplicate keys SHALL fail before any target write. The check and installed refresh paths SHALL apply the same validation and freshness rules as ordinary projections; refresh traces SHALL record selected array facts and source identity.

Source: inferred by agent from Brian's 2026-11-12 request for hooks that keep documentation current and Company Planning's work-unit status records.  The optional `key` and `link` are inferred by agent, so `lockstep.yaml` layout rows (keyed by `path`) can project (change every-file-planned, 2026-11-24).

#### Scenario: Array facts remain current

- **GIVEN** a declared projection of unit IDs and statuses from a native record array
- **WHEN** a status changes
- **THEN** the read-only check reports stale without writing and refresh updates the matching row in source order

#### Scenario: A record array keyed by another field projects

- **GIVEN** a projection with `key: path` and `link: path` over records that have `path` and `purpose` and no `id`
- **WHEN** projection runs
- **THEN** one row per record is written in source order with each path a relative link, and a duplicate `path` or a path climbing out with `..` exits 2 without writing

#### Scenario: Invalid array facts fail before writing

- **GIVEN** an array with missing or non-scalar selected fields, invalid or duplicate IDs, or an invalid array
- **WHEN** projection or refresh is requested
- **THEN** it exits 2 and leaves every target unchanged

### Requirement: Projections can read committed facts from sibling repositories

A `projections:` entry in `lockstep.yaml` MAY declare an optional `repo` slug (matching `^[A-Za-z0-9][A-Za-z0-9._-]*$`, never `..` or path separators) and an optional `ref` (defaulting to the sibling repository's default remote branch `origin/HEAD`, then `origin/main`, then `HEAD`). Lockstep SHALL resolve `repo` generically without hardcoded machine paths—checking `LOCKSTEP_REPO_MAP` (a JSON/YAML slug-to-path mapping or list of `{id, path}` records), then `LOCKSTEP_REPO_ROOT/<repo>`, then `<repo_parent>/<repo>`—and read the source file read-only from the committed git ref (or safe relative file when the sibling is not a git repo). Invalid `repo` slugs, invalid `source` paths, or missing source files/fields in a present sibling repository SHALL fail closed with exit 2 without writing. If the sibling repository is absent locally (for example offloaded or in a single-repo clone), projection and `--check` SHALL skip that entry with an explicit warning rather than failing or silently claiming it was verified.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Cross-repo projection reads committed ref and rejects invalid slugs

- **GIVEN** a consumer repository whose `lockstep.yaml` declares a projection with `repo: sibling-lib` pointing to a sibling git repository that has committed facts on `main` and an uncommitted local edit
- **WHEN** `lockstep check project` runs
- **THEN** it projects the committed fact from `sibling-lib` (ignoring the uncommitted edit), exits 0 on `--check`, and exits 2 without writing if `repo` contains `..` or `/`

#### Scenario: Missing sibling repo skips with an explicit warning

- **GIVEN** a consumer repository whose `lockstep.yaml` declares a projection with `repo: absent-lib` that is not present locally
- **WHEN** `lockstep check project --check` runs
- **THEN** it prints a warning naming `absent-lib` and `skipped_external=1` and exits 0 without crashing or modifying targets
