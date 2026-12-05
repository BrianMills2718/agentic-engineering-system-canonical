#!/usr/bin/env python3
"""Run a repository's check and merge its pull request only if the check passed.

Usage: ship [--repo DIR] [--check CMD] [--method merge|rebase|squash] [--recheck] [--keep-lane]
       [--privacy-override REASON]    or    ship --record-privacy-check SHA --by WHO

Steps (each printed and appended to `$SHIP_LOG_DIR/<date>.log`, stopping on failure): clean tree on a
non-default branch; one-page plans, prior-art check (`prior_art.py`), planning gate, and public privacy read
(`privacy_gate.py`); prepare fresh worktree env (`uv sync --all-extras` / `npm ci`) and run check (default
`make check`, skipped when this tree hash already passed in `$SHIP_STATE_DIR/passed.jsonl` unless `--recheck`);
verify clean tree and unchanged HEAD; push, open PR if needed, merge pinned to HEAD (`--match-head-commit`),
read back MERGED, and sweep finished lanes unless `--keep-lane` / `SHIP_KEEP_LANE=1`.

Merge method: `--method` if allowed, else default, else first allowed of rebase, squash, merge (excluding `merge`
when branch protection or rulesets require linear history). Planning gates read `planning.gate` /
`planning.one_page_plans` (and legacy `.copier-answers.yml` keys) from `origin/<default>` and record verdicts in
`planning-verdicts/<date>.jsonl`. New repos (first commit >= 2026-11-05) require a planning package on the plan
list or a complete one-page plan; validator runs under a fixed interpreter (`$SHIP_VALIDATOR_PYTHON`,
`/usr/bin/python3`, or `uv run --no-project`). Hidden acceptance (`lockstep accept check`) and check slots
(`$SHIP_CHECK_SLOTS`, default 3) are enforced before merge.

Implements: ship/install-ship-as-a-command-from-the-public-repository
Implements: ship/merge-only-the-commit-whose-check-passed
Implements: ship/rebase-a-branch-that-is-behind-the-default-branch-before-checking-it
Implements: ship/refuse-a-new-repository-with-no-planning-package
Implements: ship/check-every-one-page-plan-a-merge-adds-or-changes
Implements: ship/add-on-gates-switch-off-from-the-copier-answers
Implements: ship/refuse-a-branch-whose-hidden-acceptance-run-failed-or-is-out-of-date
Implements: ship/a-plan-repair-is-never-refused
Implements: ship/an-upkeep-only-change-is-never-refused
Implements: ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record
Implements: ship/a-record-only-change-is-never-refused
Implements: ship/refuse-a-planning-package-the-validator-rejects
Implements: ship/hold-a-new-repository-to-a-deployed-plan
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
"""
import argparse
import contextlib
import datetime
import fcntl
import json
import os
import re
import shutil
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from collections.abc import Callable

from lockstep import privacy_gate
from lockstep.passed_checks import already_passed, record_pass, state_dir
from lockstep.plan_run import acceptance_record_refusal, latest_acceptance_record, load_acceptance_record
from lockstep.ship_sprawl import sprawl_refusal
from lockstep.ship_planning import (
    DEFAULT_CHECK, ENVIRONMENTS, FENCE, NEW_FROM, NEW_RULE, ORIGIN_NAME, PACKAGE, PLAN_PATHS, PLAN_QUESTION,
    PLANNING_RULE, PLANS_DIR, RECORD_PATHS, SIZE_RULE, SMALL_PLAN, SMALL_PLAN_LINES, SMALL_PLAN_PARTS,
    SMALL_PLAN_PASS, SMALL_PLAN_READ, SMALL_PLAN_READ_FORM, _DEPENDENCY_FILES, _LOCK_FILES, _MODEL_ID, _VERSION,
    _Skipped, _Unavailable, _upkeep_file, committed_plan_pages, first_commit_day, incomplete_pages, is_makefile_check,
    merge_base, one_page_plan_gaps, one_page_plan_refusal, one_page_plans, outside_fences, passing_read,
    plan_content_unchanged, plan_list_refusal, plan_only_change, plan_unchanged_since, prepare_environment,
    upkeep_only_change,
)

METHODS = {"MERGE": "merge", "REBASE": "rebase", "SQUASH": "squash"}
# The repository settings that enable each method, and the order tried when the wanted one is not allowed.
ENABLED_BY = {"merge": "mergeCommitAllowed", "rebase": "rebaseMergeAllowed", "squash": "squashMergeAllowed"}
FALLBACK_ORDER = ("rebase", "squash", "merge")
SETTINGS_FIELDS = "defaultBranchRef,viewerDefaultMergeMethod," + ",".join(ENABLED_BY.values())
VALIDATOR = "plugins/company-planning/skills/planning-compliance/scripts/validate_planning_package.py"
GOAL_PROVENANCE = ("plugins/company-planning/scripts/goal_provenance.py",
                   "plugins/company-planning/scripts/goal_provenance_prompt.yaml")
# Interpreters that may run the validator, best first; each is tried with VALIDATOR_IMPORTS (the validator's
# third-party imports: jsonschema in initiative_home.py, pydantic in coverage_check.py).
VALIDATOR_PYTHONS = (["/usr/bin/python3"],
                     ["uv", "run", "--no-project", "--with", "jsonschema", "--with", "pydantic", "python"])
VALIDATOR_IMPORTS = "import jsonschema, pydantic"
IMPORT_ERRORS = ("ModuleNotFoundError:", "ImportError:")   # the exception class that ends a Python traceback
GOAL_LINE = re.compile(r"^(ok|WAIT|FAIL)\s+goal provenance:.*?\(required from (\d{4}-\d{2}-\d{2})\)", re.M)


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

    def step(self, name: str, cmd: list[str] | str, *, shell: bool = False, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        """Run one step in the repository, print and log its exit status and time."""
        started = time.monotonic()
        result = subprocess.run(cmd, cwd=self.repo, shell=shell, capture_output=True, text=True,
                                env={**os.environ, "NO_COLOR": "1", **(env or {})})
        line = f"ship: {name}: exit status {result.returncode} ({time.monotonic() - started:.1f} s)"
        print(line)
        self.write(line)
        self.write(result.stdout + result.stderr)
        return result

    def fail(self, message: str) -> int:
        """Report why the run stopped; exit status 1."""
        line = f"ship: stopped: {message}; exit status 1 (log {self.log})"
        print(line)
        self.write(line)
        return 1


def git(repo: Path, *args: str) -> str:
    """Return git's stripped output, raising on failure."""
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def validator_python(run: Run) -> list[str] | None:
    """Return the command that runs the planning validator, or None when no interpreter has its packages.

    Never sys.executable: ship is often called from a project's venv, which lacks the validator's packages
    (issue 197). $SHIP_VALIDATOR_PYTHON is taken as given; otherwise the first VALIDATOR_PYTHONS candidate whose
    probe exits 0 wins. The probe runs outside the repository so nothing in it can shadow an import.
    """
    named = os.environ.get("SHIP_VALIDATOR_PYTHON")
    if named:
        return shlex.split(named)
    for candidate in VALIDATOR_PYTHONS:
        try:
            probe = subprocess.run([*candidate, "-c", VALIDATOR_IMPORTS], cwd=run.log.parent,
                                   capture_output=True, text=True, timeout=120)
            status = f"exit status {probe.returncode}"
            usable = probe.returncode == 0
            detail = (probe.stdout + probe.stderr).strip().splitlines()[-1:] or [""]
        except (OSError, subprocess.TimeoutExpired) as error:
            status, usable, detail = f"could not start ({error})", False, [""]
        run.write(f"ship: validator interpreter {' '.join(candidate)}: {status} {detail[0]}".rstrip())
        if usable:
            return list(candidate)
    return None


def import_failure(result: subprocess.CompletedProcess) -> str | None:
    """Return the last traceback line when the process died on an import error, else None.

    A Python traceback ends with the exception's class name, so this reads that name, not prose.
    """
    lines = result.stderr.strip().splitlines()
    last = lines[-1] if lines else ""
    return last if result.returncode != 0 and last.startswith(IMPORT_ERRORS) else None


# Lockstep's prior-art check, beside this module (ported from code2-workspace 2026-11-20 so ship needs no private checkout).
PRIOR_ART_CHECK = Path(__file__).resolve().with_name("prior_art.py")
# Fully generated by `lockstep check project`; a rebase conflict confined to these is settled by regenerating them.
GENERATED = ("docs/status.md", "docs/links.json")
REGENERATE = "uv run lockstep check project"             # override: SHIP_REGENERATE
ACCEPT_RERUN = "uv run lockstep accept check {change} --run-dir {run_dir}"  # override: SHIP_ACCEPT_RERUN
PRIOR_ART_PYTHON = ["uv", "run", "--no-project", "--with", "jsonschema", "python"]
CHANGES_DIR = "openspec/changes/"


def prior_art_refusal(run: Run, repo: Path) -> str | None:
    """Return why the prior-art rule stops the merge, or None when every change the merge touches passes.

    Runs Lockstep's prior-art check (prior_art.py beside this module) on the files under openspec/changes/ that the merge adds or changes
    (every unarchived change when there is no merge base). Anything other than exit 0 refuses: a check that is
    missing or cannot run is not taken as a pass.

    Implements: ship/refuse-a-merge-whose-openspec-change-lacks-a-prior-art-record
    """
    base = merge_base(repo)
    files: list[str] | None = None
    if base:
        changed = subprocess.run(["git", "-C", str(repo), "diff", "-z", "--name-only", "--diff-filter=d", base, "HEAD",
                                  "--", CHANGES_DIR], capture_output=True, text=True)
        if changed.returncode == 0:
            files = [path for path in changed.stdout.split("\0") if path]
            if not files:
                line = "ship: prior-art check not run: this merge adds or changes no OpenSpec change"
                print(line)
                run.write(line)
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
        line = f"ship: {said.splitlines()[-1] if said else 'prior-art check passed'}"
        print(line)
        run.write(line)
        return None
    if result.returncode == 1:
        return f"{PRIOR_ART_RULE}: an OpenSpec change this merge adds or changes has no decided prior-art record:\n{said}"
    return _Unavailable(f"{PRIOR_ART_RULE}: the prior-art check could not run (exit {result.returncode}); this is not a verdict "
                        f"on the record. Its output:\n{said}")


def _missing_package_refusal(run: Run, repo: Path, first_day: str, new: bool) -> str | None:
    if new:
        pages = one_page_plans(repo)
        complete = [page for page, gaps in pages.items() if not gaps]
        if complete:
            run.say(f"ship: new repository (first commit {first_day}) has no planning package; it has a complete "
                    f"one-page plan ({', '.join(complete)}), which the {SIZE_RULE} accepts for small planned work")
            return None
        lacking = f" Its one-page plan is incomplete: {incomplete_pages(pages)}." if pages else ""
        return (f"{NEW_RULE}: new repository (first commit {first_day}) with no planning package ({PACKAGE}) and no "
                f"complete one-page plan ({PLANS_DIR}<name>.md; {SIZE_RULE}).{lacking} For small planned work write "
                "the one-page plan; otherwise build the package with the company-planning:planning-compliance skill")
    run.say(f"ship: warning: {PLANNING_RULE}: repository (first commit {first_day}) has no planning package "
            f"({PACKAGE}); not refused. Build it with the company-planning:planning-compliance skill when this "
            "repository is next planned")
    return None


def _run_planning_validator(run: Run, repo: Path, python: list[str], validator: str) -> str | None:
    from lockstep.plan_check import validator_command
    command = validator_command(python, validator, repo)
    result = run.step("planning package", command)
    print((result.stdout + result.stderr).rstrip())
    broken = import_failure(result)
    if broken:
        return _Unavailable(f"the planning validator could not run ({broken}). This is not a verdict on the planning "
                            "package. Set SHIP_VALIDATOR_PYTHON to an interpreter that has the validator's packages")
    goals = GOAL_LINE.search(result.stdout)
    if goals:
        run.say(f"ship: goal provenance: {goals.group(1)} (required from {goals.group(2)})")
    if result.returncode == 0:
        return None
    aged = run.step("planning package without the freshness check", [*command, "--no-freshness"])
    if aged.returncode == 0:
        run.say(f"ship: warning: the planning package {PACKAGE} is out of date: its plan content changed "
                "since its cold review (it passes without that check); not refused. Run the cold review again "
                "(company-planning:planning-compliance) and record the revision it read")
        return None
    return (f"the planning package is not compliant (validator exit {result.returncode}); rebuild it "
            "with the company-planning:planning-compliance skill, commit, and ship again")


def planning_gate(run: Run, repo: Path, *, always_validate: bool = False) -> str | None:
    """Return why the planning rules stop the merge, or None when it may proceed.

    always_validate runs the validator even when the merge changes no plan content (the merge-base check of a plan repair).
    """
    first_day = first_commit_day(repo)
    if first_day is None:
        return _Unavailable(f"{NEW_RULE}: could not read this repository's first commit")
    new = first_day >= NEW_FROM
    if not (repo / PACKAGE).is_file():
        return _missing_package_refusal(run, repo, first_day, new)
    if new:
        refused = plan_list_refusal(run, repo)
        if refused:
            return refused
    from lockstep.plan_check import fetch_planning_validator  # here, not at the top: plan_check imports ship
    validator, refused = fetch_planning_validator(run)
    if validator is None:
        return _Unavailable(refused or "the planning validator could not be fetched")
    python = validator_python(run)
    if python is None:
        return _Unavailable(f"the planning validator could not run: none of {', '.join(' '.join(c) for c in VALIDATOR_PYTHONS)} "
                            f"imports the validator's packages ({VALIDATOR_IMPORTS}). This is not a verdict on the planning "
                            "package. Install them for /usr/bin/python3, or set SHIP_VALIDATOR_PYTHON to an interpreter that has them")
    skipped = None if always_validate else plan_content_unchanged(run, repo, python, validator)
    if skipped:
        run.say(f"ship: skipped the planning validator: {skipped}")
        return _Skipped(skipped)
    return _run_planning_validator(run, repo, python, validator)


ANSWERS = ".copier-answers.yml"


def addon_off_line(run: "Run", gate: str, key: str) -> None:
    line = f"ship: {gate}: off ({ANSWERS} {key}: false)"
    print(line)
    run.write(line)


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
        print(line)
        run.write(line)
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
    """
    head = git(repo, "rev-parse", "HEAD")
    receipt, unreadable = latest_acceptance_record(repo, branch, merge_base(repo), run.rebased_from)
    for path in unreadable:
        line = f"ship: warning: skipped an unreadable run record {path}"
        print(line)
        run.write(line)
    if receipt is None:
        line = "ship: no hidden-test run recorded for this branch"
        print(line)
        run.write(line)
        return None
    run_id, rec, run_dir = receipt
    if (run.rebased_from and run.rebased_from != head
            and acceptance_record_refusal(run_id, rec, run.rebased_from) is None):
        # ship's own rebase moved the branch past a passing run: run the hidden tests again on the rebased commit.
        line = f"ship: rebased past run {run_id}; running the hidden tests again at {head[:12]}"
        print(line)
        run.write(line)
        command = ((os.environ.get("SHIP_ACCEPT_RERUN") or ACCEPT_RERUN)
                   .replace("{change}", shlex.quote(str(rec.get("change", ""))))
                   .replace("{run_dir}", shlex.quote(str(run_dir))))
        run.step("hidden tests again", command, shell=True)
        try:
            rec = load_acceptance_record(run_dir)
        except (OSError, ValueError):
            return f"the hidden-test rerun left no readable record in {run_dir}; run `lockstep accept check` in this worktree"
    refusal = acceptance_record_refusal(run_id, rec, head)
    if refusal is not None:
        return refusal
    line = f"ship: hidden tests passed in run {run_id} at {head[:12]} ({rec['accept']['passed']} passed)"
    print(line)
    run.write(line)
    return None


def base_planning_refusal(run: Run, repo: Path) -> str | None:
    """Why the planning gate refuses the merge base, or None when the base passes (or cannot be judged).

    The plan-repair exception lets a documentation branch repair a failing package, never make a passing one
    fail (issue #261: a docs-only branch broke goal provenance and blocked every later ship).
    """
    base = merge_base(repo)
    if not base:
        return "the merge base could not be found"
    scratch = tempfile.mkdtemp(prefix="ship-base-")
    tree = Path(scratch) / "base"
    added = run.step("check out the merge base", ["git", "-C", str(repo), "worktree", "add", "--detach", str(tree), base])
    try:
        if added.returncode:
            return None
        return planning_gate(run, tree, always_validate=True)
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(tree)], capture_output=True)
        shutil.rmtree(scratch, ignore_errors=True)


@contextlib.contextmanager
def check_slot(run: Run, repo: Path):
    """Hold one machine-wide check slot while the body runs; yield the slot number, or None when none came free.

    A slot is a flock on a file under $SHIP_STATE_DIR/check-slots, so a killed run frees it at once. The file
    says which repository holds it, and a run that has to wait prints that list once. $SHIP_CHECK_SLOTS = 0
    turns the limit off (yields 0 without locking).
    """
    slots = int(os.environ.get("SHIP_CHECK_SLOTS", CHECK_SLOTS))
    if slots <= 0:
        yield 0
        return
    wait = float(os.environ.get("SHIP_SLOT_WAIT", SLOT_WAIT))
    folder = state_dir() / "check-slots"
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
            line = f"ship: all {slots} check slots are taken ({'; '.join(busy)}); waiting up to {wait:.0f} s"
            print(line)
            run.write(line)
            announced = True
        time.sleep(min(SLOT_POLL, max(0.0, wait - waited)))
    if held is not None and announced:
        line = f"ship: check slot {number} free after {time.monotonic() - started:.0f} s"
        print(line)
        run.write(line)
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


def regenerate(run: Run, repo: Path, note: Callable[[str], None]) -> str | None:
    """After a rebase that took the default branch's generated pages, rebuild them and commit any change.

    Implements: ship/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
    """
    command = os.environ.get("SHIP_REGENERATE") or REGENERATE
    pages = ", ".join(GENERATED)
    if run.step("regenerate the generated pages", command, shell=True).returncode != 0:
        return f"the rebase took the default branch's {pages}, but `{command}` failed; run it, commit, then ship again"
    others = [line[3:] for line in subprocess.run(["git", "-C", str(repo), "status", "--porcelain"],
                                                  capture_output=True, text=True).stdout.splitlines()
              if line[3:] not in GENERATED]
    if others:
        return (f"`{command}` also changed {', '.join(others)}; review and commit them, then ship again")
    changed = [line[3:] for line in subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--", *GENERATED],
                                                   capture_output=True, text=True).stdout.splitlines()]
    if not changed:
        note(f"regenerated {pages}: unchanged")
        return None
    # Only the pages that changed: a repository may not produce every generated page, and git add refuses a missing path.
    run.step("stage the generated pages", ["git", "-C", str(repo), "add", "--", *changed])
    done = run.step("commit the generated pages", ["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m",
                                                   f"Regenerate {pages} after rebasing (ship)"])
    if done.returncode != 0:
        return f"regenerated {pages} but could not commit it; commit it, then ship again"
    note(f"regenerated {pages} and committed it")
    return None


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
        note("not rebased: the fetch failed, so the branch is merged as it is")
        return None
    head_ref = subprocess.run(["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
                              capture_output=True, text=True)
    default = head_ref.stdout.strip() if head_ref.returncode == 0 and head_ref.stdout.strip() else "origin/main"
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
        return regenerate(run, repo, note) if settled else None
    run.step("abort the rebase", ["git", "-C", str(repo), "rebase", "--abort"])
    return (f"{branch} conflicts with {default} in: {', '.join(conflicts) or 'paths git did not name'}; the branch is unchanged. "
            f"Rebase it onto {default} and resolve these (a log file may take `merge=union` in .gitattributes), then ship again")


def _check_prior_art_gate(run: Run, repo: Path) -> str | None:
    """Run and record the ship `prior-art` gate under `checks.prior-art` from the default branch."""
    from lockstep.checks.config import check_setting
    from lockstep.checks.gate_records import record_gate_verdict

    prior_mode = check_setting(repo, "prior-art")
    no_record: str | None = None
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
        incomplete = _gated(run, repo, "one-page plans", "one_page_plans", "ship_one_page_plans", one_page_plan_refusal)
        if incomplete:
            return f"{incomplete}; nothing was pushed"
        if prior_err := _check_prior_art_gate(run, repo):
            return prior_err
        refused = _gated(run, repo, "planning gate", "gate", "ship_planning_gate", planning_gate)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    if not refused:
        return None
    changed = plan_only_change(repo)
    if changed is not None and base_planning_refusal(run, repo) is None:
        return (f"{refused}; this branch changes only planning and documentation files, but the merge "
                "base passes the planning gate, so the branch would make a compliant package fail "
                "(a plan repair may fix a failing package, never break a passing one); nothing was pushed")
    if changed is not None:
        run.say(f"ship: planning gate not met ({refused}), but this branch changes only planning and "
                f"documentation files ({len(changed)}), so it may merge: a plan must always be able to become "
                "compliant")
        return None
    changed = upkeep_only_change(repo)
    if changed is None:
        return f"{refused}; nothing was pushed"
    run.say(f"ship: planning gate not met ({refused}), but this branch is upkeep only ({len(changed)} files: "
            "model names, dependency versions, lock files, documentation or record-only folders "
            f"{', '.join(RECORD_PATHS)}), so it may merge")
    return None


def _run_tree_check(run: Run, repo: Path, head: str, check_cmd: str, recheck: bool) -> str | None:
    """Run (or reuse cached pass for) `check_cmd` on `head`'s tree; return failure message or None."""
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    passed = None if recheck else already_passed(tree, check_cmd)
    if passed:
        run.say(f"ship: check skipped: tree {tree[:12]} already passed `{check_cmd}` at {passed.get('time')} "
                f"(head {str(passed.get('head'))[:8]})")
    else:
        with check_slot(run, repo) as slot:
            if slot is None:
                return (f"no check slot came free within {os.environ.get('SHIP_SLOT_WAIT', SLOT_WAIT)} s "
                        f"(SHIP_CHECK_SLOTS={os.environ.get('SHIP_CHECK_SLOTS', CHECK_SLOTS)}); nothing was pushed")
            failed = prepare_environment(run, repo, check_cmd)
            if failed:
                return f"the environment could not be set up: {failed}; nothing was pushed"
            # pipefail: a check written as `cmd | tail -1` must fail when cmd fails, not report tail's 0.
            check = run.step(f"check `{check_cmd}` on {head[:8]}", ["bash", "-o", "pipefail", "-c", check_cmd])
        tail = "\n".join((check.stdout + check.stderr).rstrip().splitlines()[-15:])
        if tail:
            print(tail)
        if check.returncode != 0:
            return "the check failed; nothing was pushed"
    if git(repo, "status", "--porcelain") or git(repo, "rev-parse", "HEAD") != head:
        return "the check changed the tree or HEAD; commit what it wrote and ship again"
    if not passed:
        record_pass(repo, tree, check_cmd, head)
    return None


def _pre_check_refusal(run: Run, repo: Path, branch: str) -> str | None:
    """Run pre-check acceptance, planning, and anti-sprawl gates in order."""
    if hidden := accept_refusal(run, repo, branch):
        return f"{hidden}; nothing was pushed"
    return _check_planning_gates(run, repo) or sprawl_refusal(run, repo)


def main(argv: list[str] | None = None) -> int:
    """Ship the current branch of --repo; return 0 only when its pull request is merged."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--check", default=DEFAULT_CHECK)
    parser.add_argument("--method", choices=sorted(METHODS.values()))
    parser.add_argument("--recheck", action="store_true", help="run the check even if this tree already passed it")
    parser.add_argument("--keep-lane", action="store_true", help="after the merge, do not remove this lane (also SHIP_KEEP_LANE=1)")
    parser.add_argument("--sweep-current", action="store_true", help="remove the current lane even when ship is invoked from inside it")
    privacy_gate.add_arguments(parser)
    args = parser.parse_args(argv)
    repo = Path(git(args.repo, "rev-parse", "--show-toplevel"))
    run = Run(repo)
    if args.record_privacy_check is not None:
        return privacy_gate.record_command(repo, args.record_privacy_check, args.by, run.say, run.fail)
    branch = git(repo, "branch", "--show-current")
    if not branch or branch in ("main", "master"):
        return run.fail(f"on {branch or 'a detached HEAD'}; ship works from a feature branch")
    if git(repo, "status", "--porcelain"):
        return run.fail("the tree has uncommitted changes; commit them first")
    if behind := privacy_gate.keeping_reads(repo, lambda: catch_up(run, repo, branch), run.say):
        return run.fail(f"{behind}; nothing was pushed")
    head = git(repo, "rev-parse", "HEAD")
    if gate_err := _pre_check_refusal(run, repo, branch):
        return run.fail(gate_err)
    gh = _gh_for(run, repo)
    if not (method := choose_method(run, args.method, gh=gh)):
        return run.fail("no merge method is allowed on this repository; nothing was pushed")
    if unread := privacy_gate.refusal(repo, head, args.privacy_override, run.say):
        return run.fail(f"{unread}\nnothing was pushed")
    if check_err := _run_tree_check(run, repo, head, args.check, args.recheck):
        return run.fail(check_err)
    status = _merge(run, branch, head, method, gh=gh)
    if status == 0:
        sweep_lanes(run, repo, keep=args.keep_lane or os.environ.get("SHIP_KEEP_LANE") == "1", sweep_current=args.sweep_current)
    return status


def _merge(run: "Run", branch: str, head: str, method: str, gh: str = "gh") -> int:
    """Push the checked head, open the pull request when there is none, merge it and read it back."""
    if run.step("push", ["git", "push", "-u", "origin", branch]).returncode != 0:
        return run.fail("push failed")
    # Only an open one: `gh pr view <branch>` also returns a merged pull request, and merging that again
    # exits 0 and reads back MERGED while the new commit never lands (code2-workspace #206, 2026-11-07).
    view = run.step("find open pull request", [gh, "pr", "list", "--head", branch, "--state", "open", "--json", "number", "-q", ".[0].number"])
    number = view.stdout.strip() if view.returncode == 0 else ""
    if not number:
        created = run.step("open pull request", [gh, "pr", "create", "--fill", "--head", branch])
        if created.returncode != 0:
            return run.fail("could not open the pull request")
        number = created.stdout.strip().rsplit("/", 1)[-1]
    merged = run.step(f"merge #{number} ({method})", [gh, "pr", "merge", number, f"--{method}", "--match-head-commit", head])
    if merged.returncode != 0:
        return run.fail(f"gh pr merge #{number} failed")
    state = run.step(f"read back #{number}", [gh, "pr", "view", number, "--json", "state,mergeCommit"])
    data = json.loads(state.stdout or "{}") if state.returncode == 0 else {}
    if data.get("state") != "MERGED":
        return run.fail(f"#{number} reads back as {data.get('state', 'unknown')}, not MERGED")
    run.say(f"ship: merged #{number} as {(data.get('mergeCommit') or {}).get('oid', '?')}; exit status 0")
    return 0


def sweep_script() -> Path:
    """Return lane_sweep.py beside the real ship.py; ship runs through the ~/.local/bin/ship symlink."""
    return Path(__file__).resolve().with_name("lane_sweep.py")


def sweep_lanes(run: "Run", repo: Path, keep: bool = False, sweep_current: bool = False) -> None:
    """Remove finished lanes; keep this one when `keep` or caller cwd is inside it unless `sweep_current`."""
    try:
        lane = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
        main_repo = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent.resolve()
        try:
            inside_lane = Path.cwd().resolve().is_relative_to(lane) and lane != main_repo
        except OSError:
            inside_lane = False
        keep_cwd = inside_lane and not keep and not sweep_current
        mode = "--keep-lane" if (keep or keep_cwd) else "--merged-lane"
        run.step("sweep finished lanes", [sys.executable, str(sweep_script()), "--apply", "--repo", str(main_repo), mode, str(lane)])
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
