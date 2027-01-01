"""Changed check: requirements whose text differs from a base revision, with their code, tests and plan.


Nothing is stored: "changed" is computed on every run from the two revisions. The base is read with
`git archive` of `openspec/`, `docs/plans/` and the test files the listed requirements need, into a
temporary folder; the working tree is not touched and no test is run.

Status: Optional check and CLI reporter under the full profile. It diffs against `origin/main` (skipped when no merge base) and ignores fenced code examples.

Implements: check-changed/changed-a-changed-statement-needs-a-changed-scenario-or-a-wording-only-declaration
Implements: check-changed/changed-and-test-first-the-base-is-where-the-branch-started
Implements: check-changed/changed-count-line-and-exit-status
Implements: check-changed/changed-documents-that-quote-a-listed-requirement-are-listed-with-it
Implements: check-changed/changed-every-listed-requirement-is-named-by-a-plan-in-the-same-change-set
Implements: check-changed/changed-every-plan-that-names-a-listed-requirement-states-its-size
Implements: check-changed/changed-requirements-that-differ-from-the-base-are-listed-with-their-code-and-tests
"""

import ast
import argparse
from dataclasses import asdict, dataclass, field
import io
import json
import sys
from pathlib import Path
from lockstep.plumbing.checks_config import Config
import re
import subprocess
import tarfile
import tempfile
import tokenize

from lockstep.checks_domain import check_trace as quotes
from lockstep.plumbing import checks_config as config
from lockstep.plumbing.git_io import base_exists as base_exists, compare_with as compare_with, extract as extract
from lockstep.plumbing.openspec_io import implementers, iter_test_functions, req_markers
from lockstep.plumbing.openspec_io import Plan, effective_plan, normal, slug
from lockstep.checks_domain.status_report import CLOSES

# Same grammar as `Closes:`: IDs separated by commas, continued on indented lines.
WORDING_ONLY = re.compile(r"^Wording-only:[ \t]*(.+(?:\n[ \t]+\S.*)*)", re.MULTILINE)
_REQUIREMENT = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$", re.MULTILINE)
PLAN_PATHS = ("openspec", "docs/plans")
# The size line `ship` already reads in docs/plans pages, with the value `full` added.
PLAN_SIZE = re.compile(r"^Plan size:[ \t]*(small|full)[ \t]*$", re.MULTILINE)
# The pointer line Company Planning's plan check reads (method_conformance/planning_package.py, LINE_RE).
PLANNING_PACKAGE = re.compile(r"^(?:\*\*)?Planning package:(?:\*\*)?[ \t]+`?(?P<path>[^`\s]+)`?[ \t]*$", re.MULTILINE)
from lockstep.contracts import outside_fences as outside_fences


@dataclass
class ChangePlan:
    """A plan in the change set: an OpenSpec change folder or a `docs/plans` page, and the IDs it names."""

    path: str
    names: set[str] = field(default_factory=set)
    wording_only: list[str] = field(default_factory=list)
    declared_in: str = ""
    sizes: set[str] = field(default_factory=set)  # `small` and/or `full`, read outside fenced code blocks
    packages: list[str] = field(default_factory=list)  # paths on `Planning package:` lines

    def read_size(self, text: str) -> None:
        """Record the `Plan size:` values and `Planning package:` paths in text, outside fenced code blocks."""
        plain = outside_fences(text)
        self.sizes = {m.group(1) for m in PLAN_SIZE.finditer(plain)}
        self.packages = [m.group("path") for m in PLANNING_PACKAGE.finditer(plain)]


@dataclass
class Item:
    """One listed requirement: its kind, what differs, what links to it, its plans and its findings."""

    id: str
    kind: str
    where: str
    differs: list[str] = field(default_factory=list)
    implementers: list[str] = field(default_factory=list)
    tests: list[dict[str, str]] = field(default_factory=list)
    documents: list[dict[str, str]] = field(default_factory=list)  # marked quotes: {where, label}
    plans: list[str] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    wording_only: str | None = None
    size: str | None = None  # `full` when any plan naming it says full, else `small` when one says small
    size_files: list[str] = field(default_factory=list)  # where the `Plan size:` line belongs
    missing_packages: list[str] = field(default_factory=list)  # `Planning package:` paths that are not files


@dataclass
class Result:
    """Every listed requirement against the base, or why nothing was checked."""

    base: str
    requirements: list[Item] = field(default_factory=list)
    skipped: str = ""
    compared: str = ""  # the commit compared with: the merge base of `base` and HEAD

    def counts(self) -> dict[str, int]:
        """Return the numbers the RESULT line prints."""
        return {
            "requirements": len(self.requirements),
            "unplanned": sum("unplanned" in i.findings for i in self.requirements),
            "no_scenario": sum("no-scenario-changed" in i.findings for i in self.requirements),
            "wording_only": sum(i.wording_only is not None for i in self.requirements),
            "small": sum(i.size == "small" for i in self.requirements),
            "full": sum(i.size == "full" for i in self.requirements),
            "no_plan_size": sum("no-plan-size" in i.findings for i in self.requirements),
            "no_planning_package": sum("no-planning-package" in i.findings for i in self.requirements),
        }

    @property
    def ok(self) -> bool:
        """True when no requirement is unplanned, changed its statement without a scenario, or lacks a size or package."""
        counts = self.counts()
        return not any(counts[k] for k in ("unplanned", "no_scenario", "no_plan_size", "no_planning_package"))

    def as_dict(self) -> dict:
        """Return the result as plain data for `--json`."""
        return {"base": self.base, "compared": self.compared,
                "requirements": [asdict(i) for i in self.requirements], "counts": self.counts()}


def _listed(text: str, pattern: re.Pattern[str]) -> list[str]:
    """Return the comma-separated IDs on the first line pattern matches in text."""
    m = pattern.search(text)
    return [i.strip() for i in m.group(1).replace("\n", " ").split(",") if i.strip()] if m else []


def _differs(path: Path, before: Path) -> bool:
    """True when the file path is absent from before or has different bytes."""
    return not before.is_file() or before.read_bytes() != path.read_bytes()


def _change(root: Path, folder: Path) -> ChangePlan:
    """Read the IDs an OpenSpec change folder names: its delta headings, `Closes:` and `Wording-only:` lines."""
    plan = ChangePlan(folder.relative_to(root).as_posix())
    for spec in sorted(folder.glob("specs/*/spec.md")):
        plan.names |= {f"{spec.parent.name}/{slug(m.group(1))}" for m in _REQUIREMENT.finditer(outside_fences(spec.read_text(encoding="utf-8")))}
    proposal = folder / "proposal.md"
    if proposal.is_file():
        text = proposal.read_text(encoding="utf-8")
        plain = outside_fences(text)
        plan.wording_only = _listed(plain, WORDING_ONLY)
        plan.names |= set(_listed(plain, CLOSES)) | set(plan.wording_only)
        plan.declared_in = proposal.relative_to(root).as_posix()
        plan.read_size(text)
    else:
        plan.declared_in = proposal.relative_to(root).as_posix()
    return plan


def change_set(root: Path, old: Path, base: str = "") -> list[ChangePlan]:
    """Return the plans new or different from the base revision.


    Args:
        root: Repository root (the working tree).
        old: A folder holding the base revision's `openspec/` and `docs/plans/`.
        base: Commit the branch started from; `Wording-only:` lines in `base..HEAD` commit messages count.

    Returns:
        Active change folders absent at base or with any file new or different; archived change
        folders absent at base; `docs/plans/*.md` pages new or different.
    """
    plans = []
    changes = root / "openspec" / "changes"
    for folder in sorted(p for p in changes.glob("*") if p.is_dir() and p.name != "archive"):
        before = old / folder.relative_to(root)
        if any(_differs(f, before / f.relative_to(folder)) for f in folder.rglob("*") if f.is_file()):
            plans.append(_change(root, folder))
    for folder in sorted(p for p in (changes / "archive").glob("*") if p.is_dir()):
        if not (old / folder.relative_to(root)).exists():
            plans.append(_change(root, folder))
    for page in sorted((root / "docs" / "plans").glob("*.md")):
        if _differs(page, old / page.relative_to(root)):
            text = page.read_text(encoding="utf-8")
            plain = outside_fences(text)
            wording = _listed(plain, WORDING_ONLY)
            rel = page.relative_to(root).as_posix()
            plan = ChangePlan(rel, set(_listed(plain, CLOSES)) | set(wording), wording, rel)
            plan.read_size(text)
            plans.append(plan)
    plans.extend(_commit_plans(root, base))
    return plans


def _commit_plans(root: Path, base: str) -> list[ChangePlan]:
    """Read `Wording-only:` lines from the messages of the commits in base..HEAD as one plan."""
    if not base:
        return []
    found = subprocess.run(["git", "-C", str(root), "log", "--format=%B%x00", f"{base}..HEAD"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    ids: list[str] = []
    for message in found.stdout.split("\0") if found.returncode == 0 else []:
        ids += _listed(outside_fences(message), WORDING_ONLY)
    return [ChangePlan("commit message", set(ids), ids, "a commit message in base..HEAD")] if ids else []


def wording_only(plans: list[ChangePlan]) -> dict[str, str]:
    """Map each requirement or scenario ID declared `Wording-only:` by a plan to the file declaring it."""
    declared: dict[str, str] = {}
    for plan in plans:
        for ident in plan.wording_only:
            declared.setdefault(ident, plan.declared_in)
    return declared


def _test_sources(root: Path, paths: list[str]) -> dict[str, str]:
    """Index source including decorators by full pytest node ID, reading each file once in its Python encoding."""
    sources = {}
    for rel in paths:
        path = root / rel
        if not path.is_file():
            continue
        with path.open("rb") as file:
            encoding, _ = tokenize.detect_encoding(file.readline)
            file.seek(0)
            with io.TextIOWrapper(file, encoding=encoding) as source:
                text = source.read()
        lines = text.split("\n")
        for node_id, node in iter_test_functions(ast.parse(text, filename=str(path)).body, rel):
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            sources[node_id] = "\n".join(lines[start - 1: node.end_lineno])
    return sources


def _compare(before: Plan, now: Plan) -> list[tuple[str, str, str, bool, list[tuple[str, str]]]]:
    """Return (ID, kind, where, statement differs, [(scenario ID, label)]) for each requirement that differs."""
    found = []
    for ident in sorted(set(before.requirements) | set(now.requirements)):
        old_sc = {s: normal(before.scenario_text.get(s, "")) for s, p in before.parent.items() if p == ident}
        new_sc = {s: normal(now.scenario_text.get(s, "")) for s, p in now.parent.items() if p == ident}
        scenarios = [(s, "new") for s in sorted(set(new_sc) - set(old_sc))]
        scenarios += [(s, "removed") for s in sorted(set(old_sc) - set(new_sc))]
        scenarios += [(s, "changed") for s in sorted(set(old_sc) & set(new_sc)) if old_sc[s] != new_sc[s]]
        if ident not in before.requirements:
            found.append((ident, "new", now.requirements[ident], True, scenarios))
        elif ident not in now.requirements:
            found.append((ident, "removed", before.requirements[ident], True, scenarios))
        else:
            statement = normal(before.text.get(ident, "")) != normal(now.text.get(ident, ""))
            if statement or scenarios:
                found.append((ident, "changed", now.requirements[ident], statement, scenarios))
    return found


def _size(root: Path, item: Item, naming: list[ChangePlan]) -> None:
    """Set item's size from the plans naming it, with `no-plan-size` or `no-planning-package` when due.


    Args:
        root: Repository root.
        item: A listed requirement that at least one plan names.
        naming: The plans in the change set that name it.
    """
    sizes = set().union(*(p.sizes for p in naming))
    item.size = "full" if "full" in sizes else ("small" if "small" in sizes else None)
    if item.size is None:
        try:
            gate_on = config.load(root).planning.get("gate", "off") != "off"
        except config.ConfigError:
            gate_on = True
        if gate_on:
            item.findings.append("no-plan-size")
            item.size_files = sorted({p.declared_in for p in naming})
        return
    if item.size == "full":
        paths = [path for p in naming for path in p.packages]
        if not any((root / path).is_file() for path in paths):
            item.findings.append("no-planning-package")
            item.missing_packages = sorted(set(paths))


def check(root: Path, base: str) -> Result:
    """List every requirement that is new, removed or changed since base, with its links, plans and findings.


    Args:
        root: Repository root (the working tree, uncommitted edits included).
        base: Git revision to compare with, such as `origin/main`.

    Returns:
        The result; `skipped` says why when base is not a commit.
    """
    root = Path(root)
    start = compare_with(root, base)
    if start is None:
        return Result(base, skipped=f"base {base} not found")
    now = effective_plan(root)
    result = Result(base, compared=start)
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp)
        extract(root, start, old, list(PLAN_PATHS))
        diffs = _compare(effective_plan(old), now)
        if not diffs:
            return result
        markers = req_markers(root)
        scenario_ids = {s for _, _, _, _, scs in diffs for s, _ in scs}
        scenario_ids |= {s for d in diffs for s, p in now.parent.items() if p == d[0]}
        needed = sorted({node.split("::")[0] for ident, _, node in markers if ident in scenario_ids})
        extract(root, start, old, needed)
        old_tests, current_tests = _test_sources(old, needed), _test_sources(root, needed)
        plans = change_set(root, old, start)
        declared = wording_only(plans)
        links = implementers(root)
        documents = quotes.check_quotes(root, [now])
        for ident, kind, where, statement, scenarios in diffs:
            item = Item(ident, kind, where)
            if kind == "changed":
                item.differs = (["statement"] if statement else []) + [f"scenario {s} ({lab})" for s, lab in scenarios]
            else:
                item.differs = [f"{kind} requirement"] + [f"scenario {s} ({lab})" for s, lab in scenarios]
            item.implementers = sorted({symbol for i, _, symbol in links if i == ident})
            own = {s for s, p in now.parent.items() if p == ident} | {s for s, _ in scenarios}
            for sid, _, node in markers:
                if sid in own:
                    before = old_tests.get(node)
                    label = "new" if before is None else (
                        "unchanged" if before == current_tests[node] else "changed")
                    item.tests.append({"node": node, "scenario": sid, "label": label})
            item.documents = [{"where": f"{q.path}:{q.line}", "label": "current" if q.state == "current" else "stale"}
                              for q in documents if q.id == ident]
            naming = [p for p in plans if ident in p.names]
            item.plans = [p.path for p in naming]
            if not item.plans:
                item.findings.append("unplanned")
            else:
                _size(root, item, naming)
            item.wording_only = declared.get(ident)
            moved = any(lab in ("new", "changed") for _, lab in scenarios)
            if kind == "changed" and statement and not moved and item.wording_only is None:
                item.findings.append("no-scenario-changed")
            result.requirements.append(item)
    return result


def run(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print each requirement changed since the base (or JSON), its findings and the count line; return the exit status."""
    result = check(root, args.base)
    if result.skipped:
        print(f"RESULT changed skipped=\"{result.skipped}\" exit=0")
        return 0
    if args.json:
        print(json.dumps(result.as_dict(), indent=1))
    else:
        for item in result.requirements:
            tests = ", ".join(f"{t['node']} ({t['label']})" for t in item.tests)
            print(f"{item.kind:13} {item.id}  ({item.where})")
            print(f"  {'differs':11} {'; '.join(item.differs)}")
            print(f"  {'code':11} {', '.join(item.implementers) or '-'}")
            print(f"  {'tests':11} {tests or '-'}")
            documents = ", ".join(f"{d['where']} ({d['label']})" for d in item.documents)
            print(f"  {'documents':11} {documents or '-'}")
            print(f"  {'plan':11} {', '.join(item.plans) or 'none'}")
            print(f"  {'size':11} {item.size or '-'}")
    out = sys.stderr if args.json else sys.stdout
    for item in result.requirements:
        named = ", ".join(item.missing_packages)
        why = f"the planning package it names is not a file: {named}" if named else "no plan naming it has a `Planning package: <path>` line"
        msgs = {
            "unplanned": f"unplanned     {item.id}  (no change or plan page added or edited since {args.base} names it)",
            "no-scenario-changed": f"no-scenario-changed  {item.id}  (the statement changed and no scenario under it is new or different; change a scenario and its test, or add `Wording-only: {item.id}` to the plan)",
            "no-plan-size": f"no-plan-size  {item.id}  (no plan naming it states its size; add the line `Plan size: small` or `Plan size: full` to {', '.join(item.size_files)})",
            "no-planning-package": f"no-planning-package  {item.id}  (its plan size is full and {why}; add the line `Planning package: <path>` naming the package file, or state `Plan size: small`)",
        }
        for key, msg in msgs.items():
            if key in item.findings:
                args.note(item.where, key, item.id)
                print(msg, file=out)
    for item in result.requirements:
        if item.wording_only:
            print(f"wording-only  {item.id}  ({item.wording_only})", file=out)
    print("RESULT changed " + " ".join(f"{k}={v}" for k, v in result.counts().items()) + f" exit={int(not result.ok)}")
    return int(not result.ok)
