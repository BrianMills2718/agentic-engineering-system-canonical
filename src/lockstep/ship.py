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
Implements: ship/prepare-a-fresh-worktree-s-environment-before-the-check
Implements: ship/skip-a-check-that-already-passed-on-the-same-tree
Implements: ship/keep-its-own-lane-when-the-caller-still-needs-it
Implements: ship/limit-how-many-checks-run-at-once
Implements: ship/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
Implements: ship/do-not-delete-the-caller-s-live-working-directory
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
    ship/limit-how-many-checks-run-at-once: `scripts/ship.py` SHALL take one of `$SHIP_CHECK_SLOTS`
        (default 3) machine-wide check slots before it sets up the environment and runs the check,
        and SHALL hold it until the check ends. A slot is a file lock under
        `$SHIP_STATE_DIR/check-slots`, so a run that dies frees it. A run that finds every slot
        taken SHALL print which repositories hold them, wait up to `$SHIP_SLOT_WAIT` seconds
        (default 1800), and then stop with exit status 1 and nothing pushed. A slot count of 0 SHALL
        turn the limit off. A run that skips its check because the tree already passed SHALL take no
        slot.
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
    ship/do-not-delete-the-caller-s-live-working-directory: When `ship` is invoked from a current
        working directory inside the worktree lane being shipped and neither `--keep-lane` nor
        `--sweep-current` is set, `ship` SHALL keep that lane via `--keep-lane` (while still
        sweeping other finished lanes) and SHALL print `cd <main_repo>` and `--sweep-current`
        guidance so the calling shell is not left in a deleted directory. When `--sweep-current` is
        explicitly passed, `ship` SHALL remove the current lane and print `cd <main_repo>`.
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
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lockstep import deletion_guards, delivery_gate, intent_gate, privacy_gate, ship_budget, ship_check_choice, ship_regen, ship_status, ui_critic_gate
from lockstep.plumbing.os_lock import try_lock_exclusive
from lockstep.plumbing.shell_exec import shell_command
from lockstep.passed_checks import already_passed, record_pass, state_dir
from lockstep.ship_fast import FAST_CHECK_SLOTS, check_env, default_branch_ref, resolve_doc_fast_check, sweep_env, verify_post_check_freshness, wait_for_memory
from lockstep.ship_sprawl import sprawl_refusal
from lockstep.ship_planning import (
    is_makefile_check as is_makefile_check, prepare_environment,
    PLANS_DIR as PLANS_DIR, incomplete_pages as incomplete_pages,  # read as ship.* by code2-workspace's planning-gate.sh
    one_page_plans as one_page_plans,  # imported from lockstep.ship by code2-workspace's repo_verdict.py
)
from lockstep.ship_gates import _check_planning_gates, accept_refusal
from lockstep.ship_merge import METHODS, _gh_for, _merge, choose_method
from lockstep.ship_run import Run as Run, default_log_dir as default_log_dir, git

CHECK_SLOTS = 3        # checks that may run at once on this machine (Brian, 2026-11-09: "i approve decision 2 and anything else that makes this more efficent")
SLOT_WAIT = 1800.0     # seconds a run waits for a slot before it stops
SLOT_POLL = 2.0        # seconds between looks at the slots


GENERATED = ("docs/status.md", "docs/links.json")
REGENERATE = "uv run lockstep check project"             # fixed: no environment override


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
