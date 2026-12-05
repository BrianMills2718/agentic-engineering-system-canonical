## ADDED Requirements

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

### Requirement: Docmeta folders and exclusions are configurable

`lockstep.yaml` MAY declare `docmeta.folders` (a non-empty list of repository-relative folder paths, defaulting to `["wiki"]`) and `docmeta.exclude` (an optional list of repository-relative folder or file prefixes to skip). `lockstep check docmeta` SHALL apply its front matter checks (`type`, `status`, `last_checked`, `successor`, `source_of_truth_for`) and two-link reachability from `<folder>/index.md` (when that index exists, exempting `index.md`, `log.md`, and `README.md`) to every Markdown file under each configured folder that is not excluded.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Configured docmeta folders check docs front matter while skipping excluded prefixes

- **GIVEN** a repository with `docmeta: {folders: [wiki, docs], exclude: [docs/decisions]}` containing an unlabelled Markdown draft under `docs/notes.md` and an excluded file under `docs/decisions/0001.md`
- **WHEN** `lockstep check docmeta` runs
- **THEN** it reports `missing_type` for `docs/notes.md`, skips `docs/decisions/0001.md`, and exits 1

### Requirement: Trace can flag untraced public source modules

`lockstep.yaml` MAY declare `trace.untraced_modules` set to `off` (default), `warn`, or `block`, and optional `trace.exclude_modules` glob patterns. When `trace.untraced_modules` is `warn` or `block`, `lockstep check trace` SHALL inspect configured Python source folders for non-private modules (excluding `__init__.py`, `_*.py`, and `trace.exclude_modules` matches) that define at least one public class or function and have zero `Implements:` lines. Under `warn`, it SHALL print each `untraced-module` finding as a warning and still exit 0 when no other trace finding exists; under `block`, any `untraced-module` finding SHALL fail `lockstep check trace` with exit 1.

Source: Brian, 2026-12-05: "ok but as always this should be configurable and shareable bwhen we are done because not everyone buidls like me"

#### Scenario: Untraced public modules obey off, warn, and block modes

- **GIVEN** a repository with a public source module `src/demo/extra.py` defining `def helper()` with no `Implements:` line
- **WHEN** `lockstep check trace` runs with `trace.untraced_modules` set to `off`, `warn`, and `block`
- **THEN** `off` reports 0 findings and exits 0, `warn` prints `untraced-module` for `src/demo/extra.py` and exits 0, and `block` prints `untraced-module` and exits 1
