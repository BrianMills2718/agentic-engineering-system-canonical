"""Company Planning merge checks for `ship` (the add-on): the planning package, one-page plans and the plan-repair
and upkeep exemptions. `ship` loads this module only when a repository's `lockstep.yaml` turns a gate on.

Implements: ship/refuse-a-new-repository-with-no-planning-package, ship/check-every-one-page-plan-a-merge-adds-or-changes,
    ship/a-plan-repair-is-never-refused, ship/an-upkeep-only-change-is-never-refused, ship/a-record-only-change-is-never-refused,
    ship/hold-a-new-repository-to-a-deployed-plan, ship/validate-the-planning-package-only-when-the-merge-changes-plan-content,
    ship/refuse-a-planning-package-the-validator-rejects, ship/company-planning-checks-are-a-switchable-add-on,
    ship/refuse-goals-that-do-not-name-their-sources, ship/settings-come-from-config

Requirement text (generated):
    ship/refuse-a-new-repository-with-no-planning-package: Before running the check,
        `scripts/ship.py` SHALL refuse, with nothing pushed, a repository whose first commit is on
        or after 2026-11-05 and that has neither `docs/planning/planning-package.json` nor a
        complete one-page plan (requirement "Check every one-page plan a merge adds or changes"),
        naming the rule, the one-page plan and the company-planning:planning-compliance skill, and
        naming what each incomplete one-page plan lacks. A new repository with no package and at
        least one complete one-page plan committed under `docs/plans/` SHALL proceed: ship SHALL
        print and log one line naming the page, and SHALL not read the plan list. For this it reads
        every committed one-page plan, whether or not the merge touches it; a page git does not
        track does not count. A repository whose first commit is earlier SHALL merge with a printed
        warning that names the rule and the skill. It applies only when ship merges in that
        repository; ship SHALL start no agent for it.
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
    ship/a-plan-repair-is-never-refused: When the planning gate would refuse (no package, or a
        package the validator rejects), `scripts/ship.py` SHALL still let the branch proceed when
        every file it changes since its merge base with the default branch is a planning or
        documentation file (under `docs/`, `wiki/` or `planning/`, or any `*.md`), and SHALL print
        that it did so. A branch that changes any other file SHALL be refused as before. The
        exception repairs, never breaks: ship SHALL also run the planning gate on the merge base,
        and when the base passes it SHALL refuse the branch (the branch would make a compliant
        package fail; issue #261).
    ship/an-upkeep-only-change-is-never-refused: When the planning gate would refuse (no package, or
        a package the validator rejects), `scripts/ship.py` SHALL still let the branch proceed when
        every file it changes since its merge base with the default branch is upkeep: a planning or
        documentation file as in "A plan repair is never refused", a lock file (`uv.lock`,
        `package-lock.json` and the like), or a file whose added lines equal its removed lines once
        model names (and, in dependency manifests, version numbers) are masked, with at least one
        name or version really changed. Ship SHALL print that the branch is upkeep only and how many
        files it changes. A branch that changes any other file, or adds or deletes a file outside
        the documentation rule, SHALL be refused as before. The classification is the one Company
        Planning's validator uses for package freshness.
    ship/a-record-only-change-is-never-refused: `scripts/ship.py` SHALL treat a file under `cases/`,
        `results/` or `raw/` as upkeep for "An upkeep-only change is never refused", so a branch
        that only adds or changes a run's record (its case folder, result files, captured sources)
        merges without the planning package gate. A branch that also changes any file outside those
        folders, the documentation rule and the model/lock rule SHALL be refused as before. Ship's
        printed line SHALL name the record-only folders.
    ship/hold-a-new-repository-to-a-deployed-plan: `scripts/ship.py` SHALL treat a repository as new
        when its earliest first commit (`git log --max-parents=0 --format=%cI`) is dated on or after
        2026-11-05. A new repository with no planning package and no complete one-page plan SHALL be
        refused, naming the company-planning:planning-compliance skill. A new repository with a
        package SHALL also be listed in the plan list: the file `plan_list_path:` names on
        `origin/main` of the checkout `plan_list_checkout:` names (Requirement:
        settings-come-from-config; fetched first, a failed fetch leaving the last fetched list),
        matched on the repository name of its clone URL, so its review page deploys; if it is not
        listed, ship SHALL refuse and print the exact line to add. When that list cannot be read,
        ship SHALL refuse and say why. Each refusal names the rule.
    ship/validate-the-planning-package-only-when-the-merge-changes-plan-content: Before running the
        validator, `scripts/ship.py` SHALL ask whether the merge (from the merge base with the
        default branch to HEAD) changes plan content. Plan content SHALL be what the validator's
        freshness check counts, read by calling the validator's own `freshness()` with the merge
        base as the reviewed revision, never a second list in ship; a change to
        `docs/planning/planning-package.json` itself SHALL also count. When the merge changes no
        plan content, ship SHALL not run the validator and SHALL print and log one line saying it
        skipped the validator and why. When it changes plan content, ship SHALL validate as before.
        When the answer cannot be had (no merge base, a validator without `freshness()`, an error),
        ship SHALL validate. Checking the merge base for a plan repair SHALL always validate. The
        new-repository rules SHALL apply as before: a new repository with no package is refused, and
        one with a package must be on the plan list.
    ship/refuse-a-planning-package-the-validator-rejects: Before running the check,
        `scripts/ship.py` SHALL look for `docs/planning/planning-package.json`. When it exists, ship
        SHALL run Company Planning's `validate_planning_package.py` on it, read from `origin/main`
        of the company-planning repository (`$SHIP_COMPANY_PLANNING`, default
        `~/code2/company-planning`, fetched first), and stop with nothing pushed unless the
        validator exits 0 or fails only for age (below). This holds however old the repository is.
        When the validator cannot be fetched or run, ship SHALL stop, and SHALL say it could not
        run, which is not a verdict on the package. ship SHALL run the validator under a fixed
        interpreter that imports its packages (`jsonschema`, `pydantic`), never under ship's own
        python, which is a project's venv when a caller such as `uv run scripts/release.py` runs
        ship: the first of `/usr/bin/python3` and `uv run --no-project --with jsonschema --with
        pydantic python` that imports both, or the command line in `$SHIP_VALIDATOR_PYTHON`. A
        validator that dies on an import error SHALL stop ship as "could not run", without the
        `--no-freshness` rerun. When the validator rejects the package, ship SHALL run it once more
        with `--no-freshness`; when that run exits 0, the package failed only for its age, so ship
        SHALL print a warning that names the out-of-date package and proceed.
    ship/company-planning-checks-are-a-switchable-add-on: The Company Planning merge checks (the
        planning-package gate and its validator launch, the new-repository and plan-list rules, the
        one-page-plan check, and the plan-repair, upkeep-only and record-only exemptions) SHALL live
        in the add-on `aes_addons.company_planning`, outside core's line budget. `ship` SHALL load
        it only to run a gate that `planning.gate` or `planning.one_page_plans` in `lockstep.yaml`
        (or the copier answers) leaves on; both stay `off` by default and keep their `off`, `warn`
        and `block` modes. When the add-on cannot be imported, an enabled gate SHALL refuse the
        merge as unavailable (recorded as `unavailable`), never pass silently. A repository's
        results with the add-on present SHALL be the same as before the move.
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

from __future__ import annotations

import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

from lockstep.gitio import git_or_empty as _git_read
from lockstep.ship_planning import (
    PLANS_DIR, SMALL_PLAN_LINES, _Skipped, _Unavailable, incomplete_pages, merge_base, one_page_plans,
)

if TYPE_CHECKING:
    from lockstep.ship import Run


PACKAGE = "docs/planning/planning-package.json"
NEW_FROM = "2026-11-05"   # a first commit on or after this date is a new repository (Brian, 2026-11-04)
PLANNING_RULE = "planning rule (agents/topics/working-method.md, \"Starting work on a project\")"
NEW_RULE = "new-repository rule (agents/topics/working-method.md, \"Starting work on a project\")"
# The one-page plan for small planned work (Brian, 2026-11-15, "6 all": decision record 0010). The marker line, the
# heading names and the wording of the read line were inferred by agent.
SIZE_RULE = "plan size rule (agents/topics/working-method.md, \"Plan size\")"
ORIGIN_NAME = re.compile(r"([^/:]+)[/:]([^/:]+?)(?:\.git)?/?$")
PLAN_PATHS = ("docs/", "wiki/", "planning/")   # with any *.md: what a plan repair may change
# Record-only folders: a run's case folder, result files and captured sources. Adding a result there changes no
# behavior the planning package describes (Brian, 2026-11-10, "fix it: 1 to 4", recommendation 1).
RECORD_PATHS = ("cases/", "results/", "raw/")

# Upkeep that changes no required behavior (Brian, 2026-11-06, "i aprpove": model-name, dependency-version and
# documentation updates do not count as work). The same rule as Company Planning's freshness check
# (validate_planning_package.py, _is_upkeep); judged from the lines a branch changes, never from its messages.
_MODEL_ID = re.compile(r"(?:[A-Za-z0-9_.-]+/)*(?:gpt|gemini|claude|o[1-9]|llama|mistral|mixtral|deepseek|qwen|grok|kimi|glm|"
                       r"command|sonar|phi|gemma|nova)-[A-Za-z0-9_.:-]*[A-Za-z0-9]", re.IGNORECASE)
_VERSION = re.compile(r"\d+(?:\.\d+)+(?:[a-z]+\d*)?")
_LOCK_FILES = {"uv.lock", "poetry.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "Cargo.lock",
               "Gemfile.lock", "go.sum", "composer.lock", "Pipfile.lock"}
_DEPENDENCY_FILES = {"pyproject.toml", "package.json", "Cargo.toml", "go.mod", "Gemfile", "Pipfile"}

# Asks the validator's own freshness check (validate_planning_package.py, freshness()) whether plan content differs
# between the merge base and HEAD, so plan content has one definition: the validator's. Prints one JSON line after
# PLAN_ANSWER; {"entry": false} when the validator has no freshness().
PLAN_QUESTION = """
import copy, importlib.util, json, sys
from pathlib import Path
validator, repo, package, base = sys.argv[1:5]
sys.path.insert(0, str(Path(validator).parent))
spec = importlib.util.spec_from_file_location("ship_plan_validator", validator)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
if not callable(getattr(module, "freshness", None)):
    print("PLAN_ANSWER " + json.dumps({"entry": False}))
    sys.exit(0)
manifest = json.loads(Path(package).read_text())
asked = copy.deepcopy(manifest) if isinstance(manifest, dict) else {}
asked["subject_revision"] = base
parts = asked.get("parts") if isinstance(asked.get("parts"), dict) else {}
if isinstance(parts.get("cold_review"), dict):
    parts["cold_review"]["reviewed_revision"] = base
row = module.freshness(Path(repo), Path(package), asked)
print("PLAN_ANSWER " + json.dumps({"entry": True, "ok": bool(row.get("ok")), "changed": row.get("changed") or [],
                                    "problems": row.get("problems") or []}))
"""


def first_commit_day(repo: Path) -> str | None:
    """Return the date of the repository's earliest first commit as YYYY-MM-DD, or None when it cannot be read."""
    done = subprocess.run(["git", "-C", str(repo), "log", "--max-parents=0", "--format=%cI"],
                          capture_output=True, text=True)
    stamps = done.stdout.split()
    if done.returncode != 0 or not stamps:
        return None
    return min(datetime.datetime.fromisoformat(stamp) for stamp in stamps).date().isoformat()


def plan_list_refusal(run: Any, repo: Path) -> str | None:
    """Return why a new repository's review page would not deploy, or None when it is on the plan list."""
    from lockstep.checks.project_graph import graph_setting, plan_list_config
    config, why = plan_list_config(repo, run.write)
    if config is None:
        return f"{NEW_RULE}: {why}"
    checkout, plan_list = (graph_setting("plan_list_checkout", "SHIP_PERSONAL_VPS", config),
                           graph_setting("plan_list_path", "SHIP_PLAN_LIST", config))
    if not checkout or not plan_list:
        return (f"{NEW_RULE}: no plan list is named: set `plan_list_checkout:` and `plan_list_path:` in {config} "
                "(or SHIP_PERSONAL_VPS and SHIP_PLAN_LIST), so ship cannot tell whether this repository's review page deploys")
    url = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True)
    match = ORIGIN_NAME.search(url.stdout.strip())
    if url.returncode != 0 or not match:
        return f"{NEW_RULE}: could not read this repository's name from its origin ({url.stdout.strip() or 'none'})"
    owner, name = match.groups()
    source = Path(checkout).expanduser()
    # A failed fetch leaves the last fetched list; a line merged on GitHub counts only after a fetch.
    run.step("fetch the plan-list checkout", ["git", "-C", str(source), "fetch", "-q", "origin"])
    shown = run.step("read the plan list", ["git", "-C", str(source), "show", f"origin/main:{plan_list}"])
    if shown.returncode != 0:
        return (f"{NEW_RULE}: could not read {plan_list} from {source} origin/main (git exit {shown.returncode}: "
                f"{shown.stderr.strip()}), so ship cannot tell whether this repository's review page deploys")
    urls = [line.split()[2] for line in shown.stdout.splitlines()
            if not line.lstrip().startswith("#") and len(line.split()) >= 3]
    listed = {found.group(2) for found in map(ORIGIN_NAME.search, urls) if found}
    if name not in listed:
        return (f"{NEW_RULE}: {name} is not on the plan list, so its review page would not deploy. Add this line to "
                f"{plan_list} in {source} (a private repository also needs a deploy key on the host that serves the "
                f"pages, see that repository's README, \"Plan pages\"): {name:<23} private     github-plans-{name}:{owner}/{name}.git")
    run.say(f"ship: new repository: {name} is on the plan list")
    return None


def plan_unchanged_since(repo: Path, base: str, python: list[str], validator: str, cwd: Path) -> tuple[str | None, str]:
    """Return (why the validator may be skipped, or None to validate; what was asked and answered).

    Plan content is the validator's own: its freshness() is called with base as the reviewed revision and compares
    base with HEAD. The planning package itself also counts. Every doubt (no freshness() entry point, an error)
    answers None, which means validate. Shared with the push hook through scripts/plan_content.py.
    """
    manifest = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", base, "HEAD", "--", PACKAGE],
                              capture_output=True, text=True)
    if manifest.returncode != 0:
        return None, f"git diff {base[:12]} failed: {manifest.stderr.strip()}"
    if manifest.stdout.strip():
        return None, f"{PACKAGE} itself changed since {base[:12]}"
    try:
        asked = subprocess.run([*python, "-c", PLAN_QUESTION, validator, str(repo), str(repo / PACKAGE), base],
                               cwd=cwd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"plan-content question could not run ({error})"
    answers = [line[len("PLAN_ANSWER "):] for line in asked.stdout.splitlines() if line.startswith("PLAN_ANSWER ")]
    try:
        answer = json.loads(answers[-1]) if asked.returncode == 0 and answers else None
    except ValueError:
        answer = None
    detail = (f"plan-content question since {base[:12]}: exit status {asked.returncode}: "
              f"{answers[-1] if answers else (asked.stdout + asked.stderr).strip()[-500:]}")
    if not isinstance(answer, dict) or not answer.get("entry") or not answer.get("ok") or answer.get("changed"):
        return None, detail
    return (f"no plan content changed since {base[:12]} (the validator's freshness check: plan files, "
            f"docs/GOAL.md, openspec/specs/; and {PACKAGE} itself)"), detail


def plan_content_unchanged(run: Any, repo: Path, python: list[str], validator: str) -> str | None:
    """Return why the validator may be skipped (the merge changes no plan content), or None to validate.

    Brian, 2026-11-12, "i approve decision 4": a package is rechecked only when the plan's own content changes,
    never because code was committed. No merge base means validate.
    """
    base = merge_base(repo)
    if not base:
        return None
    reason, detail = plan_unchanged_since(repo, base, python, validator, run.log.parent)
    run.write(f"ship: {detail}")
    return reason.replace("no plan content changed since", "the merge changes no plan content since", 1) if reason else None


def one_page_plan_refusal(run: Any, repo: Path) -> str | None:
    """Return why a one-page plan this merge adds or changes stops the merge, or None when each one is complete.

    No merge base, or a diff git cannot make, means every committed one-page plan is checked. Names are read
    NUL-separated, because git puts a name with an accented letter or a quote in quotation marks otherwise.
    """
    base = merge_base(repo)
    paths = None
    if base:
        changed = subprocess.run(["git", "-C", str(repo), "diff", "-z", "--name-only", "--diff-filter=d", base, "HEAD",
                                  "--", PLANS_DIR], capture_output=True, text=True)
        if changed.returncode == 0:
            paths = [path for path in changed.stdout.split("\0") if path.endswith(".md")]
    pages = one_page_plans(repo, paths)
    for page, gaps in pages.items():
        if not gaps:
            run.say(f"ship: one-page plan {page} is complete (its five parts, at most {SMALL_PLAN_LINES} lines, "
                    "a recorded independent read)")
    if not pages:
        return _Skipped("no one-page plan added or changed")
    if any(pages.values()):
        return (f"{SIZE_RULE}: a one-page plan this merge adds or changes is incomplete: {incomplete_pages(pages)}. "
                "Complete the page, or remove the line `Plan size: small` when the work needs the full planning package")
    return None


def plan_only_change(repo: Path) -> list[str] | None:
    """The files this branch changes when every one is a planning or documentation file, else None.

    A repository that is not compliant must still be able to become compliant, so the planning gate never
    refuses a branch that only repairs the plan.
    """
    base = merge_base(repo)
    if not base:
        return None
    changed = [f for f in _git_read(repo, "diff", "--name-only", base, "HEAD").splitlines() if f]
    if not changed or not all(f.startswith(PLAN_PATHS) or f.endswith(".md") for f in changed):
        return None
    return changed


def _upkeep_file(repo: Path, base: str, path: str) -> bool:
    """True for a lock file, or a file whose changed lines differ from removed lines only in model names
    (and, in dependency manifests, version numbers)."""
    name = path.rsplit("/", 1)[-1]
    if name in _LOCK_FILES:
        return True
    shown = subprocess.run(["git", "-C", str(repo), "diff", "--unified=0", "--no-renames", base, "HEAD", "--", path],
                           capture_output=True, text=True)
    out = "\n" + shown.stdout
    if shown.returncode != 0 or "Binary files" in out or "\nnew file mode" in out or "\ndeleted file mode" in out:
        return False
    is_dep = name in _DEPENDENCY_FILES or (name.startswith("requirements") and name.endswith(".txt"))

    def norm(line: str) -> str:
        """Mask model names (and, in dependency manifests, versions) so only other differences remain."""
        line = _MODEL_ID.sub("<model>", line)
        return _VERSION.sub("<version>", line) if is_dep else line
    removed: list[str] = []
    added: list[str] = []
    raw: list[str] = []
    for line in shown.stdout.splitlines():
        if line.startswith(("---", "+++")) or not line or line[0] not in "-+":
            continue
        (removed if line[0] == "-" else added).append(norm(line[1:]))
        raw.append(line[1:])
    return bool(raw) and sorted(removed) == sorted(added) and any(norm(r) != r for r in raw)


def upkeep_only_change(repo: Path) -> list[str] | None:
    """The files this branch changes when every one is upkeep (a model-name or dependency-version update, a lock
    file, a planning or documentation file, or a file in a record-only folder: RECORD_PATHS), else None."""
    base = merge_base(repo)
    if not base:
        return None
    changed = [f for f in _git_read(repo, "diff", "--name-only", base, "HEAD").splitlines() if f]
    if not changed or not all(f.startswith(PLAN_PATHS + RECORD_PATHS) or f.endswith(".md") or _upkeep_file(repo, base, f)
                              for f in changed):
        return None
    return changed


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


def exempt_refusal(run: Run, repo: Path, refused: str) -> str | None:
    """Apply the plan-repair and upkeep-only exemptions to a refused planning gate.

    Returns None when the branch may merge, else the refusal to report (ship adds nothing to it).
    """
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
