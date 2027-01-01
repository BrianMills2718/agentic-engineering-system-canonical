"""Status report: each requirement's implementers, each scenario's tests and whether they passed at this revision, and the IDs each plan has still to close.

Status: Reports current results for functions and class methods alongside active plans, ignores fenced `Closes:` examples, and disambiguates same-name scenarios in v1 links. Missing scenarios or incomplete example evidence keep a requirement open.

Implements: status-report/a-plan-closes-requirement-ids-only-when-they-pass
Implements: status-report/links-show-planned-files-and-exports
Implements: status-report/status-links-each-requirement-to-its-code-and-tests
Implements: status-report/status-reads-test-results-from-this-revision
Implements: status-report/the-docs-site-shows-coverage-at-its-commit

Requirement text (generated):
    status-report/a-plan-closes-requirement-ids-only-when-they-pass: `lockstep status` SHALL read
        the `Closes:` line of each plan and OpenSpec change and report each listed ID that is
        unimplemented, untested or not passing as open for that plan. It SHALL give a requirement or
        scenario the state `changed, not archived` when an active change's spec delta holds text for
        it that differs from the spec's (runs of whitespace counting as one space), whatever its
        tests' results, and SHALL report it as open for a plan that lists it. A linked requirement
        without scenarios SHALL stay `unverified`. A scenario with an example table and passing
        tests SHALL stay `unverified` until every example has matching current execution evidence. A
        failed example SHALL prevent passing. Status and links SHALL recognize the configured task
        plan (default `docs/planning/task-plan.md`) with an explicit `Closes:` line when it changed
        on this branch and no changed active OpenSpec proposal takes precedence. Example
        status-report/open-ids-of-a-plan-are-listed: - **GIVEN** a plan closing an ID that fails and
        an ID that does not exist - **WHEN** `lockstep status` runs - **THEN** both are listed as
        open with their state Tests:
        tests/checks/test_status_report.py::test_a_plan_with_passing_ids_has_none_open,
        tests/checks/test_status_report.py::test_an_archived_change_drops_out_and_its_ids_still_resolve,
        tests/checks/test_status_report.py::test_open_ids_of_a_plan_are_listed.
"""

import argparse
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from lockstep.plumbing.openspec_io import implementers, req_markers, example_outcomes, scenario_examples
from lockstep.plumbing.openspec_io import Plan, junit_key, normal, read_plan
from lockstep.plumbing.git_io import git_or_empty as _git, tested_tree as _tested_tree
from lockstep.plumbing.git_io import active_plan_paths, branch_changed_files, review_base_ref
from lockstep.plumbing.config_io import load_lockstep_yaml, task_plan_file
from lockstep.plumbing.markdown_io import outside_fences

STATUS_PAGE = Path("docs/status.md")
LINKS_FILE = Path("docs/links.json")
RESULTS = Path(".code2check/junit.xml")
RUN = Path(".code2check/run.json")
NOT_RUN = "not run at this revision"
CHANGED = "changed, not archived"
# Worst first: a requirement takes the first of these that any of its scenarios has.
_ORDER = ["untested", "failing", "skipped", NOT_RUN, "unverified", "passing"]
CLOSES = re.compile(r"^Closes:[ \t]*(.+(?:\n[ \t]+\S.*)*)", re.MULTILINE)


@dataclass
class Row:
    """One requirement or scenario: where it is defined, what links to it, and its state."""

    where: str
    links: list[str] = field(default_factory=list)
    state: str = ""
    requirement: str = ""
    files: list[str] = field(default_factory=list)  # `file:line` of each link, in the same order


@dataclass
class PlanStatus:
    """A plan or change: the IDs its `Closes:` line names and those not yet passing, with their state."""

    path: str
    closes: list[str]
    open: dict[str, str]


@dataclass
class Report:
    """The whole status: requirements, scenarios, plans, and which test results were used."""

    requirements: dict[str, Row]
    scenarios: dict[str, Row]
    plans: list[PlanStatus]
    results_valid: bool
    results_note: str

    def counts(self) -> dict[str, int]:
        """Return the numbers the RESULT line prints."""
        return {
            "requirements": len(self.requirements),
            "passing": sum(r.state == "passing" for r in self.requirements.values()),
            "scenarios": len(self.scenarios),
            "scenarios_passing": sum(s.state == "passing" for s in self.scenarios.values()),
            "not_run": sum(s.state == NOT_RUN for s in self.scenarios.values()),
            "plans": len(self.plans),
            "open": sum(len(p.open) for p in self.plans),
        }

    def as_dict(self) -> dict:
        """Return the report as plain data for `--json`."""
        return {
            "results": {"valid": self.results_valid, "note": self.results_note},
            "requirements": {k: asdict(v) for k, v in self.requirements.items()},
            "scenarios": {k: asdict(v) for k, v in self.scenarios.items()},
            "plans": [asdict(p) for p in self.plans],
            "counts": self.counts(),
        }


def record_tree_cli(argv: list[str]) -> int:
    """Bind run.json to the tested tree after fresh XML results exist. Return 1 if the evidence or tree is unavailable."""
    ap = argparse.ArgumentParser(prog="lockstep record-tree", description="record the tested tree in " + str(RUN))
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).repo
    path = root / RUN
    results = root / RESULTS
    if not path.exists() or not results.exists():
        print(f"record-tree: no {RUN} from make check with {RESULTS} written after it in {root}; nothing recorded")
        return 1
    run_stat = path.stat()
    run = json.loads(path.read_text(encoding="utf-8"))
    if not run.get("commit") or results.stat().st_mtime < run_stat.st_mtime:
        print(f"record-tree: no {RUN} from make check with {RESULTS} written after it in {root}; nothing recorded")
        return 1
    tree = _tested_tree(root)
    if not tree:
        print(f"record-tree: git could not compute the working tree in {root}")
        return 1
    run["tree"] = tree
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run) + "\n", encoding="utf-8")
    # Preserve run.json's original mtime so re-running record-tree on the same make check run stays valid (#1123).
    os.utime(path, ns=(run_stat.st_atime_ns, run_stat.st_mtime_ns))
    print(f"record-tree: tested tree {tree[:12]} recorded in {RUN}")
    return 0


def _unusable(root: Path, run: dict, head: str) -> str:
    """Return why the run record does not count for HEAD, or an empty string when it does."""
    tree = run.get("tree")
    if not (tree and tree == _git(root, "rev-parse", "HEAD^{tree}")):
        if run.get("commit") != head:
            return f"results are from {str(run.get('commit'))[:12]}, not the current commit {head[:12]}"
        if not run.get("clean"):
            return "results were recorded with uncommitted changes"
    if _git(root, "status", "--porcelain"):
        return "the tree has uncommitted changes since the results were recorded"
    return ""


def _results(root: Path) -> tuple[dict[tuple[str, str], str] | None, str]:
    """Read current clean-tree outcomes by (module, test name), or return None with the reason evidence is unusable."""
    if not (root / RUN).exists() or not (root / RESULTS).exists():
        return None, f"no test results; run make check ({RESULTS} and {RUN})"
    run = json.loads((root / RUN).read_text(encoding="utf-8"))
    head = _git(root, "rev-parse", "HEAD")
    if why := _unusable(root, run, head):
        return None, why
    outcomes: dict[tuple[str, str], str] = {}
    for case in ET.parse(root / RESULTS).iter("testcase"):
        key = (case.get("classname", ""), case.get("name", "").split("[")[0])
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failing"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        else:
            outcome = "passing"
        if key not in outcomes or _ORDER.index(outcome) < _ORDER.index(outcomes[key]):  # keep the worst case
            outcomes[key] = outcome
    how = "clean tree" if run.get("commit") == head and run.get("clean") else "tested tree matches the commit"
    return outcomes, f"{RESULTS} at {head[:12]}, {how}"


def _test_state(node: str, outcomes: dict[tuple[str, str], str]) -> str:
    """Return the outcome of a test node ID such as `tests/test_mod.py::test_works` or `...::TestX::test_works`."""
    return outcomes.get(junit_key(node), NOT_RUN)


def _task_plan(root: Path) -> tuple[Path, bool]:
    """Ignore old task plans retained on the base and give active proposals priority."""
    addons = (load_lockstep_yaml(root) or {}).get("addons") or {}
    section = addons.get("plan-fidelity") if isinstance(addons, dict) else None
    rel = task_plan_file({} if section is None else section)
    path = root / rel
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        return path, False
    changed = branch_changed_files(root, review_base_ref(root) or "HEAD")
    return path, rel in active_plan_paths(root, changed, rel)


def plan_files(root: Path) -> list[tuple[str, list[str]]]:
    """List relative paths and Closes IDs for plans, the active task and open proposals."""
    task, active = _task_plan(root)
    files = sorted(f for f in (root / "docs" / "plans").glob("*.md") if f != task)
    files += sorted(f for f in (root / "openspec" / "changes").glob("*/proposal.md") if f.parts[-3] != "archive")
    if active and task not in files:
        files.append(task)
    found = []
    for path in files:
        m = CLOSES.search(outside_fences(path.read_text(encoding="utf-8")))
        if m:
            ids = [i.strip() for i in m.group(1).replace("\n", " ").split(",") if i.strip()]
            found.append((path.relative_to(root).as_posix(), ids))
    return found


def _changed_in_delta(plan: Plan, pending: Plan) -> set[str]:
    """Find changed statements or scenario sets in active deltas, ignoring whitespace and removed requirements."""
    found = {
        s for s in set(plan.scenarios) & set(pending.scenarios)
        if normal(plan.scenario_text.get(s, "")) != normal(pending.scenario_text.get(s, ""))
    }
    for ident in (set(plan.requirements) & set(pending.requirements)) - set(pending.removed):
        old = {s for s, p in plan.parent.items() if p == ident}
        new = {s for s, p in pending.parent.items() if p == ident}
        if normal(plan.text.get(ident, "")) != normal(pending.text.get(ident, "")) or old != new or old & found:
            found.add(ident)
    return found


def _populate_states(requirements: dict[str, Row], scenarios: dict[str, Row], outcomes: dict | None, examples: dict[str, bool | None]) -> None:
    """Assign each scenario and requirement its computed state from links and test outcomes."""
    for sid, row in scenarios.items():
        if not row.links:
            row.state = "untested"
        elif outcomes is None:
            row.state = NOT_RUN
        else:
            row.state = min((_test_state(n, outcomes) for n in row.links), key=_ORDER.index)
            if row.state == "passing" and sid in examples:
                row.state = {True: "passing", False: "failing", None: "unverified"}[examples[sid]]
    for ident, row in requirements.items():
        states = [s.state for s in scenarios.values() if s.requirement == ident]
        row.state = "unimplemented" if not row.links else (min(states, key=_ORDER.index) if states else "unverified")


def report(root: Path, use_results: bool = True) -> Report:
    """Recompute requirement, scenario and plan states. With use_results=False, omit recorded test evidence."""
    plan = read_plan(root)
    pending = read_plan(root, changes=True)
    outcomes, note = _results(root) if use_results else (None, "tests not run at this revision (coverage only)")
    requirements = {i: Row(w) for i, w in {**plan.requirements, **pending.requirements}.items()}
    parents = {**plan.parent, **pending.parent}
    scenarios = {i: Row(w, requirement=parents.get(i, "")) for i, w in {**plan.scenarios, **pending.scenarios}.items()}
    for ident, where, symbol in implementers(root):
        if ident in requirements:
            requirements[ident].links.append(symbol)
            requirements[ident].files.append(where)
    for ident, where, node in req_markers(root):
        if ident in scenarios:
            scenarios[ident].links.append(node)
            scenarios[ident].files.append(where)
    tables = scenario_examples(root, include_changes=True) if outcomes else {}
    _populate_states(requirements, scenarios, outcomes, example_outcomes(root, tables) if tables else {})
    for ident in _changed_in_delta(plan, pending):  # overrides the state from links and tests
        (requirements.get(ident) or scenarios[ident]).state = CHANGED
    rows = {**requirements, **scenarios}
    plans = [PlanStatus(path, ids, {i: s for i, s in ((i, rows[i].state if i in rows else "unknown") for i in ids) if s != "passing"})
             for path, ids in plan_files(root)]
    return Report(requirements, scenarios, plans, outcomes is not None, note)


def markdown(result: Report) -> str:
    """Render requirements and scenarios with their states and links."""

    def cell(links: list[str]) -> str:
        """Return links as code spans joined by commas, or a dash."""
        return ", ".join(f"`{x}`" for x in links) or "-"

    lines = [
        "# Requirement status",
        "",
        "<!-- generated by `lockstep check project`; do not edit -->",
        "",
        f"Test results: {result.results_note}. This page shows which code implements each requirement and",
        "which tests cover each scenario at this commit. For pass or fail, run `make check`, then",
        "`lockstep status`.",
        "",
        "| Requirement | State | Implemented by |",
        "| --- | --- | --- |",
    ]
    def placed(row: Row) -> str:
        """Return each implementing symbol with its `file:line`, or a dash."""
        return ", ".join(f"`{s}` (`{w}`)" for s, w in zip(row.links, row.files, strict=True)) or "-"

    lines += [f"| `{i}` | {r.state} | {placed(r)} |" for i, r in result.requirements.items()]
    lines += ["", "| Scenario | Requirement | State | Tests |", "| --- | --- | --- | --- |"]
    lines += [f"| `{i}` | `{s.requirement}` | {s.state} | {cell(s.links)} |" for i, s in result.scenarios.items()]
    return "\n".join(lines) + "\n"


def _place(where: str) -> tuple[str, int | None]:
    path, _, number = where.rpartition(":")
    return (path, int(number)) if number.isdigit() else (where, None)


def _add_requirement_links(result: Report, node: Callable[..., dict], link: Callable[[dict, str], None]) -> None:
    for ident, row in result.requirements.items():
        capability = ident.split("/", 1)[0]
        link(node(capability, "capability", row.where), ident)
        requirement = node(ident, "requirement", row.where)
        for symbol, where in zip(row.links, row.files, strict=True):
            path, line = _place(where)
            if symbol == path:  # a comment-line implementer has no Python symbol: link the file itself
                link(requirement, path)
                node(path, "file", path)
                continue
            link(requirement, symbol)
            link(node(symbol, "symbol", path, line), path)
            node(path, "file", path)


def links(result: Report, root: Path | None = None) -> dict:
    """Build version 1 links with sphinx-needs style nodes (id, type, title, file, line and links).

    With root, add active and archived plans, quotes and sources. Put unresolved targets in unknown.
    """
    nodes: dict[str, dict] = {}

    def node(ident: str, kind: str, file: str = "", line: int | None = None) -> dict:
        title = ident.rsplit("/", 1)[-1].rsplit("::", 1)[-1].rsplit(".", 1)[-1].replace("-", " ")
        return nodes.setdefault(ident, {"id": ident, "type": kind, "title": title, "file": file, "line": line,
                                        "links": []})

    def link(source: dict, target: str) -> None:
        if target not in source["links"]:
            source["links"].append(target)

    _add_requirement_links(result, node, link)
    for ident, row in result.scenarios.items():
        # Preserve established v1 addresses. Only a colliding example needs a qualified address.
        scenario = node(f"scenario:{ident}" if ident in nodes else ident, "scenario", row.where)
        if row.requirement:
            link(node(row.requirement, "requirement", row.where), scenario["id"])
        for test, where in zip(row.links, row.files, strict=True):
            path, line = _place(where)
            link(scenario, test)
            link(node(test, "test", path, line), path)
            node(path, "file", path)
    if root is not None:
        _existing_lines(Path(root), nodes, node)
        _layout_nodes(Path(root), node, link)
    return {"version": 1, "nodes": list(nodes.values())}


def _layout_nodes(root: Path, node: Callable[..., dict], link: Callable[[dict, str], None]) -> None:
    """Add planned or existing nodes for each layout file and exported symbol."""
    import ast

    from lockstep.plumbing.openspec_io import source_dirs
    from lockstep.plumbing.layout_io import layout_rows

    for row in layout_rows(root):
        path = row["path"]
        target = root / path
        file_node = node(path, "file", path)
        file_node["state"] = "exists" if target.is_file() else "planned"
        for ident in row["implements"] + row["tests"]:
            link(file_node, ident)
        defined: set[str] = set()
        if target.is_file() and path.endswith(".py"):
            try:
                tree = ast.parse(target.read_text(encoding="utf-8"))
                defined = {n.name for n in tree.body
                           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            except SyntaxError:
                pass
        folder = next((d for d in source_dirs(root) if target.is_relative_to(d)), root)
        parts = list(target.relative_to(folder).with_suffix("").parts)
        module = ".".join(parts[:-1] if parts and parts[-1] == "__init__" else parts)
        for export in row["exports"]:
            name = export.split("(", 1)[0].split(":", 1)[0].strip()
            symbol = node(f"{module}.{name}" if module else name, "symbol", path)
            symbol["state"] = "exists" if name in defined else "planned"
            link(symbol, path)


def _archived_plan_closes(root: Path) -> list[tuple[str, list[str], str]]:
    found: list[tuple[str, list[str], str]] = []
    for path in sorted((root / "openspec" / "changes" / "archive").glob("*/proposal.md")):
        m = CLOSES.search(outside_fences(path.read_text(encoding="utf-8")))
        if m:
            ids = [i.strip() for i in m.group(1).replace("\n", " ").split(",") if i.strip()]
            found.append((path.relative_to(root).as_posix(), ids, "archived"))
    return found


def _existing_lines(root: Path, nodes: dict[str, dict], node) -> None:
    """Add plan and quote nodes and requirement sources from the lines the repository already writes."""
    from lockstep.checks_domain import check_sources as sources, check_trace as quotes
    decisions = sources
    from lockstep.plumbing import checks_config as config

    def point(source: dict, ids: list[str]) -> None:
        for ident in ids:
            target = source["links"] if ident in nodes and nodes[ident]["type"] != "plan" else source["unknown"]
            if ident not in target:
                target.append(ident)

    for rel, ids, state in [(r, i, "active") for r, i in plan_files(root)] + _archived_plan_closes(root):
        plan = node(rel, "plan", rel)
        plan.update(type="plan", state=state, unknown=[])
        point(plan, ids)
    for q in quotes.check_quotes(root):
        quote = node(f"{q.path}:{q.line}", "quote", q.path, q.line)
        quote.update(state=q.state, unknown=[])
        point(quote, [q.id])
    try:
        pattern = config.load(root).human_pattern
    except (OSError, ValueError, KeyError, TypeError, config.ConfigError):
        pattern = sources.DEFAULT_HUMAN_PATTERN
    req_nodes = {i: n for i, n in nodes.items() if n["type"] == "requirement"}
    for item in sources.check(root, pattern):
        if item.id in req_nodes:
            req_nodes[item.id].update(source=item.text, source_kind=item.source)
    known = {i for i, n in nodes.items() if n["type"] in ("requirement", "capability")}
    for d in decisions.read_decisions(root, known, pattern):
        decision = node(d.id, "decision", d.file)
        decision.update(type="decision", title=d.title, status=d.status, superseded_by=d.superseded_by,
                        source=d.source, source_kind=d.source_kind, governs=d.raw, unknown=[])
        [node(t, "file", t.rstrip("/")) for t in d.paths]
        point(decision, d.paths + d.ids)
