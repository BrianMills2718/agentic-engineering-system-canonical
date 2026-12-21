"""Ship's pre-check gates: the prior-art check and the hidden acceptance run.

Implements: ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch

Requirement text (generated):
    ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch: `ship` MUST read
        `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to
        `block`, tolerating unknown sibling check names written by newer Lockstep versions) and
        record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`):
        `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a
        change lacks a valid record (still refusing when the check tool itself cannot run), and
        `block` MUST refuse merges with missing or invalid prior-art records.
"""
import os
import subprocess
from pathlib import Path

from lockstep import ship_check_choice
from lockstep.plan_run import acceptance_record_refusal, latest_acceptance_record, load_acceptance_record
from lockstep.plumbing.shell_exec import shell_command
from lockstep.ship_planning import _Unavailable, merge_base
from lockstep.ship_run import Run, git

PRIOR_ART_RULE = "prior-art rule (every OpenSpec change that adds a requirement holds an inline `## Prior art` section in proposal.md or a decided prior-art.json)"
# Lockstep's prior-art check, beside this module (ported from code2-workspace 2026-11-20 so ship needs no private checkout).
PRIOR_ART_CHECK = Path(__file__).resolve().with_name("prior_art.py")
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
    """Run the ship pre-check gates (the prior-art gate); a ConfigError refuses the merge with its message."""
    from lockstep.checks.config import ConfigError
    try:
        return _check_prior_art_gate(run, repo)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
