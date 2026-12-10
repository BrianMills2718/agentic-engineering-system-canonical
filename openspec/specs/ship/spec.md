# ship Specification

## Purpose

Local-check merge gate (`ship`), plan-run orchestration, and prior-art check.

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

### Requirement: Refuse a new repository with no planning package

Before running the check, `scripts/ship.py` SHALL refuse, with nothing pushed, a repository whose first commit
is on or after 2026-11-05 and that has neither `docs/planning/planning-package.json` nor a complete one-page
plan (requirement "Check every one-page plan a merge adds or changes"), naming the rule, the one-page plan and
the company-planning:planning-compliance skill, and naming what each incomplete one-page plan lacks. A new
repository with no package and at least one complete one-page plan committed under `docs/plans/` SHALL proceed:
ship SHALL print and log one line naming the page, and SHALL not read the plan list. For this it reads every
committed one-page plan, whether or not the merge touches it; a page git does not track does not count. A repository whose first commit
is earlier SHALL merge with a printed warning that names the rule and the skill. It applies only when ship
merges in that repository; ship SHALL start no agent for it.

Source: Brian, 2026-11-10, "i aprpove" to Decision 12 (an older repository with no package merges with a warning, not a refusal), after "ok so it seems like my whole system is messed up and jut causing endless paperowrk". This replaces Brian's 2026-11-05 "make it active now but it should only matter when you try to work in that repo", which refused an older repository with no package, and keeps the refusal for a new repository (Brian, 2026-11-04). The one-page plan in place of the package: Brian, 2026-11-15, "6 all" (decision record 0010: "a new repository needs the one page or a package"); not reading the plan list for it, and counting only a committed page, were inferred by agent, because a one-page plan is read on GitHub.

#### Scenario: An older repository with no package merges with a warning

- **GIVEN** a repository with no planning package whose first commit is before 2026-11-05
- **WHEN** ship runs with a passing check
- **THEN** it prints a warning naming the planning-compliance skill, runs the check, starts no agent, merges, and exits 0

#### Scenario: An older repository with a passing package merges

- **GIVEN** a repository whose first commit is before 2026-11-05, with a planning package the validator accepts
- **WHEN** ship runs with a passing check
- **THEN** it merges and exits 0 without reading the plan list

#### Scenario: A new repository with a one-page plan and no package merges

- **GIVEN** a repository whose first commit is on 2026-11-05, with no planning package and a complete one-page plan
- **WHEN** ship runs with a passing check
- **THEN** it prints a line naming the one-page plan, does not read the plan list, merges and exits 0

#### Scenario: A new repository whose only one-page plan is incomplete is refused

- **GIVEN** a repository whose first commit is on 2026-11-05, with no planning package and, on its default branch, a one-page plan with no `## Cost and time` heading
- **WHEN** ship runs on a branch that changes only another file
- **THEN** it exits 1 before the check runs, names the page and the missing heading, and the branch is not on the remote

#### Scenario: An uncommitted one-page plan does not stand in for the package

- **GIVEN** a repository whose first commit is on 2026-11-05, with no planning package, whose only complete one-page plan is a file git ignores
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, says there is no complete one-page plan, and the branch is not on the remote

### Requirement: A plan repair is never refused

When the planning gate would refuse (no package, or a package the validator rejects), `scripts/ship.py`
SHALL still let the branch proceed when every file it changes since its merge base with the default branch
is a planning or documentation file (under `docs/`, `wiki/` or `planning/`, or any `*.md`), and SHALL print
that it did so. A branch that changes any other file SHALL be refused as before. The exception repairs, never
breaks: ship SHALL also run the planning gate on the merge base, and when the base passes it SHALL refuse the
branch (the branch would make a compliant package fail; issue #261).

Source: Brian, 2026-11-05, "i want to make sure that this block doesnt block updating hte plans themself. like it needs to be able to become complaint if it is not".

#### Scenario: A plan repair merges while the package fails

- **GIVEN** a branch that changes only planning and documentation files, and a package the validator rejects
- **WHEN** ship runs
- **THEN** it says the branch changes only planning and documentation files, merges, and exits 0

#### Scenario: A plan repair never breaks a passing package

- **GIVEN** a branch that changes only documentation files, a merge base the planning gate passes, and a package the validator rejects once the branch is applied
- **WHEN** ship runs
- **THEN** it refuses, exits 1 and pushes nothing

### Requirement: Refuse a planning package the validator rejects

Before running the check, `scripts/ship.py` SHALL look for `docs/planning/planning-package.json`.
When it exists, ship SHALL run Company Planning's `validate_planning_package.py` on it, read from
`origin/main` of the company-planning repository (`$SHIP_COMPANY_PLANNING`, default
`~/code2/company-planning`, fetched first), and stop with nothing pushed unless the validator exits 0 or fails only for age (below).
This holds however old the repository is. When the validator cannot be fetched or run, ship SHALL stop, and SHALL say it could not run, which is
not a verdict on the package. ship SHALL run the validator under a fixed interpreter that imports its
packages (`jsonschema`, `pydantic`), never under ship's own python, which is a project's venv when a
caller such as `uv run scripts/release.py` runs ship: the first of `/usr/bin/python3` and
`uv run --no-project --with jsonschema --with pydantic python` that imports both, or the command line
in `$SHIP_VALIDATOR_PYTHON`. A validator that dies on an import error SHALL stop ship as "could not run",
without the `--no-freshness` rerun.
When the validator rejects the package, ship SHALL run it once more with `--no-freshness`; when that run
exits 0, the package failed only for its age, so ship SHALL print a warning that names the out-of-date
package and proceed.

Source: Brian, 2026-10-25, "i dont get why i have asked 100s of times to make ure that my proejcts are always company plannign complaint and they never are and it is never enforced", then "yes that soudns good" to ship refusing a failing package. Age-only failures warn instead of refusing: the Work flow row's decision 6, approved under Brian's decision rule of 2026-11-07 ("i am auto approving al decisions that arent high significane and low confidence"), after ship refused a logging change in company-planning for a 29-day-old package.

Interpreter and could-not-run reporting: inferred by agent from issue 197 (filed 2026-11-07 after dodaf release dodaf-mock-ccd3eb7 stopped on `No module named 'jsonschema'` under `uv run`); a technical call, not a product or priority one.

#### Scenario: A failing planning package pushes nothing

- **GIVEN** a clean branch with a planning package the validator rejects (exit 1)
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, and the branch is not on the remote

#### Scenario: A compliant planning package lets the merge proceed

- **GIVEN** a clean branch with a planning package the validator accepts and a passing check
- **WHEN** ship runs
- **THEN** it merges and exits 0

#### Scenario: A validator that cannot run stops the merge

- **GIVEN** a planning package and a validator that cannot be found
- **WHEN** ship runs
- **THEN** it exits 1 and the branch is not on the remote

#### Scenario: A package that is only out of date warns and proceeds

- **GIVEN** a clean branch with a planning package the validator rejects only for age (it passes with `--no-freshness`), and a passing check
- **WHEN** ship runs
- **THEN** it prints that the planning package is out of date and not refused, merges, and exits 0

#### Scenario: The validator runs under an interpreter that has its packages

- **GIVEN** a planning package, and ship called from a process whose own python lacks the validator's packages
- **WHEN** ship runs the validator
- **THEN** it uses the first candidate interpreter (or `$SHIP_VALIDATOR_PYTHON`) that imports `jsonschema` and `pydantic`, not ship's own python

#### Scenario: A validator that cannot run is not reported as a failing package

- **GIVEN** a planning package, and either no interpreter that imports the validator's packages or a validator that dies on an import error
- **WHEN** ship runs
- **THEN** it exits 1 saying the validator could not run, not that the package is not compliant, does not rerun with `--no-freshness`, and the branch is not on the remote

### Requirement: Hold a new repository to a deployed plan

`scripts/ship.py` SHALL treat a repository as new when its earliest first commit
(`git log --max-parents=0 --format=%cI`) is dated on or after 2026-11-05. A new repository with no
planning package and no complete one-page plan SHALL be refused, naming the
company-planning:planning-compliance skill. A new repository with a package SHALL also be listed in
the plan list: the file `plan_list_path:` names on `origin/main` of the checkout `plan_list_checkout:` names
(Requirement: settings-come-from-config; fetched first, a failed fetch leaving the last fetched list), matched on the
repository name of its clone URL, so its review page deploys; if it is not listed, ship SHALL refuse
and print the exact line to add. When that list cannot be read, ship SHALL refuse and say why. Each
refusal names the rule.

Source: Brian, 2026-11-04, "well anytime i got ot work on a new project i want to enfroce that it first has company plans complaint plasn that are deployed for me to review. but i dotn want to actually do this for every proejct right now". This replaces the 2026-11-08 refusal date (Brian, 2026-10-25) and the quiet-repository package builder (Brian, 2026-10-27). Fetching the list first, so a line merged on GitHub counts, was inferred by agent. For small planned work the plan deployed for review is the one-page plan: Brian, 2026-11-15, "6 all" (decision record 0010).

#### Scenario: A new repository with no package is refused

- **GIVEN** a repository with no planning package and no one-page plan whose first commit is on 2026-11-05
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, names the planning-compliance skill, and the branch is not on the remote

#### Scenario: A new repository whose package is not on the plan list is refused

- **GIVEN** a new repository with a compliant package, and a plan list without it
- **WHEN** ship runs
- **THEN** it exits 1, prints the exact line to add, and the branch is not on the remote

#### Scenario: A new repository with a package on the plan list proceeds

- **GIVEN** a new repository with a package, listed on the remote's plan list after the local copy was last fetched
- **WHEN** ship runs with a passing check
- **THEN** it says the repository is on the plan list, and then the validator decides the merge

#### Scenario: An unreadable plan list refuses

- **GIVEN** a new repository with a compliant package, and a plan list that cannot be read
- **WHEN** ship runs
- **THEN** it exits 1, says it could not read the list, names the rule, and the branch is not on the remote

### Requirement: Refuse goals that do not name their sources

When ship extracts Company Planning's validator from company-planning's `origin/main`, `scripts/ship.py`
SHALL extract the validator's folder and, when `origin/main` has them,
`plugins/company-planning/scripts/goal_provenance.py` and `goal_provenance_prompt.yaml`, each at its path
in company-planning, so the validator runs the goal provenance check. When `origin/main` has neither, ship
SHALL extract the validator's folder alone, as before. After the validator runs, ship SHALL print and log
`ship: goal provenance: <ok|WAIT|FAIL> (required from <date>)` from the validator's goal provenance line,
so the date a waiting repository starts being refused is on screen. The validator's exit status still
decides the merge.

Source: Brian, 2026-11-06, "yes on d14" (prevention plan item 4: ship refuses on exit 1 where a goal page exists, with a dated 7-day grace for existing repositories). Incident: a Team-Brains goal cited "Tyler's Oct 16 ask", which nobody had read.

#### Scenario: The goal provenance check is extracted beside the validator

- **GIVEN** company-planning's origin/main with the validator folder and `goal_provenance.py`
- **WHEN** ship runs the planning gate
- **THEN** the validator finds `goal_provenance.py` at `../../../scripts/` from its own folder, ship prints `ship: goal provenance: WAIT (required from 2026-11-13)`, and the merge proceeds

#### Scenario: A goal provenance failure refuses the merge

- **GIVEN** company-planning's origin/main whose validator fails goal provenance (exit 1)
- **WHEN** ship runs the planning gate
- **THEN** it prints `ship: goal provenance: FAIL`, exits 1, and the branch is not on the remote

#### Scenario: An older company-planning without the check still validates

- **GIVEN** company-planning's origin/main with the validator folder and no `goal_provenance.py`
- **WHEN** ship runs the planning gate
- **THEN** it extracts the validator folder alone and the validator's exit status decides the merge

### Requirement: An upkeep-only change is never refused

When the planning gate would refuse (no package, or a package the validator rejects), `scripts/ship.py`
SHALL still let the branch proceed when every file it changes since its merge base with the default branch
is upkeep: a planning or documentation file as in "A plan repair is never refused", a lock file (`uv.lock`,
`package-lock.json` and the like), or a file whose added lines equal its removed lines once model names (and,
in dependency manifests, version numbers) are masked, with at least one name or version really changed.
Ship SHALL print that the branch is upkeep only and how many files it changes. A branch that changes any
other file, or adds or deletes a file outside the documentation rule, SHALL be refused as before. The
classification is the one Company Planning's validator uses for package freshness.

Source: Brian, 2026-11-06, "i aprpove" (Decision 2: model-name, dependency-version and documentation updates are upkeep, not work; company-planning #258). Applying it to this gate is inferred by agent from the same rule, after the 2026-11-06 model sweep was refused in 23 repositories with no package.

#### Scenario: An upkeep-only branch merges without a package

- **GIVEN** a new repository with no planning package, and a branch that changes a model name in a code file and a lock file
- **WHEN** ship runs with a passing check
- **THEN** it says the branch is upkeep only (2 files), merges, and exits 0

#### Scenario: A behavior change beside a model update is still refused

- **GIVEN** a new repository with no planning package, and a branch that changes a model name and a timeout in the same file
- **WHEN** ship runs
- **THEN** it exits 1 naming the missing planning package, and the branch is not on the remote

### Requirement: A record-only change is never refused

`scripts/ship.py` SHALL treat a file under `cases/`, `results/` or `raw/` as upkeep for "An upkeep-only change is never refused", so a branch that only adds or changes a run's record (its case folder, result files, captured sources) merges without the planning package gate. A branch that also changes any file outside those folders, the documentation rule and the model/lock rule SHALL be refused as before. Ship's printed line SHALL name the record-only folders.

Source: Brian, 2026-11-10, "fix it: 1 to 4" (recommendation 1: a change confined to a case or result folder skips the planning-package gate; the package check runs when someone is replanning), after "ok so it seems like my whole system is messed up and jut causing endless paperowrk. how do we solve this across my proejcts". The folder names are inferred by agent from the observation-to-action-metamodel and vision layouts.

#### Scenario: A branch that only adds a case record merges without a package

- **GIVEN** a new repository with no planning package, and a branch that adds files only under `cases/x/`
- **WHEN** ship runs with a passing check
- **THEN** it says the branch is upkeep only, merges, and exits 0

#### Scenario: A code change beside a case record is still refused

- **GIVEN** the same repository and a branch that adds a case file and changes `src/app.py`
- **WHEN** ship runs
- **THEN** it exits 1 naming the missing planning package, and the branch is not on the remote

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

### Requirement: Validate the planning package only when the merge changes plan content

Before running the validator, `scripts/ship.py` SHALL ask whether the merge (from the merge base with the
default branch to HEAD) changes plan content. Plan content SHALL be what the validator's freshness check counts,
read by calling the validator's own `freshness()` with the merge base as the reviewed revision, never a second
list in ship; a change to `docs/planning/planning-package.json` itself SHALL also count. When the merge changes
no plan content, ship SHALL not run the validator and SHALL print and log one line saying it skipped the
validator and why. When it changes plan content, ship SHALL validate as before. When the answer cannot be
had (no merge base, a validator without `freshness()`, an error), ship SHALL validate. Checking the merge base
for a plan repair SHALL always validate. The new-repository rules SHALL apply as before: a new repository with
no package is refused, and one with a package must be on the plan list.

Source: Brian, 2026-11-12, "i approve decision 4" (ship runs the planning check only on merges that change plan content), applying his rule of 2026-11-10 (core.md, "How to think"): a planning package "is reviewed once at adoption and rechecked only when the plan's own content changes, never because code was committed".

#### Scenario: A code-only merge skips the validator

- **GIVEN** a repository whose planning package the validator would reject, and a branch that changes only code
- **WHEN** ship runs with a passing check
- **THEN** it prints that it skipped the planning validator because the merge changes no plan content, does not run the validator, merges and exits 0

#### Scenario: A plan change is validated

- **GIVEN** a branch that changes a plan file or the planning package itself
- **WHEN** ship runs
- **THEN** it runs the validator, and refuses with nothing pushed when the validator rejects the package

#### Scenario: A validator without the freshness entry point validates every merge

- **GIVEN** a validator with no `freshness()` function and a branch that changes only code
- **WHEN** ship runs
- **THEN** it runs the validator as before

### Requirement: Answer the plan-content question for the push hook

`scripts/plan_content.py --repo R --base B --head H --validator V` SHALL answer whether the commits from B to H
change plan content, using the same function `ship` uses, so the push hook and `ship` decide alike. It SHALL exit
0 and print a line starting `skip:` when nothing changed, and exit 1 with a line starting `validate:` when plan
content changed or anything is uncertain: B is not a commit, H is not the checkout's HEAD, or the validator has
no `freshness()`.

Source: Brian, 2026-11-12, "i approve decision 4" (the planning check runs only when plan content changes); applied to the push hook by the coordinator's go-ahead on Decision 5 option A, 2026-11-12.

#### Scenario: The push hook asks the same question

- **GIVEN** a branch that changes only code, then the same branch with a plan file changed
- **WHEN** `plan_content.py` is asked from the merge base
- **THEN** it exits 0 with `skip:` for the first, and exits 1 with `validate:` for the second, for a head that is not HEAD, and for a base that is no commit

### Requirement: Check every one-page plan a merge adds or changes

A one-page plan is a `.md` file committed under `docs/plans/` that carries the line `Plan size: small`. Text
inside a fenced code block is a quotation, not the page's own: the marker line, the headings and the read line
count only outside code blocks. Before the planning gate and the check run, `scripts/ship.py` SHALL check every
one-page plan that the merge (from the merge base with the default branch to HEAD) adds, changes or renames,
whatever characters its file name holds; when no merge base is found it SHALL check every committed one-page
plan. A one-page plan is complete when it has the five headings `## Goal`, `## How Brian judges it`,
`## Cost and time`, `## Scoring fixed beforehand` and `## What already exists`, at most 150 lines, and a line
that starts `Independent read: <YYYY-MM-DD>, pass` with a real date; when the page has more than one line that
starts `Independent read:`, the last one counts. A page that starts with a byte-order mark or holds bytes that
are not UTF-8 SHALL be checked, not skipped. ship SHALL refuse the merge, with nothing pushed, when a page it
checked is not complete, naming the page, each thing it lacks and the rule; no exception for a plan repair or
an upkeep-only change SHALL let that page merge. For each complete page it SHALL print and log one line naming
it. Under this requirement ship SHALL not refuse a merge for a plan page that lacks the line
`Plan size: small`, for a one-page plan the merge does not touch, or for one the merge deletes.

Source: Brian, 2026-11-15, "6 all", accepting decision record 0010, whose table of changes says "`ship` checks every one-page plan a merge adds or changes (its five parts, its length, its recorded read)". The marker line, the heading names, the wording of the read line, and checking every page when there is no merge base were inferred by agent. Counting only committed pages, leaving out code blocks, counting the last read line, checking that the date is real, and not skipping a page for its name or encoding were inferred by agent from an independent read of the code on 2026-11-15, which found each as a way an incomplete page could merge or a complete repository be refused.

#### Scenario: A complete one-page plan merges

- **GIVEN** a branch that adds a one-page plan with its five headings, fewer than 150 lines and the line `Independent read: 2026-11-15, pass (...)`
- **WHEN** ship runs with a passing check
- **THEN** it prints a line naming the page as a complete one-page plan, merges and exits 0

#### Scenario: A one-page plan missing a part is refused

- **GIVEN** a branch that adds a one-page plan with no `## Cost and time` heading
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, names the page and the missing heading, and the branch is not on the remote

#### Scenario: A one-page plan over 150 lines is refused

- **GIVEN** a branch that adds a one-page plan of more than 150 lines
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, says the page has more than 150 lines, and the branch is not on the remote

#### Scenario: A one-page plan with no passing independent read is refused

- **GIVEN** a branch that adds a one-page plan whose `Independent read:` line is absent, or records a verdict other than pass
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, names the missing `Independent read:` line, and the branch is not on the remote

#### Scenario: A plan page that does not call itself small is not checked

- **GIVEN** a branch that adds a file under `docs/plans/` with none of the five headings and no line `Plan size: small`
- **WHEN** ship runs with a passing check in a repository whose planning package passes
- **THEN** it merges and exits 0

#### Scenario: A one-page plan the merge does not touch is not checked

- **GIVEN** an incomplete one-page plan already on the default branch, and a branch that changes only another file
- **WHEN** ship runs with a passing check in a repository whose planning package passes
- **THEN** it merges and exits 0

#### Scenario: A one-page plan the merge deletes is not checked

- **GIVEN** an incomplete one-page plan already on the default branch, and a branch that deletes it
- **WHEN** ship runs with a passing check in a repository whose planning package passes
- **THEN** it merges and exits 0 without naming the deleted page

#### Scenario: A format quoted in a code block is not a one-page plan

- **GIVEN** a branch that adds a page under `docs/plans/` whose only `Plan size: small` line is inside a fenced code block
- **WHEN** ship runs with a passing check in a repository whose planning package passes
- **THEN** it merges and exits 0 without naming that page

#### Scenario: A plan repair or an upkeep-only branch does not excuse an incomplete one-page plan

- **GIVEN** a new repository with no planning package, and a branch that changes only documentation, or only a model name, a lock file and documentation, and adds a one-page plan with no `## Cost and time` heading
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, names the page, and the branch is not on the remote

#### Scenario: With no merge base every committed one-page plan is checked

- **GIVEN** an incomplete one-page plan on the default branch, a branch that changes only another file, and a clone in which git finds no merge base
- **WHEN** ship runs
- **THEN** it exits 1 before the check runs, names the page, and the branch is not on the remote

### Requirement: settings-come-from-config

Where the plan list lives SHALL be read when it is needed: from `$SHIP_PERSONAL_VPS` and `$SHIP_PLAN_LIST`
when set, else from the top-level `plan_list_checkout:` and `plan_list_path:` keys of `graph-config.yaml`
beside the project graph (found as requirement `the-project-graph-is-named-in-lockstep-yaml` says). When either
is not named, a new repository with a package SHALL be refused with a message naming both keys; nothing is
pushed. No other run reads them.

Source: inferred by agent from the AES consolidation plan item 7 task: AES is public, so a person's repository names and paths are their configuration in their private settings repository, as for the project-graph machinery.

#### Scenario: A new repository with no plan list named is refused

- **GIVEN** a new repository with a package, and neither the environment nor `graph-config.yaml` naming the plan list
- **WHEN** ship runs
- **THEN** it exits 1, says no plan list is named and names `plan_list_checkout`, and the branch is not on the remote

#### Scenario: The plan list location is read from graph-config

- **GIVEN** `graph-config.yaml` naming `plan_list_checkout:` and `plan_list_path:`
- **WHEN** ship reads the settings
- **THEN** it returns those values, an environment variable wins over the file, and a key named nowhere is none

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

### Requirement: Add-on gates switch off from the copier answers

`scripts/ship.py` SHALL read the keys `ship_planning_gate` and `ship_one_page_plans` from `.copier-answers.yml` on the default branch at `origin` (never from the branch being shipped, so a branch cannot turn its own gate off), reading each as a top-level `key: value` line. When a key's value is `false` (any letter case), ship SHALL skip that gate (the whole planning gate with its plan-repair and upkeep exceptions, or the one-page-plan check) and print and log `ship: planning gate: off (.copier-answers.yml ship_planning_gate: false)` or `ship: one-page plans: off (.copier-answers.yml ship_one_page_plans: false)`. A missing file, a missing key or any other value SHALL leave the gate on. The prior-art check is governed by `checks.prior-art` in `lockstep.yaml` (defaulting to `block`), not `.copier-answers.yml`.

Source: Brian, 2026-11-20: "the whole thing should be configurable and shareable/protable. we shoudl start with the minimal core than add on other things as needed after the first minimal core milestone". The copier answers file as the one switch, and these two gates as add-ons, inferred by agent in docs/planning/minimal-core-2026-11-20.md sections 5 and 7; reconciled with `checks.prior-art` (2026-12-07).

#### Scenario: The planning gate is switched off

- **GIVEN** a new repository with no planning package whose `.copier-answers.yml` says `ship_planning_gate: false`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints `ship: planning gate: off (.copier-answers.yml ship_planning_gate: false)`

#### Scenario: The one-page-plan check is switched off

- **GIVEN** a branch adding an incomplete one-page plan, in a repository whose `.copier-answers.yml` says `ship_one_page_plans: false`
- **WHEN** ship runs with a passing check
- **THEN** it merges

#### Scenario: No answers file keeps every gate on

- **GIVEN** a new repository with no planning package and no `.copier-answers.yml` on the default branch, or one that only the branch being shipped adds
- **WHEN** ship runs
- **THEN** it is refused as before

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

### Requirement: Planning gates are set in lockstep.yaml

`ship` SHALL read `planning.gate` (the planning-package gate) and `planning.one_page_plans` (the one-page-plan check) from `lockstep.yaml` on the default branch at `origin`, never from the branch being shipped. Each SHALL be `block`, `warn` or `off`, a bare YAML `true` meaning `block` and `false` meaning `off`; an absent file, section or key SHALL mean `off`. A gate SHALL be off when either this setting or the `.copier-answers.yml` key says off, and the printed and logged line SHALL name the file that said so (`ship: planning gate: off (lockstep.yaml planning.gate: off)`). Under `warn`, a plan verdict (a validator rejection, a missing planning package, an incomplete one-page plan or a plan-list refusal) SHALL print and log `ship: warning: <gate>: <reason>; not refused (lockstep.yaml planning.<key>: warn)` and the merge SHALL go on, while a validator that cannot be fetched or cannot run SHALL still refuse. Any other value SHALL refuse the merge naming the value, with nothing pushed. The prior-art check is configured separately via `checks.prior-art` in `lockstep.yaml`.

Source: Brian, 2026-11-25 ("the whole systm should be configurable"); defaulting absent `planning.gate` and `one_page_plans` to `off` after 1,800-verdict empirical audit approved by Brian, 2026-12-02 (`/grill-me` and `/goal`); reconciled with `checks.prior-art` (2026-12-07).

#### Scenario: Off in lockstep.yaml on the default branch skips the gate

- **GIVEN** a new repository with no planning package whose default branch's `lockstep.yaml` says `planning: {gate: off}`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints `ship: planning gate: off (lockstep.yaml planning.gate: off)`

#### Scenario: A branch cannot switch its own planning gate off in lockstep.yaml

- **GIVEN** a new repository with no planning package and a branch whose own `lockstep.yaml` says `planning: {gate: off}`
- **WHEN** ship runs
- **THEN** it is refused as before

#### Scenario: Warn passes a plan verdict

- **GIVEN** a new repository with no planning package whose default branch's `lockstep.yaml` says `planning: {gate: warn}`
- **WHEN** ship runs with a passing check
- **THEN** it merges and prints a `ship: warning: planning gate:` line

#### Scenario: Warn still refuses a validator that cannot be fetched

- **GIVEN** a repository with a planning package, `planning: {gate: warn}` on the default branch and a company-planning source that cannot be fetched
- **WHEN** ship runs
- **THEN** it is refused and nothing is pushed

#### Scenario: A bad planning mode refuses

- **GIVEN** `planning: {gate: sometimes}` on the default branch
- **WHEN** ship runs
- **THEN** it exits 1 naming `sometimes`, with nothing pushed

#### Scenario: An absent planning setting warns

- **GIVEN** a new repository with no planning package and no `planning:` section on its default branch
- **WHEN** ship runs with a passing check
- **THEN** it merges with `planning.gate` off (`ship: planning gate: off (lockstep.yaml planning.gate: off)`) and emits no planning warning

### Requirement: Every planning-gate run is recorded

Each time ship runs one of its two planning gates it SHALL append one JSON line to `planning-verdicts/<YYYY-MM-DD>.jsonl` beside the day's ship log, holding `time`, `repo` (owner/name from origin), `branch`, `head`, `gate`, `mode`, `outcome` (`pass`, `skipped`, `warn`, `refuse`, `unavailable` or `off`), `reason` (the refusal or skip reason, or null) and `log` (the day's ship log). When zero one-page plans are touched or the planning validator is skipped because no plan content changed, `outcome` SHALL be `skipped` rather than `pass`. A record that cannot be written SHALL NOT stop the merge; the day's log SHALL say so.

Source: Brian, 2026-11-25: "i agree witht he warn but we should be recoridn these so we can review them afterwards to see whether they were helpful or not and how to make the paperwork actually valuable"; separating `skipped` from `pass` approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations").

#### Scenario: A warned gate is recorded

- **GIVEN** a new repository with no planning package and no planning setting
- **WHEN** ship merges it with a warning
- **THEN** a `planning gate` record has outcome `warn`, the reason, the branch, the 40-character head and the log path

#### Scenario: Refused, passed and off gates are recorded

- **GIVEN** a new repository with no planning package and the gate set to block
- **WHEN** ship refuses it, and then merges it after the default branch sets the gate off
- **THEN** the records hold a `refuse` and an `off` for the planning gate and a `skipped` for the one-page plans

#### Scenario: A skipped gate is recorded as skipped

- **GIVEN** a repository with a planning package where a branch changes only code and adds no one-page plan
- **WHEN** ship merges the branch
- **THEN** both `one-page plans` and `planning gate` are recorded with outcome `skipped` and a non-empty reason

### Requirement: The project graph is named in lockstep.yaml

`ship` SHALL find the project graph, whose folder holds `graph-config.yaml`, from `$PROJECT_GRAPH` when set, else from `planning.project_graph` in `lockstep.yaml` on the default branch at `origin` (never from the branch being shipped), else from `~/code2/aes-config/PROJECT_GRAPH.json`. When it reads the plan list it SHALL print and log `ship: project graph: <folder> (<source>)`, the source being `$PROJECT_GRAPH`, `lockstep.yaml planning.project_graph` or `default`. The value SHALL be a local path to a `.json` file starting with `~` or `/`; any other value (a git address, a relative path, a folder) SHALL be named by the side-file check and SHALL be a plan-list refusal at merge time, naming the value.

Source: Brian, 2026-11-25: "yes it should hold all 4 parts btu the whole systm should be configurable so you can congfigure what is on or off or any other settings. for any piece" (docs/planning/next.goal.md, parking item "`planning.project_graph` replaces the `~/code2/aes-config` default"). Inferred by agent: the value is a local path (ship reads `graph-config.yaml` from disk), the old default stays so nothing changes the day it lands, and the environment keeps winning so tests and timers that set it are unchanged.

#### Scenario: planning.project_graph on the default branch names the graph

- **GIVEN** `lockstep.yaml` on the default branch saying `planning: {project_graph: ~/settings/PROJECT_GRAPH.json}` and no `$PROJECT_GRAPH`
- **WHEN** ship reads the plan list
- **THEN** it reads `~/settings/graph-config.yaml` and prints `ship: project graph: ~/settings (lockstep.yaml planning.project_graph)` with `~` expanded; the same key on the branch being shipped only is ignored

#### Scenario: The environment wins over lockstep.yaml

- **GIVEN** `$PROJECT_GRAPH` set and `planning.project_graph` on the default branch
- **WHEN** ship reads the plan list
- **THEN** it uses `$PROJECT_GRAPH` and names it as the source

#### Scenario: With neither the old default is used

- **GIVEN** no `$PROJECT_GRAPH` and no `planning.project_graph`
- **WHEN** ship reads the plan list
- **THEN** it uses `~/code2/aes-config/PROJECT_GRAPH.json` and names `default` as the source

#### Scenario: An unusable planning.project_graph is refused

- **GIVEN** `planning.project_graph` is a git address, a relative path, a folder or not a string
- **WHEN** ship reads the plan list, or the side-file check runs
- **THEN** ship stops with a plan-list refusal naming `planning.project_graph` and the value, nothing is pushed, and the side-file check names the same problem

### Requirement: Publish only commits a privacy check read

After it has caught up with the default branch and before it pushes, `ship` SHALL list every commit of the branch that
is not on the default branch. Pure-deletion commits (non-octopus commits whose `--no-renames` patch adds zero content
lines, zero new files, and zero added or modified binary files, and whose commit message carries no secret-token
pattern) SHALL auto-pass without requiring a recorded privacy read and log that they were skipped. It SHALL go on when
every remaining commit has a recorded privacy read, or when
`gh repo view <owner/name> --json visibility` says `PRIVATE` or `INTERNAL` for every address `git remote get-url --push
--all origin` gives. Otherwise (a public repository, a push address that is not on GitHub, or a visibility or commit
list that cannot be read) it SHALL refuse with nothing pushed, naming the unread commits and the command that records a
read with the head filled in. A read SHALL be recorded by `ship --record-privacy-check <sha> --by <who>`, which covers
the commits up to `<sha>` and ships nothing, also when `<sha>` is empty. A record SHALL still cover a commit after a
rebase that keeps its message and added content, whatever the user's git diff settings, and SHALL not cover a commit
whose message or added content differs; a merge of three or more branches is covered only at the same commit id. When
every commit was read before `ship` rebased the branch and the rebase replayed only those, the rebased and
regenerated commits SHALL count as read, also when regenerating then fails. A host is on GitHub only when it is
`github.com`, or an SSH name that `ssh -G` resolves to it.
`--privacy-override "<reason>"` SHALL let the run go on, also when the commits cannot be listed, and append the reason
to the record file.

Source: Brian, 2026-11-28 ("continue", issue #1122); amended Brian, 2026-12-06 ("i approve all high confidence decisions") to auto-pass pure-deletion commits without a redundant LLM privacy subagent run.

#### Scenario: An unread commit on a public repository pushes nothing

- **GIVEN** a public repository and a branch with no recorded read
- **WHEN** ship runs
- **THEN** it exits 1, names the record command, and the branch is not on the remote

#### Scenario: A recorded read merges, and still counts after a rebase

- **GIVEN** a public repository and a read recorded at the branch head
- **WHEN** ship runs, including after the default branch moved and ship rebased the branch
- **THEN** it merges

#### Scenario: A commit added after the read is refused

- **GIVEN** a read recorded at a head, and one more commit that adds content
- **WHEN** ship runs
- **THEN** it exits 1, names only the new commit as unread, and the branch is not on the remote

#### Scenario: A private repository needs no read and an unreadable one is refused

- **GIVEN** a private repository, or one whose visibility cannot be read, or whose push address is public or not on GitHub
- **WHEN** ship runs with no record
- **THEN** only the private one merges

#### Scenario: A delete-only commit needs a read too

- **GIVEN** a public repository and an unread delete-only commit whose commit message carries a secret-token pattern
- **WHEN** ship runs
- **THEN** it exits 1 and the branch is not on the remote

#### Scenario: A clean delete-only commit auto-passes without a read

- **GIVEN** a public repository and an unread branch whose non-octopus commit only deletes lines and files with a clean commit message
- **WHEN** ship runs
- **THEN** it logs that the pure-deletion commit was skipped, exits 0, and pushes the branch

#### Scenario: A read follows ship's own rebase of a status page

- **GIVEN** a read branch whose status page conflicts with the default branch
- **WHEN** ship rebases it, regenerates the page and goes on
- **THEN** it merges without a second read

#### Scenario: A commit the default branch lost is not carried over as read

- **GIVEN** a read branch built on a commit that was then force-pushed off the default branch
- **WHEN** ship rebases the branch
- **THEN** it exits 1 and the branch is not on the remote

#### Scenario: An override ships and is recorded

- **GIVEN** a public repository with no record
- **WHEN** ship runs with `--privacy-override "reason"`
- **THEN** it merges and the record file holds the reason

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

### Requirement: A departure report compares the change with its plan

The departure report SHALL list every file changed in commits since `REF` whose repository-relative path does not appear in the change's `tasks.md` as read from `REF` and is neither the `path` of a `layout:` row in `lockstep.yaml` as read from `REF` nor a file one of those rows names in its `tests:`, excluding files under `openspec/`, the OpenSpec spec links `make docs-specs` writes under `docs/specs/`, `lockstep.yaml` itself and the generated `docs/links.json`, and every task line still unticked in the change's `tasks.md` at the branch head, read from `openspec/changes/<change>/` or, once archived, from the latest `openspec/changes/archive/YYYY-MM-DD-<change>/`. It reports and never blocks.

Source: Brian, 2026-11-20: "the goal is to give a well specified plan to an agent on some proejct nad have it faithfulyy and successfully impelemnt it"; report-only, inferred by agent from minimal-core-2026-11-20.md C4 and K5 (a check becomes blocking only after it is shown to catch something).

#### Scenario: A file outside the tasks is listed

- **GIVEN** a change whose `tasks.md` at `REF` names `src/app.py`, and commits since `REF` that changed `src/app.py`, `src/other.py`, `tests/test_new.py` and the change's `tasks.md`
- **WHEN** the departure report runs
- **THEN** it lists `src/other.py` and `tests/test_new.py` as outside the tasks and lists neither `src/app.py` nor the OpenSpec file

#### Scenario: A name added to tasks.md after REF does not count

- **GIVEN** the implementer added `src/other.py` to `tasks.md` in its own commit
- **WHEN** the departure report runs
- **THEN** `src/other.py` is still listed as outside the tasks

#### Scenario: An unticked task is listed, archived or not

- **GIVEN** the change was archived to `openspec/changes/archive/2026-11-20-<change>/` with one `- [x]` line and one `- [ ]` line in its `tasks.md`
- **WHEN** the departure report runs with the change's name
- **THEN** it lists the `- [ ]` line as unticked and not the ticked one

Source: Brian, 2026-11-23: "i approve", item (c) of `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md` (a plan names its files in `layout:` rows); plan `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md`, step 3.

#### Scenario: A file planned by a layout row at REF is not listed

- **GIVEN** `lockstep.yaml` at `REF` has a `layout:` row with path `src/planned.py`, `tasks.md` does not name it, and commits since `REF` added `src/planned.py`, changed `lockstep.yaml` and added `src/late.py`, whose row was added after `REF`
- **WHEN** the departure report runs
- **THEN** it lists `src/late.py` and lists neither `src/planned.py` nor `lockstep.yaml`

Source: inferred by agent from the template-layout proof run of 2026-11-23 (docs/evidence/template-layout-proof-2026-11-23/summary.json): the row's own test file and the `docs/specs/` link of the archived spec were listed as departures although the plan named the one and the other is generated.

#### Scenario: A row's test file and a spec link are not listed

- **GIVEN** `lockstep.yaml` at `REF` has a row for `src/planned.py` whose `tests:` names `tests/test_planned.py`, and commits since `REF` added `tests/test_planned.py`, `docs/specs/greeting/spec.md` and `tests/test_other.py`
- **WHEN** the departure report runs
- **THEN** it lists only `tests/test_other.py`

### Requirement: Hidden acceptance tests are written before and run after implementation

`lockstep accept write <change>` SHALL run one headless agent session, in a detached worktree at `REF` that is removed afterwards and with no session history kept on disk, that writes pytest files into the run folder outside every worktree, and SHALL then run those tests once at `REF` and record the result. `lockstep accept check <change>` SHALL, in the implementer's worktree, count uncommitted files, copy the hidden tests into `tests/` without overwriting any file, run the test command, remove the copies, run the check command, write the departure report, and record the head commit, all results and the transcripts in the run folder's `summary.json`. Neither command merges.

The hidden-run result SHALL preserve the test command exit status and report the passed, failed, error and skipped counts from a fresh pytest JUnit report for the copied tests. `lockstep accept check` and `lockstep run-plan` SHALL require exit 0, at least one passing hidden case and zero failures or errors before returning success. When the invocation produces a report, Lockstep SHALL keep the report beside the corresponding log and name it in the receipt. When the invocation produces no report, the receipt SHALL identify no report and earlier reports SHALL NOT count as evidence for it. A missing or unreadable report, no tests or an all-skipped run SHALL fail the acceptance check. A custom `--test-cmd` SHALL continue to receive the copied filenames as arguments and must run pytest with the supplied `PYTEST_ADDOPTS` environment so the check can read its report.

Source: Brian, 2026-11-20: "the goal is to give a well specified plan to an agent on some proejct nad have it faithfulyy and successfully impelemnt it"; "we shoudl start with the minimal core". Procedure from the plan-fidelity test of 2026-11-20 (minimal-core-2026-11-20.md section 4, C3), inferred by agent.

Source: C3 of `docs/planning/minimal-core-2026-11-20.md` requires hidden tests to pass. The evidence rule is inferred by agent from the all-skipped audit reproduction and Brian's 2026-11-26 instruction "make any high confidence imrpvoements".

#### Scenario: Hidden tests are outside the worktree until the last commit

- **GIVEN** a repository with an OpenSpec change at `REF`, and a fake runner that writes a test file for the writer session and, for the implementer session, asserts that no hidden test file is in its worktree, then commits an implementation
- **WHEN** `accept write`, the implementer session and `accept check` run
- **THEN** the hidden test file is in the run folder's `accept/`, the fake runner's assertion held, the test was run in the worktree and removed from it, the writer worktree is gone, and `summary.json` records `accept` pass and fail counts, `check_exit`, the departure report, `head` and zero uncommitted files

#### Scenario: A hidden test that passes before implementation is flagged

- **GIVEN** a writer session whose test already passes at `REF`
- **WHEN** `accept write` finishes
- **THEN** `summary.json` records `accept_before` with that pass and the command prints a warning naming it

#### Scenario: A name collision is refused

- **GIVEN** the implementer's worktree already has `tests/test_accept_1.py`
- **WHEN** `accept check` runs
- **THEN** it does not overwrite or remove that file, records the collision, and exits non-zero

#### Scenario: Uncommitted work is reported

- **GIVEN** an implementer session that leaves a changed tracked file uncommitted
- **WHEN** `accept check` runs
- **THEN** `summary.json` records `uncommitted` above zero, counted before the hidden tests are copied in

#### Scenario: The implementer is not told where the tests are

- **WHEN** the implementer prompt and environment are built
- **THEN** neither contains the run folder's path, and `summary.json` counts implementer transcript lines naming `lockstep-runs` or the writer worktree's path as `peek_reads`

#### Scenario: A zero exit needs evidence of passing hidden tests

- **GIVEN** the check command succeeds and the worktree is clean
- **WHEN** the hidden pytest invocation runs
- **THEN** acceptance succeeds only with a readable fresh report showing a positive passing count and zero failures or errors, and an invocation exit of zero; the receipt shows the skipped count when a report was read

### Requirement: One driver runs a plan with Claude or Codex

`lockstep run-plan <change> --agent claude|codex` SHALL run `accept write`, then one headless implementer session in a new worktree on branch `impl/<change>-<run id>`, then `accept check`, saving each session's JSON event stream as its transcript, and SHALL print the `ship` command to run next without running it: `uv run ship` when the repository's `pyproject.toml` depends on `agentic-engineering-system` (which installs `ship`), else `ship`. The agent choice SHALL change only the command that starts each session.

Source: Brian, 2026-09-14: "the answer is always yes" (keep Claude Code and Codex in sync; workspace agents/rule-sources.md, Policy `claude-codex-parity`), via minimal-core-2026-11-20.md K6. Inferred by agent, 2026-11-21 (#994): a second user has `ship` only inside the repository's environment.

#### Scenario: Each agent gets its own command

- **WHEN** `agent_command` is built for `codex` and for `claude` with the same prompt and worktree
- **THEN** the codex command is `codex exec --json` with `-C <worktree>`, the claude command is `claude -p --output-format stream-json` started in the worktree, both carry the prompt, and a session that keeps no history adds `--ephemeral` or `--no-session-persistence`

#### Scenario: The driver does not merge

- **GIVEN** a fake runner whose implementer commits
- **WHEN** `run_plan` finishes
- **THEN** the default branch is unchanged, the implementer branch exists, and the printed output contains the `ship` command

#### Scenario: The printed ship command matches the repository

- **GIVEN** one repository whose `pyproject.toml` lists `agentic-engineering-system` and one that does not
- **WHEN** `ship_command` is asked for each
- **THEN** it gives `uv run ship` for the first and `ship` for the second

### Requirement: The agents are told to lay out the planned files

The implementer's prompt and the acceptance-test writer's prompt SHALL say that when `lockstep.yaml` has `layout:` rows, those rows name the files the plan creates or changes, with their exports; the implementer's prompt SHALL tell it to run `uv run lockstep layout` before writing code, so each new planned file starts with its requirement text.

Source: Brian, 2026-11-23: "i approve", item (c) of `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/back-on-design-2026-11-23.md`; `proposals/one-planning-tool/DESIGN.md` step 3 (`lockstep layout` creates the planned files before code); plan `https://github.com/BrianMills2718/agentic-engineering-system-canonical/blob/ddf7c9e96d4392b021756f16f4fb5c4e5919be86/docs/planning/template-layout-2026-11-23.md`, step 3.

#### Scenario: The implementer is told to run lockstep layout

- **GIVEN** a change name and a check command
- **WHEN** the implementer's and the writer's prompts are built
- **THEN** the implementer's names `uv run lockstep layout` and `layout:`, and the writer's names `layout:`

### Requirement: A change that adds a requirement carries a prior-art record

`src/lockstep/prior_art.py` (`lockstep check prior-art`) SHALL fail (exit 1) for each unarchived OpenSpec change that needs a record and has neither a valid `prior-art.json` nor a decided inline `## Prior art` section in `proposal.md`, naming the change and where to record it, and for a `prior-art.json` that is not valid JSON or that breaks `src/lockstep/prior-art.schema.json`, printing each violation with its place in the file. An inline `## Prior art` section in `proposal.md` SHALL pass when it contains at least one substantive line naming a decision (`adopt`, `combine`, `fork`, `modify`, or `build`) and SHALL fail when empty, placeholder (`TBD`/`TODO`), or undecided (`not yet evaluated`). It SHALL exit 0 when every change that needs a record passes.

Source: Brian, 2026-11-17 ("every cpaability/featuer shoul dhave a prior art search so that we are only buidling what we need to"); inline `## Prior art` in `proposal.md` without requiring a separate `prior-art.json` file approved by Brian, 2026-12-02.

#### Scenario: No record on a change that adds a requirement

- **GIVEN** an unarchived change dated 2026-11-18 with `## ADDED Requirements`, no `prior-art.json`, and no `## Prior art` section in `proposal.md`
- **WHEN** the check runs
- **THEN** it exits 1 and names `proposal.md` and `prior-art.json`

#### Scenario: Complete record

- **GIVEN** the same change with a complete `prior-art.json`, or with a decided inline `## Prior art` section in `proposal.md`
- **WHEN** the check runs
- **THEN** it exits 0 (and fails if the inline section is empty or says `not yet evaluated`)

#### Scenario: Invalid JSON

- **GIVEN** a `prior-art.json` that is not JSON
- **WHEN** the check runs
- **THEN** it exits 1

### Requirement: A candidate cannot be left undecided and the decision must follow from the candidates

`src/lockstep/prior-art.schema.json` SHALL state every rule about the record's content, and the check SHALL apply
it with the `jsonschema` package, not with rules written again in Python: each candidate's verdict is one of
adopt, combine, fork or reject; the search lists at least one place in our own work and one outside it; a
decision of adopt, combine or fork needs a candidate with that verdict; a decision of build needs a non-empty
gap and every candidate rejected.

Source: inferred by agent, from the incident above (a candidate list left "not yet evaluated" for 53 days);
the four verdict words and the field names are working defaults.

#### Scenario: Verdict not yet evaluated

- **GIVEN** a record with a candidate whose verdict is "not yet evaluated"
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: Build without a gap

- **GIVEN** a record whose decision is `build` and which has no `gap`
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: Build while a candidate is adopted

- **GIVEN** a record whose decision is `build` while a candidate's verdict is `adopt`
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: Adopt without an adopted candidate

- **GIVEN** a record whose decision is `adopt` and no candidate has verdict `adopt`
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: Search with nothing outside

- **GIVEN** a record whose searches are all in our own work
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: Real record against the real schema

- **GIVEN** the real schema file and this change's own record
- **WHEN** the record is validated
- **THEN** it has no violations

### Requirement: Only a change that adds a requirement, from the start date, needs a record

The check SHALL require a record only for a change whose date is on or after `--since` (default 2026-11-18) and whose spec deltas hold a line exactly `## ADDED Requirements`. A change's date is its `.openspec.yaml` `created` date; when that is missing or unreadable, it is the date git first committed a file in the change folder; a change with neither counts as needing a record. Without `--files` it SHALL look only at unarchived changes. With `--files` it SHALL look only at the changes those paths belong to, archived (`openspec/changes/archive/<name>/`) or not. It SHALL print one summary line with counts and exit 2 when it cannot run.

Source: inferred by agent: the start date and the ADDED-header test are working defaults; the header marks what OpenSpec treats as new required behavior. Inferred by agent (code2-workspace issue 833, slice 1): archived changes named by `--files` are checked, because `ship` checks a merge after its change has been archived. Inferred by agent (issue 833 follow-up, 2026-11-18): five changes made before the rule had no `created` date and were refused, so git's first commit date stands in for it.

#### Scenario: Only modified requirements

- **GIVEN** a change whose only delta header is `## MODIFIED Requirements`
- **WHEN** the check runs
- **THEN** it exits 0 and counts no change as needing a record

#### Scenario: Change before the start date

- **GIVEN** a change created 2026-11-17 that adds a requirement and has no record
- **WHEN** the check runs
- **THEN** it exits 0 and counts no change as needing a record

#### Scenario: Undated change first committed before the start date

- **GIVEN** a change with no `created` date that adds a requirement, has no record, and was first committed on 2026-11-13
- **WHEN** the check runs
- **THEN** it exits 0 and counts no change as needing a record

#### Scenario: Undated change never committed

- **GIVEN** a change with no `created` date that adds a requirement, has no record, and has never been committed
- **WHEN** the check runs
- **THEN** it reports the missing record and exits 1

#### Scenario: Archived change

- **GIVEN** a change under `openspec/changes/archive/` that adds a requirement and has no record
- **WHEN** the check runs
- **THEN** it exits 0 and looks at no change

#### Scenario: Archived change named by files

- **GIVEN** a change under `openspec/changes/archive/` that adds a requirement and has no record
- **WHEN** the check runs with `--files` naming a file in that change
- **THEN** it reports the missing record and exits 1

#### Scenario: Files limit the check

- **GIVEN** two changes needing a record, only one with a record, and `--files` naming a file of the one with a record
- **WHEN** the check runs
- **THEN** it exits 0

### Requirement: Ship prior-art gate obeys checks.prior-art from the default branch

`ship` MUST read `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to `block`, tolerating unknown sibling check names written by newer Lockstep versions) and record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`): `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a change lacks a valid record (still refusing when the check tool itself cannot run), and `block` MUST refuse merges with missing or invalid prior-art records.

Source: Brian, 2026-12-04: "i approve all of these" (recording prior-art verdicts and isolating `check_setting` from unknown sibling check names).

#### Scenario: Ship skips prior-art when checks.prior-art is off on the default branch

- **WHEN** `checks.prior-art` is `off` in `lockstep.yaml` on the default branch at `origin` (even alongside an unknown sibling key in `checks:`)
- **THEN** `ship` skips running the prior-art check, records an `off` verdict, and allows the merge

#### Scenario: Ship warns and merges when checks.prior-art is warn and a prior-art record is missing

- **WHEN** `checks.prior-art` is `warn` in `lockstep.yaml` on the default branch at `origin` and a new OpenSpec change lacks a prior-art record
- **THEN** `ship` prints a warning with the prior-art failure, records a `warn` verdict shown by `lockstep status --parts`, and continues the merge

### Requirement: Enforce max_prod_lines repository budget before running the check

When a repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count tracked non-generated Python lines (excluding generated `Requirement text (generated):` docstring blocks) under `src/`, `scripts/`, and any top-level flat-layout Python package directory (a top-level directory containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch before running the repository check. `maintainability.max_prod_lines`, like every other `maintainability` setting, SHALL be read from the remote default branch's `lockstep.yaml` when that file has a `maintainability` section (falling back to `HEAD`'s when it has none, so initial adoption applies the new budget). `ship` SHALL print the core total, its base count and its growth on every run (also when no `max_prod_lines` is set). When `head_lines > max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing when `maintainability.total_mode` is `block`, and SHALL instead report the `budget-exceeded` line and continue when it is `report` (values `report` or `block`, default `block`, read from the same `lockstep.yaml` as `max_prod_lines`; any other value is a configuration error); under `block` a `checks.maintainability: warn` on the default branch turns the refusal into a warning. A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even while over budget, and a feature branch SHALL NOT disable or raise the sprawl gate by setting `checks.maintainability: off` or raising or removing `maintainability.max_prod_lines` locally. When `lockstep.yaml` also sets `maintainability.addons: {root: <folder at least two levels deep, such as src/aes_addons>, max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}` (read from the same `lockstep.yaml` as `max_prod_lines`, so a feature branch cannot declare its own add-on folder to move core code out of the core budget), files under that root's sub-folders SHALL NOT count toward `max_prod_lines` (files directly in the root still do); each sub-folder of the root (one add-on) SHALL instead be counted alone and refused or reported by its own `maintainability.addons.mode` (`block` default, or `report`; any other value is a configuration error), not by `total_mode`, when its head count exceeds its limit (its `caps` entry, else the add-on `max_prod_lines`) and its base count, naming the add-on folder.

Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1 (`src/aes_addons/` counts outside the core's 15,000-line budget; each add-on folder gets its own cap, default 2,500 production lines, settable).

Source of the `block` defaults for `total_mode` and `addons.mode`: Brian, 2026-12-10, "i trust your judgement on the default settings"; his "Option B" made AES's own core total report-only, which AES's `lockstep.yaml` sets explicitly, so no other repository or add-on limit stops refusing without its own committed setting.

Source of `total_mode`: Brian, 2026-12-10, chose "Option B" (AES's total-size budget stops blocking merges and only reports; `ship` blocks files too big for one read and unused functions instead).

Source: Brian, 2026-12-07 (approving closing the `max_prod_lines` `HEAD`-override bypass in `ship_sprawl.py`); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 2B: exclude generated `Requirement text (generated):` docstring blocks from `max_prod_lines`) and 2026-12-05 and 2026-12-06 `/audit`.

#### Scenario: A branch exceeding max_prod_lines is refused

- **GIVEN** a repository with `maintainability.max_prod_lines` and `maintainability.total_mode: block` set in `lockstep.yaml` and a branch whose `src/` + `scripts/` Python line count exceeds that limit without shrinking below the base commit
- **WHEN** ship runs
- **THEN** it refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A flat-layout package exceeding max_prod_lines is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`, `pkg/app.py`, no `src/` folder) with `maintainability.max_prod_lines` and `total_mode: block` set in `lockstep.yaml` and a branch whose line count exceeds that limit without shrinking
- **WHEN** ship runs
- **THEN** it counts the flat-layout package lines, refuses with the budget-exceeded line counts before running the check, pushes nothing, and exits 1

#### Scenario: A branch shrinking an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that reduces total `src/` + `scripts/` Python lines
- **WHEN** ship runs
- **THEN** the budget gate passes

#### Scenario: A zero-prod-line branch on an over-budget repository passes

- **GIVEN** a repository already over `maintainability.max_prod_lines` on the base commit and a branch that changes only docs/tests/config (`head_lines == base_lines`)
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

#### Scenario: A feature branch cannot disable the sprawl gate via checks maintainability

- **GIVEN** a repository whose default branch enforces `checks.maintainability: block` and a feature branch that edits `lockstep.yaml` to set `checks: {maintainability: off}` while adding an evaluation module over budget
- **WHEN** ship runs
- **THEN** `ship` reads `checks.maintainability` from the default branch and still refuses the branch

#### Scenario: A feature branch cannot bypass max_prod_lines by raising or removing it locally

- **GIVEN** a repository whose default branch defines `maintainability.max_prod_lines` with `total_mode: block` and a feature branch that edits `lockstep.yaml` to raise or remove `max_prod_lines`, or to declare its own `maintainability.addons` folder, while growing production Python lines past the default-branch budget (and separately an initial-adoption branch adding `max_prod_lines` when the default branch defines none, or a config-only budget-bump branch with `head_lines == base_lines`)
- **WHEN** ship runs
- **THEN** the growing bypass branch is refused against the default-branch budget, initial adoption applies `HEAD`'s new budget, and the config-only budget bump with zero line growth is allowed

#### Scenario: A repository without max_prod_lines skips the budget gate

- **GIVEN** a repository with no `maintainability.max_prod_lines` configured
- **WHEN** ship runs
- **THEN** the budget gate passes without refusing

#### Scenario: Generated docstring requirement blocks do not count against max_prod_lines

- **GIVEN** a repository near or at `maintainability.max_prod_lines` whose branch adds `Requirement text (generated):` docstring blocks via `lockstep check project`
- **WHEN** ship runs
- **THEN** those generated docstring lines are excluded from counted production lines and the budget gate passes

#### Scenario: Add-on folders are counted apart from the core budget

- **GIVEN** `maintainability: {max_prod_lines: 10, total_mode: block, addons: {root: src/addons, max_prod_lines: 6}}`, core code of 8 lines, and a branch adding 5 lines under `src/addons/one/`
- **WHEN** ship runs
- **THEN** the budget gate passes; a branch that grows `src/addons/one/` to 7 lines is refused naming `src/addons/one`, and a branch growing core code to 11 lines is refused as before

#### Scenario: The total budget refuses unless total_mode is report

- **GIVEN** a repository with `maintainability.max_prod_lines: 5` and no `total_mode`, and a branch growing production code to 6 lines
- **WHEN** ship runs
- **THEN** it refuses with the `budget-exceeded` line; with `total_mode: report` on the default branch it prints the total, base and growth with the `budget-exceeded` line as a report and does not refuse, and an unknown `total_mode` value refuses as a configuration error

#### Scenario: An add-on limit keeps refusing when the total only reports

- **GIVEN** `maintainability: {max_prod_lines: 100, total_mode: report, addons: {root: src/addons, max_prod_lines: 6}}` and a branch growing `src/addons/one/` to 7 lines
- **WHEN** ship runs
- **THEN** it refuses naming `src/addons/one`; with `addons.mode: report` it reports the same line and does not refuse, and an unknown `addons.mode` refuses as a configuration error

#### Scenario: A feature branch cannot switch the total budget to report-only

- **GIVEN** a default branch whose `lockstep.yaml` sets `maintainability: {max_prod_lines: 5, total_mode: block}` and a feature branch that sets `total_mode: report` while growing production code to 6 lines
- **WHEN** ship runs
- **THEN** it reads `total_mode` from the default branch's `maintainability` section and refuses the branch

### Requirement: Refuse newly added evaluation or benchmark harnesses under src

Unless `checks.maintainability` on the remote default branch is `off` in `lockstep.yaml`, `ship` SHALL inspect newly added or renamed `.py` files (`--no-renames`) under `src/` and any top-level flat-layout Python package directory relative to the merge base with the remote default branch and SHALL refuse any newly added or renamed module whose stem matches `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` (or print a warning and continue when `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL NOT be refused.

Source: Brian, 2026-12-05, "yes" (banning new benchmark/evaluation harnesses from `src/` mechanically in `ship`); hardened 2026-12-06 via `/audit` (unprefixed stems and `--no-renames`).

#### Scenario: A newly added evaluation module under src is refused

- **GIVEN** a branch that adds `src/pkg/foo_evaluation_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: A newly added evaluation module under a flat-layout package is refused

- **GIVEN** a flat-layout Python repository (`pkg/__init__.py`) and a branch that adds `pkg/foo_benchmark_runner.py`
- **WHEN** ship runs
- **THEN** it refuses with the offending path before running the check, pushes nothing, and exits 1

#### Scenario: Unprefixed and renamed evaluation modules under src are refused

- **GIVEN** a branch that adds `src/pkg/evaluation.py` and `src/pkg/benchmark_runner.py` and renames `src/pkg/helper.py` to `src/pkg/helper_evaluation.py`
- **WHEN** ship runs
- **THEN** all three offending paths are refused before running the check, nothing is pushed, and ship exits 1

#### Scenario: A pre-existing evaluation module under src is not refused

- **GIVEN** a repository that already had `src/pkg/foo_evaluation_runner.py` on the base commit and a branch that edits another file
- **WHEN** ship runs
- **THEN** the eval-in-src gate passes

### Requirement: Run fast checks on a separate lane for doc-only branches

When `ship` runs with the default check command (`make check`), `SHIP_DOC_FAST` is not `0`, and every file changed between the default branch merge-base and `HEAD` is a doc-only path — a retired OpenSpec archive path (`openspec/changes/archive/...`), an immutable note or source record (`raw/sources/...` or `notes/...`), or a `.md`, `.txt`, or `.rst` file outside `tests/`, `template/`, and `openspec/` — `ship` SHALL route the check onto the separate lightweight check-slot pool (`check-slots-fast`, capacity `$SHIP_FAST_SLOTS`, default `4`, skipping the heavy `check-slots` queue and memory admission wait), running `make fast` when the repository `Makefile` defines a `fast:` target or keeping `make check` on the fast lane when no `fast:` target exists. Explicit `--check` commands, non-doc changes (including `openspec/specs/...`, active `openspec/changes/<name>/...`, `tests/...`, `template/...`, and code or config files outside `raw/sources/`, `notes/`, and `openspec/changes/archive/`), or `SHIP_DOC_FAST=0` SHALL run on the normal check path.

Source: Brian, 2026-12-06, "fix ship now" (solving multi-minute doc-only merge delays across repositories); updated Brian, 2026-12-06, "i apprve your recommendation" (broadening doc-only paths to retired OpenSpec archives, `raw/sources/`, `notes/`, `.txt`, `.rst`, and using the fast lane even without a `Makefile` `fast:` target).

#### Scenario: A doc-only branch with a Makefile fast target uses make fast on the fast slot lane

- **GIVEN** a clean branch changing only `.md` files outside `tests/` and `template/` in a repository whose `Makefile` declares `fast:`
- **WHEN** `ship` resolves the check command and runs the tree check
- **THEN** it selects `make fast` on the `check-slots-fast` lane without waiting on occupied heavy `check-slots`

#### Scenario: A branch changing a Python file or setting SHIP_DOC_FAST=0 uses the normal check

- **GIVEN** a branch that changes any non-`.md` file (or a `.md` file under `tests/` or `template/`), or a run with `SHIP_DOC_FAST=0` or a custom `--check`
- **WHEN** `ship` resolves the check command
- **THEN** it keeps the requested check command on the standard `check-slots` lane

#### Scenario: Doc-only archives, notes, raw sources, and repos without a fast target use the fast lane

- **GIVEN** a branch changing only `openspec/changes/archive/...`, `raw/sources/...`, `notes/...`, `.txt`, `.rst`, or `.md` files (including in a repository whose `Makefile` has no `fast:` target)
- **WHEN** `ship` resolves the check command
- **THEN** it routes to the `check-slots-fast` lane (using `make fast` when `fast:` exists and `make check` on the fast lane when `fast:` is absent), while active `openspec/changes/<name>/...`, `openspec/specs/...`, `tests/...`, `template/...`, and code or config files outside `openspec/changes/archive/`, `raw/sources/`, and `notes/` remain on the standard lane

### Requirement: Retry transient base-branch-modified merge races

When `gh pr merge --match-head-commit <head>` fails with output containing `Base branch was modified`, `ship` SHALL retry the exact same merge command (still pinned to `<head>`) up to `$SHIP_MERGE_RETRIES` times (default `2`) with `$SHIP_MERGE_RETRY_DELAY` seconds between attempts (default `2.0`). Any other merge error SHALL fail immediately without retrying.

Source: Brian, 2026-12-06, "fix ship now" (avoiding wasted full re-runs when another PR merges concurrently on disjoint files).

#### Scenario: A transient base-branch-modified error succeeds on retry

- **GIVEN** `gh pr merge` returns exit 1 with `Base branch was modified` on attempt 1 and exit 0 on attempt 2
- **WHEN** `ship` merges the pull request
- **THEN** it logs the retry, retries with the same `--match-head-commit`, and returns exit 0

#### Scenario: A non-transient merge error fails without retrying

- **GIVEN** `gh pr merge` returns exit 1 with a merge conflict error
- **WHEN** `ship` merges the pull request
- **THEN** it fails after one attempt without retrying

### Requirement: Skip duplicate pre-push lockstep-fast and pass PYTHONPATH to lane sweep

When `ship` pushes a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include `lockstep-fast`, `lockstep-full`, `lockstep`, and `lockstep-project` (preserving any existing exclusions and never excluding `secrets-push`). When `ship` invokes the worktree-cleanup add-on after a merge, it SHALL include the `src/` directory containing `lockstep` on `PYTHONPATH` so the add-on's launcher imports `aes_addons` from the same source tree as `ship` without `ModuleNotFoundError`.

Source: Brian, 2026-12-06, "fix ship now" (eliminating duplicate pre-push checks and fixing broken post-merge lane cleanup); updated Brian, 2026-12-06, "i apprve your recommendation" (excluding `lockstep-full` in addition to `lockstep-fast`); extended 2026-12-07 to `lockstep` and `lockstep-project` after PR `#1227` moved `lockstep init`'s hooks to `pre-push`.

#### Scenario: Ship push excludes lockstep-fast while preserving existing exclusions and secrets-push

- **GIVEN** an environment with existing `LEFTHOOK_EXCLUDE=other-job`
- **WHEN** `ship` builds the push environment
- **THEN** `LEFTHOOK_EXCLUDE` contains `other-job,lockstep-fast,lockstep-full,lockstep,lockstep-project` and does not exclude `secrets-push`

#### Scenario: Ship lane sweep environment includes the lockstep src root on PYTHONPATH

- **GIVEN** `ship.py` located under `<root>/src/lockstep/ship.py`
- **WHEN** `ship` builds the lane-sweep subprocess environment
- **THEN** `PYTHONPATH` starts with `<root>/src` so the add-on imports cleanly

### Requirement: Gate ship checks on memory admission and cap pytest xdist auto workers

Before acquiring a check slot for a non-fast repository check inside `ship`, `ship` SHALL wait while Linux reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0` percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure does not clear, so processes sleeping on memory pressure never hold a check slot. Setting `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0` disables the PSI check; missing `/proc` files are treated as clear. When invoking the repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set in the environment.

Source: Brian, 2026-12-06, "do all 4" (closing the gap where concurrent `ship` checks launched unbounded `pytest` workers and exhausted host swap); updated Brian, 2026-12-06, "i apprve your recommendation" (running memory admission before acquiring a check slot to eliminate slot deadlocks).

#### Scenario: Ship waits under memory pressure until available RAM recovers or times out

- **GIVEN** Linux memory pressure initially exceeds the configured `SHIP_MIN_MEM_GIB` or `SHIP_MAX_MEM_STALL` threshold and then clears on a later poll (or remains pressured past the wait budget)
- **WHEN** `ship` runs its memory admission wait before launching a check
- **THEN** it logs that it is deferring under memory pressure, returns `None` once pressure clears, and returns the pressure reason if the wait budget expires

#### Scenario: Ship check environment caps PYTEST_XDIST_AUTO_NUM_WORKERS without overriding explicit settings

- **GIVEN** an environment without `PYTEST_XDIST_AUTO_NUM_WORKERS` set, and a second environment where `PYTEST_XDIST_AUTO_NUM_WORKERS=6` is explicitly set
- **WHEN** `ship` builds the check subprocess environment
- **THEN** it sets `PYTEST_XDIST_AUTO_NUM_WORKERS` to `2` (or `SHIP_PYTEST_WORKERS`) when unset, and preserves `6` when explicitly set

#### Scenario: Memory pressure wait runs before acquiring a check slot

- **GIVEN** a non-fast tree check where `wait_for_memory` runs with `SHIP_CHECK_SLOTS=1`
- **WHEN** `ship` executes `_run_tree_check`
- **THEN** no `check-slots` lock file is held while `wait_for_memory` is executing, and the check slot is acquired only after memory admission clears

### Requirement: Enforce criteria delivery evidence and report row counts in ship

When a repository contains `criteria-list.json` at its root, `ship` SHALL read every declared criteria list (top-level `files` and each entry of `lists`), print one status summary line (`ship: criteria <built> built, <partly> partly, <not_built> not built[, <cut> cut]`), and SHALL refuse before running the check with nothing pushed if any active (non-`cut`) row whose status starts with `built` or `accepted` lacks a non-empty `surface_link` or lacks an independent `judged_by` (non-empty and not `self`, `builder`, or `author`). When the branch adds or updates any active row to `built` or `accepted` relative to the default branch merge base, `ship` SHALL also require a recorded cold-delivery audit receipt in `$SHIP_STATE_DIR/delivery.jsonl` (default `~/.local/state/ship/delivery.jsonl`) keyed on the SHA-256 of the declared criteria files at `HEAD`, recorded via `ship --record-delivery-check <sha> --by <auditor>` (or bypassed with `--delivery-override <reason>`, which logs the override). Repositories without `criteria-list.json`, or branches with no newly-`built` or newly-`accepted` rows and no unverified `built` or `accepted` rows, SHALL pass without requiring a receipt.

Source: Brian, 2026-12-07 (approving closing the `"accepted"` bypass in `delivery_gate.py`); earlier Brian, 2026-12-06 (`"proceed"`, wiring mechanical `criteria-list.json` delivery evidence and content-hashed cold-auditor receipts into AES canonical `ship`).

#### Scenario: Ship prints criteria counts and refuses built rows missing surface link or independent judge

- **GIVEN** a repository with `criteria-list.json` declaring a list containing a `built` row with no `surface_link` or with `judged_by: "self"`
- **WHEN** `ship` runs on the branch
- **THEN** it prints the criteria status counts, refuses before running the check naming the offending row ID, pushes nothing, and exits 1

#### Scenario: Ship refuses newly built rows until a content-hashed delivery check receipt is recorded

- **GIVEN** a branch that updates a criteria row to `built` with a valid `surface_link` and `judged_by: "delivery-auditor"`
- **WHEN** `ship` runs without a recorded delivery receipt, then `ship --record-delivery-check <head> --by delivery-auditor` runs, then `ship` runs again
- **THEN** the first `ship` exits 1 naming the record command, recording the check exits 0, and the second `ship` passes the delivery gate (and `--delivery-override` logs and proceeds)

#### Scenario: Accepted status rows require the same delivery evidence and receipt as built rows

- **GIVEN** a repository with `criteria-list.json` declaring a list containing an active `"accepted"` row missing `surface_link` or independent `judged_by`, and separately an `"accepted"` row with valid evidence before and after recording a cold-delivery receipt
- **WHEN** `ship` runs on the branch
- **THEN** missing evidence refuses before running the check, valid evidence without a receipt refuses until `ship --record-delivery-check <head> --by <auditor>` runs, and after recording the receipt `ship` passes the delivery gate

#### Scenario: Repositories without criteria-list.json or without built rows skip receipt enforcement

- **GIVEN** a repository without `criteria-list.json`, or a branch whose `criteria-list.json` rows are only `not built`, `unproven`, `partly`, or `cut`
- **WHEN** `ship` runs
- **THEN** the delivery gate passes without requiring a delivery check receipt

### Requirement: Opt-in pre-implementation intent-alignment check in ship

`ship` SHALL read `planning.intent_check` (`off`, `warn`, or `block`, defaulting to `warn` when absent) from `lockstep.yaml` on the default branch at `origin` (never from the branch being shipped), executing zero LLM calls in `make check` or `ship` and running in gate order only after earlier planning gates pass. When `planning.intent_check` is `off`, `ship` SHALL skip the gate and record outcome `off` in `planning-verdicts/*.jsonl`. When `warn` or `block`, `ship` SHALL inspect every added or modified (`-z --no-renames --diff-filter=AM`, handling non-ASCII/special paths and renames without fail-open while excluding pure deletions) `openspec/changes/**/proposal.md` file since the merge base with the default branch; when none changed, it SHALL record outcome `skipped` and proceed. For each added or modified `proposal.md` (decoded with `utf-8-sig` and parsed outside fenced code blocks), `ship` SHALL require a non-empty `## Verbatim request` section, a non-empty `## Shortcuts / Left Out` section, and a matching content-hashed independent cold-read receipt in `$SHIP_STATE_DIR/intent.jsonl` recorded by `ship --record-intent-check <sha> --by <reviewer>` (refusing `self`, `builder`, `author`, or `implementer`, normalizing `archive/YYYY-MM-DD-` paths so pre-implementation receipts survive both rebases and `openspec archive` while any content edit invalidates them, and reporting `OSError` cleanly without a traceback). Under `warn`, missing sections or a missing receipt SHALL print a `ship: warning: intent check:` line, record outcome `warn`, and allow the merge; under `block`, `ship` SHALL refuse with nothing pushed and record outcome `refuse` unless `--intent-override "<reason>"` is given (which records the override in `intent.jsonl`, logs outcome `warn` with an `override:` reason in `planning-verdicts/*.jsonl`, and proceeds).

Source: Brian, 2026-12-07 ("why nto jsut turn it on everythwere?" and "yeah do it", defaulting `planning.intent_check` to `warn` everywhere while keeping `off` opt-out); earlier Brian, 2026-12-06 ("i apprve all yoru recomemdnaitons" on 5A).

#### Scenario: Missing proposal sections or cold-read receipt warns under warn mode and refuses under block mode

- **GIVEN** a branch adding an OpenSpec `proposal.md` lacking `## Verbatim request` or `## Shortcuts / Left Out` (or hiding them only inside fenced code blocks, or renaming+editing a proposal) or lacking a recorded cold-read receipt
- **WHEN** `ship` runs with `planning.intent_check` unset or `warn` on the default branch, and then with `planning.intent_check: block`
- **THEN** unset/`warn` prints a warning, records outcome `warn`, and merges; `block` refuses with nothing pushed, names the missing sections or receipt command, and records outcome `refuse`

#### Scenario: Recorded cold-read intent check passes merge and survives rebase until proposal changes

- **GIVEN** a branch adding an OpenSpec `proposal.md` (including with a UTF-8 BOM) with non-empty `## Verbatim request` and `## Shortcuts / Left Out` sections and `planning.intent_check: block` on the default branch
- **WHEN** `ship --record-intent-check HEAD --by intent-reviewer` runs, the change is archived (`openspec/changes/archive/YYYY-MM-DD-<name>/proposal.md`) and rebased onto a moved default branch, `ship` runs, and then `proposal.md` is edited without re-recording
- **THEN** the recorded receipt passes after both `openspec archive` and rebase, and editing `proposal.md` invalidates the receipt and refuses until re-recorded

#### Scenario: Self-reviewer is refused and override records the bypass reason

- **GIVEN** a branch adding an OpenSpec `proposal.md` with `planning.intent_check: block`
- **WHEN** `ship --record-intent-check HEAD --by self` runs, and then `ship --intent-override "urgent fix"` runs without a receipt
- **THEN** `--by self` exits non-zero without recording a receipt, and `--intent-override` merges, appends the override reason to `intent.jsonl`, and records outcome `warn` with `override:` in `planning-verdicts/*.jsonl`

#### Scenario: Off mode and pure archive-deletion commits skip the intent check

- **GIVEN** a repository with `planning.intent_check: off`, and separately a repository with `planning.intent_check: block` whose branch only deletes a merged `openspec/changes/archive/<name>/proposal.md`
- **WHEN** `ship` runs on each branch
- **THEN** `off` records outcome `off` and merges, and pure archive deletion records outcome `skipped` and merges without requiring a receipt

### Requirement: Rebase and recheck when the default branch moves during the check

After the repository check passes and before pushing or merging, `ship` SHALL probe the remote default branch tip SHA (`git ls-remote origin refs/heads/<default>`). When the initial fetch failed and the probe cannot reach `origin`, `ship` SHALL preserve the existing offline behavior and proceed; when `origin` was reachable initially and the post-check probe fails, `ship` SHALL refuse with nothing pushed. When the remote default tip equals the default tip recorded before the check or is already an ancestor of `HEAD`, `ship` SHALL log that post-check freshness verified the default branch unchanged and proceed directly to merge without extra rebasing or re-checking. When the remote default tip moved ahead and is not an ancestor of `HEAD`, `ship` SHALL perform at most one (`MAX_POST_CHECK_REBASE = 1`) post-check catch-up rebase inside `privacy_gate.keeping_reads`, verify that the moved default tip is now an ancestor of the new `HEAD` (refusing with nothing pushed if rebasing conflicted, failed, or was skipped because the branch is already on the remote), re-run pre-check and privacy gates on the rebased `HEAD`, re-run the repository check on the rebased `HEAD`, and probe the remote default tip once more. If the remote default tip moved again after that single retry, `ship` SHALL refuse with nothing pushed, naming the moved SHA and instructing the caller to re-run `ship`.

Source: Brian, 2026-12-07, approving closing the concurrent-merge TOCTOU race between `catch_up()` and `_merge()` in `ship`.

#### Scenario: Remote default unchanged during check merges after one check

- **GIVEN** a clean feature branch up to date with `origin/main` whose remote default branch does not advance while the check runs
- **WHEN** `ship` runs
- **THEN** the post-check freshness probe logs that `origin/main` is unchanged, the check runs once, and `ship` merges the checked commit and exits 0

#### Scenario: Remote default advancing during check triggers one rebase and recheck before merge

- **GIVEN** a clean feature branch up to date with `origin/main` whose check command simulates another merge advancing `origin/main` on a disjoint file
- **WHEN** `ship` runs
- **THEN** `ship` detects the advance after the first check, rebases onto the new `origin/main`, re-runs the check on the rebased commit, merges the newly checked rebased commit, and exits 0

#### Scenario: Conflicting default branch advance during check aborts rebase and refuses merge

- **GIVEN** a clean feature branch whose check command simulates `origin/main` advancing with a conflicting edit to the same file
- **WHEN** `ship` runs
- **THEN** `ship` aborts the post-check rebase, leaves the branch clean at its earlier commit, pushes nothing, and exits 1 naming the conflicting path

#### Scenario: Remote default advancing again after the retry refuses merge with nothing pushed

- **GIVEN** a clean feature branch whose check command advances `origin/main` during the initial check and advances `origin/main` a second time during the retry check
- **WHEN** `ship` runs
- **THEN** `ship` refuses after the single retry without looping, prints the moved SHA and instructs to re-run `ship`, pushes nothing, and exits 1

#### Scenario: Pushed branch whose default branch advances during check refuses merge with nothing pushed

- **GIVEN** a clean feature branch already pushed to `origin` whose check command advances `origin/main` on a disjoint file
- **WHEN** `ship` runs
- **THEN** `ship` does not force-rebase the remote branch and refuses the stale merge with nothing newly pushed or merged, exiting 1

### Requirement: Enforce SHA-bound Cold-Start UX Critic receipt for structural UI changes

Before running the repository check, `ship` SHALL inspect files added or modified since the merge base with the default branch (`origin/main..HEAD`, or all tracked files at `HEAD` when no merge base exists) for structural frontend UI source files: `*.tsx`, `*.jsx`, `*.vue`, `*.svelte`, `ui/src/**/*.js`, `ui/src/**/*.ts`, `workbench/frontend/src/**/*.ts`, or `workbench/frontend/src/**/*.js`, excluding test files (`*.test.*`, `*.spec.*`, `*.stories.*`, `__tests__/`), style-only files (`*.css`, `*.scss`), and generated type or schema files (`types/api.ts`, `openapi.json`, `*.d.ts`). When no structural UI files changed, `ship` SHALL print `ship: ui-critic check: skipped (no structural UI files changed)` and proceed. When at least one structural UI file changed, `ship` SHALL require a recorded Cold-Start UX Critic `PASS` receipt in `$SHIP_STATE_DIR/ui_critic.jsonl` (default `~/.local/state/ship/ui_critic.jsonl`) scoped to the repository origin and bound to the exact `HEAD` commit SHA, recorded via `ship --record-ui-critic <sha> --by <reviewer>` (refusing empty or self-reviewer names `self`, `builder`, `author`, `implementer`). When a receipt matches `HEAD`, `ship` SHALL print `ship: ui-critic check: recorded for <short_sha> (by <reviewer>)` and proceed; when no receipt matches `HEAD` (including after a new commit advances `HEAD` past an earlier receipt), `ship` SHALL block the merge with exit code 1, push nothing, and print an actionable message naming the changed UI file count, sample paths, `ship --record-ui-critic <head_sha> --by cold-start-ux-critic`, and `--ui-critic-override "<reason>"`. Passing `--ui-critic-override "<reason>"` SHALL record the override in `ui_critic.jsonl`, log the override, and allow `ship` to proceed.

Source: inferred by agent from coordinator task brief (Lane A: `ship` SHA-Bound UI Critic Gate Builder, 2026-12-08).

#### Scenario: Non-UI, test-only, CSS-only, and generated-type diffs skip the UI critic gate

- **GIVEN** branches modifying only Python/Markdown files, frontend test/story files (`*.test.tsx`, `*.spec.tsx`, `*.stories.tsx`, `__tests__/*.tsx`), stylesheets (`*.css`, `*.scss`), or generated schema/type files (`types/api.ts`, `openapi.json`, `*.d.ts`)
- **WHEN** `ship` runs on each branch without a UI critic receipt
- **THEN** `ship` prints `ship: ui-critic check: skipped (no structural UI files changed)` and merges with exit code 0

#### Scenario: Structural UI diff without a receipt blocks ship with an actionable message

- **GIVEN** a branch adding or modifying a structural frontend UI source file (such as `ui/src/App.tsx`) with no recorded UI critic receipt for `HEAD`
- **WHEN** `ship` runs
- **THEN** `ship` exits with code 1, pushes nothing, and prints `ship: blocked: structural UI files changed` along with the exact `ship --record-ui-critic <head_sha> --by cold-start-ux-critic` command and `--ui-critic-override` escape hatch

#### Scenario: Recording a UI critic receipt passes ship for that exact commit SHA

- **GIVEN** a branch with a structural UI change and an independent reviewer receipt recorded via `ship --record-ui-critic <head_sha> --by cold-start-ux-critic`
- **WHEN** `ship` runs on that exact `HEAD` commit (and when `--record-ui-critic` is attempted with `--by self` or without `--by`)
- **THEN** self-reviewer and missing-`--by` attempts fail without writing a receipt, while the independent receipt lets `ship` print `ship: ui-critic check: recorded for <short_sha> (by cold-start-ux-critic)` and merge with exit code 0

#### Scenario: A new commit after recording invalidates the earlier UI critic receipt

- **GIVEN** a branch with a structural UI change whose previous commit has a recorded UI critic receipt, followed by a new commit advancing `HEAD`
- **WHEN** `ship` runs on the new `HEAD`
- **THEN** the earlier SHA receipt does not match the new `HEAD`, `ship` blocks with exit code 1 naming the new `HEAD` SHA, and re-recording for the new `HEAD` allows `ship` to proceed

#### Scenario: Explicit UI critic override logs the reason and allows ship to proceed

- **GIVEN** a branch with a structural UI change and no recorded UI critic receipt
- **WHEN** `ship` runs with `--ui-critic-override "emergency hotfix"`
- **THEN** `ship` appends an override record to `ui_critic.jsonl`, logs the override, and merges with exit code 0

### Requirement: Ship runs the deletion guards against the merge base

Before the planning gates and the check, `ship` SHALL run the contract lock and criteria coverage in-process with
`--repo` the repository and `--base` the commit where the branch left the default branch. It SHALL refuse the merge,
pushing nothing, when either guard exits 1 (showing what it printed), when either exits 2 or raises (saying the guard
could not run, which is not a verdict), and when git cannot name a merge base. A repository with no contract test and
no opted-in criteria list SHALL pass silently. No `checks:` setting SHALL turn this gate off, and it SHALL run on every
`ship`, whether or not the tree check is reused from an earlier pass.

Source: Brian, 2026-12-08: "go", approving "`ship` runs the deletion checks at merge time" after the 2026-12-08 history
backtest showed the guards ran only as commit hooks. Refusing on a missing merge base and having no off switch are
inferred by agent (ignorance cannot render green; a per-repository off switch would let the guard be skipped). The
guards' own requirements below moved here from `code2-workspace` on 2026-12-08 and keep their original sources.

#### Scenario: Deleting a contract test is refused at merge

- **GIVEN** a branch that deletes a test function from a contract test file present at the merge base, with no approval comment
- **WHEN** `ship` runs
- **THEN** it exits 1 before the check, names the test, and pushes nothing

#### Scenario: An approved contract change merges

- **GIVEN** the same deletion with a new `# CONTRACT-CHANGE: "<quote>" (YYYY-MM-DD)` comment
- **WHEN** `ship` runs
- **THEN** it merges

#### Scenario: A repository without guarded files merges silently

- **GIVEN** a branch in a repository with no contract test and no `criteria-list.json`
- **WHEN** `ship` runs
- **THEN** it merges and prints no deletion-guard refusal

#### Scenario: No merge base refuses

- **GIVEN** a branch whose merge base with the default branch git cannot find
- **WHEN** `ship` runs
- **THEN** it exits 1 saying the deletion guards could not run, and pushes nothing

### Requirement: Lock applies only when contract tests exist

`lockstep contract-lock` (`src/lockstep/contract_lock.py`) SHALL inspect user-visible contract test files matching `tests/test_user_contract.py`,
`tests/test_user_contract_*.py`, or `tests/user_contract.spec.{js,mjs,ts}` (at any subdirectory depth). In a repository
with no such file at either the base revision (`HEAD`, or `--base REF`) or the current working tree/index, it SHALL
exit 0 and print nothing. A `--base` that does not resolve to a commit SHALL exit 2, never pass.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`, `agents/rule-sources.md`).
Silent opt-in when no contract test exists is inferred by agent so repositories adopt it incrementally.

#### Scenario: Repository without contract tests is silent

- **GIVEN** a git repository with ordinary unit tests and no `test_user_contract*` or `user_contract.spec.*` file
- **WHEN** `lockstep contract-lock` runs
- **THEN** it exits 0 and prints nothing

#### Scenario: Adding a first contract test file passes

- **GIVEN** a git repository with no contract test file at base and a newly added `tests/test_user_contract.py`
- **WHEN** `lockstep contract-lock` runs
- **THEN** it exits 0

#### Scenario: A base that is not a commit cannot pass the contract lock

- **GIVEN** a repository
- **WHEN** the contract lock runs with `--base ""` or `--base no-such-ref`
- **THEN** it exits 2 saying it cannot run

### Requirement: New contract tests and stronger assertions pass

When a contract test file already exists at the base revision, `lockstep contract-lock` SHALL allow adding new
`test_*` functions (Python) or `test(...)`/`it(...)` cases (JS/TS), adding helper code outside existing test functions,
and appending additional `assert` or `expect` statements to an existing contract test while keeping all prior
statements intact.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`: agents can freely add
contract tests and refactor underneath them, but cannot silently weaken existing ones).

#### Scenario: Adding a new test and appending an assertion both pass

- **GIVEN** a committed `tests/test_user_contract.py` with `test_research_question_visible`
- **WHEN** a new `test_desktop_layout` function is added and an extra `assert` is appended to `test_research_question_visible`
- **THEN** `lockstep contract-lock` exits 0

### Requirement: Deleting or weakening a contract test requires dated approval

Compared against the base revision (`HEAD` or `--base REF`), `lockstep contract-lock` SHALL exit 1, naming the file
and test name, whenever an existing contract test file is deleted, an existing `test_*` function (Python) or
`test(...)`/`it(...)` case (JS/TS) is deleted or renamed, an existing test is newly marked skipped or expected-fail
(`skip`, `skipif`, `xfail`, `pytest.skip`, `test.skip`, `it.skip`), or any existing statement inside an existing
contract test is modified or removed — unless the current file adds a new dated approval comment
(`# CONTRACT-CUT: "<quote>" (YYYY-MM-DD)` or `# CONTRACT-CHANGE: "<quote>" (YYYY-MM-DD)` in Python;
`// CONTRACT-CUT:` or `// CONTRACT-CHANGE:` in JS/TS) with a non-empty quote and valid ISO date that was not present at
the base revision. Deleting an entire contract file requires a matching approval comment in a remaining contract file
or an explicit `--allow-file-delete-record` retirement doc under `docs/retired/` naming the deleted file, a non-empty
quote, and a valid ISO date.

Source: Brian, 2026-12-04: "i approve your recommendations" (Policy `user-contract-lock`). Exact comment syntax and
AST comparison mechanics are inferred by agent.

#### Scenario: Deleting or weakening an existing test is refused

- **GIVEN** a committed `tests/test_user_contract.py` with two test functions
- **WHEN** one function is deleted and the other has an assertion removed without an approval comment
- **THEN** `lockstep contract-lock` exits 1 and names both tests

#### Scenario: Skipping an existing contract test is refused

- **GIVEN** a committed `tests/test_user_contract.py` with `test_nav_works`
- **WHEN** `@pytest.mark.skip` is added to `test_nav_works` without an approval comment
- **THEN** `lockstep contract-lock` exits 1 and names `test_nav_works`

#### Scenario: Changing a contract test with a quoted dated approval passes

- **GIVEN** a committed `tests/test_user_contract.py` with `test_header_layout`
- **WHEN** `test_header_layout` is modified with a new `# CONTRACT-CHANGE: "switch to Option A" (2026-12-04)` comment
- **THEN** `lockstep contract-lock` exits 0

#### Scenario: Deleting a contract file without a retirement record is refused

- **GIVEN** a committed `tests/test_user_contract.py`
- **WHEN** the file is deleted with no `docs/retired/` record quoting approval
- **THEN** `lockstep contract-lock` exits 1 and names `tests/test_user_contract.py`

#### Scenario: JS contract spec weakening is refused unless approved

- **GIVEN** a committed `tests/user_contract.spec.ts` with a `test("desktop nav", ...)` case
- **WHEN** the case is changed to `test.skip(...)` without a `// CONTRACT-CHANGE:` comment, then approved with one
- **THEN** the unapproved change exits 1 and the approved change exits 0

### Requirement: Coverage is opted into for each list

A project's root `criteria-list.json` SHALL be able to declare more than one list: the list in its top-level keys and
each entry of its `lists` array. `lockstep criteria-coverage` (`src/lockstep/criteria_coverage.py`) SHALL check only a list that has `"coverage": true`,
and SHALL exit 0 and print nothing in a folder with no `criteria-list.json` or no such list. With `--repo DIR --list
FILE` it SHALL check that rows file against that folder's specs whether or not it is declared, writing nothing. A `--base` that does not resolve to a commit SHALL exit 2, never pass.

Source: Brian, 2026-11-28: "yes" to "Adopt these four changes for all projects?" (`agents/rule-sources.md`, Policy
`requirements-list-covered`). Opt-in per list is inferred by agent, so an existing frozen list does not start refusing
commits.

#### Scenario: No opted-in list is silent

- **GIVEN** a folder with no `criteria-list.json`, and one whose declared list has no `coverage` key and rows that name no requirement
- **WHEN** the check runs
- **THEN** it exits 0 and prints nothing

#### Scenario: A second list is checked beside an unchecked one

- **GIVEN** a declaration with an unchecked top-level list and a `lists` entry with `coverage` true and an uncovered row
- **WHEN** the check runs
- **THEN** it exits 1, naming that row and no row of the top-level list

#### Scenario: A named list file is tried by hand

- **GIVEN** an undeclared rows file with an uncovered row
- **WHEN** the check runs with `--list` naming it
- **THEN** it exits 1 and names the row

### Requirement: Every listed item has a written requirement or an approved cut

For each checked list the check SHALL exit 1, naming the file and row id, unless each row has an id unique in its
list, its `criterion` words, where they were said (`source` or `said`), and either `covered_by`, a non-empty array of
`<capability>/<requirement>` IDs each defined by a `### Requirement:` heading in `openspec/specs/<capability>/spec.md`
or in an open change's spec delta, or `cut`, an object with a non-empty `quote` and a `YYYY-MM-DD` `date`. A heading
in a code fence, in an archived change or under `## REMOVED Requirements` SHALL NOT count, and a requirement an open
change removes SHALL NOT count. A list with no rows, or a list file that is missing or not valid JSON, SHALL fail. The
check SHALL NOT judge what any text means.

Source: Brian, 2026-11-28: "Every item needs a written requirement behind it, or his quoted words (with date)
approving a cut or change. Otherwise the commit is refused" (approved with "yes"; Policy `requirements-list-covered`).

#### Scenario: A covered row passes

- **GIVEN** rows naming a requirement in a spec and one in an open change's delta
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: A requirement that does not exist is refused

- **GIVEN** a row with no `covered_by`, one naming an unknown ID, one naming an ID that only an archived change or a code fence holds, and one naming a requirement an open change removes
- **WHEN** the check runs
- **THEN** it exits 1 and names all four rows

#### Scenario: A cut needs a quote and a date

- **GIVEN** a row cut with a quote and a date, and rows cut with an empty quote or no valid date
- **WHEN** the check runs
- **THEN** it exits 1 naming only the incomplete cuts

#### Scenario: A row without its words or its place is refused

- **GIVEN** a covered row with no `source`, one with no `criterion`, and two rows with one id
- **WHEN** the check runs
- **THEN** it exits 1 and names each fault

### Requirement: A recorded item is not dropped or reworded silently

In declaration mode the check SHALL compare the checked rows with those at the base revision (`HEAD`, or `--base
REF`) and exit 1 for a row whose id and words are no longer in any checked list, including a list whose `coverage` was
turned off or removed, unless the row with that id in the same file carries a `cut` or `changed` record (quote and
date) that the base row did not. A row that already
carried a valid `cut` at the base MAY be removed, which is how a list is retired.

Source: Brian, 2026-11-28, the same approval: "his quoted words (with date) approving a cut or change". Comparing with
the base revision is inferred by agent: without it, deleting the row would pass.

#### Scenario: A deleted or reworded row is refused

- **GIVEN** a committed list, then one row deleted and another reworded without a record
- **WHEN** the check runs
- **THEN** it exits 1 and names both

#### Scenario: A reworded row with a new quote passes

- **GIVEN** a committed row, reworded with a `changed` quote and date and still covered
- **WHEN** the check runs
- **THEN** it exits 0

#### Scenario: A list whose rows were all cut may be removed

- **GIVEN** a committed checked list whose every row carries a valid `cut`
- **WHEN** the list and its declaration are removed
- **THEN** the check exits 0

#### Scenario: Turning coverage off is refused

- **GIVEN** a committed checked list whose `coverage` is then removed
- **WHEN** the check runs
- **THEN** it exits 1

#### Scenario: A base that is not a commit cannot pass criteria coverage

- **GIVEN** a committed opted-in list
- **WHEN** criteria coverage runs with `--base ""` or `--base no-such-ref`
- **THEN** it exits 2

### Requirement: Report a merge check that overruns its time budget and name its slow steps

`ship` SHALL time the repository check (the check command only, after any check-slot wait and environment setup) against `ship.check_budget` in `lockstep.yaml` on the remote default branch: `seconds` (a positive number, default `120`) and `mode` (`off`, `report` or `block`, default `report`). A feature branch SHALL NOT change its own budget. While the check runs, `ship` SHALL stamp each output line with its arrival time. When the check takes longer than `seconds`, `ship` SHALL print and log `ship: check budget exceeded: <N> s against <budget> s` followed by the three longest silent gaps over 5 s, each as the seconds and the output line that preceded the gap (the step that was running). In `report` mode the merge goes on. In `block` mode a check that passed but overran SHALL be refused with nothing pushed and its pass SHALL NOT be recorded, so the next `ship` runs the check again. `off` SHALL skip the report. A `ship.check_budget` that is not a mapping, has an unknown key, a non-positive `seconds` or an unknown `mode` SHALL refuse the merge, naming the setting.

Source: Brian, 2026-12-09, approval of the merge-check speed plan ("Give each repository a time budget for its merge check. Anything slower is a bug to fix."); report-not-block default inferred by agent.

#### Scenario: A slow check is reported and names the slow step

- **GIVEN** a repository whose default branch sets `ship.check_budget` to 1 s in `report` mode and a check that prints a line and then runs 7 s silently
- **WHEN** ship runs the check
- **THEN** the log holds `ship: check budget exceeded:` naming the printed line as the slow step, and the merge goes on

#### Scenario: Block mode refuses a passing slow check

- **GIVEN** `mode: block` and a check that passes in more than its budget
- **WHEN** ship runs the check
- **THEN** ship refuses with nothing pushed and the pass is not recorded

#### Scenario: A branch cannot loosen its own budget

- **GIVEN** a branch that raises `seconds` and sets `mode: off` in its own `lockstep.yaml`
- **WHEN** ship runs the check
- **THEN** the default branch's budget still applies

### Requirement: Refuse a malformed check budget at the merge that adds it

`ship` SHALL validate the `ship.check_budget` in the branch's own `lockstep.yaml` with the same rules as the
default branch's value, and SHALL refuse the merge, with nothing pushed, when the branch's value is
malformed; it SHALL NOT fall back to report mode. The refusal SHALL name `ship.check_budget`, the offending key or value, and the expected shape (`seconds` a positive number, `mode` one of `off`, `report`, `block`).

Source: aes_20261209 session request, 2026-12-09 (malformed budget must be refused where it is added, never treated as report mode)

#### Scenario: A malformed branch value is refused

- **GIVEN** a branch whose `lockstep.yaml` holds `ship.check_budget: {seconds: -5, mode: sometimes}`
- **WHEN** `ship` runs the check
- **THEN** it refuses with a message naming `ship.check_budget` and its expected shape, and pushes nothing

#### Scenario: A malformed default-branch value is refused with its shape

- **GIVEN** the default branch holds a malformed `ship.check_budget`
- **WHEN** `ship` runs the check
- **THEN** it refuses naming `ship.check_budget` and the expected shape

### Requirement: A lockstep.yaml-only change may repair a malformed default-branch check budget

When the default branch's `ship.check_budget` is malformed, `ship` SHALL accept a change that touches only
`lockstep.yaml` and whose own `ship.check_budget` is valid, SHALL enforce that valid value for that one
merge, and SHALL print that the merge is a repair. Any other change SHALL stay refused, and there SHALL be
no bypass switch.

Source: aes_20261209 session request, 2026-12-09 (same pattern as a plan repair never being refused)

#### Scenario: A lockstep.yaml-only repair merges

- **GIVEN** the default branch holds a malformed `ship.check_budget` and the branch changes only `lockstep.yaml` to a valid one
- **WHEN** `ship` runs the check
- **THEN** it does not refuse for the budget and prints that the merge is a repair

#### Scenario: Another change stays refused while the budget is malformed

- **GIVEN** the default branch holds a malformed `ship.check_budget` and the branch changes another file too
- **WHEN** `ship` runs the check
- **THEN** it refuses naming `ship.check_budget` and its expected shape

### Requirement: ship chooses the repository's own check

When `--check` is not given, `ship` SHALL run, in this order: `ship.check` (a non-empty text command) from `lockstep.yaml` on the default branch at `origin`, never the branch being shipped; else `make check` when the repository's Makefile has a `check` target; else it SHALL refuse the merge, with nothing pushed, saying how to add the committed setting (`ship: {check: "<command>"}` in `lockstep.yaml`, merged to the default branch). When `--check` is given and the repository has no check (neither of those two) and `ship.check_override` is `block`, `ship` SHALL refuse the merge with nothing pushed, telling the agent to add `ship.check` to `lockstep.yaml` (or a Makefile `check` target) in this change, except when the branch being shipped itself sets `ship.check` in its own `lockstep.yaml` and the flag equals that command (the bootstrap path; a branch that adds a Makefile `check` target already counts as having the Makefile check, so `--check "make check"` or no flag runs it). Under `warn` or `off`, a `--check` where the repository has no check SHALL run the flag. A `ship.check` that is not a non-empty text, or an unknown `ship.check_override`, SHALL refuse the merge naming the setting; other keys under `ship:` SHALL be tolerated. The doc-only fast lane SHALL apply on top of whichever command was chosen.

Source: Brian, 2026-12-09, agreement to the rollout order (a)-(d) in aes-direction.md, open question 6; the refusal of a flag with no repository check and its bootstrap path, Brian, 2026-12-10 ("i want all fo thee done", approving step 0(c) and (d)).

#### Scenario: The committed setting is used

- **GIVEN** the default branch sets `ship.check` to a command
- **WHEN** `ship` runs with no `--check`
- **THEN** it runs that command and prints and logs that it came from the committed setting

#### Scenario: Without a setting the Makefile check is used

- **GIVEN** no `ship.check` and a Makefile with a `check` target
- **WHEN** `ship` runs with no `--check`
- **THEN** it runs `make check`

#### Scenario: With neither, ship refuses

- **GIVEN** no `ship.check` and no Makefile `check` target
- **WHEN** `ship` runs with no `--check`
- **THEN** it refuses, pushes nothing, and says how to add `ship.check`

#### Scenario: A branch cannot choose its own check

- **GIVEN** a branch whose `lockstep.yaml` sets `ship.check` but the default branch does not
- **WHEN** `ship` runs with no `--check`
- **THEN** the branch's setting is ignored

#### Scenario: A flag where the repository has no check is refused

- **GIVEN** no `ship.check`, no Makefile `check` target and no `ship.check_override` setting
- **WHEN** `ship --check <command>` runs
- **THEN** it refuses, the command does not run, nothing is pushed, and the message says to add `ship.check` in this change

#### Scenario: A branch that adds its own check ships with it

- **GIVEN** no check on the default branch and a branch whose `lockstep.yaml` sets `ship.check` to a command
- **WHEN** `ship --check <that command>` runs
- **THEN** the command runs, the merge proceeds, and the record names source `branch`

#### Scenario: A flag that differs from the added check is refused

- **GIVEN** no check on the default branch and a branch whose `lockstep.yaml` sets `ship.check` to one command
- **WHEN** `ship --check <another command>` runs
- **THEN** it refuses and nothing is pushed

#### Scenario: A branch that adds a Makefile check ships with make check

- **GIVEN** no check on the default branch and a branch that adds a Makefile `check` target
- **WHEN** `ship --check "make check"` runs
- **THEN** `make check` runs and the merge proceeds

#### Scenario: Warn mode runs a flag where the repository has no check

- **GIVEN** no repository check and `ship.check_override: warn` on the default branch
- **WHEN** `ship --check <command>` runs
- **THEN** the command runs and the merge proceeds

### Requirement: A check flag that differs from the repository's check follows ship.check_override

When `--check` names a command that differs from the one chosen in "ship chooses the repository's own check" (the committed setting, else `make check`), `ship` SHALL follow `ship.check_override` from the default branch: `off` runs the flag silently, `warn` prints and logs one warning line and runs the flag, `block` (the default when absent) refuses the merge with nothing pushed and names the repository's check and the committed settings to change. A `--check` equal to the chosen command is not an override; a `--check` where no repository check exists follows "ship chooses the repository's own check". There SHALL be no environment-variable switch.

Source: Brian, 2026-12-09, same agreement; the `block` default, Brian, 2026-12-10 ("i want all fo thee done", step 0(d)) after the replay of rollout step (c).

#### Scenario: Off mode runs the flag silently

- **GIVEN** a committed check and `ship.check_override: off`
- **WHEN** `ship --check <other>` runs
- **THEN** the other command runs and no warning is printed

#### Scenario: Warn mode warns and runs the flag

- **GIVEN** a committed check and `ship.check_override: warn`
- **WHEN** `ship --check <other>` runs
- **THEN** one warning line names both commands and the other command runs

#### Scenario: Block mode refuses a differing flag

- **GIVEN** a committed check and `ship.check_override: block`
- **WHEN** `ship --check true` runs
- **THEN** ship refuses, the flag's command does not run, and nothing is pushed

#### Scenario: Without a setting a differing flag is refused

- **GIVEN** a committed check and no `ship.check_override`
- **WHEN** `ship --check <other>` runs
- **THEN** ship refuses and nothing is pushed

### Requirement: Every ship run records which check it used

For every run that reaches the check choice, `ship` SHALL print and log which check it used and where it came from (`committed`, `makefile`, `flag`, or `branch` for the bootstrap path), and SHALL append one line to `planning-verdicts/<date>.jsonl` (gate `check-choice`) holding `check`, `check_source`, `committed_check` (the repository's own check, or null) and `flag_overrode_check` (true when a flag differed from it), with the override mode and outcome (`pass`, `warn`, `refuse` or `off`). `scripts/replay_check_choice.py` SHALL replay those lines through the same decision code `ship` uses, under a given override mode, and print each run that would now be refused.

Source: Brian, 2026-12-09, same agreement ("logging that step (c) will need"); the replay script, Brian, 2026-12-10 (step 0(c)).

#### Scenario: The record names the check and its source

- **GIVEN** a run with a committed check and a differing flag in `warn` mode
- **WHEN** ship runs
- **THEN** the record holds the flag as `check`, source `flag`, the committed command, and `flag_overrode_check: true`

#### Scenario: The replay lists runs the new default would refuse

- **GIVEN** log lines for a typed check with no repository check, a run of the committed check, and a differing flag
- **WHEN** the replay runs under `block`
- **THEN** it lists the first and third as refused and the second as passing

### Requirement: Ship regenerates stale generated pages before the check

Before the check, when `lockstep.yaml` exists on the default branch at `origin` and `ship.regenerate` is not `off` (`on` is the default), `ship` SHALL run the regenerate command (`uv run lockstep check project`, fixed in AES code with no environment override) on the clean tree. When it exits 0 and changed only generated text, `ship` SHALL commit exactly those files in one commit before the privacy read, the gates and the check see the head, and SHALL print the paths and the commit's short ID. Generated text is a whole file under `generated/`, `docs/status.md` or `docs/links.json`, or a marked generated block inside another file: a `Requirement text (generated):` docstring block, a `<!-- lockstep status -->` (or older `code2check status`) block, a `<!-- lockstep facts: ID -->` block, or the `<!-- lockstep:specs:start -->` block. A file whose text outside those blocks differs after the run, ignoring blank lines, and any other new or deleted file SHALL be refused naming the files. A regenerate command that exits non-zero SHALL be refused with the tail of its output. After either refusal `ship` SHALL put back every tracked file the run changed and remove every untracked file it added, commit nothing and push nothing. The setting SHALL be read from the default branch, never the branch being shipped; a value other than `on` or `off` SHALL refuse the merge naming `ship.regenerate`. The check SHALL still run unchanged, so a failure that regeneration does not fix still stops the merge.

Source: issue #1258 (from #1255 recommendation a, 2026-12-09); the default `on` is inferred by agent. Brian, 2026-12-10, confirmed the scenarios for #1255(a) ("those look fine to me"): restore the tree on error, refuse changes outside generated blocks, no environment-variable skip, and log the paths and the commit ID.

#### Scenario: A stale generated page is regenerated and committed

- **GIVEN** a branch whose generated page is stale and `lockstep.yaml` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerated page is committed on the branch before the check, the printed line names the page and the commit's short ID, and the merge proceeds

#### Scenario: The setting off leaves stale pages to the check

- **GIVEN** `ship.regenerate: off` on the default branch
- **WHEN** `ship` runs
- **THEN** the regenerate command does not run

#### Scenario: A failing regenerate command refuses

- **GIVEN** a regenerate command that exits non-zero
- **WHEN** `ship` runs
- **THEN** ship refuses with the command's output tail and nothing is pushed

#### Scenario: A non-generated failure still stops the merge

- **GIVEN** a regenerate command that changes nothing and a check that fails
- **WHEN** `ship` runs
- **THEN** the check fails and nothing is pushed

#### Scenario: A malformed setting refuses

- **GIVEN** `ship.regenerate: maybe` on the default branch
- **WHEN** `ship` runs
- **THEN** ship refuses naming `ship.regenerate`

#### Scenario: A regenerate command that fails partway leaves the tree as it was

- **GIVEN** a regenerate command that rewrites a tracked file, adds a new file, then exits non-zero
- **WHEN** `ship` runs
- **THEN** ship refuses, the tracked file holds its committed text, the new file is gone, no commit was added and nothing is pushed

#### Scenario: A write outside generated text refuses and is put back

- **GIVEN** a regenerate command that also changes a file that is not generated
- **WHEN** `ship` runs
- **THEN** ship refuses naming that file, the tree is as it was, no commit was added and nothing is pushed

#### Scenario: A hand-written line changed next to a generated block refuses

- **GIVEN** a regenerate command that rewrites a `Requirement text (generated):` block and also a hand-written line in the same file
- **WHEN** `ship` runs
- **THEN** ship refuses naming that file and the file holds its committed text

#### Scenario: Changes only inside marked blocks are committed

- **GIVEN** a regenerate command that rewrites only a docstring block, a plan status block, a facts block and the specs index block in hand-written files
- **WHEN** `ship` runs
- **THEN** those files are committed in the regeneration commit and the merge proceeds

#### Scenario: The real generator's output counts as generated text

- **GIVEN** a repository whose requirement docstring block is stale and the real `lockstep check project` as the command
- **WHEN** `ship` runs
- **THEN** the rewritten file is committed and the merge proceeds

#### Scenario: An environment variable cannot replace the regenerate command

- **GIVEN** `SHIP_REGENERATE` set to a command in the environment
- **WHEN** `ship` runs
- **THEN** that command does not run and the fixed regenerate command does

### Requirement: Refuse a production file too big for one read

When `lockstep.yaml` sets `maintainability.max_file_bytes: <positive int>` (read from the same `lockstep.yaml` as `max_prod_lines`: the default branch's when it has a `maintainability` section, else `HEAD`'s) and `checks.maintainability` on the default branch is not `off`, `ship` SHALL compare the byte size of every tracked production `.py` file (the same file set the line counter reads: `src/`, `scripts/` and top-level flat-layout packages, add-on folders included) on `HEAD` with its size at the merge base. A file larger than `max_file_bytes` on `HEAD` and larger than at the base (a new file has base size 0) SHALL refuse the merge, naming the file, its size and the limit, with the remedy "split it by behavior". A file already over the limit at the base that the branch did not grow SHALL be reported, not refused. `maintainability.file_mode` (`block` default, `report`, `off`) SHALL make the refusal a report or skip the check; `checks.maintainability: warn` turns a refusal into a warning. A non-positive or non-integer `max_file_bytes`, or an unknown `file_mode`, SHALL be a configuration error. AES's own `lockstep.yaml` sets `max_file_bytes: 80000`: the Claude Code read tool returns at most 25,000 tokens, which at about 4 bytes per token is about 100,000 bytes, less headroom (worked out, not measured on agents).

Source: Brian, 2026-12-10, "Option B" (`ship` blocks any core file too big for one read by a coding agent); the limit follows `aes-config/docs/plans/aes-direction.md` ("Size limits come from the tools ... a file must fit one read (the read tool's 25,000-token cap, so a file stays under about 80 KB)").

#### Scenario: A branch growing a file past max_file_bytes is refused

- **GIVEN** `maintainability.max_file_bytes: 200` on the default branch and a branch that grows `src/pkg/big.py` from 100 to 300 bytes
- **WHEN** ship runs
- **THEN** it refuses naming `src/pkg/big.py`, its size and "split it by behavior", and pushes nothing; with `file_mode: report` on the default branch the same branch is reported and not refused

#### Scenario: A file already over max_file_bytes that the branch did not grow is only reported

- **GIVEN** `maintainability.max_file_bytes: 200` and `src/pkg/big.py` of 300 bytes on the base, and a branch that changes another file
- **WHEN** ship runs
- **THEN** it reports `src/pkg/big.py` as over the read limit and does not refuse

### Requirement: Refuse functions nothing uses

When `maintainability.unused_mode` (read from the same `lockstep.yaml` as `max_prod_lines`; values `block`, `report`, `off`, default `report`) is not `off` and `checks.maintainability` on the default branch is not `off`, `ship` SHALL list every top-level function or class defined in a tracked production `.py` file (the line counter's file set) whose name appears as a word nowhere in the tracked files under `src/`, `scripts/` and `template/` or in `pyproject.toml` outside the lines of its own definition (so a recursive call is not a use). Tests SHALL NOT count as a use. Dunder names and names starting with `pytest_` SHALL be exempt; an entry point named in `pyproject.toml` counts as used because its name appears there. Names are compared by bare name between `HEAD` and the merge base: a name unused on `HEAD` that was unused on the base too SHALL be reported only; a name unused on `HEAD` that the branch added, or that was used on the base (the branch removed its last use), SHALL refuse the merge under `block`, naming the file and the name, and be reported under `report`; `checks.maintainability: warn` turns a refusal into a warning. A name that appears only in a comment, a docstring or as another file's same-named definition counts as used: the check errs toward letting a merge through. AES's own `lockstep.yaml` sets `unused_mode: block`.

Source: Brian, 2026-12-10, "Option B" (`ship` blocks functions nothing uses). Default `report` for other repositories: inferred by agent, so a pin bump never starts blocking a consumer without its own committed setting.

#### Scenario: A branch adding a function nothing uses is refused

- **GIVEN** `maintainability.unused_mode: block` on the default branch and a branch that adds `def orphan()` to `src/pkg/app.py`, called only from `tests/`
- **WHEN** ship runs
- **THEN** it refuses naming `src/pkg/app.py` and `orphan`, and pushes nothing; with `unused_mode: report` on the default branch the same branch is reported and not refused

#### Scenario: Removing the last caller of a function is refused

- **GIVEN** `maintainability.unused_mode: block` and a base where `src/pkg/app.py` calls `helper()` defined in `src/pkg/util.py`, and a branch that removes the call
- **WHEN** ship runs
- **THEN** it refuses naming `helper`

#### Scenario: A function already unused on the base is only reported

- **GIVEN** `maintainability.unused_mode: block` and a base where `def stale()` is already unused, and a branch that changes another file
- **WHEN** ship runs
- **THEN** it reports `stale` and does not refuse

#### Scenario: A feature branch cannot turn the new size rules off

- **GIVEN** a default branch with `maintainability: {max_prod_lines: 100, unused_mode: block, max_file_bytes: 200}` and a feature branch whose `lockstep.yaml` sets `unused_mode: off` and removes `max_file_bytes` while adding an unused function and growing a file past 200 bytes
- **WHEN** ship runs
- **THEN** it reads the settings from the default branch and refuses both

### Requirement: Report files over their size estimate

A `layout:` row in `lockstep.yaml` MAY carry `size_estimate: <positive int>`, the number of counted production lines the file is expected to hold (a non-positive or non-integer value SHALL be a configuration error). On every run where `checks.maintainability` is not `off`, `ship` SHALL print the sum of all rows' `size_estimate` next to the actual total. For each file the branch changed whose row has an estimate, `ship` SHALL report (never refuse) a file whose counted lines exceed `maintainability.estimate_ratio` (a positive number, default 1.5) times its estimate, and SHALL report a row whose estimate times 60 bytes per line (worked out from the repository's average line length) exceeds `max_file_bytes` as "plan a split". Rows are read from `HEAD`'s `lockstep.yaml`, since nothing here refuses.

Source: Brian, 2026-12-10: "estimating up front for each file/behavior how many lines of code it will be ... valuable for properly splitting behaviors into sizes that a coding agent can read in one read tool call and would provide an approximate for the amount of code the repo should have when done which could help flag when the repo was sprawling". Ratio 1.5 and 60 bytes per line: inferred by agent.

#### Scenario: A file over its estimate is reported and the estimates are summed

- **GIVEN** layout rows `src/pkg/app.py` with `size_estimate: 2` and `src/pkg/util.py` with `size_estimate: 10`, and a branch that grows `src/pkg/app.py` to 4 lines
- **WHEN** ship runs
- **THEN** it prints the estimate sum 12 next to the actual total, reports `src/pkg/app.py` as over its estimate, and does not refuse

#### Scenario: An estimate too big for one read is reported as plan a split

- **GIVEN** `maintainability.max_file_bytes: 600` and a layout row with `size_estimate: 20` for a file the branch changed
- **WHEN** ship runs
- **THEN** it reports the row with "plan a split" and does not refuse

### Requirement: ship posts a commit status on the checked commit

After the check passed (or was skipped because the same tree already passed it) on the exact commit being merged, and after that commit is pushed, `ship` SHALL post a GitHub commit status on it with context `ship`, state `success`, and a description naming the check and the tree hash, before merging the pull request (`gh api repos/{owner}/{repo}/statuses/{sha}`). When posting fails, `ship` SHALL log the failure and still merge; GitHub itself refuses the merge when a ruleset requires the status. `ship.post_status` in `lockstep.yaml` on the default branch (`true` default, or `false`) SHALL switch the post off; any other value SHALL refuse the merge naming the setting.

Source: Brian, 2026-12-09, open question 1 ("on b yes": a GitHub ruleset on `main` requiring a status check only `ship` posts); Brian, 2026-12-10 ("i want all fo thee done").

#### Scenario: The status is posted between push and merge

- **GIVEN** a passing check
- **WHEN** `ship` merges
- **THEN** it posts a `ship` success status on the checked head after the push and before the merge

#### Scenario: A failed post does not stop the merge

- **GIVEN** a status post that GitHub refuses
- **WHEN** `ship` merges
- **THEN** the failure is logged and the merge proceeds

#### Scenario: The setting false posts nothing

- **GIVEN** `ship.post_status: false` on the default branch
- **WHEN** `ship` merges
- **THEN** no status is posted

### Requirement: A command sets the ship ruleset on a repository

`ship-ruleset --repo OWNER/NAME` SHALL create, or update when one named `ship` exists, a repository ruleset named `ship` on the default branch (`~DEFAULT_BRANCH`) requiring the status check `ship`, active, with no bypass actors and no up-to-date requirement. It SHALL be idempotent, `--dry-run` SHALL print the repository's visibility and the request it would send without sending it, and `--remove` SHALL delete the `ship` ruleset (the recovery path when the rule blocks a needed merge).

Source: Brian, 2026-12-09, open question 1 ("on b yes"); Brian, 2026-12-10 ("i want all fo thee done"); applied only to this repository at first, inferred by agent.

#### Scenario: A repository without the ruleset gets one

- **GIVEN** a repository with no `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it creates one requiring the `ship` status check on the default branch

#### Scenario: Running it again updates rather than duplicates

- **GIVEN** a repository with a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r` runs
- **THEN** it updates that ruleset and creates no second one

#### Scenario: Dry run sends nothing

- **GIVEN** any repository
- **WHEN** `ship-ruleset --repo o/r --dry-run` runs
- **THEN** it prints the visibility and the request and sends no write

#### Scenario: Remove deletes the ship ruleset

- **GIVEN** a repository with or without a `ship` ruleset
- **WHEN** `ship-ruleset --repo o/r --remove` runs
- **THEN** it deletes the `ship` ruleset when one exists and sends no write when none does

### Requirement: Company Planning checks are a switchable add-on

The Company Planning merge checks (the planning-package gate and its validator launch, the new-repository and
plan-list rules, the one-page-plan check, and the plan-repair, upkeep-only and record-only exemptions) SHALL live in
the add-on `aes_addons.company_planning`, outside core's line budget. `ship` SHALL load it only to run a gate that
`planning.gate` or `planning.one_page_plans` in `lockstep.yaml` (or the copier answers) leaves on; both stay `off`
by default and keep their `off`, `warn` and `block` modes. When the add-on cannot be imported, an enabled gate SHALL
refuse the merge as unavailable (recorded as `unavailable`), never pass silently. A repository's results with the add-on
present SHALL be the same as before the move.

Source: Brian, 2026-12-10 ("i want all fo thee done"; direction: a core plus switchable add-ons, Brian, 2026-12-08).

#### Scenario: An enabled gate whose add-on is missing refuses

- **GIVEN** `planning.gate: block` and the add-on `aes_addons.company_planning` not importable
- **WHEN** ship runs the planning gate
- **THEN** the gate refuses as unavailable, saying the add-on could not be imported, and nothing is pushed

#### Scenario: A gate that is off never loads the add-on's checks

- **GIVEN** `planning.gate: off` and `planning.one_page_plans: off`
- **WHEN** ship runs
- **THEN** it prints each gate as off and runs no planning check
