## ADDED Requirements

### Requirement: Route gh by repository owner

`ship` and its `privacy_gate` visibility probe SHALL select the `gh` executable for a repository by its `origin` owner instead of hardcoding plain `gh`: use `SHIP_GH` when set, else plain `gh` when `GH_CONFIG_DIR` is explicitly set in the environment, else the `github_accounts:` wrapper configured for the `origin` owner in `graph-config.yaml` when available on `PATH`, else a matching `gh-<owner>` wrapper on `PATH` (case-insensitive, punctuation stripped), else plain `gh`.

Source: Brian, 2026-12-03 ("yes proceed", approving AES #1148 fix; issue filed 2026-12-02: "Fix: pick the gh config from the origin owner, as prune_merged_worktrees.py already does").

#### Scenario: Configured or PATH owner wrapper is used instead of plain gh

- **GIVEN** a repository whose `origin` remote belongs to an organization with a configured `github_accounts:` wrapper or matching `gh-<owner>` wrapper on `PATH` and no explicit `GH_CONFIG_DIR`
- **WHEN** `ship` resolves `gh` or runs a merge
- **THEN** every `gh` call uses that owner wrapper rather than plain `gh`

#### Scenario: Explicit GH_CONFIG_DIR keeps plain gh

- **GIVEN** a repository with an organization `origin` remote and `GH_CONFIG_DIR` set in the environment
- **WHEN** `ship` resolves `gh`
- **THEN** it uses plain `gh` so the caller's explicit config directory is honored

### Requirement: Do not delete the caller's live working directory

When `ship` is invoked from a current working directory inside the worktree lane being shipped and neither `--keep-lane` nor `--sweep-current` is set, `ship` SHALL keep that lane via `--keep-lane` (while still sweeping other finished lanes) and SHALL print `cd <main_repo>` and `--sweep-current` guidance so the calling shell is not left in a deleted directory. When `--sweep-current` is explicitly passed, `ship` SHALL remove the current lane and print `cd <main_repo>`.

Source: Brian, 2026-12-03 ("yes proceed", approving AES #1148 fix; issue filed 2026-12-02: "Fix: print the cd <main checkout> the caller needs, or sweep the current lane only with --sweep-current").

#### Scenario: Running ship from inside a lane keeps it and sweeps other lanes

- **GIVEN** a clean worktree lane whose `cwd` is inside that lane and another idle merged lane
- **WHEN** `ship` merges without `--keep-lane` or `--sweep-current`
- **THEN** the current lane stays on disk, the other lane is removed, and stdout names `cd <main_repo>` and `--sweep-current`

#### Scenario: Sweep-current removes the lane even when invoked from inside it

- **GIVEN** a clean worktree lane whose `cwd` is inside that lane
- **WHEN** `ship` merges with `--sweep-current`
- **THEN** the current lane is removed and stdout prints `cd <main_repo>`
