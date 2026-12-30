"""Trace check: every requirement has an implementer, every scenario a test, and no ID is unknown.

Status: Active in verify and pre-push; flags missing configured/default source folders, supports per-spec `trace.specs` overrides, and configurable `untraced_modules`.

Implements: check-trace/trace-a-marked-quote-matches-its-requirement
Implements: check-trace/trace-can-flag-untraced-public-source-modules
Implements: check-trace/trace-comment-lines-in-configured-files-implement-requirements
Implements: check-trace/trace-every-requirement-has-an-implementer
Implements: check-trace/trace-every-scenario-has-a-test
Implements: check-trace/trace-flags-missing-source-folders-when-python-packages-or-configured-paths-exist
Implements: check-trace/trace-ids-from-changes-in-progress-are-known
Implements: check-trace/trace-source-folders-are-configurable
Implements: check-trace/trace-supports-per-spec-mode-overrides-in-lockstep-yaml
Implements: check-trace/trace-test-folders-are-configurable
Implements: check-trace/trace-unknown-ids-fail
"""

import ast
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
import re
import subprocess

from lockstep.plumbing.openspec_io import (
    Plan, _param_req_markers, implementers, implements, missing_source_dirs, normal, read_plan, req_markers, source_dirs,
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
    """Compare the specs with source docstrings and test markers.

    Args:
        root: Repository root.

    Returns:
        Findings, unimplemented first, then untested, then unknown, then the marked quotes in
        Markdown documents (`stale-quote`, `unknown`, `unclosed-quote`, each at `<path>:<line>`);
        empty when everything traces.
    """
    plan = read_plan(root)
    pending = read_plan(root, changes=True)
    known_requirements = plan.requirements.keys() | pending.requirements.keys()
    known_scenarios = plan.scenarios.keys() | pending.scenarios.keys()
    impl = implements(root)
    tests = req_markers(root)
    implemented = {i for i, _ in impl}
    tested = {i for i, _, _ in tests}
    findings = []
    if plan.requirements:
        missing, cands = missing_source_dirs(root)
        if missing:
            hint = f"set [tool.lockstep] source = {cands!r} in pyproject.toml" if cands else "fix [tool.lockstep] source in pyproject.toml"
            findings.append(Finding("missing-source-dir", ",".join(missing), hint))
    findings += [Finding("unimplemented", r, w) for r, w in plan.requirements.items() if r not in implemented]
    findings += [Finding("untested", s, w) for s, w in plan.scenarios.items() if s not in tested]
    findings += [Finding("unknown", i, w) for i, w in impl if i not in known_requirements]
    findings += [Finding("unknown", i, w) for i, w, _ in tests if i not in known_scenarios]
    findings += [Finding("param-req-marker", i, w) for i, w in _param_req_markers(root)]
    findings += [Finding(QUOTE_FINDINGS[q.state], q.id, f"{q.path}:{q.line}")
                 for q in check_quotes(root, [plan, pending]) if q.state != "current"]
    return findings


def untraced_modules(root: Path, exclude: tuple[str, ...] = ()) -> list[Finding]:
    """Return `untraced-module` findings for public Python modules in source folders with zero `Implements:` links."""
    findings: list[Finding] = []
    for folder in source_dirs(root):
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.py")):
            if path.name == "__init__.py" or path.stem.startswith("_"):
                continue
            rel = path.relative_to(root).as_posix()
            if any(fnmatch(rel, pat) for pat in exclude):
                continue
            tree = ast.parse(path.read_bytes(), filename=str(path))
            has_public = any(
                isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not n.name.startswith("_")
                for n in tree.body
            )
            if has_public and not implementers(root, only=path):
                module = ".".join(path.relative_to(folder).with_suffix("").parts)
                findings.append(Finding("untraced-module", module, rel))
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
    """One marked quote: its file, the line of its start marker, the ID, the passage and its state.

    `state` is `current` (the passage appears in the requirement's or a scenario's text), `stale`
    (it does not), `unknown` (no plan defines the ID) or `unclosed` (no end marker follows).
    """

    path: str
    line: int
    id: str
    passage: str
    state: str


def markdown_files(root: Path) -> list[Path]:
    """Return the Markdown files whose quotes are read, outside `openspec/`.

    Args:
        root: Repository root.

    Returns:
        The `*.md` files git tracks under root; in a folder that is not a git repository, every
        `*.md` file outside folders whose name starts with a dot. Sorted; `openspec/` left out.
    """
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "*.md"], capture_output=True)
    if listed.returncode == 0:
        rels = [Path(p) for p in listed.stdout.decode().split("\0") if p]
    else:
        rels = [p.relative_to(root) for p in root.rglob("*.md")
                if not any(part.startswith(".") for part in p.relative_to(root).parts[:-1])]
    return sorted(root / r for r in rels if r.parts[0] != "openspec" and (root / r).is_file())


def _texts(ident: str, plan: Plan) -> list[str]:
    """Return the requirement's statement and its scenarios' text (or a scenario's own text) in plan."""
    if ident in plan.requirements:
        return [plan.text.get(ident, "")] + [plan.scenario_text.get(s, "") for s, p in plan.parent.items() if p == ident]
    if ident in plan.scenarios:
        return [plan.scenario_text.get(ident, "")]
    return []


def _state(ident: str, passage: str, plans: list[Plan]) -> str:
    """Say whether passage appears in the text plans give ident: current, stale or unknown."""
    if not any(ident in p.requirements or ident in p.scenarios for p in plans):
        return "unknown"
    wanted = normal(passage)
    return "current" if any(wanted in normal(t) for p in plans for t in _texts(ident, p)) else "stale"


_CODE = re.compile(r"^```.*?^```[^\n]*$|(`+)[^\n]+?\1", re.MULTILINE | re.DOTALL)


def _blank_code(text: str) -> str:
    """Return text with fenced blocks and inline code spans blanked, so a marker shown as code is not a marker.

    Line breaks are kept, so line numbers stay right.
    """
    return _CODE.sub(lambda m: "".join(c if c == "\n" else " " for c in m.group(0)), text)


def check_quotes(root: Path, plans: list[Plan] | None = None) -> list[Quote]:
    """Find every marked quote in the Markdown files and compare it with its requirement.


    Args:
        root: Repository root.
        plans: The plans whose text counts; default `openspec/specs/` and the active change deltas.

    Returns:
        Each quote in file order, then by position in its file.
    """
    root = Path(root)
    if plans is None:
        plans = [read_plan(root), read_plan(root, changes=True)]
    found = []
    for path in markdown_files(root):
        text = path.read_text(errors="replace", encoding="utf-8")
        if "lockstep quote" not in text:
            continue
        rel = path.relative_to(root).as_posix()
        markers = _blank_code(text)  # find markers here; read passages from text
        at = 0
        while (start := START.search(markers, at)) is not None:
            line = text.count("\n", 0, start.start()) + 1
            end = END.search(markers, start.end())
            if end is None:
                found.append(Quote(rel, line, start.group(1), text[start.end():], "unclosed"))
                break
            passage = text[start.end():end.start()]
            found.append(Quote(rel, line, start.group(1), passage, _state(start.group(1), passage, plans)))
            at = end.end()
    return found
