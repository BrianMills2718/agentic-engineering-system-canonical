"""Ship's pre-check gates: the prior-art check, the hidden acceptance run, and the Company Planning gates loaded from
the add-on (`aes_addons.company_planning`) in each gate's mode.

Implements: ship/check-every-one-page-plan-a-merge-adds-or-changes
Implements: ship/company-planning-checks-are-a-switchable-add-on
Implements: ship/add-on-gates-switch-off-from-the-copier-answers
Implements: ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch
Implements: ship/refuse-goals-that-do-not-name-their-sources
Implements: ship/settings-come-from-config

Requirement text (generated):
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
    ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch: `ship` MUST read
        `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to
        `block`, tolerating unknown sibling check names written by newer Lockstep versions) and
        record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`):
        `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a
        change lacks a valid record (still refusing when the check tool itself cannot run), and
        `block` MUST refuse merges with missing or invalid prior-art records.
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
    ship/settings-come-from-config: Where the plan list lives SHALL be read when it is needed: from
        `$SHIP_PERSONAL_VPS` and `$SHIP_PLAN_LIST` when set, else from the top-level
        `plan_list_checkout:` and `plan_list_path:` keys of `graph-config.yaml` beside the project
        graph (found as requirement `the-project-graph-is-named-in-lockstep-yaml` says). When either
        is not named, a new repository with a package SHALL be refused with a message naming both
        keys; nothing is pushed. No other run reads them.
"""
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

from lockstep import ship_check_choice
from lockstep.plan_run import acceptance_record_refusal, latest_acceptance_record, load_acceptance_record
from lockstep.ship_planning import _Skipped, _Unavailable, merge_base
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
