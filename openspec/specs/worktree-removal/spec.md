# Worktree Archive & Safe Removal

## Purpose

Safely moves aside, archives (refs + verified bundles), counts regenerable/non-cache ignored files, and removes finished or idle unmerged worktrees.

## Requirements

### Requirement: Archive then remove idle unmerged lanes

`aes-worktree-cleanup` SHALL remove the worktree of a lane whose content is not on the remote default branch
when it passes every other check of "Remove finished lanes and report the rest" (clean, ignored non-cache files under 1 MiB, not in use by a process
or a systemd user unit, not locked, not passed as `--keep-lane`, no submodules) and has been idle for at least
the archive limit: the `rescue_after_hours` add-on setting (default 72 hours), overridden by
`$LANE_SWEEP_ARCHIVE_AFTER_HOURS` and then `--archive-after-hours`; 0 or less SHALL turn this off. `--merged-lane`
SHALL NOT shorten this wait. Before any move it SHALL preserve the tip: when no remote-tracking branch holds the
tip, it SHALL create the local ref `refs/archive/<YYYYMMDD>/<lane folder name>` at the tip with `git update-ref`
refusing to overwrite (a name already taken by another commit gets `-<tip>` appended), write a `git bundle` of
that ref and the lane's branch holding only the commits not on the remote default branch into the log folder,
and run `git bundle verify` on it. A detached lane SHALL get the local ref even when a remote-tracking branch
holds its tip. When creating the ref, the bundle or its verification fails, the lane SHALL be kept whole and
the sweep SHALL exit 1. The ref SHALL be pushed to origin only when origin's GitHub owner is the `owner:` setting
and GitHub, asked through that owner's gh wrapper, reports the repository private; a failed push SHALL be logged
and SHALL NOT stop the removal. The removal SHALL then run as in "Remove finished lanes and report the rest",
except that the local branch SHALL be kept. The day's log SHALL name the branch, the tip, the bundle and the
command `git -C <repo> worktree add <path> <branch, or the archive ref when detached>` that restores the lane, and
SHALL list the ignored files the removal deletes, other than rebuildable caches such as `.venv`. Without
`--apply` the lane SHALL only be listed as archivable, with no ref and no bundle written.

Source: inferred by agent (the coordinating session's brief of 2026-11-19 for this change, with what it measured on Brian's machine that day: `~/code2`
had 136 worktrees using about 23 GB (mostly a `.venv` per lane), the 21:00 sweep kept 188 lanes and removed 0
because each was "work not on origin/main", and 47 lanes had their last commit on 2026-11-13 (one fan-out day,
29 of them in one repository) and were never merged; 86 were removed by hand with this procedure, which this
requirement automates). Also inferred by agent: that a ref is pushed only to a private repository (a tip no remote
branch holds was never published; the 2026-11-09 world-substrate archive, `~/code2/.lane-sweep-logs/
world-substrate-old-lanes-2026-11-09.remove.sh`, pushed its refs only because every tip was already public), that
the owner is the `owner:` setting rather than a name in code (requirement "settings-come-from-config"), that the
bundle holds only the commits not on the default branch (a full-history bundle per lane would spend the disk this
change frees), and that a detached lane always gets its local ref (the sweep fetches without `--prune`, so a
remote-tracking ref may name a branch GitHub no longer has).

#### Scenario: An unmerged lane holding ignored non-cache files is kept and not archived

- **GIVEN** a clean worktree with a commit not on origin/main, idle past the archive limit, holding ignored `site/index.html` (2 MiB)
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, reported as `work not on origin/main; holds ignored non-cache files: site/`, and no archive ref or bundle is written

#### Scenario: A clean idle unmerged lane is archived and removed with its branch kept

- **GIVEN** a clean worktree with a commit not on origin/main, on no remote branch, idle past the archive limit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, the branch stays at its tip, `refs/archive/<YYYYMMDD>/<name>` points at the tip, a verified bundle is in the log folder, and the logged `git worktree add` command brings the lane back

#### Scenario: A detached unmerged lane gets an archive ref

- **GIVEN** a clean, idle, detached worktree with a commit not on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, `refs/archive/<YYYYMMDD>/<name>` points at its tip, and the logged command restores it from that ref

#### Scenario: An unmerged lane whose tip is on a remote branch needs no bundle

- **GIVEN** a clean, idle worktree whose branch tip is pushed to origin but not on origin/main
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree folder is gone, the branch stays, no archive ref or bundle is written, and the log names the remote branch

#### Scenario: A dirty unmerged lane is kept

- **GIVEN** a worktree idle less than the archive limit, with a commit not on origin/main and an uncommitted edit
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree and its edit stay, it is listed as having uncommitted changes, and no archive ref is written

#### Scenario: A locked unmerged lane is kept

- **GIVEN** an idle worktree with a commit not on origin/main, locked with `git worktree lock`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, it is listed as locked, and no archive ref is written

#### Scenario: An unmerged lane idle less than the limit is kept

- **GIVEN** a clean worktree with a commit not on origin/main, idle 71 hours, passed as `--merged-lane`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays and is listed as not on main, to be archived after 72 hours idle

#### Scenario: Without apply an unmerged lane is only reported

- **GIVEN** a clean worktree with a commit not on origin/main, idle past the archive limit
- **WHEN** the sweep runs without `--apply`
- **THEN** the worktree stays, it is listed as archivable and counted in the summary, and no ref or bundle is written

#### Scenario: A bundle that fails to verify keeps the lane

- **GIVEN** a clean, idle unmerged worktree whose bundle `git bundle verify` rejects
- **WHEN** the sweep runs with `--apply`
- **THEN** it exits 1, the worktree, its files and its branch stay, and the log says the verify failed

#### Scenario: An archive ref is pushed only to a private repository of the configured owner

- **GIVEN** a clean, idle unmerged lane, `owner:` set, and origin a GitHub repository
- **WHEN** the sweep runs with `--apply`
- **THEN** the archive ref reaches origin when origin's owner is `owner:` and the repository is private, and not when the owner differs or the repository is not private; the lane is removed in every case

#### Scenario: The archive limit comes from the add-on settings

- **GIVEN** add-on settings with `rescue_after_hours: 0`
- **WHEN** the sweep runs with `--apply` over a clean unmerged lane idle 73 hours
- **THEN** the lane stays and is listed as not on main; with no setting the limit is 72 hours

### Requirement: Count ignored files a repository declares regenerable as caches

`aes-worktree-cleanup` SHALL read `addons.worktree-cleanup.regenerable`, a list of path globs relative to the
repository root, from `lockstep.yaml` on the repository's remote default branch, and SHALL count an ignored path as a
regenerable cache when the path, or any folder above it, matches one of the globs (Python `fnmatch`, where `*` also
matches `/`). This applies to every check of ignored non-cache files ("Remove finished lanes and report the rest",
archive, rescue and leftover clones) and to files inside an ignored folder that git reports as one entry; a folder
holding only declared files is not listed. A declaration that exists only on a lane's own branch or working tree
SHALL NOT count. A repository with no `lockstep.yaml` on that branch, no such key, a file that is not valid YAML, or a
value that is not a list of non-empty text SHALL count nothing extra, so its lanes are kept as before, and the sweep
SHALL go on. `lockstep.yaml` SHALL accept a top-level `addons:` mapping, and `lockstep check` SHALL report an
`addons.worktree-cleanup.regenerable` that is not a list of non-empty text. A repository made from the template SHALL
declare `docs/links.json`, `docs/status.md` and `generated/wiki/results.md`, which `lockstep check project` writes
and the template's `.gitignore` ignores.

Source: Brian, 2026-12-11, asking why automatic cleanup is not working: finished lanes of this repository were kept
for days because its own `make check` writes 1,058,796 bytes of ignored files, over the 1 MiB keep limit. The
per-repository declaration in committed settings is the coordinating session's brief of 2026-12-11; reading it from
the remote default branch is inferred by agent (same reason as `ship.check_budget`: a branch does not change its own
limits).

#### Scenario: A lane holding only declared regenerable files is removed

- **GIVEN** `lockstep.yaml` on `origin/main` declaring `regenerable: [docs/links.json, generated/wiki/results.md]`, and a finished, idle worktree holding those ignored files at 2 MiB each
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree is removed

#### Scenario: An undeclared ignored file still keeps the lane

- **GIVEN** the same declaration and a finished, idle worktree holding 2 MiB in declared `docs/links.json` and 2 MiB in undeclared `data/x.db`
- **WHEN** the sweep runs with `--apply`
- **THEN** the worktree stays, reported as `holds ignored non-cache files: data/` without naming `docs/links.json`

#### Scenario: A declaration only on the lane's branch does not count

- **GIVEN** no declaration on `origin/main`, and a lane whose own committed `lockstep.yaml` declares `data/*`
- **WHEN** the sweep runs with `--apply` over the lane holding 2 MiB in ignored `data/x.db`
- **THEN** the worktree stays, reported as holding `data/`
