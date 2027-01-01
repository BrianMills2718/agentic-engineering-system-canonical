"""Read OpenSpec specifications, active change deltas, `Implements:` pointers, and `@pytest.mark.req` markers."""

from __future__ import annotations

import ast, json, re, tomllib, xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from lockstep.contracts import SpecExample
from lockstep.plumbing.git_io import tested_tree

EXAMPLE_RESULTS = Path(".code2check/example-results.json")

_HEADING = re.compile(r"^(#{3,4})\s+(Requirement|Scenario):\s*(.+?)\s*$")
_FENCE = re.compile(r"^[ \t]*(?:```|~~~)")
_SEP_CELL = re.compile(r"^:?-{3,}:?$")


def slug(name: str) -> str:
    """Turn a requirement or scenario heading name into a lowercase hyphenated ID part."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _strip_code(cell: str) -> str:
    s = cell.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == "`" and s[-1] == "`" else s


def _table_cells(line: str) -> list[str] | None:
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|") and len(s) > 2):
        return None
    return [c.strip() for c in s[1:-1].split("|")]


def parse_scenario_examples(lines: list[str]) -> list[SpecExample]:
    """Parse Markdown `| Case | Input | Expected |` (or `| Input | Expected |`) tables from scenario lines."""
    out: list[SpecExample] = []
    fenced = False
    i = 0
    while i < len(lines):
        if _FENCE.match(lines[i]):
            fenced = not fenced
        elif not fenced and i + 2 < len(lines) and (hdr := _table_cells(lines[i])) and (sep := _table_cells(lines[i + 1])):
            low = [h.lower() for h in hdr]
            if len(hdr) == len(sep) and all(_SEP_CELL.match(c) for c in sep) and "input" in low and "expected" in low:
                ci, ii, ei = (low.index("case") if "case" in low else -1), low.index("input"), low.index("expected")
                i += 2
                while i < len(lines) and (row := _table_cells(lines[i])) and len(row) == len(hdr):
                    case = _strip_code(row[ci]) if ci >= 0 else f"case-{len(out) + 1}"
                    out.append(SpecExample(case, _strip_code(row[ii]), _strip_code(row[ei])))
                    i += 1
                continue
        i += 1
    return out


def scenario_examples_from_text(capability: str, text: str) -> dict[str, list[SpecExample]]:
    """Map `<capability>/<scenario-slug>` -> example rows for every scenario with an example table in `text`."""
    blocks: dict[str, list[str]] = {}
    cur, fenced = "", False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and (m := _HEADING.match(line)):
            cur = f"{capability}/{slug(m.group(3))}" if m.group(2) == "Scenario" else ""
            if cur: blocks.setdefault(cur, [])
            continue
        elif not fenced and line.startswith("#"):
            cur = ""
            continue
        if cur: blocks[cur].append(line)
    return {sid: rows for sid, lns in blocks.items() if (rows := parse_scenario_examples(lns))}


def scenario_examples(root: Path, include_changes: bool = False) -> dict[str, list[SpecExample]]:
    """Return `{scenario_id: [SpecExample, ...]}` across `openspec/specs/*/spec.md` (plus active deltas when `include_changes=True`)."""
    return {sid: rows for spec, delta in _spec_files(root) if include_changes or not delta
            for sid, rows in scenario_examples_from_text(spec.parent.name, spec.read_text(encoding="utf-8", errors="replace")).items()}


def spec_examples(scenario_id: str, repo: Path | None = None) -> list[SpecExample]:
    """Load typed `SpecExample` rows for `<capability>/<scenario-slug>` from `openspec/specs/` or active deltas; fail closed."""
    if "/" not in scenario_id:
        raise ValueError(f"spec_examples expects '<capability>/<scenario-slug>', got {scenario_id!r}")
    cap = scenario_id.split("/", 1)[0]
    start = (repo or Path.cwd()).resolve()
    root = next((c for c in (start, *start.parents) if (c / "openspec" / "specs" / cap / "spec.md").is_file() or any(p.parts[-4] != "archive" for p in (c / "openspec" / "changes").glob(f"*/specs/{cap}/spec.md"))), None)
    if root is None:
        raise ValueError(f"spec_examples: spec `openspec/specs/{cap}/spec.md` not found from {start}")
    rows = scenario_examples(root, include_changes=True).get(scenario_id)
    if not rows:
        raise ValueError(f"spec_examples: no example table found for `{scenario_id}` under {root / 'openspec'}")
    return rows


def _latest_results(root: Path) -> dict[tuple[str, str], dict]:
    """Read the JUnit session only, or the latest session for standalone trace checks."""
    path, run, junit = root / EXAMPLE_RESULTS, root / ".code2check/run.json", root / ".code2check/junit.xml"
    observed: dict[tuple[str, str], dict] = {}
    session = ""
    try:
        if not path.is_file() or (run.exists() and path.stat().st_mtime_ns < run.stat().st_mtime_ns):
            return {}
        if junit.is_file():
            session, = {p.get("value", "") for p in ET.parse(junit).iter("property") if p.get("name") == "lockstep-run"}
            if not session or (run.exists() and junit.stat().st_mtime_ns < run.stat().st_mtime_ns):
                return {}
        tree = tested_tree(root)
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            rec = json.loads(line)
            if isinstance(rec, dict) and session and rec.get("run") != session:
                continue
            if not isinstance(rec, dict) or not tree or rec.get("tree") != tree:
                break
            if not all(isinstance(rec.get(k), str) and rec[k] for k in ("run", "scenario", "case")):
                return {}
            session = rec["run"]
            observed.setdefault((rec["scenario"], rec["case"]), rec)
    except (OSError, ValueError, ET.ParseError):
        return {}
    return observed


def example_outcomes(root: Path, tables: dict[str, list[SpecExample]]) -> dict[str, bool | None]:
    """True for complete matching output, False for a failed case, None for missing proof."""
    observed = _latest_results(root) if tables else {}
    results: dict[str, bool | None] = dict.fromkeys(tables)
    for sid, rows in tables.items():
        if not rows or len({row.case for row in rows}) != len(rows):
            continue
        seen = [(observed[sid, row.case], row.expected) for row in rows if (sid, row.case) in observed]
        if any(rec.get("passed") is not True or rec.get("actual") != expected or rec.get("expected") != expected for rec, expected in seen):
            results[sid] = False
        elif len(seen) == len(rows):
            results[sid] = True
    return results


@dataclass
class Plan:
    """Every requirement and scenario ID the specs define, each mapped to its spec file.

    `parent` maps each scenario ID to the requirement it sits under; `text` maps each requirement ID
    to its statement: the lines under its heading before its `Source:` line, or, when there are none,
    the lines after the `Source:` paragraph (which runs to a blank line) up to its first scenario;
    `scenario_text` maps each scenario ID to the lines under its heading up to the next heading.
    `removed` lists the requirement IDs a delta puts under `## REMOVED Requirements` (they are also in
    `requirements`, as the delta's headings are).
    """

    requirements: dict[str, str] = field(default_factory=dict)
    scenarios: dict[str, str] = field(default_factory=dict)
    parent: dict[str, str] = field(default_factory=dict)
    text: dict[str, str] = field(default_factory=dict)
    scenario_text: dict[str, str] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)
    titles: dict[str, str] = field(default_factory=dict)


def _active_change_specs(root: Path) -> list[Path]:
    return sorted(f for f in (root / "openspec" / "changes").glob("*/specs/*/spec.md") if f.parts[-4] != "archive")


def _spec_files(root: Path) -> list[tuple[Path, bool]]:
    """Each spec file to read, with whether it is an active change's delta: specs first, then active changes."""
    return [(f, False) for f in sorted((root / "openspec" / "specs").glob("*/spec.md"))] + [(f, True) for f in _active_change_specs(root)]


def read_plan(root: Path, changes: bool = False, *, caps: set[str] | None = None) -> Plan:
    """Collect IDs from `openspec/specs/` (or active change deltas when `changes=True`)."""
    files = _active_change_specs(root) if changes else sorted((root / "openspec" / "specs").glob("*/spec.md"))
    plan = Plan()
    for spec in files:
        if caps is None or spec.parent.name in caps:
            _read_file(root, spec, plan)
    return plan


def _append_body_line(line: str, plan: Plan, requirement: str, scenario: str,
                      collecting: bool, in_source: bool, removing: bool) -> tuple[str, bool, bool, bool]:
    if line.startswith("## "):
        removing = line.strip().lower().startswith("## removed")
    if line.startswith("#"):
        return "", False, in_source, removing
    if line.startswith("Source:"):
        in_source, collecting = True, collecting and not plan.text.get(requirement)
    elif not line.strip():
        in_source = False
    elif collecting and not in_source:
        plan.text[requirement] = f"{plan.text.get(requirement, '')} {line.strip()}".strip()
    if scenario and line.strip():
        plan.scenario_text[scenario] = f"{plan.scenario_text.get(scenario, '')} {line.strip()}".strip()
    return scenario, collecting, in_source, removing


def _read_file(root: Path, spec: Path, plan: Plan) -> None:
    """Add the requirements and scenarios of one spec or delta file to plan (skipping fenced code blocks)."""
    add_spec_text(root, spec, plan, spec.read_text(encoding="utf-8"))


def add_spec_text(root: Path, spec: Path, plan: Plan, text: str) -> None:
    """Parse the same OpenSpec grammar for working files and Git snapshots."""
    capability, requirement, scenario = spec.parent.name, "", ""
    collecting = in_source = removing = fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        m = None if fenced else _HEADING.match(line)
        if not m:
            scenario, collecting, in_source, removing = _append_body_line(
                line, plan, requirement, scenario, collecting, in_source, removing
            )
            continue
        collecting = m.group(2) == "Requirement"
        in_source = False
        ident = f"{capability}/{slug(m.group(3))}"
        if collecting:
            plan.requirements[ident] = spec.relative_to(root).as_posix()
            plan.titles[ident] = m.group(3)
            requirement, scenario = ident, ""
            if removing:
                plan.removed.append(ident)
        else:
            plan.scenarios[ident] = spec.relative_to(root).as_posix()
            plan.parent[ident] = requirement
            plan.scenario_text.setdefault(ident, "")
            scenario = ident


def normal(text: str) -> str:
    """Return text with every run of whitespace made one space, so re-wrapping is not a change."""
    return " ".join(text.split())


def _forget_requirement(plan: Plan, req: str) -> None:
    for sid in [s for s, p in plan.parent.items() if p == req]:
        for table in (plan.scenarios, plan.parent, plan.scenario_text):
            table.pop(sid, None)
    for table in (plan.requirements, plan.text, plan.titles):
        table.pop(req, None)


def effective_plan(root: Path, *, caps: set[str] | None = None) -> Plan:
    """Return the plan at a revision: `openspec/specs/` with each active change's spec delta applied over it."""
    plan = read_plan(root, caps=caps)
    for spec in _active_change_specs(root):
        if caps is not None and spec.parent.name not in caps: continue
        delta = Plan()
        _read_file(root, spec, delta)
        for req in delta.requirements:
            _forget_requirement(plan, req)
            if req in delta.removed:
                continue
            plan.requirements[req] = delta.requirements[req]
            plan.titles[req] = delta.titles[req]
            if req in delta.text:
                plan.text[req] = delta.text[req]
            for sid, parent in delta.parent.items():
                if parent == req:
                    plan.scenarios[sid] = delta.scenarios[sid]
                    plan.parent[sid] = req
                    plan.scenario_text[sid] = delta.scenario_text.get(sid, "")
    return plan


# --- Marker & implementer scanning (formerly checks/markers.py) ---

# A wrapped list continues on indented lines; an indented line that starts a new `Implements:` is its own entry.
_IMPLEMENTS = re.compile(r"^[ \t]*Implements:[ \t]*(.+(?:\n[ \t]+(?!Implements:)\S.*)*)", re.MULTILINE)
# One comment line in a configured non-Python file: a comment opener (required, so a docstring line in a
# `.py.jinja` starter file is not read), then `Implements:`, then IDs to a closer or line end.
_COMMENT_IMPLEMENTS = re.compile(r"^[ \t]*(?:\{#|#|//|<!--)[ \t]*Implements:[ \t]*(.+?)[ \t]*(?:#\}|-->)?[ \t]*$", re.MULTILINE)


def _tool_table(root: Path) -> dict:
    """Return `[tool.lockstep]` from pyproject.toml, else {}."""
    pyproject = root / "pyproject.toml"
    if not pyproject.exists():
        return {}
    return tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool", {}).get("lockstep") or {}


def source_dirs(root: Path) -> list[Path]:
    """Return folders named by `[tool.lockstep] source` in pyproject.toml, or `src` when omitted."""
    return [root / name for name in _tool_table(root).get("source", ["src"])]


def missing_source_dirs(root: Path) -> tuple[list[str], list[str]]:
    """Return `(missing_names, candidate_pkgs)` when NO configured `source` dir exists (or default `src` is missing beside top-level Python packages)."""
    raw = _tool_table(root).get("source")
    names = [str(n) for n in raw] if isinstance(raw, list) and raw else ["src"]
    missing = [n for n in names if not (root / n).is_dir()]
    if not missing or any((root / n).is_dir() for n in names): return [], []
    cands = sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".") and p.name != "tests" and (p / "__init__.py").is_file())
    return (missing, cands) if (raw is not None or cands) else ([], [])


def test_dirs(root: Path) -> list[Path]:
    """Return configured test folders (`[tool.lockstep] tests`), defaulting to `tests`."""
    return [root / name for name in _tool_table(root).get("tests", ["tests"])]


def implementers(root: Path, only: Path | None = None) -> list[tuple[str, str, str]]:
    """List `(requirement ID, file:line, symbol)` for each `Implements:` line in source docstrings."""
    found = []
    for folder in source_dirs(root):
        if only is not None and (only.suffix != ".py" or not only.is_relative_to(folder)): continue
        for path in [only] if only is not None else sorted(folder.rglob("*.py")):
            tree = ast.parse(path.read_bytes(), filename=str(path))  # bytes: honours a BOM or coding line
            parts = list(path.relative_to(folder).with_suffix("").parts)
            module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
            for node, symbol in _documented(tree, module):
                doc = ast.get_docstring(node, clean=False)  # type: ignore[arg-type]  # _documented yields AST nodes with docstrings
                if not doc: continue
                line = getattr(node, "lineno", 1)
                for m in _IMPLEMENTS.finditer(doc):
                    found += [(ident.strip(), f"{path.relative_to(root).as_posix()}:{line}", symbol)
                              for ident in m.group(1).replace("\n", " ").split(",") if ident.strip()]
    return found + _comment_implementers(root, only)


def _comment_implementers(root: Path, only: Path | None = None) -> list[tuple[str, str, str]]:
    """List (requirement ID, file:line, file) for each `Implements:` comment line in `[tool.lockstep] comment_sources`."""
    found = []
    for name in _tool_table(root).get("comment_sources", []):
        base = root / name
        if only is not None and not only.is_relative_to(base): continue
        for path in [only] if only is not None else ([base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())):
            try: text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError): continue
            rel = path.relative_to(root).as_posix()
            for m in _COMMENT_IMPLEMENTS.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                found += [(i.strip(), f"{rel}:{line}", rel) for i in m.group(1).split(",") if i.strip()]
    return found


def _documented(node: ast.AST, name: str) -> list[tuple[ast.AST, str]]:
    """Return node and every class or function inside it, at any depth, each with its dotted name."""
    found = [(node, name)]
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): found += _documented(child, f"{name}.{child.name}")
        else: found += [(n, s) for n, s in _documented(child, name)[1:]]
    return found


def implements(root: Path) -> list[tuple[str, str]]:
    """List `(requirement ID, file:line)` for each `Implements:` line in source docstrings."""
    return [(ident, where) for ident, where, _ in implementers(root)]


def _const_strings(body: list[ast.stmt]) -> dict[str, str]:
    return {t.id: s.value.value for s in body if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str) for t in s.targets if isinstance(t, ast.Name)}


def iter_test_functions(body: list[ast.stmt], parent: str) -> Iterator[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Yield full pytest node IDs under a file or class, excluding functions local to a test."""
    for node in body:
        if isinstance(node, ast.ClassDef):
            yield from iter_test_functions(node.body, f"{parent}::{node.name}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield f"{parent}::{node.name}", node


def _calls(tree: ast.AST, name: str) -> Iterator[ast.Call]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and (getattr(node.func, "attr", None) or getattr(node.func, "id", None)) == name:
            yield node


def _req_calls(nodes: Iterable[ast.AST]) -> Iterator[tuple[str, ast.Call]]:
    for node in nodes:
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "req"
                and node.args and isinstance(node.args[0], ast.Constant)):
            yield str(node.args[0].value), node


def _links_table(fn: ast.FunctionDef | ast.AsyncFunctionDef, sid: str, module: ast.Module) -> bool:
    scope = {**_const_strings(module.body), **_const_strings(fn.body)}
    for call in _calls(fn, "spec_examples"):
        arg = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg == "scenario_id"), None)
        if (isinstance(arg, ast.Constant) and arg.value == sid) or (isinstance(arg, ast.Name) and scope.get(arg.id) == sid):
            return True
    return False


def _scan_tests(root: Path, existing: bool | None = None, tables: set[str] | None = None, *, only: Path | None = None) -> tuple[list[tuple[str, str, str]], list[tuple[str, str]], set[str]]:
    """Collect test markers and, for trace, invalid parameter marks and example links in the same parse."""
    found, linked = [], set()
    invalid: list[tuple[str, str]] = []
    if only is not None and (not only.match("test_*.py") or not any(only.is_relative_to(d) for d in test_dirs(root))):
        return found, invalid, linked
    paths = [only] if only is not None else sorted({p for folder in test_dirs(root) for p in folder.rglob("test_*.py")})
    for path in paths:
        tree = ast.parse(path.read_bytes(), filename=str(path))
        rel = path.relative_to(root).as_posix()
        def visit(body: list[ast.stmt], prefix: str = "") -> None:
            for node in body:
                if isinstance(node, ast.ClassDef): visit(node.body, f"{prefix}{node.name}::")
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
                for sid, dec in _req_calls(node.decorator_list):
                    flag = any(k.arg == "existing" and isinstance(k.value, ast.Constant) and k.value.value is True for k in dec.keywords)
                    if existing is None or flag == existing:
                        found.append((sid, f"{rel}:{dec.lineno}", f"{rel}::{prefix}{node.name}"))
                    if tables and sid in tables and _links_table(node, sid, tree):
                        linked.add(sid)
        visit(tree.body)
        if tables is not None:
            invalid.extend((sid, f"{rel}:{dec.lineno}") for call in _calls(tree, "param") for k in call.keywords
                           if k.arg == "marks" for sid, dec in _req_calls(ast.walk(k.value)))
    return found, invalid, linked


def junit_key(node: str) -> tuple[str, str]:
    """Map a pytest node ID to its JUnit classname and unparameterized test name."""
    path, *classes, name = node.split("::")
    return ".".join([path.removesuffix(".py").replace("/", "."), *classes]), name


def req_markers(root: Path, existing: bool | None = None, *, only: Path | None = None) -> list[tuple[str, str, str]]:
    """List (scenario ID, file:line, test node ID) for each test's requirement marker."""
    return _scan_tests(root, existing, only=only)[0]


# --- OpenSpec requirement/scenario lookup (formerly openspec_text.py) ---

_TEXT_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
_REQUIREMENT = re.compile(r"^#{3,4}[ \t]+Requirement:[ \t]*(.+?)[ \t]*$")
_SCENARIO = re.compile(r"^#{3,4}[ \t]+Scenario:")

requirement_slug = slug


def _parse(spec: Path, root: Path, delta: bool) -> dict[str, tuple[str, str]]:
    """Requirement ID -> (spec path relative to root, the requirement's block word for word) for one spec file."""
    capability, rel, ident, fenced, removed = spec.parent.name, spec.relative_to(root).as_posix(), "", False, False
    found: dict[str, tuple[str, str]] = {}
    block: list[str] | None = None

    def close() -> None:
        if block is not None: found[ident] = (rel, "\n".join(block).rstrip())

    for line in spec.read_text(encoding="utf-8", errors="replace").splitlines():
        if _FENCE.match(line): fenced = not fenced
        elif not fenced and (heading := _TEXT_HEADING.match(line)):
            requirement = _REQUIREMENT.match(line)
            if requirement or not (_SCENARIO.match(line) and block is not None):
                close(); block = None
                if heading.group(1) == "##": removed = delta and heading.group(2).upper().startswith("REMOVED")
                if requirement and not removed: ident, block = f"{capability}/{requirement_slug(requirement.group(1))}", []
        if block is not None: block.append(line)
    close()
    return found


def read_requirements(root: Path) -> dict[str, str]:
    """Every requirement ID the specs and active changes under `root` define, with its block word for word."""
    found: dict[str, tuple[str, str]] = {}
    for spec, delta in _spec_files(root): found.update(_parse(spec, root, delta))
    return {ident: text for ident, (_, text) in found.items()}
