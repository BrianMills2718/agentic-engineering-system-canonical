# ship-merge Specification

## Purpose

Local-check merge gate (`ship`): catch-up rebase, check-slot locking, pre-check gates, PR push/merge, and post-merge lane sweep.

## Requirements

### Requirement: Merge only the commit whose check passed

`scripts/ship.py` SHALL run the repository's check (default `make check`, or `--check`) on a clean
tree, and push and merge only when it exits 0. The merge SHALL be pinned to the checked commit
(`gh pr merge --match-head-commit`), the pull request merged SHALL be one that is open for the
branch (a merged one is never reused), and the run SHALL succeed only when the pull request reads back
as MERGED. Every step prints its exit status and time, and the whole run is appended to one log file
per day.

Source: Brian, 2026-10-24, "i approve" (the proposal named one ship command that runs the check and merges only if it passes, after PR #548 merged with a failing test)

#### Scenario: A failing check pushes nothing

- **GIVEN** a clean branch whose check exits 1
- **WHEN** ship runs
- **THEN** it exits 1, and the branch is not on the remote

#### Scenario: A dirty tree is refused before the check

- **GIVEN** a branch with an uncommitted change
- **WHEN** ship runs
- **THEN** it exits 1 without running the check

#### Scenario: A passing check merges the checked commit

- **GIVEN** a clean branch whose check exits 0
- **WHEN** ship runs
- **THEN** it pushes the branch, opens a pull request, merges it with `--match-head-commit` set to the checked commit, reads back MERGED and exits 0

#### Scenario: A merge that does not read back as MERGED fails

- **GIVEN** a passing check whose pull request reads back as OPEN after the merge call
- **WHEN** ship runs
- **THEN** it exits 1

#### Scenario: A branch whose earlier pull request merged gets a new pull request

- **GIVEN** a passing check on a branch whose only pull request is already merged
- **WHEN** ship runs
- **THEN** it looks up only an open pull request for the branch, opens a new one, and merges that one

### Requirement: Prepare a fresh worktree's environment before the check

Before running the check, `scripts/ship.py` SHALL run `uv sync --all-extras` when the repository top
has a `uv.lock` or `pyproject.toml` and the check is a `make` command (the repository's own Makefile check,
which the default `make check` is) — even when `.venv` already exists, so an empty or partial `.venv` gets
all extras — and `npm ci` when it has a `package-lock.json` and no `node_modules`. A `--check` that is not a
`make` command SHALL NOT trigger `uv sync`, and when `.venv` is absent ship SHALL print one line saying it was
skipped. Each step that runs SHALL be a logged step, and a nonzero exit SHALL stop the run with nothing pushed
and SHALL remove `.venv` or `node_modules` only when that folder did not exist before the step. A present
`node_modules` SHALL be left alone.

Source: inferred by agent from a 14-day audit of `~/code2/.ship-logs/`: fresh worktrees failed the check for a missing `.venv` or `node_modules` (three wasted runs of about 2.5 minutes in one session). Changed 2026-11-17 on Brian's instruction: research_v3 could not ship a hook-only change with `--check` because `uv sync` failed on open-web-retrieval and left an empty `.venv`. Updated 2026-12-03 for #1018 and #1084: an empty or partial `.venv` created by `uv run` still needs `uv sync --all-extras` before `make check` while preserving a pre-existing `.venv` on failure.

#### Scenario: A fresh worktree gets its environment before the check

- **GIVEN** a clean branch with `pyproject.toml` and `package-lock.json` but no `.venv` or `node_modules`
- **WHEN** ship runs with the Makefile check (`make check`), which needs both
- **THEN** it runs `uv sync --all-extras` and `npm ci` first, merges and exits 0, and a later non-Makefile run with both present runs neither while a later Makefile run leaves `node_modules` alone

#### Scenario: A failing environment setup pushes nothing

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and `uv sync` exiting 1
- **WHEN** ship runs the Makefile check
- **THEN** it exits 1 without running the check, and the branch is not on the remote

#### Scenario: A failing environment setup leaves no empty folder

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and a `uv sync` that exits 1 after creating an empty `.venv`
- **WHEN** ship runs the Makefile check
- **THEN** it exits 1 and the `.venv` no longer exists

#### Scenario: A custom check does not sync the python environment

- **GIVEN** a clean branch with `pyproject.toml`, no `.venv`, and a `uv sync` that would exit 1
- **WHEN** ship runs with `--check` set to a command that is not a `make` command
- **THEN** `uv` is never called, the check runs, the branch merges and ship exits 0

#### Scenario: A Makefile check resyncs an existing virtual environment and keeps it on failure

- **GIVEN** a clean branch with `pyproject.toml` and an existing `.venv`
- **WHEN** ship runs `make check` and `uv sync --all-extras` first succeeds and later exits 1
- **THEN** `uv sync --all-extras` runs on the existing `.venv` and a failing sync exits 1 without deleting the pre-existing `.venv`

### Requirement: Skip a check that already passed on the same tree

After the check exits 0 on an unchanged tree, `scripts/ship.py` SHALL append the tree hash
(`git rev-parse HEAD^{tree}`), check command, repository, head and time to
`~/.local/state/ship/passed.jsonl` (folder overridable by `$SHIP_STATE_DIR`). Before running the
check, when an entry has the same tree hash and check command, ship SHALL skip the check and print
and log `ship: check skipped: tree <hash> already passed`<cmd>`at <time> (head <sha>)`. `--recheck`
SHALL run the check regardless. A failed check SHALL record nothing.

Source: inferred by agent from a 14-day audit of `~/code2/.ship-logs/`: identical trees were re-checked after unrelated failures.

#### Scenario: A tree that already passed skips the check

- **GIVEN** a tree whose check passed in an earlier ship run, now under a different head
- **WHEN** ship runs with the same check command
- **THEN** it prints `check skipped`, does not run the check, merges the new head and exits 0

#### Scenario: Recheck runs the check again

- **GIVEN** a tree whose check already passed
- **WHEN** ship runs with `--recheck`
- **THEN** it runs the check again

#### Scenario: A different check command or a failed check is not skipped

- **GIVEN** a tree whose check failed, or passed only under another command
- **WHEN** ship runs
- **THEN** it runs the check

### Requirement: Keep its own lane when the caller still needs it

When given `--keep-lane`, or when the environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL,
after the pull request reads back MERGED, run the worktree-cleanup add-on (resolved via
`SHIP_LANE_SWEEP` or `aes-worktree-cleanup` on `PATH`, skipping cleanly when absent) for its repository
without removing its own lane (passing `--keep-lane`, which keeps that lane with the reason
`kept by --keep-lane`), and SHALL print and log
`ship: kept this lane (--keep-lane); the periodic sweep removes it once idle`. The repository's other
finished lanes SHALL still be removed. Without the flag, ship SHALL remove its own lane as before.

Source: inferred by agent from BrianMills2718/dodaf#563; updated 2026-12-06 (audit of PR #1197) to remove hardcoded machine path fallback; updated 2026-12-08 (Brian, harness plan step 1: the worktree cleanup returns to AES as the add-on `aes-worktree-cleanup`, and ship's post-merge sweep calls it).

#### Scenario: Keep-lane leaves this lane and sweeps the others

- **GIVEN** a clean lane being shipped and another clean lane whose work is already on main
- **WHEN** ship runs with `--keep-lane` and the merge reads back MERGED
- **THEN** it prints `kept this lane (--keep-lane)`, exits 0, this lane and its branch remain, and the other lane is removed

#### Scenario: The lane sweep is resolved from PATH or skips cleanly when absent

- **GIVEN** the worktree-cleanup add-on installed as `aes-worktree-cleanup`
- **WHEN** `ship.sweep_script()` resolves the sweep executable via `SHIP_LANE_SWEEP` or `PATH` (`aes-worktree-cleanup`) without hardcoded home-directory fallbacks
- **THEN** it returns the resolved executable path when configured or on `PATH`, and `None` when absent

#### Scenario: The environment variable keeps the lane too

- **GIVEN** a clean lane being shipped
- **WHEN** ship runs with `SHIP_KEEP_LANE=1` and no flag
- **THEN** the lane and its branch remain after the merge

### Requirement: Merge with a method the repository allows

Before the check, `scripts/ship.py` SHALL read which merge methods the repository allows
(`gh repo view --json mergeCommitAllowed,rebaseMergeAllowed,squashMergeAllowed,viewerDefaultMergeMethod,defaultBranchRef`)
and whether its default branch requires linear history (branch protection `required_linear_history`
or an active ruleset rule of type `required_linear_history`); linear history rules out `merge`. It SHALL
merge with `--method` when that method is allowed, else with the repository's default method when
allowed, else with the first allowed of rebase, squash, merge, and SHALL print and log each
replacement of `--method`. When no method is allowed it SHALL stop with exit status 1 before the check
and push nothing. When the settings cannot be read it SHALL use `--method`, else `merge`, and say the
settings were unreadable (a branch that is not protected, or protection that cannot be read without
admin rights, is not a refusal).

Source: inferred by agent from BrianMills2718/code2-workspace#62 (Brian's issue, 2026-10-26: "ship should read the repo's merge settings / branch protection before checking and pick the allowed method"); the order of preference (default, then rebase, squash, merge) is the agent's.

#### Scenario: A repository that requires linear history is merged by rebase

- **GIVEN** a passing check on a repository whose default branch requires linear history and whose default method is merge
- **WHEN** ship runs without `--method`
- **THEN** it merges with `--rebase`, reads back MERGED and exits 0

#### Scenario: A merge method that the repository does not allow is replaced before the check

- **GIVEN** a repository whose default branch requires linear history
- **WHEN** ship runs with `--method merge`
- **THEN** it prints that merge is not allowed and rebase is used, merges with `--rebase` and exits 0

#### Scenario: An allowed method that was asked for is used

- **GIVEN** a repository that allows all three methods
- **WHEN** ship runs with `--method squash`
- **THEN** it merges with `--squash`

#### Scenario: A ruleset that requires linear history is honored too

- **GIVEN** a repository whose default branch has no protection but an active ruleset rule `required_linear_history`
- **WHEN** ship runs without `--method`
- **THEN** it merges with `--rebase`

#### Scenario: A repository that disables a method falls back to the allowed ones

- **GIVEN** a repository that disables merge commits and whose default method is merge
- **WHEN** ship runs without `--method`
- **THEN** it merges with `--rebase`

#### Scenario: A repository that allows no merge method stops before the check

- **GIVEN** a repository that requires linear history and disables rebase and squash merges
- **WHEN** ship runs
- **THEN** it exits 1 without running the check, and the branch is not on the remote

#### Scenario: The merge settings are read before the check

- **GIVEN** a check that exits 0 only when the repository's settings were already read
- **WHEN** ship runs
- **THEN** it exits 0

#### Scenario: Settings that cannot be read leave the method unchanged

- **GIVEN** a repository whose settings `gh repo view` cannot read
- **WHEN** ship runs with `--method squash`
- **THEN** it says the settings were unreadable, merges with `--squash` and exits 0

### Requirement: Limit how many checks run at once

`scripts/ship.py` SHALL take one of `$SHIP_CHECK_SLOTS` (default 3) machine-wide check slots before
it sets up the environment and runs the check, and SHALL hold it until the check ends. A slot is a
file lock under `$SHIP_STATE_DIR/check-slots`, so a run that dies frees it. A run that finds every
slot taken SHALL print which repositories hold them, wait up to `$SHIP_SLOT_WAIT` seconds (default
1800), and then stop with exit status 1 and nothing pushed. A slot count of 0 SHALL turn the limit
off. A run that skips its check because the tree already passed SHALL take no slot.

Source: Brian, 2026-11-09, "i approve decision 2 andanything else that makes this more efficent
gogin forward" (Decision 4, limit concurrent merge checks); the count of 3 and the 30-minute wait are
the agent's, from a machine at load 27 to 31 on 20 cores.

#### Scenario: Every slot taken and none freed stops the run with nothing pushed

- **GIVEN** every check slot is held by another run and the wait is one second
- **WHEN** ship runs
- **THEN** it says the slots are taken and by whom, exits 1 without running the check, and the branch is not on the remote

#### Scenario: A slot that frees lets the check run

- **GIVEN** every check slot is held and one is released while ship waits
- **WHEN** ship runs with a passing check
- **THEN** it prints that it waited, runs the check, merges and exits 0

#### Scenario: The slot is released after the check

- **GIVEN** one check slot and a passing check
- **WHEN** ship runs and finishes
- **THEN** the slot can be locked again by another process

### Requirement: Refuse a merge whose OpenSpec change lacks a prior-art record

Before the planning gate and the check, `ship` SHALL run Lockstep's prior-art check (`src/lockstep/prior_art.py`, the file beside ship's own module) with `--repo` set to the repository and `--files` set to every file under `openspec/changes/` that the merge (from the merge base with the default branch to HEAD) adds or changes; when no merge base is found it SHALL run it without `--files`. When the merge adds or changes no file under `openspec/changes/` it SHALL run nothing and print and log one line saying so. It SHALL refuse the merge, with nothing pushed, when the check exits 1, showing what the check printed. When the check file is missing it SHALL refuse the merge and say to reinstall `ship`; when the check exits with any status other than 0 or 1 it SHALL refuse the merge, show the exit status and say this is not a verdict on the record. When the check exits 0 it SHALL print and log its summary line.

Source: Brian, 2026-11-17: "every cpaability/featuer shoul dhave a prior art search so that we are only buidling what we need to. that needs to be ienforced" (code2-workspace Policy `prior-art-per-feature`; issue 833, slice 1, names `ship` as the merge point). Inferred by agent: running nothing when no change is touched, and refusing when the check is missing or cannot run (the merge rules fail closed). Inferred by agent, 2026-11-20 (minimal core, section 7): the check ships inside the public package instead of being read from the private workspace checkout, so `ship` works on another machine.

#### Scenario: A change with no record is refused

- **GIVEN** a branch that adds an OpenSpec change whose prior-art check exits 1
- **WHEN** `ship` runs
- **THEN** it exits 1, the check does not run, nothing is pushed, and the output holds what the prior-art check printed

#### Scenario: A change with a record merges

- **GIVEN** a branch that adds an OpenSpec change whose prior-art check exits 0
- **WHEN** `ship` runs
- **THEN** it merges, the prior-art check was given `--files` naming the change's files, and its summary line is printed and logged

#### Scenario: A merge that touches no change runs nothing

- **GIVEN** a branch that changes no file under `openspec/changes/`
- **WHEN** `ship` runs
- **THEN** the prior-art check is not run, a line says no OpenSpec change is in the merge, and the merge proceeds

#### Scenario: A missing prior-art check refuses

- **GIVEN** a branch that adds an OpenSpec change, and no prior-art check beside ship's module
- **WHEN** `ship` runs
- **THEN** it exits 1 with nothing pushed and says to reinstall `ship`

#### Scenario: A prior-art check that cannot run refuses

- **GIVEN** a branch that adds an OpenSpec change whose prior-art check exits 2
- **WHEN** `ship` runs
- **THEN** it exits 1 with nothing pushed, and says the exit status and that this is not a verdict on the record

### Requirement: Rebase a branch that is behind the default branch before checking it

After refusing a dirty tree and before the gates and the check, `scripts/ship.py` SHALL fetch `origin` and, when the default branch (`origin/HEAD`, else `origin/main`) is not an ancestor of HEAD and the branch is not on the remote, rebase the branch onto the default branch, then check and merge the rebased commit. A repository's `.gitattributes` merge drivers apply to this rebase, so a file marked `merge=union` keeps the lines both sides added. When the rebase stops on a conflict it SHALL abort the rebase, leave the branch at its earlier commit, refuse the merge with nothing pushed, and name the conflicting paths. When the branch is already on the remote, or the fetch fails, it SHALL print and log one line saying it did not rebase and why, and go on.

Source: inferred by agent (code2-workspace issue 472, 2026-11-17): two sessions adding a top entry to the same log file conflicted on GitHub's merge, which does not apply `.gitattributes` merge drivers; a local rebase does. A pushed branch is not rebased because that would need a force-push.

#### Scenario: A branch behind the default branch is rebased and merged

- **GIVEN** a branch whose default branch gained a commit touching another file after the branch was cut
- **WHEN** ship runs
- **THEN** it rebases the branch onto the default branch, merges the rebased commit, and exits 0

#### Scenario: Two top entries in a union log both survive

- **GIVEN** a log file marked `merge=union` in `.gitattributes`, and the default branch and the branch each added a different entry at its top
- **WHEN** ship runs
- **THEN** it merges, and the merged log holds both entries

#### Scenario: A conflicting rebase pushes nothing

- **GIVEN** a branch and its default branch that changed the same line of a file with no merge driver
- **WHEN** ship runs
- **THEN** it exits 1, names the file, the branch is at its earlier commit with no rebase in progress, and nothing is pushed

#### Scenario: A branch already on the remote is not rebased

- **GIVEN** a branch that is behind the default branch and was pushed earlier
- **WHEN** ship runs
- **THEN** it says it did not rebase because the branch is on the remote, and merges as before

### Requirement: Refuse a branch whose hidden acceptance run failed or is out of date

After it has caught up with the default branch and before it runs the check, `scripts/ship.py` SHALL read every readable `summary.json` under `${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<repository>/` (the main checkout's folder name) whose `branch` is the branch being shipped or whose `head` is a commit reachable from HEAD and not from the default branch; an unreadable one SHALL be skipped with a printed warning. When there is at least one, ship SHALL refuse the merge with nothing pushed, naming `lockstep accept check <change>` as the way to record a new run, unless the newest by run id has `accept.exit` 0, a positive integer `accept.passed`, zero `accept.failed` and `accept.errors`, `uncommitted` 0, and `head` equal to HEAD as it will be merged (so a branch that was rebased must be checked again). With none, ship SHALL print and log `ship: no hidden-test run recorded for this branch` and go on; a run made by another user or under another `XDG_STATE_HOME` is not found, which this message makes visible. Missing or malformed acceptance counts SHALL refuse a matching record, including a record rewritten after ship's own rebase. A legacy record with valid exit, pass, failure and error fields may omit the skipped count.

Source: minimal-core-2026-11-20.md section 6 step 2, hidden tests "must pass before `ship`" (inferred by agent from the 2026-11-20 plan-fidelity test, where they were the check that measured success), under Brian, 2026-11-20: "the goal is to give a well specified plan to an agent on some proejct nad have it faithfulyy and successfully impelemnt it".

Source: the positive-evidence check is inferred by agent from the all-skipped audit reproduction and Brian's 2026-11-26 instruction "make any high confidence imrpvoements".

#### Scenario: A passing record at HEAD merges

- **GIVEN** a run record for the branch with `accept.exit` 0, `uncommitted` 0 and `head` equal to HEAD
- **WHEN** ship runs with a passing check
- **THEN** it merges

#### Scenario: A failing or out-of-date record is refused

- **GIVEN** a run record for the branch whose hidden tests failed or did not run, or whose `head` is another commit, or which counted uncommitted files
- **WHEN** ship runs
- **THEN** it exits 1, names `lockstep accept check`, and the branch is not on the remote

#### Scenario: No record goes on

- **GIVEN** no run record for the branch
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints `ship: no hidden-test run recorded for this branch`

#### Scenario: A successful exit without a passing count is refused

- **GIVEN** a matching hidden-test receipt with exit zero and zero, missing or malformed passing evidence, either from the original run or from a rerun
- **WHEN** ship reads the receipt
- **THEN** it refuses the merge and names `lockstep accept check` as the recovery command

### Requirement: Install ship as a command from the public repository

The package SHALL install a `ship` command (`lockstep.ship:main`), so `uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical ship` runs it on any machine with `uv`, `git` and `gh`. The file `scripts/ship.py` SHALL keep working as before, run as a file or imported from `scripts/`, by loading the module in `src/lockstep/`.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; updated 2026-12-06 (AES Trim Slice 2) after `lane_sweep.py` moved to `code2-workspace`.

#### Scenario: The command and the old file both run

- **GIVEN** the package installed, and the file `scripts/ship.py`
- **WHEN** `python -m lockstep.ship --help` and `python scripts/ship.py --help` run
- **THEN** both exit 0 and print ship's usage

#### Scenario: The old import path is the moved module

- **GIVEN** `scripts/` on the import path
- **WHEN** `import ship` runs
- **THEN** the module is `lockstep.ship`

### Requirement: Regenerate a status-page conflict and rerun hidden tests after ship's own rebase

When the rebase in "Rebase a branch that is behind the default branch before checking it" stops and every conflicted
path is `docs/status.md`, `ship` SHALL take the default branch's copy, continue the rebase (a commit left empty is
dropped), run the regenerate command (`uv run lockstep check project`, fixed in AES code) and commit the page
when it changed, under the same generated-text rule as "Ship regenerates stale generated pages before the check";
when any other path conflicts it SHALL abort as that requirement says. When `ship` itself rebased
the branch and the newest hidden-test record passed at the head before that rebase, `ship` SHALL run the hidden tests
again (the command in `ship.accept_rerun` from `lockstep.yaml` on the default branch at `origin`, never the branch
being shipped, with `{change}` and `{run_dir}` filled in; default `uv run lockstep accept check <change> --run-dir
<run folder>`; no environment variable sets it) and judge the rewritten record; a `ship.accept_rerun` that is not a
non-empty text SHALL refuse the merge naming the setting; a record out of date for any other reason SHALL still be refused.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable"; inferred by agent from the
2026-11-21 milestone run, where two plans merged one after the other each stopped on a `docs/status.md` conflict and
then on a hidden-test record made stale by the rebase. Brian, 2026-12-10: no environment-variable override of the regenerate command; Brian, 2026-12-10 ("i want all fo thee done"): every check is configured in committed settings, never by an environment variable.

#### Scenario: A conflict only in the status page is regenerated

- **GIVEN** a branch and its default branch that each rewrote `docs/status.md`, and nothing else in common
- **WHEN** ship runs
- **THEN** it rebases, the page holds the regenerate command's output, the branch keeps its other changes, and it merges

#### Scenario: Hidden tests run again after ship's own rebase

- **GIVEN** a passing hidden-test record at the branch head and a default branch that moved on
- **WHEN** ship rebases the branch
- **THEN** it runs the hidden tests again on the rebased commit and merges only when the new record passes

#### Scenario: Only the default branch's accept rerun command is run

- **GIVEN** a passing hidden-test record and a default branch that moved on, with `ship.accept_rerun` committed on the default branch, or set only in the shipped branch's `lockstep.yaml`
- **WHEN** ship rebases the branch
- **THEN** it runs the default branch's command and merges when the rewritten record passes, while a command set only on the shipped branch is not run and the out-of-date record is refused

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

### Requirement: Ship prior-art gate obeys checks.prior-art from the default branch

`ship` MUST read `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to `block`, tolerating unknown sibling check names written by newer Lockstep versions) and record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`): `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a change lacks a valid record (still refusing when the check tool itself cannot run), and `block` MUST refuse merges with missing or invalid prior-art records.

Source: Brian, 2026-12-04: "i approve all of these" (recording prior-art verdicts and isolating `check_setting` from unknown sibling check names).

#### Scenario: Ship skips prior-art when checks.prior-art is off on the default branch

- **WHEN** `checks.prior-art` is `off` in `lockstep.yaml` on the default branch at `origin` (even alongside an unknown sibling key in `checks:`)
- **THEN** `ship` skips running the prior-art check, records an `off` verdict, and allows the merge

#### Scenario: Ship warns and merges when checks.prior-art is warn and a prior-art record is missing

- **WHEN** `checks.prior-art` is `warn` in `lockstep.yaml` on the default branch at `origin` and a new OpenSpec change lacks a prior-art record
- **THEN** `ship` prints a warning with the prior-art failure, records a `warn` verdict shown by `lockstep status --parts`, and continues the merge
