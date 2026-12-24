#!/usr/bin/env python3
"""Run a repository's check and merge its pull request only if the check passed.

Usage: ship [--repo DIR] [--check CMD] [--method merge|rebase|squash] [--recheck] [--keep-lane]
       [--privacy-override REASON]    or    ship --record-privacy-check SHA --by WHO

Steps (printed and appended to `$SHIP_LOG_DIR/<date>.log`): clean non-default branch; planning, prior-art,
sprawl, and public privacy gates; prepare fresh worktree env and run check (`make check`, cached by tree hash
unless `--recheck`); verify clean tree/HEAD; push, open/merge PR pinned to HEAD, read back MERGED, and sweep lanes.

Status: Active on Windows and Linux; runs all merge gates, auto-settles generated doc conflicts, and merges PRs safely.

Implements: ship-merge/do-not-delete-the-caller-s-live-working-directory
Implements: ship-merge/install-ship-as-a-command-from-the-public-repository
Implements: ship-merge/keep-its-own-lane-when-the-caller-still-needs-it
Implements: ship-merge/limit-how-many-checks-run-at-once
Implements: ship-merge/merge-only-the-commit-whose-check-passed
Implements: ship-merge/merge-with-a-method-the-repository-allows
Implements: ship-merge/prepare-a-fresh-worktree-s-environment-before-the-check
Implements: ship-merge/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it
Implements: ship-merge/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date
Implements: ship-merge/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record
Implements: ship-merge/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
Implements: ship-merge/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch
Implements: ship-merge/skip-a-check-that-already-passed-on-the-same-tree

Requirement text (generated):
    ship-merge/do-not-delete-the-caller-s-live-working-directory: When `ship` is invoked from a
        current working directory inside the worktree lane being shipped and neither `--keep-lane`
        nor `--sweep-current` is set, `ship` SHALL keep that lane via `--keep-lane` (while still
        sweeping other finished lanes) and SHALL print `cd <main_repo>` and `--sweep-current`
        guidance so the calling shell is not left in a deleted directory. When `--sweep-current` is
        explicitly passed, `ship` SHALL remove the current lane and print `cd <main_repo>`.
    ship-merge/install-ship-as-a-command-from-the-public-repository: The package SHALL install a
        `ship` command (`lockstep.ship:main`), so `uvx --from
        git+https://github.com/BrianMills2718/agentic-engineering-system-canonical ship` runs it on
        any machine with `uv`, `git` and `gh`. The file `scripts/ship.py` SHALL keep working as
        before, run as a file or imported from `scripts/`, by loading the module in `src/lockstep/`.
    ship-merge/keep-its-own-lane-when-the-caller-still-needs-it: When given `--keep-lane`, or when
        the environment has `SHIP_KEEP_LANE=1`, `scripts/ship.py` SHALL, after the pull request
        reads back MERGED, run the worktree-cleanup add-on (resolved via `SHIP_LANE_SWEEP` or
        `aes-worktree-cleanup` on `PATH`, skipping cleanly when absent) for its repository without
        removing its own lane (passing `--keep-lane`, which keeps that lane with the reason `kept by
        --keep-lane`), and SHALL print and log `ship: kept this lane (--keep-lane); the periodic
        sweep removes it once idle`. The repository's other finished lanes SHALL still be removed.
        Without the flag, ship SHALL remove its own lane as before.
    ship-merge/limit-how-many-checks-run-at-once: `scripts/ship.py` SHALL take one of
        `$SHIP_CHECK_SLOTS` (default 3) machine-wide check slots before it sets up the environment
        and runs the check, and SHALL hold it until the check ends. A slot is a file lock under
        `$SHIP_STATE_DIR/check-slots`, so a run that dies frees it. A run that finds every slot
        taken SHALL print which repositories hold them, wait up to `$SHIP_SLOT_WAIT` seconds
        (default 1800), and then stop with exit status 1 and nothing pushed. A slot count of 0 SHALL
        turn the limit off. A run that skips its check because the tree already passed SHALL take no
        slot.
    ship-merge/merge-only-the-commit-whose-check-passed: `scripts/ship.py` SHALL run the
        repository's check (default `make check`, or `--check`) on a clean tree, and push and merge
        only when it exits 0. The merge SHALL be pinned to the checked commit (`gh pr merge
        --match-head-commit`), the pull request merged SHALL be one that is open for the branch (a
        merged one is never reused), and the run SHALL succeed only when the pull request reads back
        as MERGED. Every step prints its exit status and time, and the whole run is appended to one
        log file per day.
    ship-merge/merge-with-a-method-the-repository-allows: Before the check, `scripts/ship.py` SHALL
        read which merge methods the repository allows (`gh repo view --json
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
    ship-merge/prepare-a-fresh-worktree-s-environment-before-the-check: Before running the check,
        `scripts/ship.py` SHALL run `uv sync --all-extras` when the repository top has a `uv.lock`
        or `pyproject.toml` and the check is a `make` command (the repository's own Makefile check,
        which the default `make check` is) — even when `.venv` already exists, so an empty or
        partial `.venv` gets all extras — and `npm ci` when it has a `package-lock.json` and no
        `node_modules`. A `--check` that is not a `make` command SHALL NOT trigger `uv sync`, and
        when `.venv` is absent ship SHALL print one line saying it was skipped. Each step that runs
        SHALL be a logged step, and a nonzero exit SHALL stop the run with nothing pushed and SHALL
        remove `.venv` or `node_modules` only when that folder did not exist before the step. A
        present `node_modules` SHALL be left alone.
    ship-merge/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it: After refusing
        a dirty tree and before the gates and the check, `scripts/ship.py` SHALL fetch `origin` and,
        when the default branch (`origin/HEAD`, else `origin/main`) is not an ancestor of HEAD and
        the branch is not on the remote, rebase the branch onto the default branch, then check and
        merge the rebased commit. A repository's `.gitattributes` merge drivers apply to this
        rebase, so a file marked `merge=union` keeps the lines both sides added. When the rebase
        stops on a conflict it SHALL abort the rebase, leave the branch at its earlier commit,
        refuse the merge with nothing pushed, and name the conflicting paths. When the branch is
        already on the remote, or the fetch fails, it SHALL print and log one line saying it did not
        rebase and why, and go on.
    ship-merge/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date: After it has
        caught up with the default branch and before it runs the check, `scripts/ship.py` SHALL read
        every readable `summary.json` under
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
    ship-merge/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record: Before the planning
        gate and the check, `ship` SHALL run Lockstep's prior-art check
        (`src/lockstep/prior_art.py`, the file beside ship's own module) with `--repo` set to the
        repository and `--files` set to every file under `openspec/changes/` that the merge (from
        the merge base with the default branch to HEAD) adds or changes; when no merge base is found
        it SHALL run it without `--files`. When the merge adds or changes no file under
        `openspec/changes/` it SHALL run nothing and print and log one line saying so. It SHALL
        refuse the merge, with nothing pushed, when the check exits 1, showing what the check
        printed. When the check file is missing it SHALL refuse the merge and say to reinstall
        `ship`; when the check exits with any status other than 0 or 1 it SHALL refuse the merge,
        show the exit status and say this is not a verdict on the record. When the check exits 0 it
        SHALL print and log its summary line.
    ship-merge/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase:
        When the rebase in "Rebase a branch that is behind the default branch before checking it"
        stops and every conflicted path is `docs/status.md`, `ship` SHALL take the default branch's
        copy, continue the rebase (a commit left empty is dropped), run the regenerate command (`uv
        run lockstep check project`, fixed in AES code) and commit the page when it changed, under
        the same generated-text rule as "Ship regenerates stale generated pages before the check";
        when any other path conflicts it SHALL abort as that requirement says. When `ship` itself
        rebased the branch and the newest hidden-test record passed at the head before that rebase,
        `ship` SHALL run the hidden tests again (the command in `ship.accept_rerun` from
        `lockstep.yaml` on the default branch at `origin`, never the branch being shipped, with
        `{change}` and `{run_dir}` filled in; default `uv run lockstep accept check <change>
        --run-dir <run folder>`; no environment variable sets it) and judge the rewritten record; a
        `ship.accept_rerun` that is not a non-empty text SHALL refuse the merge naming the setting;
        a record out of date for any other reason SHALL still be refused.
    ship-merge/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch: `ship` MUST read
        `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to
        `block`, tolerating unknown sibling check names written by newer Lockstep versions) and
        record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`):
        `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a
        change lacks a valid record (still refusing when the check tool itself cannot run), and
        `block` MUST refuse merges with missing or invalid prior-art records.
    ship-merge/skip-a-check-that-already-passed-on-the-same-tree: After the check exits 0 on an
        unchanged tree, `scripts/ship.py` SHALL append the tree hash (`git rev-parse HEAD^{tree}`),
        check command, repository, head and time to `~/.local/state/ship/passed.jsonl` (folder
        overridable by `$SHIP_STATE_DIR`). Before running the check, when an entry has the same tree
        hash and check command, ship SHALL skip the check and print and log `ship: check skipped:
        tree <hash> already passed`<cmd>`at <time> (head <sha>)`. `--recheck` SHALL run the check
        regardless. A failed check SHALL record nothing.
"""
import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lockstep.plumbing.layout_io import is_generated_doc_path
from lockstep.plumbing.os_lock import try_lock_exclusive
from lockstep.plumbing.shell_exec import shell_command
from lockstep.plumbing.ship_io import (
    METHODS as METHODS,
    PLANS_DIR as PLANS_DIR,
    Run as Run,
    _Unavailable,
    already_passed,
    choose_method as choose_method,
    default_log_dir as default_log_dir,
    git as git,
    incomplete_pages as incomplete_pages,
    is_makefile_check as is_makefile_check,
    merge_base,
    one_page_plans as one_page_plans,
    prepare_environment,
    push_and_merge,
    record_pass,
    state_dir,
)
from lockstep.ship_domain import (
    contract_lock,
    delivery_gate,
    intent_gate,
    prior_art,
    privacy_gate,
    ship_budget,
    ship_check_choice,
    ship_regen,
    ship_status,
    ui_critic_gate,
)
from lockstep.ship_domain.plan_run import acceptance_record_refusal, latest_acceptance_record, load_acceptance_record
from lockstep.ship_domain.ship_fast_lane import (
    FAST_CHECK_SLOTS,
    check_env,
    default_branch_ref,
    merge_pr_with_retry,
    push_env,
    resolve_doc_fast_check,
    sweep_env,
    verify_post_check_freshness,
    wait_for_memory,
)
from lockstep.ship_domain.ship_sprawl import sprawl_refusal

CHECK_SLOTS = 3        # checks that may run at once on this machine (Brian, 2026-11-09: "i approve decision 2 and anything else that makes this more efficent")
SLOT_WAIT = 1800.0     # seconds a run waits for a slot before it stops
SLOT_POLL = 2.0        # seconds between looks at the slots


GENERATED = ("docs/status.md", "docs/links.json")
REGENERATE = "uv run python -m lockstep.cli check project" # fixed: no environment override; avoids Windows .exe shim blocks


def _read_slot_label(handle, slot: int) -> str:
    try:
        handle.seek(0)
        return handle.read().strip() or f"slot {slot}"
    except OSError:
        return f"slot {slot}"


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
                try_lock_exclusive(handle)
            except OSError:
                busy.append(_read_slot_label(handle, n))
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


def _settle_generated_conflicts(run: Run, repo: Path, default: str, rebased: subprocess.CompletedProcess) -> tuple[subprocess.CompletedProcess, bool, list[str]]:
    """Resolve rebase conflicts confined to GENERATED pages by taking ours and continuing."""
    settled, conflicts = False, []
    for _ in range(100):  # one stop per replayed commit at most
        if rebased.returncode == 0:
            break
        conflicts = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", "--diff-filter=U"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.split()
        if not conflicts or any(path not in GENERATED and not is_generated_doc_path(path) for path in conflicts):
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
    tip = subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", default], capture_output=True, text=True, encoding="utf-8", errors="replace")
    run.default_tip = (tip.stdout.strip() or None) if tip.returncode == 0 else None
    behind = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", default, "HEAD"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if behind.returncode == 0:
        return None
    if behind.returncode != 1:
        note(f"not rebased: git cannot compare the branch with {default}")
        return None
    if subprocess.run(["git", "-C", str(repo), "ls-remote", "--exit-code", "--heads", "origin", branch],
                      capture_output=True, text=True, encoding="utf-8", errors="replace").returncode == 0:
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
            # pipefail on POSIX; direct argv or Git Bash on Windows.
            check = run.step(f"check `{check_cmd}` on {head[:8]}", shell_command(check_cmd), env=check_env(), timed=True)
        if tail := "\n".join((check.stdout + check.stderr).rstrip().splitlines()[-15:]): print(tail)
        over = ship_budget.report_budget(run, repo)  # reports an overrun even when the check failed
        if check.returncode != 0 or over: return "the check failed; nothing was pushed" if check.returncode != 0 else over
    if git(repo, "status", "--porcelain") or git(repo, "rev-parse", "HEAD") != head:
        return "the check changed the tree or HEAD; commit what it wrote and ship again"
    if not passed: record_pass(repo, tree, check_cmd, head)
    return None


PRIOR_ART_RULE = "prior-art rule (every OpenSpec change that adds a requirement holds an inline `## Prior art` section in proposal.md or a decided prior-art.json)"
# Lockstep's prior-art check, beside this module (ported from code2-workspace 2026-11-20 so ship needs no private checkout).
PRIOR_ART_CHECK = Path(prior_art.__file__).resolve()
PRIOR_ART_PYTHON = ["uv", "run", "--no-project", "--with", "jsonschema", "python"]
CHANGES_DIR = "openspec/changes/"


def prior_art_refusal(run: Run, repo: Path) -> str | None:
    """Return why the prior-art rule stops the merge, or None when every change the merge touches passes.

    Runs Lockstep's prior-art check (prior_art.py beside this module) on the files under openspec/changes/ that the merge adds or changes
    (every unarchived change when there is no merge base). Anything other than exit 0 refuses: a check that is
    missing or cannot run is not taken as a pass.


    """
    base = merge_base(repo)
    files: list[str] | None = None
    if base:
        changed = subprocess.run(["git", "-C", str(repo), "diff", "-z", "--name-only", "--diff-filter=d", base, "HEAD",
                                  "--", CHANGES_DIR], capture_output=True, text=True, encoding="utf-8", errors="replace")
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


def accept_refusal(run: "Run", repo: Path, branch: str) -> str | None:
    """Return why the newest hidden-test run recorded for this branch stops the merge, or None.

    Run records are the `summary.json` files `lockstep accept check` writes (spec ship) under
    ${XDG_STATE_HOME:-~/.local/state}/lockstep-runs/<main checkout folder name>/<run id>/. A record belongs to this
    branch when its `branch` is this branch's name or its `head` is a commit on this branch (reachable from HEAD,
    not from the default branch). The newest must show the hidden tests ran and passed, nothing uncommitted, and
    its head equal to HEAD as it will be merged.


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
        run.step("hidden tests again", shell_command(command))
        try:
            rec = load_acceptance_record(run_dir)
        except (OSError, ValueError):
            return f"the hidden-test rerun left no readable record in {run_dir}; run `lockstep accept check` in this worktree"
    refusal = acceptance_record_refusal(run_id, rec, head)
    if refusal is not None:
        return refusal
    run.say(f"ship: hidden tests passed in run {run_id} at {head[:12]} ({rec['accept']['passed']} passed)")
    return None


def _check_prior_art_gate(run: Run, repo: Path) -> str | None:
    """Run and record the ship `prior-art` gate under `checks.prior-art` from the default branch."""
    from lockstep.plumbing.checks_config import check_setting
    from lockstep.plumbing.gate_records import record_gate_verdict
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
    """Run the ship pre-check gates (the prior-art gate); a ConfigError refuses the merge with its message."""
    from lockstep.contracts import ConfigError
    try:
        return _check_prior_art_gate(run, repo)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"


def _gh_for(run: Run, repo: Path) -> str:
    """Resolve the owner-routed gh executable for `repo` and log non-default wrappers."""
    gh = privacy_gate.gh_for_repo(repo)
    if gh != "gh":
        run.say(f"ship: gh wrapper: {gh}")
    return gh


def _pre_check_refusal(run: Run, repo: Path, branch: str, head: str = "", delivery_override: str | None = None,
                       intent_override: str | None = None, ui_critic_override: str | None = None) -> str | None:
    """Run pre-check acceptance, planning, intent, anti-sprawl, deletion-guard, delivery, and UI critic gates in short-circuiting order."""
    if hidden := accept_refusal(run, repo, branch): return f"{hidden}; nothing was pushed"
    if err := _check_planning_gates(run, repo) or (intent_gate.check_gate(run, repo, head, intent_override) if head else None) or sprawl_refusal(run, repo): return err
    if (deliv := contract_lock.deletion_guards_refusal(repo, run.say)) or head and (deliv := delivery_gate.refusal(repo, head, delivery_override, run.say)): return f"{deliv}; nothing was pushed"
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
    status = push_and_merge(run, branch, head, method, gh=gh, push_env_fn=push_env, merge_pr_fn=merge_pr_with_retry, post=(lambda h: ship_status.post_status(run, h, args.check, gh)) if args.post_status else None)
    if status == 0:
        sweep_lanes(run, repo, keep=args.keep_lane or os.environ.get("SHIP_KEEP_LANE") == "1", sweep_current=args.sweep_current)
    return status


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
        run.step("sweep finished lanes", [sys.executable, str(script), "--apply", "--repo", str(main_repo), mode, str(lane)], env=sweep_env(Path(__file__)), cwd=main_repo)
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
