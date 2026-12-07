"""Planning-package, one-page-plan, plan-repair, and upkeep-only gate helpers for `ship`.

Implements: ship/refuse-a-new-repository-with-no-planning-package, ship/check-every-one-page-plan-a-merge-adds-or-changes,
    ship/a-plan-repair-is-never-refused, ship/an-upkeep-only-change-is-never-refused, ship/a-record-only-change-is-never-refused,
    ship/hold-a-new-repository-to-a-deployed-plan, ship/validate-the-planning-package-only-when-the-merge-changes-plan-content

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
"""

from __future__ import annotations

import datetime
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

PACKAGE = "docs/planning/planning-package.json"
NEW_FROM = "2026-11-05"   # a first commit on or after this date is a new repository (Brian, 2026-11-04)
PLANNING_RULE = "planning rule (agents/topics/working-method.md, \"Starting work on a project\")"
NEW_RULE = "new-repository rule (agents/topics/working-method.md, \"Starting work on a project\")"
# The one-page plan for small planned work (Brian, 2026-11-15, "6 all": decision record 0010). The marker line, the
# heading names and the wording of the read line were inferred by agent.
SIZE_RULE = "plan size rule (agents/topics/working-method.md, \"Plan size\")"
PLANS_DIR = "docs/plans/"
SMALL_PLAN = re.compile(r"^Plan size:[ \t]*small[ \t]*$", re.M)
SMALL_PLAN_PARTS = ("Goal", "How Brian judges it", "Cost and time", "Scoring fixed beforehand", "What already exists")
SMALL_PLAN_LINES = 150
SMALL_PLAN_READ = re.compile(r"^Independent read:.*$", re.M)
SMALL_PLAN_PASS = re.compile(r"Independent read:[ \t]*(\d{4}-\d{2}-\d{2}),[ \t]*pass\b")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SMALL_PLAN_READ_FORM = "Independent read: <YYYY-MM-DD>, pass (<who read it, and what was fixed>)"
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


class _Unavailable(str):
    """A planning-gate refusal that is not a plan verdict (no validator to run); `warn` still refuses it."""


class _Skipped(str):
    """A planning gate that did not run because nothing applicable changed; recorded as `skipped`, not `pass`."""


def _git_read(repo: Path, *args: str) -> str:
    """Return git's stripped stdout, or '' when git exits non-zero."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ""


def merge_base(repo: Path) -> str:
    """The commit where this branch left the default branch, or "" when git cannot say."""
    default = _git_read(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD") or "origin/main"
    return _git_read(repo, "merge-base", "HEAD", default)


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


def outside_fences(text: str) -> str:
    """Return text without its fenced code blocks: a page that quotes the format in a code block is not using it."""
    kept, fence = [], ""
    for line in text.splitlines():
        mark = FENCE.match(line)
        if not fence:
            if mark:
                fence = mark.group(1)
            else:
                kept.append(line)
        elif mark and mark.group(1).startswith(fence) and not line.strip().strip(fence[0]):
            fence = ""
    return "\n".join(kept)


def passing_read(text: str) -> bool:
    """Whether the last `Independent read:` line records a pass on a real date (a later read replaces an earlier one)."""
    reads = SMALL_PLAN_READ.findall(text)
    found = SMALL_PLAN_PASS.match(reads[-1]) if reads else None
    if not found:
        return False
    try:
        datetime.date.fromisoformat(found.group(1))
    except ValueError:
        return False
    return True


def one_page_plan_gaps(text: str) -> list[str] | None:
    """Return what a one-page plan lacks ([] when it is complete), or None when the page does not call itself small.

    The marker line, the headings and the read line count only outside fenced code blocks; the length is the whole file's.
    """
    own = outside_fences(text)
    if not SMALL_PLAN.search(own):
        return None
    gaps = [f"the heading `## {part}`" for part in SMALL_PLAN_PARTS
            if not re.search(rf"^## {re.escape(part)}[ \t]*$", own, re.M)]
    lines = len(text.splitlines())
    if lines > SMALL_PLAN_LINES:
        gaps.append(f"a length of at most {SMALL_PLAN_LINES} lines (it has {lines})")
    if not passing_read(own):
        gaps.append(f"the line `{SMALL_PLAN_READ_FORM}` recording an independent read that passed")
    return gaps


def committed_plan_pages(repo: Path) -> list[str]:
    """Every .md file git tracks under docs/plans/. A page git ignores is not on GitHub for Brian to read, so it does not count."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", PLANS_DIR], capture_output=True, text=True)
    return sorted(path for path in listed.stdout.split("\0") if path.endswith(".md")) if listed.returncode == 0 else []


def one_page_plans(repo: Path, paths: list[str] | None = None) -> dict[str, list[str]]:
    """Return {page: what it lacks} for the one-page plans among paths (default: every committed .md under docs/plans/).

    A byte-order mark is dropped and bytes that are not UTF-8 are replaced, so such a page is checked, not skipped.
    """
    if paths is None:
        paths = committed_plan_pages(repo)
    found = {}
    for path in paths:
        try:
            gaps = one_page_plan_gaps((repo / path).read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            continue
        if gaps is not None:
            found[path] = gaps
    return found


def incomplete_pages(pages: dict[str, list[str]]) -> str:
    """Name each incomplete one-page plan and what it lacks, for a refusal."""
    return "; ".join(f"{page} lacks {', '.join(gaps)}" for page, gaps in pages.items() if gaps)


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


DEFAULT_CHECK = "make check"

ENVIRONMENTS = [  # (files that call for it, what it creates, the command that creates it, only for a Makefile check)
    (("uv.lock", "pyproject.toml"), ".venv", ["uv", "sync", "--all-extras"], True),
    (("package-lock.json",), "node_modules", ["npm", "ci"], False),
]


def is_makefile_check(check: str) -> bool:
    """True when the check is a `make` command, which is the repository's own Makefile check."""
    try:
        words = shlex.split(check)
    except ValueError:
        return False
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):  # leading VAR=value words
        words = words[1:]
    return bool(words) and words[0] == "make"


def prepare_environment(run: Any, repo: Path, check: str = DEFAULT_CHECK) -> str | None:
    """Prepare .venv (via `uv sync --all-extras` for a Makefile check) and missing node_modules; return error or None."""
    for markers, made, cmd, makefile_only in ENVIRONMENTS:
        if not any((repo / m).is_file() for m in markers):
            continue
        existed = (repo / made).exists()
        if not makefile_only and existed:
            continue
        if makefile_only and not is_makefile_check(check):
            if not existed:
                run.say(f"ship: environment `{' '.join(cmd)}` skipped: the check `{check}` is not a Makefile check")
            continue
        result = run.step(f"environment `{' '.join(cmd)}`", cmd)
        if result.returncode != 0:
            print("\n".join((result.stdout + result.stderr).rstrip().splitlines()[-15:]))
            leftover = repo / made
            if not existed and leftover.is_dir() and not leftover.is_symlink():
                shutil.rmtree(leftover)
                run.write(f"ship: removed the {made} that the failed `{' '.join(cmd)}` left behind")
            return f"`{' '.join(cmd)}` exited {result.returncode}"
    return None
