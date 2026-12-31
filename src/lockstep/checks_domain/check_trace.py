"""Trace check: every requirement has an implementer, every scenario a test, and no ID is unknown.

Status: Active in verify and pre-push; flags missing source folders, AST- and outcome-verified unexecuted scenario example tables (`unexecuted-example`, including active OpenSpec deltas), per-spec `trace.specs` overrides, and configurable `untraced_modules`.

Implements: check-trace/trace-a-marked-quote-matches-its-requirement
Implements: check-trace/trace-can-flag-untraced-public-source-modules
Implements: check-trace/trace-comment-lines-in-configured-files-implement-requirements
Implements: check-trace/trace-every-requirement-has-an-implementer
Implements: check-trace/trace-every-scenario-has-a-test
Implements: check-trace/trace-flags-missing-source-folders-when-python-packages-or-configured-paths-exist
Implements: check-trace/trace-ids-from-changes-in-progress-are-known
Implements: check-trace/trace-scenario-example-tables-are-executed-by-marked-tests
Implements: check-trace/trace-source-folders-are-configurable
Implements: check-trace/trace-supports-per-spec-mode-overrides-in-lockstep-yaml
Implements: check-trace/trace-test-folders-are-configurable
Implements: check-trace/trace-unknown-ids-fail
"""

import ast, json, re, subprocess
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from lockstep.plumbing.git_io import tested_tree
from lockstep.plumbing.openspec_io import (
    Plan, _param_req_markers, implementers, implements, missing_source_dirs, normal, read_plan, req_markers, scenario_examples, source_dirs,
)

# A quote's state, other than current, and the finding it gives.
QUOTE_FINDINGS = {"stale": "stale-quote", "unknown": "unknown", "unclosed": "unclosed-quote"}


@dataclass(frozen=True)
class Finding:
    """One trace problem: its kind, the ID, and where it was found."""

    kind: str
    id: str
    where: str


def _recorded_passing_examples(root: Path) -> dict[str, set[str]]:
    path = root / ".code2check" / "example-results.json"
    if not path.is_file(): return {}
    try: data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {}
    if not isinstance(data, dict) or not data.get("tree") or data.get("tree") != tested_tree(root): return {}
    passed: dict[str, set[str]] = {}
    for sid, cases in (data.get("scenarios") or {}).items():
        if isinstance(cases, dict): passed[str(sid)] = {str(k) for k, v in cases.items() if isinstance(v, dict) and v.get("passed") is True}
    return passed


def _const_strings(body: list[ast.stmt]) -> dict[str, str]:
    return {t.id: s.value.value for s in body if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str) for t in s.targets if isinstance(t, ast.Name)}


def _fn_calls_spec_examples(fn: ast.FunctionDef | ast.AsyncFunctionDef, sid: str, env: dict[str, str]) -> bool:
    scope = {**env, **_const_strings(fn.body)}
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call): continue
        callee = node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
        if callee != "spec_examples": continue
        arg0 = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "scenario_id"), None)
        val = arg0.value if isinstance(arg0, ast.Constant) else (scope.get(arg0.id) if isinstance(arg0, ast.Name) else None)
        if val == sid: return True
    return False


def _file_executes_examples(path: Path, sid: str) -> bool:
    try: tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError): return False
    env = _const_strings(tree.body)
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
        has_req = any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "req" and d.args and isinstance(d.args[0], ast.Constant) and d.args[0].value == sid for d in node.decorator_list)
        if has_req and _fn_calls_spec_examples(node, sid, env): return True
    return False


def _unexecuted_example_findings(root: Path, plan: Plan, pending: Plan, tests: list[tuple[str, str, str]]) -> list[Finding]:
    """Flag any tested scenario with an Example Table whose marked test functions neither call `spec_examples(sid)` in AST nor pass in `.code2check/example-results.json`."""
    by_scen = scenario_examples(root, include_changes=True)
    if not by_scen: return []
    files_by_scen: dict[str, set[str]] = {}
    for ident, where, _ in tests: files_by_scen.setdefault(ident, set()).add(where.rsplit(":", 1)[0])
    recorded = _recorded_passing_examples(root)
    locs = {**plan.scenarios, **pending.scenarios}
    out: list[Finding] = []
    for sid, rows in sorted(by_scen.items()):
        tfiles = files_by_scen.get(sid)
        if not tfiles: continue
        if all(ex.case in recorded.get(sid, set()) for ex in rows): continue
        if not any(_file_executes_examples(root / rel, sid) for rel in sorted(tfiles) if (root / rel).is_file()):
            out.append(Finding("unexecuted-example", sid, locs.get(sid, sid)))
    return out


def check(root: Path) -> list[Finding]:
    """Compare specs with source docstrings, test markers, scenario example tables, and marked quotes."""
    plan = read_plan(root)
    pending = read_plan(root, changes=True)
    known_requirements = plan.requirements.keys() | pending.requirements.keys()
    known_scenarios = plan.scenarios.keys() | pending.scenarios.keys()
    impl = implements(root)
    tests = req_markers(root)
    implemented, tested = {i for i, _ in impl}, {i for i, _, _ in tests}
    findings = []
    if plan.requirements:
        missing, cands = missing_source_dirs(root)
        if missing:
            hint = f"set [tool.lockstep] source = {cands!r} in pyproject.toml" if cands else "fix [tool.lockstep] source in pyproject.toml"
            findings.append(Finding("missing-source-dir", ",".join(missing), hint))
    findings += [Finding("unimplemented", r, w) for r, w in plan.requirements.items() if r not in implemented]
    findings += [Finding("untested", s, w) for s, w in plan.scenarios.items() if s not in tested]
    findings += _unexecuted_example_findings(root, plan, pending, tests)
    findings += [Finding("unknown", i, w) for i, w in impl if i not in known_requirements]
    findings += [Finding("unknown", i, w) for i, w, _ in tests if i not in known_scenarios]
    findings += [Finding("param-req-marker", i, w) for i, w in _param_req_markers(root)]
    findings += [Finding(QUOTE_FINDINGS[q.state], q.id, f"{q.path}:{q.line}") for q in check_quotes(root, [plan, pending]) if q.state != "current"]
    return findings


def untraced_modules(root: Path, exclude: tuple[str, ...] = ()) -> list[Finding]:
    """Return `untraced-module` findings for public Python modules in source folders with zero `Implements:` links."""
    findings: list[Finding] = []
    for folder in source_dirs(root):
        if not folder.is_dir(): continue
        for path in sorted(folder.rglob("*.py")):
            if path.name == "__init__.py" or path.stem.startswith("_"): continue
            rel = path.relative_to(root).as_posix()
            if any(fnmatch(rel, pat) for pat in exclude): continue
            tree = ast.parse(path.read_bytes(), filename=str(path))
            if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not n.name.startswith("_") for n in tree.body) and not implementers(root, only=path):
                findings.append(Finding("untraced-module", ".".join(path.relative_to(folder).with_suffix("").parts), rel))
    return findings

def split_by_spec_mode(findings: list[Finding], default_mode: str, spec_modes: dict[str, str]) -> tuple[list[Finding], list[Finding]]:
    """Split trace findings into `(blocking, warnings)` using optional per-capability `trace.specs` overrides."""
    if not spec_modes: return (findings, []) if default_mode == "block" else ([], findings) if default_mode == "warn" else ([], [])
    blocking, warnings = [], []
    for f in findings:
        cap = f.id.split("/", 1)[0] if "/" in f.id else ""
        mode = ("block" if "block" in spec_modes.values() else default_mode) if f.kind == "missing-source-dir" else spec_modes.get(cap, default_mode)
        if mode == "block": blocking.append(f)
        elif mode == "warn": warnings.append(f)
    return blocking, warnings


# --- Marked requirement quotes (formerly checks/quotes.py) ---

START = re.compile(r"<!--[ \t]*lockstep quote:[ \t]*(\S+?)[ \t]*-->")
END = re.compile(r"<!--[ \t]*/lockstep quote[ \t]*-->")


@dataclass(frozen=True)
class Quote:
    """One marked quote (`current`, `stale`, `unknown`, or `unclosed`)."""
    path: str; line: int; id: str; passage: str; state: str


def markdown_files(root: Path) -> list[Path]:
    """Return tracked `*.md` files under `root` outside `openspec/` (falling back to walk outside git)."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.md"], capture_output=True)
    rels = ([Path(p) for p in listed.stdout.decode().split("\0") if p] if listed.returncode == 0
            else [p.relative_to(root) for p in root.rglob("*.md") if not any(part.startswith(".") for part in p.relative_to(root).parts[:-1])])
    return sorted(root / r for r in rels if r.parts[0] != "openspec" and (root / r).is_file())


def _texts(ident: str, plan: Plan) -> list[str]:
    if ident in plan.requirements: return [plan.text.get(ident, "")] + [plan.scenario_text.get(s, "") for s, p in plan.parent.items() if p == ident]
    return [plan.scenario_text.get(ident, "")] if ident in plan.scenarios else []


def _state(ident: str, passage: str, plans: list[Plan]) -> str:
    if not any(ident in p.requirements or ident in p.scenarios for p in plans): return "unknown"
    wanted = normal(passage)
    return "current" if any(wanted in normal(t) for p in plans for t in _texts(ident, p)) else "stale"


_CODE = re.compile(r"^```.*?^```[^\n]*$|(`+)[^\n]+?\1", re.MULTILINE | re.DOTALL)


def _blank_code(text: str) -> str:
    return _CODE.sub(lambda m: "".join(c if c == "\n" else " " for c in m.group(0)), text)


def check_quotes(root: Path, plans: list[Plan] | None = None) -> list[Quote]:
    """Find every marked quote in tracked Markdown files and compare it with its requirement."""
    root = Path(root)
    plans = [read_plan(root), read_plan(root, changes=True)] if plans is None else plans
    found = []
    for path in markdown_files(root):
        text = path.read_text(errors="replace", encoding="utf-8")
        if "lockstep quote" not in text: continue
        rel, markers, at = path.relative_to(root).as_posix(), _blank_code(text), 0
        while (start := START.search(markers, at)) is not None:
            line, end = text.count("\n", 0, start.start()) + 1, END.search(markers, start.end())
            if end is None: found.append(Quote(rel, line, start.group(1), text[start.end():], "unclosed")); break
            found.append(Quote(rel, line, start.group(1), text[start.end():end.start()], _state(start.group(1), text[start.end():end.start()], plans)))
            at = end.end()
    return found
