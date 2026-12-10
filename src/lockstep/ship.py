#!/usr/bin/env python3
"""Run a repository's check and merge its pull request only if the check passed.

Usage: ship [--repo DIR] [--check CMD] [--method merge|rebase|squash] [--recheck] [--keep-lane]
       [--privacy-override REASON]    or    ship --record-privacy-check SHA --by WHO

Steps (printed and appended to `$SHIP_LOG_DIR/<date>.log`): clean non-default branch; planning, prior-art,
sprawl, and public privacy gates; prepare fresh worktree env and run check (`make check`, cached by tree hash
unless `--recheck`); verify clean tree/HEAD; push, open/merge PR pinned to HEAD, read back MERGED, and sweep lanes.

Implements: ship/install-ship-as-a-command-from-the-public-repository
Implements: ship/merge-only-the-commit-whose-check-passed
Implements: ship/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it
Implements: ship/check-every-one-page-plan-a-merge-adds-or-changes
Implements: ship/company-planning-checks-are-a-switchable-add-on
Implements: ship/add-on-gates-switch-off-from-the-copier-answers
Implements: ship/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date
Implements: ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record
Implements: ship/prepare-a-fresh-worktree-s-environment-before-the-check
Implements: ship/skip-a-check-that-already-passed-on-the-same-tree
Implements: ship/keep-its-own-lane-when-the-caller-still-needs-it
Implements: ship/refuse-goals-that-do-not-name-their-sources
Implements: ship/merge-with-a-method-the-repository-allows
Implements: ship/limit-how-many-checks-run-at-once
Implements: ship/settings-come-from-config
Implements: ship/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
Implements: ship/route-gh-by-repository-owner
Implements: ship/do-not-delete-the-caller-s-live-working-directory
Implements: ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch
Implements: ship/gate-ship-checks-on-memory-admission-and-cap-pytest-xdist-auto-workers
Implements: ship/enforce-criteria-delivery-evidence-and-report-row-counts-in-ship
Implements: ship/rebase-and-recheck-when-the-default-branch-moves-during-the-check

Requirement text (generated):
    ship/install-ship-as-a-command-from-the-public-repository: The package SHALL install a `ship`
        command (`lockstep.ship:main`), so `uvx --from
        git+https://github.com/BrianMills2718/agentic-engineering-system-canonical ship` runs it on
        any machine with `uv`, `git` and `gh`. The file `scripts/ship.py` SHALL keep working as
        before, run as a file or imported from `scripts/`, by loading the module in `src/lockstep/`.
    ship/merge-only-the-commit-whose-check-passed: `scripts/ship.py` SHALL run the repository's
        check (default `make check`, or `--check`) on a clean tree, and push and merge only when it
        exits 0. The merge SHALL be pinned to the checked commit (`gh pr merge
        --match-head-commit`), the pull request merged SHALL be one that is open for the branch (a
        merged one is never reused), and the run SHALL succeed only when the pull request reads back
        as MERGED. Every step prints its exit status and time, and the whole run is appended to one
        log file per day.
    ship/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it: After refusing a
        dirty tree and before the gates and the check, `scripts/ship.py` SHALL fetch `origin` and,
        when the default branch (`origin/HEAD`, else `origin/main`) is not an ancestor of HEAD and
        the branch is not on the remote, rebase the branch onto the default branch, then check and
        merge the rebased commit. A repository's `.gitattributes` merge drivers apply to this
        rebase, so a file marked `merge=union` keeps the lines both sides added. When the rebase
        stops on a conflict it SHALL abort the rebase, leave the branch at its earlier commit,
        refuse the merge with nothing pushed, and name the conflicting paths. When the branch is
        already on the remote, or the fetch fails, it SHALL print and log one line saying it did not
        rebase and why, and go on.
    ship/check-every-one-page-plan-a-merge-adds-or-changes: A one-page plan is a `.md` file
        committed under `docs/plans/` that carries the line `Plan size: small`. Text inside a fenced
        code block is a quotation, not the page's own: the marker line, the headings and the read
        line count only outside code blocks. Before the planning gate and the check run,
        `scripts/ship.py` SHALL check every one-page plan that the merge (from the merge base with
        the default branch to HEAD) adds, changes or renames, whatever characters its file name
        holds; when no merge base is found it SHALL check every committed one-page plan. A one-page
        plan is complete when it has the five headings `## Goal`, `## How Brian judges it`, `## Cost
        and time`, `## Scoring fixed beforehand` and `## What already exists`, at most 150 lines,
        and a line that starts `Independent read: <YYYY-MM-DD>, pass` with a real date; when the
        page has more than one line that starts `Independent read:`, the last one counts. A page
        that starts with a byte-order mark or holds bytes that are not UTF-8 SHALL be checked, not
        skipped. ship SHALL refuse the merge, with nothing pushed, when a page it checked is not
        complete, naming the page, each thing it lacks and the rule; no exception for a plan repair
        or an upkeep-only change SHALL let that page merge. For each complete page it SHALL print
        and log one line naming it. Under this requirement ship SHALL not refuse a merge for a plan
        page that lacks the line `Plan size: small`, for a one-page plan the merge does not touch,
        or for one the merge deletes.
    ship/company-planning-checks-are-a-switchable-add-on: The Company Planning merge checks (the
        planning-package gate and its validator launch, the new-repository and plan-list rules, the
        one-page-plan check, and the plan-repair, upkeep-only and record-only exemptions) SHALL live
        in the add-on `aes_addons.company_planning`, outside core's line budget. `ship` SHALL load
        it only to run a gate that `planning.gate` or `planning.one_page_plans` in `lockstep.yaml`
        (or the copier answers) leaves on; both stay `off` by default and keep their `off`, `warn`
        and `block` modes. When the add-on cannot be imported, an enabled gate SHALL refuse the
        merge as unavailable (recorded as `unavailable`), never pass silently. A repository's
        results with the add-on present SHALL be the same as before the move.
    ship/add-on-gates-switch-off-from-the-copier-answers: `scripts/ship.py` SHALL read the keys
        `ship_planning_gate` and `ship_one_page_plans` from `.copier-answers.yml` on the default
        branch at `origin` (never from the branch being shipped, so a branch cannot turn its own
        gate off), reading each as a top-level `key: value` line. When a key's value is `false` (any
        letter case), ship SHALL skip that gate (the whole planning gate with its plan-repair and
        upkeep exceptions, or the one-page-plan check) and print and log `ship: planning gate: off
        (.copier-answers.yml ship_planning_gate: false)` or `ship: one-page plans: off
        (.copier-answers.yml ship_one_page_plans: false)`. A missing file, a missing key or any
        other value SHALL leave the gate on. The prior-art check is governed by `checks.prior-art`
        in `lockstep.yaml` (defaulting to `block`), not `.copier-answers.yml`.
    ship/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date: After it has caught
        up with the default branch and before it runs the check, `scripts/ship.py` SHALL read every
        readable `summary.json` under
        `${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<repository>/` (the main checkout's folder
        name) whose `branch` is the branch being shipped or whose `head` is a commit reachable from
        HEAD and not from the default branch; an unreadable one SHALL be skipped with a printed
        warning. When there is at least one, ship SHALL refuse the merge with nothing pushed, naming
        `lockstep accept check <change>` as the way to record a new run, unless the newest by run id
        has `accept.exit` 0, a positive integer `accept.passed`, zero `accept.failed` and
        `accept.errors`, `uncommitted` 0, and `head` equal to HEAD as it will be merged (so a branch
        that was rebased must be checked again). With none, ship SHALL print and log `ship: no
        hidden-test run recorded for this branch` and go on; a run made by another user or under
        another `XDG_STATE_HOME` is not found, which this message makes visible. Missing or
        malformed acceptance counts SHALL refuse a matching record, including a record rewritten
        after ship's own rebase. A legacy record with valid exit, pass, failure and error fields may
        omit the skipped count.
    ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record: Before the planning gate and
        the check, `ship` SHALL run Lockstep's prior-art check (`src/lockstep/prior_art.py`, the
        file beside ship's own module) with `--repo` set to the repository and `--files` set to
        every file under `openspec/changes/` that the merge (from the merge base with the default
        branch to HEAD) adds or changes; when no merge base is found it SHALL run it without
        `--files`. When the merge adds or changes no file under `openspec/changes/` it SHALL run
        nothing and print and log one line saying so. It SHALL refuse the merge, with nothing
        pushed, when the check exits 1, showing what the check printed. When the check file is
        missing it SHALL refuse the merge and say to reinstall `ship`; when the check exits with any
        status other than 0 or 1 it SHALL refuse the merge, show the exit status and say this is not
        a verdict on the record. When the check exits 0 it SHALL print and log its summary line.
    ship/prepare-a-fresh-worktree-s-environment-before-the-check: Before running the check,
        `scripts/ship.py` SHALL run `uv sync --all-extras` when the repository top has a `uv.lock`
        or `pyproject.toml` and the check is a `make` command (the repository's own Makefile check,
        which the default `make check` is) — even when `.venv` already exists, so an empty or
        partial `.venv` gets all extras — and `npm ci` when it has a `package-lock.json` and no
        `node_modules`. A `--check` that is not a `make` command SHALL NOT trigger `uv sync`, and
        when `.venv` is absent ship SHALL print one line saying it was skipped. Each step that runs
        SHALL be a logged step, and a nonzero exit SHALL stop the run with nothing pushed and SHALL
        remove `.venv` or `node_modules` only when that folder did not exist before the step. A
        present `node_modules` SHALL be left alone.
    ship/skip-a-check-that-already-passed-on-the-same-tree: After the check exits 0 on an unchanged
        tree, `scripts/ship.py` SHALL append the tree hash (`git rev-parse HEAD^{tree}`), check
        command, repository, head and time to `~/.local/state/ship/passed.jsonl` (folder overridable
        by `$SHIP_STATE_DIR`). Before running the check, when an entry has the same tree hash and
        check command, ship SHALL skip the check and print and log `ship: check skipped: tree <hash>
        already passed`<cmd>`at <time> (head <sha>)`. `--recheck` SHALL run the check regardless. A
        failed check SHALL record nothing.
    ship/keep-its-own-lane-when-the-caller-still-needs-it: When given `--keep-lane`, or when the
        environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL, after the pull request reads
        back MERGED, run the worktree-cleanup add-on (resolved via `SHIP_LANE_SWEEP` or
        `aes-worktree-cleanup` on `PATH`, skipping cleanly when absent) for its repository without
        removing its own lane (passing `--keep-lane`, which keeps that lane with the reason `kept by
        --keep-lane`), and SHALL print and log `ship: kept this lane (--keep-lane); the periodic
        sweep removes it once idle`. The repository's other finished lanes SHALL still be removed.
        Without the flag, ship SHALL remove its own lane as before.
    ship/refuse-goals-that-do-not-name-their-sources: When ship extracts Company Planning's
        validator from company-planning's `origin/main`, `scripts/ship.py` SHALL extract the
        validator's folder and, when `origin/main` has them,
        `plugins/company-planning/scripts/goal_provenance.py` and `goal_provenance_prompt.yaml`,
        each at its path in company-planning, so the validator runs the goal provenance check. When
        `origin/main` has neither, ship SHALL extract the validator's folder alone, as before. After
        the validator runs, ship SHALL print and log `ship: goal provenance: <ok|WAIT|FAIL>
        (required from <date>)` from the validator's goal provenance line, so the date a waiting
        repository starts being refused is on screen. The validator's exit status still decides the
        merge.
    ship/merge-with-a-method-the-repository-allows: Before the check, `scripts/ship.py` SHALL read
        which merge methods the repository allows (`gh repo view --json
        mergeCommitAllowed,rebaseMergeAllowed,squashMergeAllowed,viewerDefaultMergeMethod,defaultBranchRef`)
        and whether its default branch requires linear history (branch protection
        `required_linear_history` or an active ruleset rule of type `required_linear_history`);
        linear history rules out `merge`. It SHALL merge with `--method` when that method is
        allowed, else with the repository's default method when allowed, else with the first allowed
        of rebase, squash, merge, and SHALL print and log each replacement of `--method`. When no
        method is allowed it SHALL stop with exit status 1 before the check and push nothing. When
        the settings cannot be read it SHALL use `--method`, else `merge`, and say the settings were
        unreadable (a branch that is not protected, or protection that cannot be read without admin
        rights, is not a refusal).
    ship/limit-how-many-checks-run-at-once: `scripts/ship.py` SHALL take one of `$SHIP_CHECK_SLOTS`
        (default 3) machine-wide check slots before it sets up the environment and runs the check,
        and SHALL hold it until the check ends. A slot is a file lock under
        `$SHIP_STATE_DIR/check-slots`, so a run that dies frees it. A run that finds every slot
        taken SHALL print which repositories hold them, wait up to `$SHIP_SLOT_WAIT` seconds
        (default 1800), and then stop with exit status 1 and nothing pushed. A slot count of 0 SHALL
        turn the limit off. A run that skips its check because the tree already passed SHALL take no
        slot.
    ship/settings-come-from-config: Where the plan list lives SHALL be read when it is needed: from
        `$SHIP_PERSONAL_VPS` and `$SHIP_PLAN_LIST` when set, else from the top-level
        `plan_list_checkout:` and `plan_list_path:` keys of `graph-config.yaml` beside the project
        graph (found as requirement `the-project-graph-is-named-in-lockstep-yaml` says). When either
        is not named, a new repository with a package SHALL be refused with a message naming both
        keys; nothing is pushed. No other run reads them.
    ship/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase: When the
        rebase in "Rebase a branch that is behind the default branch before checking it" stops and
        every conflicted path is `docs/status.md`, `ship` SHALL take the default branch's copy,
        continue the rebase (a commit left empty is dropped), run the regenerate command (`uv run
        lockstep check project`, fixed in AES code) and commit the page when it changed, under the
        same generated-text rule as "Ship regenerates stale generated pages before the check"; when
        any other path conflicts it SHALL abort as that requirement says. When `ship` itself rebased
        the branch and the newest hidden-test record passed at the head before that rebase, `ship`
        SHALL run the hidden tests again (the command in `ship.accept_rerun` from `lockstep.yaml` on
        the default branch at `origin`, never the branch being shipped, with `{change}` and
        `{run_dir}` filled in; default `uv run lockstep accept check <change> --run-dir <run
        folder>`; no environment variable sets it) and judge the rewritten record; a
        `ship.accept_rerun` that is not a non-empty text SHALL refuse the merge naming the setting;
        a record out of date for any other reason SHALL still be refused.
    ship/route-gh-by-repository-owner: `ship` and its `privacy_gate` visibility probe SHALL select
        the `gh` executable for a repository by its `origin` owner instead of hardcoding plain `gh`:
        use `SHIP_GH` when set, else plain `gh` when `GH_CONFIG_DIR` is explicitly set in the
        environment, else the `github_accounts:` wrapper configured for the `origin` owner in
        `graph-config.yaml` when available on `PATH`, else a matching `gh-<owner>` wrapper on `PATH`
        (case-insensitive, punctuation stripped), else plain `gh`.
    ship/do-not-delete-the-caller-s-live-working-directory: When `ship` is invoked from a current
        working directory inside the worktree lane being shipped and neither `--keep-lane` nor
        `--sweep-current` is set, `ship` SHALL keep that lane via `--keep-lane` (while still
        sweeping other finished lanes) and SHALL print `cd <main_repo>` and `--sweep-current`
        guidance so the calling shell is not left in a deleted directory. When `--sweep-current` is
        explicitly passed, `ship` SHALL remove the current lane and print `cd <main_repo>`.
    ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch: `ship` MUST read
        `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to
        `block`, tolerating unknown sibling check names written by newer Lockstep versions) and
        record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`):
        `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a
        change lacks a valid record (still refusing when the check tool itself cannot run), and
        `block` MUST refuse merges with missing or invalid prior-art records.
    ship/gate-ship-checks-on-memory-admission-and-cap-pytest-xdist-auto-workers: Before acquiring a
        check slot for a non-fast repository check inside `ship`, `ship` SHALL wait while Linux
        reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or
        `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0`
        percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure
        does not clear, so processes sleeping on memory pressure never hold a check slot. Setting
        `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0`
        disables the PSI check; missing `/proc` files are treated as clear. When invoking the
        repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to
        `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set
        in the environment.
    ship/enforce-criteria-delivery-evidence-and-report-row-counts-in-ship: When a repository
        contains `criteria-list.json` at its root, `ship` SHALL read every declared criteria list
        (top-level `files` and each entry of `lists`), print one status summary line (`ship:
        criteria <built> built, <partly> partly, <not_built> not built[, <cut> cut]`), and SHALL
        refuse before running the check with nothing pushed if any active (non-`cut`) row whose
        status starts with `built` or `accepted` lacks a non-empty `surface_link` or lacks an
        independent `judged_by` (non-empty and not `self`, `builder`, or `author`). When the branch
        adds or updates any active row to `built` or `accepted` relative to the default branch merge
        base, `ship` SHALL also require a recorded cold-delivery audit receipt in
        `$SHIP_STATE_DIR/delivery.jsonl` (default `~/.local/state/ship/delivery.jsonl`) keyed on the
        SHA-256 of the declared criteria files at `HEAD`, recorded via `ship --record-delivery-check
        <sha> --by <auditor>` (or bypassed with `--delivery-override <reason>`, which logs the
        override). Repositories without `criteria-list.json`, or branches with no newly-`built` or
        newly-`accepted` rows and no unverified `built` or `accepted` rows, SHALL pass without
        requiring a receipt.
    ship/rebase-and-recheck-when-the-default-branch-moves-during-the-check: After the repository
        check passes and before pushing or merging, `ship` SHALL probe the remote default branch tip
        SHA (`git ls-remote origin refs/heads/<default>`). When the initial fetch failed and the
        probe cannot reach `origin`, `ship` SHALL preserve the existing offline behavior and
        proceed; when `origin` was reachable initially and the post-check probe fails, `ship` SHALL
        refuse with nothing pushed. When the remote default tip equals the default tip recorded
        before the check or is already an ancestor of `HEAD`, `ship` SHALL log that post-check
        freshness verified the default branch unchanged and proceed directly to merge without extra
        rebasing or re-checking. When the remote default tip moved ahead and is not an ancestor of
        `HEAD`, `ship` SHALL perform at most one (`MAX_POST_CHECK_REBASE = 1`) post-check catch-up
        rebase inside `privacy_gate.keeping_reads`, verify that the moved default tip is now an
        ancestor of the new `HEAD` (refusing with nothing pushed if rebasing conflicted, failed, or
        was skipped because the branch is already on the remote), re-run pre-check and privacy gates
        on the rebased `HEAD`, re-run the repository check on the rebased `HEAD`, and probe the
        remote default tip once more. If the remote default tip moved again after that single retry,
        `ship` SHALL refuse with nothing pushed, naming the moved SHA and instructing the caller to
        re-run `ship`.
"""
import argparse
import contextlib
import datetime
import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from collections.abc import Callable

from lockstep import deletion_guards, delivery_gate, intent_gate, privacy_gate, ship_budget, ship_check_choice, ship_regen, ship_status, ui_critic_gate
from lockstep.passed_checks import already_passed, record_pass, state_dir
from lockstep.plan_run import acceptance_record_refusal, latest_acceptance_record, load_acceptance_record
from lockstep.ship_fast import FAST_CHECK_SLOTS, check_env, default_branch_ref, merge_pr_with_retry, push_env, resolve_doc_fast_check, sweep_env, verify_post_check_freshness, wait_for_memory
from lockstep.ship_sprawl import sprawl_refusal
from lockstep.ship_planning import (
    _Skipped, _Unavailable, is_makefile_check as is_makefile_check, merge_base, prepare_environment,
    PLANS_DIR as PLANS_DIR, incomplete_pages as incomplete_pages,  # read as ship.* by code2-workspace's planning-gate.sh
    one_page_plans as one_page_plans,  # imported from lockstep.ship by code2-workspace's repo_verdict.py
)

METHODS = {"MERGE": "merge", "REBASE": "rebase", "SQUASH": "squash"}
# The repository settings that enable each method, and the order tried when the wanted one is not allowed.
ENABLED_BY = {"merge": "mergeCommitAllowed", "rebase": "rebaseMergeAllowed", "squash": "squashMergeAllowed"}
FALLBACK_ORDER = ("rebase", "squash", "merge")
SETTINGS_FIELDS = "defaultBranchRef,viewerDefaultMergeMethod," + ",".join(ENABLED_BY.values())


def default_log_dir(name: str) -> Path:
    """~/code2/.<name>-logs where the ~/code2 workspace exists (its scripts read it), else
    ${XDG_STATE_HOME:-~/.local/state}/<name>/logs, so another machine gets no ~/code2 folder."""
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / f".{name}-logs"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / name / "logs"
PRIOR_ART_RULE = "prior-art rule (every OpenSpec change that adds a requirement holds an inline `## Prior art` section in proposal.md or a decided prior-art.json)"
CHECK_SLOTS = 3        # checks that may run at once on this machine (Brian, 2026-11-09: "i approve decision 2 and anything else that makes this more efficent")
SLOT_WAIT = 1800.0     # seconds a run waits for a slot before it stops
SLOT_POLL = 2.0        # seconds between looks at the slots


class Run:
    """One ship run: prints each step and appends it, with the check's full output, to the day's log."""

    def __init__(self, repo: Path, log_dir: Path | None = None):
        """Open the day's log (in log_dir when given, e.g. `lockstep plan check`'s own folder) and record the start."""
        self.repo = repo
        self.rebased_from: str | None = None  # the head before ship's own rebase, when it rebased
        self.fetch_ok: bool = False
        self.default_tip: str | None = None
        log_dir = log_dir or Path(os.environ.get("SHIP_LOG_DIR") or default_log_dir("ship"))
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log = log_dir / f"{datetime.date.today().isoformat()}.log"
        self.write(f"\n=== ship {repo} at {datetime.datetime.now().isoformat(timespec='seconds')}")

    def write(self, text: str) -> None:
        """Append text to the day's log."""
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(text.rstrip("\n") + "\n")

    def say(self, line: str) -> None:
        """Print one line and append it to the day's log."""
        print(line)
        self.write(line)

    def step(self, name: str, cmd: list[str] | str, *, shell: bool = False, env: dict[str, str] | None = None, timed: bool = False) -> subprocess.CompletedProcess:
        """Run one step in the repository, print and log its exit status and time (`timed`: stamp the output, ship_budget)."""
        started = time.monotonic()
        if timed: return ship_budget.timed_step(self, name, cmd, env)
        result = subprocess.run(cmd, cwd=self.repo, shell=shell, capture_output=True, text=True,
                                env={**os.environ, "NO_COLOR": "1", **(env or {})})
        self.say(f"ship: {name}: exit status {result.returncode} ({time.monotonic() - started:.1f} s)")
        self.write(result.stdout + result.stderr)
        return result

    def fail(self, message: str) -> int:
        """Report why the run stopped; exit status 1."""
        self.say(f"ship: stopped: {message}; exit status 1 (log {self.log})")
        return 1


def git(repo: Path, *args: str) -> str:
    """Return git's stripped output, raising on failure."""
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


# Lockstep's prior-art check, beside this module (ported from code2-workspace 2026-11-20 so ship needs no private checkout).
PRIOR_ART_CHECK = Path(__file__).resolve().with_name("prior_art.py")
GENERATED = ("docs/status.md", "docs/links.json")
REGENERATE = "uv run lockstep check project"             # fixed: no environment override
PRIOR_ART_PYTHON = ["uv", "run", "--no-project", "--with", "jsonschema", "python"]
CHANGES_DIR = "openspec/changes/"


def prior_art_refusal(run: Run, repo: Path) -> str | None:
    """Return why the prior-art rule stops the merge, or None when every change the merge touches passes.

    Runs Lockstep's prior-art check (prior_art.py beside this module) on the files under openspec/changes/ that the merge adds or changes
    (every unarchived change when there is no merge base). Anything other than exit 0 refuses: a check that is
    missing or cannot run is not taken as a pass.

    Implements: ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record

    Requirement text (generated):
        ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record: Before the planning gate
            and the check, `ship` SHALL run Lockstep's prior-art check (`src/lockstep/prior_art.py`,
            the file beside ship's own module) with `--repo` set to the repository and `--files` set
            to every file under `openspec/changes/` that the merge (from the merge base with the
            default branch to HEAD) adds or changes; when no merge base is found it SHALL run it
            without `--files`. When the merge adds or changes no file under `openspec/changes/` it
            SHALL run nothing and print and log one line saying so. It SHALL refuse the merge, with
            nothing pushed, when the check exits 1, showing what the check printed. When the check
            file is missing it SHALL refuse the merge and say to reinstall `ship`; when the check
            exits with any status other than 0 or 1 it SHALL refuse the merge, show the exit status
            and say this is not a verdict on the record. When the check exits 0 it SHALL print and
            log its summary line.
    """
    base = merge_base(repo)
    files: list[str] | None = None
    if base:
        changed = subprocess.run(["git", "-C", str(repo), "diff", "-z", "--name-only", "--diff-filter=d", base, "HEAD",
                                  "--", CHANGES_DIR], capture_output=True, text=True)
        if changed.returncode == 0:
            files = [path for path in changed.stdout.split("\0") if path]
            if not files:
                run.say("ship: prior-art check not run: this merge adds or changes no OpenSpec change")
                return None
    script = PRIOR_ART_CHECK
    if not script.is_file():
        return _Unavailable(f"{PRIOR_ART_RULE}: the prior-art check {script} is missing, so this merge's OpenSpec changes cannot "
                            "be checked; reinstall ship (uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical "
                            "ship, or pull the checkout it runs from) and ship again")
    python = os.environ.get("SHIP_PRIOR_ART_PYTHON")
    command = [*(python.split() if python else PRIOR_ART_PYTHON), str(script), "--repo", str(repo)]
    if files is not None:
        command += ["--files", *files]
    result = run.step("prior-art check", command)
    said = (result.stdout + result.stderr).strip()
    if result.returncode == 0:
        run.say(f"ship: {said.splitlines()[-1] if said else 'prior-art check passed'}")
        return None
    if result.returncode == 1:
        return f"{PRIOR_ART_RULE}: an OpenSpec change this merge adds or changes has no decided prior-art record:\n{said}"
    return _Unavailable(f"{PRIOR_ART_RULE}: the prior-art check could not run (exit {result.returncode}); this is not a verdict "
                        f"on the record. Its output:\n{said}")


def _company_planning_gate(name: str) -> Callable[..., str | None]:
    """The named Company Planning check from the add-on (`aes_addons.company_planning.gates`).

    The add-on is loaded in-process only when an enabled gate runs the check. When it cannot be imported the gate refuses as
    unavailable, never passes silently.
    """
    def check(run: "Run", repo: Path) -> str | None:
        try:
            from aes_addons.company_planning import gates
        except ImportError as error:
            return _Unavailable(f"the Company Planning add-on (aes_addons.company_planning) could not be imported ({error})")
        return getattr(gates, name)(run, repo)
    return check


ANSWERS = ".copier-answers.yml"


def addon_off_line(run: "Run", gate: str, key: str) -> None:
    run.say(f"ship: {gate}: off ({ANSWERS} {key}: false)")


def _gated(run: "Run", repo: Path, gate: str, key: str, answers_key: str, check: Callable[["Run", Path], str | None]) -> str | None:
    """Run and record one planning gate in its mode (lockstep.yaml `planning.<key>`, else the copier answers): its refusal."""
    from lockstep.checks.config import copier_answer_on, planning_setting
    from lockstep.checks.gate_records import record_gate_verdict
    mode, refused, outcome, line = planning_setting(repo, key), None, "off", ""
    if mode == "off":
        line = f"ship: {gate}: off (lockstep.yaml planning.{key}: off)"
    elif not copier_answer_on(repo, answers_key):
        addon_off_line(run, gate, answers_key)
        mode = f"off ({ANSWERS} {answers_key})"
    else:
        refused = check(run, repo)
        outcome = ("pass" if not refused else "skipped" if isinstance(refused, _Skipped) else "unavailable"
                   if isinstance(refused, _Unavailable) else "warn" if mode == "warn" else "refuse")
        if outcome == "warn":
            line = f"ship: warning: {gate}: {refused}; not refused (lockstep.yaml planning.{key}: warn)"
    if line:
        run.say(line)
    record_gate_verdict(run.log, repo, gate, mode, outcome, refused, on_error=run.write)
    return refused if outcome in ("refuse", "unavailable") else None


def accept_refusal(run: "Run", repo: Path, branch: str) -> str | None:
    """Return why the newest hidden-test run recorded for this branch stops the merge, or None.

    Run records are the `summary.json` files `lockstep accept check` writes (spec ship) under
    ${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<main checkout folder name>/<run id>/. A record belongs to this
    branch when its `branch` is this branch's name or its `head` is a commit on this branch (reachable from HEAD,
    not from the default branch). The newest must show the hidden tests ran and passed, nothing uncommitted, and
    its head equal to HEAD as it will be merged.

    Implements: ship/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date

    Requirement text (generated):
        ship/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date: After it has
            caught up with the default branch and before it runs the check, `scripts/ship.py` SHALL
            read every readable `summary.json` under
            `${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<repository>/` (the main checkout's
            folder name) whose `branch` is the branch being shipped or whose `head` is a commit
            reachable from HEAD and not from the default branch; an unreadable one SHALL be skipped
            with a printed warning. When there is at least one, ship SHALL refuse the merge with
            nothing pushed, naming `lockstep accept check <change>` as the way to record a new run,
            unless the newest by run id has `accept.exit` 0, a positive integer `accept.passed`,
            zero `accept.failed` and `accept.errors`, `uncommitted` 0, and `head` equal to HEAD as
            it will be merged (so a branch that was rebased must be checked again). With none, ship
            SHALL print and log `ship: no hidden-test run recorded for this branch` and go on; a run
            made by another user or under another `XDG_STATE_HOME` is not found, which this message
            makes visible. Missing or malformed acceptance counts SHALL refuse a matching record,
            including a record rewritten after ship's own rebase. A legacy record with valid exit,
            pass, failure and error fields may omit the skipped count.
    """
    head = git(repo, "rev-parse", "HEAD")
    receipt, unreadable = latest_acceptance_record(repo, branch, merge_base(repo), run.rebased_from)
    for path in unreadable:
        run.say(f"ship: warning: skipped an unreadable run record {path}")
    if receipt is None:
        run.say("ship: no hidden-test run recorded for this branch")
        return None
    run_id, rec, run_dir = receipt
    if (run.rebased_from and run.rebased_from != head
            and acceptance_record_refusal(run_id, rec, run.rebased_from) is None):
        # ship's own rebase moved the branch past a passing run: run the hidden tests again on the rebased commit.
        run.say(f"ship: rebased past run {run_id}; running the hidden tests again at {head[:12]}")
        command, bad = ship_check_choice.accept_rerun(repo, str(rec.get("change", "")), run_dir)  # lockstep.yaml ship.accept_rerun
        if bad or command is None: return bad
        run.step("hidden tests again", command, shell=True)
        try:
            rec = load_acceptance_record(run_dir)
        except (OSError, ValueError):
            return f"the hidden-test rerun left no readable record in {run_dir}; run `lockstep accept check` in this worktree"
    refusal = acceptance_record_refusal(run_id, rec, head)
    if refusal is not None:
        return refusal
    run.say(f"ship: hidden tests passed in run {run_id} at {head[:12]} ({rec['accept']['passed']} passed)")
    return None


@contextlib.contextmanager
def check_slot(run: Run, repo: Path, *, fast: bool = False):
    """Hold one machine-wide check slot while the body runs; yield the slot number, or None when none came free."""
    slots = int(os.environ.get("SHIP_FAST_SLOTS", FAST_CHECK_SLOTS) if fast else os.environ.get("SHIP_CHECK_SLOTS", CHECK_SLOTS))
    if slots <= 0:
        yield 0
        return
    wait = float(os.environ.get("SHIP_SLOT_WAIT", SLOT_WAIT))
    folder = state_dir() / ("check-slots-fast" if fast else "check-slots")
    folder.mkdir(parents=True, exist_ok=True)
    started, announced, held, number = time.monotonic(), False, None, None
    while held is None:
        busy = []
        for n in range(slots):
            handle = open(folder / f"slot-{n}.lock", "a+", encoding="utf-8")
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.seek(0)
                busy.append(handle.read().strip() or f"slot {n}")
                handle.close()
                continue
            handle.seek(0)
            handle.truncate()
            handle.write(f"{repo.name} (pid {os.getpid()})")
            handle.flush()
            held, number = handle, n
            break
        if held is not None:
            break
        waited = time.monotonic() - started
        if waited >= wait:
            break
        if not announced:
            run.say(f"ship: all {slots} check slots are taken ({'; '.join(busy)}); waiting up to {wait:.0f} s")
            announced = True
        time.sleep(min(SLOT_POLL, max(0.0, wait - waited)))
    if held is not None and announced:
        run.say(f"ship: check slot {number} free after {time.monotonic() - started:.0f} s")
    try:
        yield number
    finally:
        if held is not None:
            held.close()   # closing the file releases the lock


def read_json(result: subprocess.CompletedProcess):
    """Return the JSON a gh step printed, or None when it failed or did not print JSON."""
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def _gh_for(run: Run, repo: Path) -> str:
    """Resolve the owner-routed gh executable for `repo` and log non-default wrappers."""
    gh = privacy_gate.gh_for_repo(repo)
    if gh != "gh":
        run.say(f"ship: gh wrapper: {gh}")
    return gh


def requires_linear_history(run: Run, branch: str, gh: str = "gh") -> bool:
    """Return whether the branch's protection or an active ruleset requires linear history.

    Unprotected, or protection this login cannot read (404, 403), counts as not required: GitHub enforces
    the rule at merge time, and a rule that cannot be seen is no reason to refuse before the check.
    """
    protection = read_json(run.step(f"read protection of {branch} (exit 1 with a 404 means none)",
                                    [gh, "api", f"repos/{{owner}}/{{repo}}/branches/{branch}/protection"]))
    if isinstance(protection, dict) and (protection.get("required_linear_history") or {}).get("enabled"):
        return True
    rules = read_json(run.step(f"read rulesets of {branch}",
                               [gh, "api", f"repos/{{owner}}/{{repo}}/rules/branches/{branch}"]))
    return isinstance(rules, list) and any(isinstance(r, dict) and r.get("type") == "required_linear_history"
                                           for r in rules)


def choose_method(run: Run, requested: str | None, gh: str = "gh") -> str | None:
    """Return the merge method to use, or None when the repository allows none (the caller stops the run).

    Read before the check, so a repository that cannot take the merge costs no check. Settings that cannot
    be read leave the old behaviour (the requested method, else merge) and say so.
    """
    info = read_json(run.step("read merge settings", [gh, "repo", "view", "--json", SETTINGS_FIELDS]))
    if not isinstance(info, dict):
        method = requested or "merge"
        run.say(f"ship: merge settings unreadable; using {method} unchecked")
        return method
    allowed = [m for m in FALLBACK_ORDER if info.get(ENABLED_BY[m], True)]
    branch = (info.get("defaultBranchRef") or {}).get("name")
    why = "the repository's settings disable it"
    if branch and "merge" in allowed and requires_linear_history(run, branch, gh=gh):
        allowed.remove("merge")
        why = f"{branch} requires linear history"
    if not allowed:
        return None
    default = METHODS.get(info.get("viewerDefaultMergeMethod") or "")
    wanted = requested or default
    if wanted in allowed:
        return wanted
    chosen = allowed[0]
    if wanted is None:
        return chosen
    run.say(f"ship: merge method: {wanted or 'the default'} is not allowed ({why}); using {chosen}")
    return chosen


def _settle_generated_conflicts(run: Run, repo: Path, default: str, rebased: subprocess.CompletedProcess) -> tuple[subprocess.CompletedProcess, bool, list[str]]:
    """Resolve rebase conflicts confined to GENERATED pages by taking ours and continuing."""
    settled, conflicts = False, []
    for _ in range(100):  # one stop per replayed commit at most
        if rebased.returncode == 0:
            break
        conflicts = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", "--diff-filter=U"],
                                   capture_output=True, text=True).stdout.split()
        if not conflicts or any(path not in GENERATED for path in conflicts):
            break
        took = run.step(f"take {default}'s {', '.join(conflicts)}",
                        ["git", "-C", str(repo), "checkout", "--ours", "--", *conflicts])
        if took.returncode != 0 or run.step("stage it", ["git", "-C", str(repo), "add", "--", *conflicts]).returncode != 0:
            break
        rebased = run.step("continue the rebase", ["git", "-C", str(repo), "-c", "core.editor=true", "rebase", "--continue"],
                           env={"GIT_EDITOR": "true", "GIT_SEQUENCE_EDITOR": "true"})
        settled = True
    return rebased, settled, conflicts


def catch_up(run: Run, repo: Path, branch: str) -> str | None:
    """Rebase an unpushed branch onto the default branch when it is behind; return why it cannot, or None.

    GitHub's merge ignores `.gitattributes` merge drivers, so two branches that each add a top entry to one log
    file conflict there; a local rebase applies `merge=union` and keeps both (code2-workspace issue 472).
    """
    def note(text: str) -> None:
        run.say(f"ship: {text}")
    if run.step("fetch origin", ["git", "-C", str(repo), "fetch", "-q", "origin"]).returncode != 0:
        run.fetch_ok = False
        note("not rebased: the fetch failed, so the branch is merged as it is")
        return None
    run.fetch_ok = True
    default, _ = default_branch_ref(repo)
    tip = subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", default], capture_output=True, text=True)
    run.default_tip = (tip.stdout.strip() or None) if tip.returncode == 0 else None
    behind = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", default, "HEAD"],
                            capture_output=True, text=True)
    if behind.returncode == 0:
        return None
    if behind.returncode != 1:
        note(f"not rebased: git cannot compare the branch with {default}")
        return None
    if subprocess.run(["git", "-C", str(repo), "ls-remote", "--exit-code", "--heads", "origin", branch],
                      capture_output=True, text=True).returncode == 0:
        note(f"not rebased onto {default}: {branch} is already on the remote and rebasing it would need a force-push")
        return None
    before = git(repo, "rev-parse", "HEAD")
    rebased = run.step(f"rebase onto {default}", ["git", "-C", str(repo), "rebase", "-q", default])
    rebased, settled, conflicts = _settle_generated_conflicts(run, repo, default, rebased)
    if rebased.returncode == 0:
        run.rebased_from = before
        note(f"rebased onto {default} ({git(repo, 'rev-parse', '--short', default)})")
        return ship_regen.commit_regenerated(run, repo, REGENERATE) if settled else None
    run.step("abort the rebase", ["git", "-C", str(repo), "rebase", "--abort"])
    return (f"{branch} conflicts with {default} in: {', '.join(conflicts) or 'paths git did not name'}; the branch is unchanged. "
            f"Rebase it onto {default} and resolve these (a log file may take `merge=union` in .gitattributes), then ship again")


def _check_prior_art_gate(run: Run, repo: Path) -> str | None:
    """Run and record the ship `prior-art` gate under `checks.prior-art` from the default branch."""
    from lockstep.checks.config import check_setting
    from lockstep.checks.gate_records import record_gate_verdict
    prior_mode = check_setting(repo, "prior-art")
    if prior_mode == "off":
        run.say("ship: prior-art: off (lockstep.yaml checks.prior-art: off)")
        record_gate_verdict(run.log, repo, "prior-art", prior_mode, "off", None, on_error=run.write)
        return None
    no_record = prior_art_refusal(run, repo)
    outcome = ("pass" if not no_record else "unavailable" if isinstance(no_record, _Unavailable)
               else "warn" if prior_mode == "warn" else "refuse")
    if outcome == "warn":
        run.say(f"ship: warning: prior-art: {no_record}; not refused (lockstep.yaml checks.prior-art: warn)")
    record_gate_verdict(run.log, repo, "prior-art", prior_mode, outcome, no_record, on_error=run.write)
    return f"{no_record}\nnothing was pushed" if outcome in ("refuse", "unavailable") else None


def _check_planning_gates(run: Run, repo: Path) -> str | None:
    """Run one-page-plans, prior-art, and planning gates (applying plan-repair and upkeep exemptions)."""
    from lockstep.checks.config import ConfigError
    try:
        incomplete = _gated(run, repo, "one-page plans", "one_page_plans", "ship_one_page_plans",
                           _company_planning_gate("one_page_plan_refusal"))
        if incomplete:
            return f"{incomplete}; nothing was pushed"
        if prior_err := _check_prior_art_gate(run, repo):
            return prior_err
        refused = _gated(run, repo, "planning gate", "gate", "ship_planning_gate",
                         _company_planning_gate("planning_gate"))
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    if not refused:
        return None
    try:
        from aes_addons.company_planning import gates
    except ImportError:
        return f"{refused}; nothing was pushed"
    return gates.exempt_refusal(run, repo, refused)


def _run_tree_check(run: Run, repo: Path, head: str, check_cmd: str, recheck: bool, committed: bool = False) -> str | None:
    """Run (or reuse cached pass for) `check_cmd` on `head`'s tree; return failure message or None."""
    check_cmd, fast_lane = resolve_doc_fast_check(run, repo, check_cmd, committed)
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    passed = None if recheck else already_passed(tree, check_cmd)
    if passed:
        run.say(f"ship: check skipped: tree {tree[:12]} already passed `{check_cmd}` at {passed.get('time')} "
                f"(head {str(passed.get('head'))[:8]})")
    else:
        if not fast_lane and (pressured := wait_for_memory(run, float(os.environ.get("SHIP_SLOT_WAIT", SLOT_WAIT)), SLOT_POLL)):
            return f"memory pressure did not clear ({pressured}); nothing was pushed"
        with check_slot(run, repo, fast=fast_lane) as slot:
            if slot is None:
                return (f"no check slot came free within {os.environ.get('SHIP_SLOT_WAIT', SLOT_WAIT)} s "
                        f"(SHIP_CHECK_SLOTS={os.environ.get('SHIP_CHECK_SLOTS', CHECK_SLOTS)}); nothing was pushed")
            if failed := prepare_environment(run, repo, check_cmd): return f"the environment could not be set up: {failed}; nothing was pushed"
            # pipefail: a check written as `cmd | tail -1` must fail when cmd fails, not report tail's 0.
            check = run.step(f"check `{check_cmd}` on {head[:8]}", ["bash", "-o", "pipefail", "-c", check_cmd], env=check_env(), timed=True)
        if tail := "\n".join((check.stdout + check.stderr).rstrip().splitlines()[-15:]): print(tail)
        over = ship_budget.report_budget(run, repo)  # reports an overrun even when the check failed
        if check.returncode != 0 or over: return "the check failed; nothing was pushed" if check.returncode != 0 else over
    if git(repo, "status", "--porcelain") or git(repo, "rev-parse", "HEAD") != head:
        return "the check changed the tree or HEAD; commit what it wrote and ship again"
    if not passed: record_pass(repo, tree, check_cmd, head)
    return None


def _pre_check_refusal(run: Run, repo: Path, branch: str, head: str = "", delivery_override: str | None = None,
                       intent_override: str | None = None, ui_critic_override: str | None = None) -> str | None:
    """Run pre-check acceptance, planning, intent, anti-sprawl, deletion-guard, delivery, and UI critic gates in short-circuiting order."""
    if hidden := accept_refusal(run, repo, branch): return f"{hidden}; nothing was pushed"
    if err := _check_planning_gates(run, repo) or (intent_gate.check_gate(run, repo, head, intent_override) if head else None) or sprawl_refusal(run, repo): return err
    if (deliv := deletion_guards.refusal(repo, run.say)) or head and (deliv := delivery_gate.refusal(repo, head, delivery_override, run.say)): return f"{deliv}; nothing was pushed"
    return ui_critic_gate.refusal(repo, head, ui_critic_override, run.say) if head else None


def _dispatch_record(args: argparse.Namespace, repo: Path, run: Run) -> int | None:
    for opt, mod in ((args.record_privacy_check, privacy_gate), (args.record_delivery_check, delivery_gate),
                     (args.record_intent_check, intent_gate), (args.record_ui_critic, ui_critic_gate)):
        if opt is not None: return mod.record_command(repo, opt, args.by, run.say, run.fail)
    return None


def _check_and_verify_fresh(run: Run, repo: Path, branch: str, head: str, args: argparse.Namespace) -> tuple[str, str | None]:
    """Run the tree check and retry once if `origin`'s default branch advances while the check runs."""
    def recheck_gates(new_head: str) -> str | None:
        return (_pre_check_refusal(run, repo, branch, new_head, args.delivery_override, args.intent_override, args.ui_critic_override)
                or (f"{u}\nnothing was pushed" if (u := privacy_gate.refusal(repo, new_head, args.privacy_override, run.say)) else None))
    return verify_post_check_freshness(
        run, repo, branch, head,
        run_check=lambda cur, force: _run_tree_check(run, repo, cur, args.check, args.recheck or force, args.check_committed),
        catch_up_fn=lambda: privacy_gate.keeping_reads(repo, lambda: catch_up(run, repo, branch), run.say),
        recheck_gates=recheck_gates, head_fn=lambda: git(repo, "rev-parse", "HEAD"),
    )


def main(argv: list[str] | None = None) -> int:
    """Ship the current branch of --repo; return 0 only when its pull request is merged."""
    parser = argparse.ArgumentParser(prog="ship", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--check", default=None, help="check command; without it ship runs the repository's own (ship.check in lockstep.yaml, else make check)")
    parser.add_argument("--method", choices=sorted(METHODS.values()))
    parser.add_argument("--recheck", action="store_true", help="run the check even if this tree already passed it")
    parser.add_argument("--keep-lane", action="store_true", help="after the merge, do not remove this lane (also SHIP_KEEP_LANE=1)")
    parser.add_argument("--sweep-current", action="store_true", help="remove the current lane even when ship is invoked from inside it")
    privacy_gate.add_arguments(parser); delivery_gate.add_arguments(parser); intent_gate.add_arguments(parser); ui_critic_gate.add_arguments(parser)
    args = parser.parse_args(argv)
    repo = Path(git(args.repo, "rev-parse", "--show-toplevel"))
    run = Run(repo)
    if (recorded := _dispatch_record(args, repo, run)) is not None: return recorded
    branch = git(repo, "branch", "--show-current")
    if not branch or branch in ("main", "master"): return run.fail(f"on {branch or 'a detached HEAD'}; ship works from a feature branch")
    if git(repo, "status", "--porcelain"): return run.fail("the tree has uncommitted changes; commit them first")
    if behind := privacy_gate.keeping_reads(repo, lambda: catch_up(run, repo, branch) or ship_regen.regenerate_stale(run, repo, REGENERATE), run.say): return run.fail(f"{behind}; nothing was pushed")
    head = git(repo, "rev-parse", "HEAD")
    if gate_err := ship_check_choice.choose_check(run, repo, args) or _pre_check_refusal(run, repo, branch, head, args.delivery_override, args.intent_override, args.ui_critic_override): return run.fail(gate_err)
    gh = _gh_for(run, repo)
    if not (method := choose_method(run, args.method, gh=gh)): return run.fail("no merge method is allowed on this repository; nothing was pushed")
    if unread := privacy_gate.refusal(repo, head, args.privacy_override, run.say): return run.fail(f"{unread}\nnothing was pushed")
    head, check_err = _check_and_verify_fresh(run, repo, branch, head, args)
    if check_err: return run.fail(check_err)
    status = _merge(run, branch, head, method, gh=gh, post=(lambda h: ship_status.post_status(run, h, args.check, gh)) if args.post_status else None)
    if status == 0:
        sweep_lanes(run, repo, keep=args.keep_lane or os.environ.get("SHIP_KEEP_LANE") == "1", sweep_current=args.sweep_current)
    return status


def _merge(run: "Run", branch: str, head: str, method: str, gh: str = "gh", post: Callable[[str], None] | None = None) -> int:
    """Push the checked head, open the pull request when there is none, `post` the `ship` status on it, merge it, read it back."""
    if run.step("push", ["git", "push", "-u", "origin", branch], env=push_env()).returncode != 0:
        return run.fail("push failed")
    # Only an open one: `gh pr view <branch>` also returns a merged pull request, and merging that again
    # exits 0 and reads back MERGED while the new commit never lands (code2-workspace #206, 2026-11-07).
    view = run.step("find open pull request", [gh, "pr", "list", "--head", branch, "--state", "open", "--json", "number", "-q", ".[0].number"])
    number = view.stdout.strip() if view.returncode == 0 else ""
    if not number:
        created = run.step("open pull request", [gh, "pr", "create", "--fill", "--head", branch])
        if created.returncode != 0: return run.fail("could not open the pull request")
        number = created.stdout.strip().rsplit("/", 1)[-1]
    if post: post(head)  # after the push: GitHub refuses a status on a commit it does not have
    if merge_pr_with_retry(run, number, method, head, gh=gh).returncode != 0:
        return run.fail(f"gh pr merge #{number} failed")
    state = run.step(f"read back #{number}", [gh, "pr", "view", number, "--json", "state,mergeCommit"])
    data = json.loads(state.stdout or "{}") if state.returncode == 0 else {}
    if data.get("state") != "MERGED":
        return run.fail(f"#{number} reads back as {data.get('state', 'unknown')}, not MERGED")
    run.say(f"ship: merged #{number} as {(data.get('mergeCommit') or {}).get('oid', '?')}; exit status 0")
    return 0


def sweep_script() -> Path | None:
    """Resolve the worktree-cleanup add-on from SHIP_LANE_SWEEP or PATH (`aes-worktree-cleanup`)."""
    if env := os.environ.get("SHIP_LANE_SWEEP"):
        return p.resolve() if (p := Path(env).expanduser()).is_file() else None
    return Path(found).resolve() if (found := shutil.which("aes-worktree-cleanup")) else None


def sweep_lanes(run: "Run", repo: Path, keep: bool = False, sweep_current: bool = False) -> None:
    """Remove finished lanes; keep this one when `keep` or caller cwd is inside it unless `sweep_current`."""
    if not (script := sweep_script()):
        return run.write("ship: lane sweep skipped (aes-worktree-cleanup not installed)")
    try:
        lane = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
        main_repo = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent.resolve()
        try:
            inside_lane = Path.cwd().resolve().is_relative_to(lane) and lane != main_repo
        except OSError:
            inside_lane = False
        keep_cwd = inside_lane and not keep and not sweep_current
        mode = "--keep-lane" if (keep or keep_cwd) else "--merged-lane"
        run.step("sweep finished lanes", [sys.executable, str(script), "--apply", "--repo", str(main_repo), mode, str(lane)], env=sweep_env(Path(__file__)))
        if keep:
            run.say("ship: kept this lane (--keep-lane); the periodic sweep removes it once idle")
        elif keep_cwd:
            run.say(f"ship: kept current lane (cwd is inside {lane}); run `cd {main_repo}` or pass --sweep-current to remove it now")
        elif inside_lane:
            run.say(f"ship: removed current lane; run `cd {main_repo}`" if not lane.exists() else f"ship: kept current lane ({lane} still exists after lane sweep)")
    except (OSError, subprocess.SubprocessError) as exc:
        run.write(f"ship: lane sweep did not run: {exc}")


if __name__ == "__main__":
    sys.exit(main())
