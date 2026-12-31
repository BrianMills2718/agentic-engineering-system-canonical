"""Trace check: every requirement has an implementer, every scenario a test, and no ID is unknown.

Status: Checks links among requirements, implementations and tests. A loader call links a test to an example table. Only recorded results demonstrate the outputs.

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

import ast, re, subprocess
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from lockstep.plumbing.openspec_io import (
    Plan, _scan_tests, example_outcomes, implementers, implements, missing_source_dirs, normal, read_plan, scenario_examples, source_dirs,
)

# A quote's state, other than current, and the finding it gives.
QUOTE_FINDINGS = {"stale": "stale-quote", "unknown": "unknown", "unclosed": "unclosed-quote"}


@dataclass(frozen=True)
class Finding:
    """One trace problem: its kind, the ID, and where it was found."""

    kind: str
    id: str
    where: str


def check(root: Path) -> list[Finding]:
    """Compare specs with source docstrings, test markers, scenario example tables, and marked quotes."""
    plan = read_plan(root)
    pending = read_plan(root, changes=True)
    known_requirements = plan.requirements.keys() | pending.requirements.keys()
    known_scenarios = plan.scenarios.keys() | pending.scenarios.keys()
    impl = implements(root)
    tables = scenario_examples(root, include_changes=True)
    tests, invalid, linked = _scan_tests(root, tables=set(tables))
    recorded = example_outcomes(root, tables)
    implemented, tested = {i for i, _ in impl}, {i for i, _, _ in tests}
    findings = []
    if plan.requirements:
        missing, cands = missing_source_dirs(root)
        if missing:
            hint = f"set [tool.lockstep] source = {cands!r} in pyproject.toml" if cands else "fix [tool.lockstep] source in pyproject.toml"
            findings.append(Finding("missing-source-dir", ",".join(missing), hint))
    findings += [Finding("unimplemented", r, w) for r, w in plan.requirements.items() if r not in implemented]
    findings += [Finding("untested", s, w) for s, w in plan.scenarios.items() if s not in tested]
    locations = {**plan.scenarios, **pending.scenarios}
    findings += [Finding("unexecuted-example", sid, locations.get(sid, sid))
                 for sid in sorted((tested & tables.keys()) - linked) if recorded[sid] is not True]
    findings += [Finding("unknown", i, w) for i, w in impl if i not in known_requirements]
    findings += [Finding("unknown", i, w) for i, w, _ in tests if i not in known_scenarios]
    findings += [Finding("param-req-marker", i, w) for i, w in invalid]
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
