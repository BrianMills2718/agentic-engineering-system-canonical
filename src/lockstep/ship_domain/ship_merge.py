#!/usr/bin/env python3
"""Run a repository's check and merge its pull request only if the check passed.

Usage: ship [--repo DIR] [--check CMD] [--method merge|rebase|squash] [--recheck] [--keep-lane]
       [--privacy-override REASON]    or    ship --record-privacy-check SHA --by WHO

Steps (printed and appended to `$SHIP_LOG_DIR/<date>.log`): clean non-default branch; planning, prior-art,
sprawl, and public privacy gates; prepare fresh worktree env and run check (`make check`, cached by tree hash
unless `--recheck`); verify clean tree/HEAD; push, open/merge PR pinned to HEAD, read back MERGED, and sweep lanes.

Status: Active on Windows and Linux; runs committed checks (validating check_budget even on cached passes), privacy/intent/sprawl/contract-lock gates, uvx-aware regeneration fallback, repo-scoped cache, and PR merges.

Implements: ship-merge/do-not-delete-the-caller-s-live-working-directory
Implements: ship-merge/install-ship-as-a-command-from-the-public-repository
Implements: ship-merge/keep-its-own-lane-when-the-caller-still-needs-it
Implements: ship-merge/limit-how-many-checks-run-at-once
Implements: ship-merge/merge-only-the-commit-whose-check-passed
Implements: ship-merge/merge-with-a-method-the-repository-allows
Implements: ship-merge/prepare-a-fresh-worktree-s-environment-before-the-check
Implements: ship-merge/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it
Implements: ship-merge/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record
Implements: ship-merge/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
Implements: ship-merge/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch
Implements: ship-merge/skip-a-check-that-already-passed-on-the-same-tree
"""
import argparse
import contextlib
import os
import re
import shlex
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
    intent_gate,
    prior_art,
    privacy_gate,
    ship_budget,
    ship_check_choice,
    ship_regen,
    ship_status,
)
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
_DEFAULT_REGENERATE = "uv run python -m lockstep.cli check project"
REGENERATE = _DEFAULT_REGENERATE  # fixed: no environment override; avoids Windows .exe shim blocks


def _repo_has_lockstep(repo: Path) -> bool:
    """True when `repo` installs Lockstep locally (canonical itself or `pyproject.toml` naming `agentic-engineering-system`)."""
    if (repo / "src" / "lockstep").is_dir():
        return True
    pyproject = repo / "pyproject.toml"
    if not pyproject.is_file():
        return False
    try:
        return "agentic-engineering-system" in pyproject.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


_PINNED_AES_RE = re.compile(r"git\+https://[^\s'\"`]+agentic-engineering-system-canonical(?:\.git)?@[0-9a-fA-F]{7,40}")


def _pinned_aes_url(repo: Path) -> str | None:
    """Return a repo's pinned AES git URL from `.githooks/pre-push` so regen never uses a drifted global binary."""
    hook = repo / ".githooks" / "pre-push"
    if not hook.is_file():
        return None
    try:
        m = _PINNED_AES_RE.search(hook.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    return m.group(0) if m else None


def _regenerate_command(repo: Path) -> str:
    """Use `REGENERATE` (preserving overrides); honor `.githooks/pre-push` AES pin on `uvx`-only repos before falling back."""
    if REGENERATE != _DEFAULT_REGENERATE or _repo_has_lockstep(repo):
        return REGENERATE
    if pinned := _pinned_aes_url(repo):
        return f"uvx --from {shlex.quote(pinned)} lockstep check project"
    return f"{shlex.quote(Path(sys.executable).as_posix())} -m lockstep.cli check project"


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
        return ship_regen.commit_regenerated(run, repo, _regenerate_command(repo)) if settled else None
    run.step("abort the rebase", ["git", "-C", str(repo), "rebase", "--abort"])
    return (f"{branch} conflicts with {default} in: {', '.join(conflicts) or 'paths git did not name'}; the branch is unchanged. "
            f"Rebase it onto {default} and resolve these (a log file may take `merge=union` in .gitattributes), then ship again")


def _run_tree_check(run: Run, repo: Path, head: str, check_cmd: str, recheck: bool, committed: bool = False) -> str | None:
    """Run (or reuse cached pass for) `check_cmd` on `head`'s tree; return failure message or None."""
    check_cmd, fast_lane = resolve_doc_fast_check(run, repo, check_cmd, committed)
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    passed, budget_err = ship_budget.validate_cached_pass(run, repo, None if recheck else already_passed(tree, check_cmd, repo=repo))
    if budget_err: return budget_err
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
    if not passed:
        timed = getattr(run, "last_timed", None)
        record_pass(repo, tree, check_cmd, head, elapsed=timed.elapsed if timed is not None else None)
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


def _pre_check_refusal(run: Run, repo: Path, branch: str, head: str = "", intent_override: str | None = None) -> str | None:
    """Run pre-check planning, intent, anti-sprawl, and deletion-guard gates in short-circuiting order."""
    if err := _check_planning_gates(run, repo) or (intent_gate.check_gate(run, repo, head, intent_override) if head else None) or sprawl_refusal(run, repo): return err
    if deliv := contract_lock.deletion_guards_refusal(repo, run.say): return f"{deliv}; nothing was pushed"
    return None


def _dispatch_record(args: argparse.Namespace, repo: Path, run: Run) -> int | None:
    for opt, mod in ((args.record_privacy_check, privacy_gate), (args.record_intent_check, intent_gate)):
        if opt is not None: return mod.record_command(repo, opt, args.by, run.say, run.fail)
    return None


def _check_and_verify_fresh(run: Run, repo: Path, branch: str, head: str, args: argparse.Namespace) -> tuple[str, str | None]:
    """Run the tree check and retry once if `origin`'s default branch advances while the check runs."""
    def recheck_gates(new_head: str) -> str | None:
        return (_pre_check_refusal(run, repo, branch, new_head, args.intent_override)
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
    privacy_gate.add_arguments(parser); intent_gate.add_arguments(parser)
    args = parser.parse_args(argv)
    repo = Path(git(args.repo, "rev-parse", "--show-toplevel"))
    run = Run(repo)
    if (recorded := _dispatch_record(args, repo, run)) is not None: return recorded
    branch = git(repo, "branch", "--show-current")
    if not branch or branch in ("main", "master"): return run.fail(f"on {branch or 'a detached HEAD'}; ship works from a feature branch")
    if git(repo, "status", "--porcelain"): return run.fail("the tree has uncommitted changes; commit them first")
    if behind := privacy_gate.keeping_reads(repo, lambda: catch_up(run, repo, branch) or ship_regen.regenerate_stale(run, repo, _regenerate_command(repo)), run.say): return run.fail(f"{behind}; nothing was pushed")
    head = git(repo, "rev-parse", "HEAD")
    if gate_err := ship_check_choice.choose_check(run, repo, args) or _pre_check_refusal(run, repo, branch, head, args.intent_override): return run.fail(gate_err)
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
