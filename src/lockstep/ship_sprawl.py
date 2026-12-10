"""Anti-sprawl merge gates for ship: max_prod_lines budget and no-eval-in-src.

Implements: ship/enforce-max-prod-lines-repository-budget-before-running-the-check,
    ship/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src

Requirement text (generated):
    ship/enforce-max-prod-lines-repository-budget-before-running-the-check: When a repository's
        `lockstep.yaml` defines `maintainability.max_prod_lines` and `checks.maintainability` on the
        remote default branch is not `off`, `ship` SHALL count tracked non-generated Python lines
        (excluding generated `Requirement text (generated):` docstring blocks) under `src/`,
        `scripts/`, and any top-level flat-layout Python package directory (a top-level directory
        containing `__init__.py` outside non-production directories such as `tests/` or `docs/`) on
        `HEAD` against the merge base with the remote default branch before running the repository
        check. `maintainability.max_prod_lines` SHALL be read from the remote default branch when
        defined there (falling back to `HEAD` when absent on the default branch so initial adoption
        applies the new budget). `ship` SHALL print the core total, its base count and its growth on
        every run (also when no `max_prod_lines` is set). When `head_lines > max_prod_lines` and
        `head_lines > base_lines`, `ship` SHALL report the `budget-exceeded` line and continue, and
        SHALL refuse and push nothing only when `maintainability.total_mode` is `block` (values
        `report` or `block`, default `report`, read from the same `lockstep.yaml` as
        `max_prod_lines`; any other value is a configuration error); under `block` a
        `checks.maintainability: warn` on the default branch turns the refusal into a warning. A
        branch that does not increase total lines (`head_lines <= base_lines`) SHALL be allowed even
        while over budget, and a feature branch SHALL NOT disable or raise the sprawl gate by
        setting `checks.maintainability: off` or raising or removing
        `maintainability.max_prod_lines` locally. When `lockstep.yaml` also sets
        `maintainability.addons: {root: <folder at least two levels deep, such as src/aes_addons>,
        max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}`
        (read from the same `lockstep.yaml` as `max_prod_lines`: the default branch's when it sets
        either budget, else `HEAD`'s at initial adoption, so a feature branch cannot declare its own
        add-on folder to move core code out of the core budget), files under that root's sub-folders
        SHALL NOT count toward `max_prod_lines` (files directly in the root still do); each
        sub-folder of the root (one add-on) SHALL instead be counted alone and reported or refused
        the same way (by `total_mode`) when its head count exceeds its limit (its `caps` entry, else
        the add-on `max_prod_lines`) and its base count, naming the add-on folder. Source of the
        add-on budgets: Brian, 2026-12-08, harness plan step 1 (`src/aes_addons/` counts outside the
        core's 15,000-line budget; each add-on folder gets its own cap, default 2,500 production
        lines, settable). Source of report-by-default (`total_mode`): Brian, 2026-12-10, chose
        "Option B" (the total-size budget stops blocking merges and only reports; `ship` blocks
        files too big for one read and unused functions instead).
    ship/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src: Unless
        `checks.maintainability` on the remote default branch is `off` in `lockstep.yaml`, `ship`
        SHALL inspect newly added or renamed `.py` files (`--no-renames`) under `src/` and any
        top-level flat-layout Python package directory relative to the merge base with the remote
        default branch and SHALL refuse any newly added or renamed module whose stem matches
        `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` (or print a warning and continue when
        `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL
        NOT be refused.
"""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.changed import compare_with
from lockstep.checks.config import ConfigError, MODES, _addon_budget, _max_prod_lines, _total_mode
from lockstep.gitio import git as _git

_BANNED_SRC_STEM = re.compile(r"(?:^|_)(evaluation|benchmark|experiment)(?:_|$)")
_DEFAULT_MAX_PROD_LINES = 3000
_NON_PROD_DIRS = frozenset({
    "tests", "test", "docs", "doc", "examples", "example", "benchmarks", "benchmark",
    "experiments", "experiment", "evals", "eval", "scratch", "runs", "proposals",
    "openspec", "template", "worktrees", "build", "dist", "site", "node_modules",
    "frontend", "data", "fixtures", "generated", "research", "evidence",
})
_SKIP_WALK_PARTS = frozenset({".git", ".venv", "__pycache__", "node_modules", "worktrees"})


def _default_branch_and_base(repo: Path) -> tuple[str, str] | None:
    """Return ``(default_ref, merge_base_sha)`` for origin's default branch, or None when unavailable."""
    sym = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True,
    )
    candidates: list[str] = []
    if sym.returncode == 0 and sym.stdout.strip():
        candidates.append(sym.stdout.strip().removeprefix("refs/remotes/"))
    candidates.extend(["origin/main", "origin/master"])
    for ref in dict.fromkeys(candidates):
        base = compare_with(repo, ref)
        if base is not None:
            return ref, base
    return None


def _load_yaml_mapping(text: str, label: str) -> dict[str, Any]:
    """Parse ``lockstep.yaml`` text into a top-level dict; raises ConfigError on malformed YAML or non-mapping."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{label} is not valid YAML ({exc})") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"{label} must hold a mapping")
    return data


def _maintainability_mode(data: dict[str, Any]) -> str:
    """Read ``checks.maintainability`` from parsed ``lockstep.yaml``, normalizing YAML booleans like config.py."""
    checks = data.get("checks") or {}
    if not isinstance(checks, dict):
        raise ConfigError("lockstep.yaml: checks must map a check name to block, warn or off")
    if "maintainability" not in checks:
        return "block"
    raw = checks["maintainability"]
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES:
        raise ConfigError(f"lockstep.yaml: checks.maintainability must be one of {MODES}, got {mode!r}")
    return str(mode)


def _read_lockstep_at_ref(repo: Path, ref: str) -> str | None:
    """Read ``lockstep.yaml`` from git ref ``ref``, or return None if absent."""
    done = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:lockstep.yaml"], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def _sprawl_settings(repo: Path, default_ref: str | None = None) -> tuple[str, int | None, tuple | None, str]:
    """Return ``(mode, max_prod_lines, addons, total_mode)``; budgets come from one file: default branch, else HEAD."""
    default_text = _read_lockstep_at_ref(repo, default_ref) if default_ref else None
    side = repo / "lockstep.yaml"
    head_text = side.read_text(encoding="utf-8") if side.is_file() else None
    found = [_load_yaml_mapping(text, "lockstep.yaml") for text in (default_text, head_text) if text is not None]
    mode = _maintainability_mode(found[0]) if found else "block"
    src = next((d for d in found if _max_prod_lines(d) is not None or _addon_budget(d) is not None), None)
    return (mode, _max_prod_lines(src) if src else None, _addon_budget(src) if src else None,
            _total_mode(src) if src else "report")


def budget_findings(head: dict[str, int], base: dict[str, int], max_prod_lines: int | None, addons: tuple | None,
                    grow: int = 1) -> list[str]:
    """`budget-exceeded` lines for core and each add-on folder over its limit that grew by `grow` lines or more."""
    root, default, caps = addons if addons else ("", None, {})

    def part(path: str) -> str | None:
        rest = path[len(root) + 1:] if root and path.startswith(root + "/") else ""
        return f"{root}/{rest.split('/', 1)[0]}" if "/" in rest else None

    h: dict[str | None, int] = {None: 0}
    b: dict[str | None, int] = {}
    for counts, into in ((head, h), (base, b)):
        for path, n in counts.items():
            into[part(path)] = into.get(part(path), 0) + n
    limits = {name: (max_prod_lines if name is None else caps.get(name.rsplit("/", 1)[1], default)) for name in h}
    return [f"budget-exceeded {'prod-lines' if name is None else 'add-on ' + name}: {h[name]} lines, over max_prod_lines "
            f"{cap} (base {b.get(name, 0)})" for name, cap in limits.items() if cap is not None and h[name] > cap
            and h[name] - b.get(name, 0) >= grow]


def _is_flat_package_dir(name: str) -> bool:
    return bool(name) and not name.startswith(".") and name not in _NON_PROD_DIRS and name not in ("src", "scripts")


def _discover_git_roots(repo: Path, rev: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return `(prod_roots, code_roots)` at `rev`: `src/` + flat Python packages (+ `scripts/` for prod_roots)."""
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", rev).split("\0")
    has_src = False
    has_scripts = False
    flat_pkgs: set[str] = set()
    for path in listed:
        if not path or "/" not in path:
            continue
        top, rest = path.split("/", 1)
        if top == "src":
            has_src = True
        elif top == "scripts":
            has_scripts = True
        elif rest == "__init__.py" and _is_flat_package_dir(top):
            flat_pkgs.add(top)
    code_roots = tuple((["src"] if has_src else []) + sorted(flat_pkgs))
    prod_roots = code_roots + (("scripts",) if has_scripts else ())
    return prod_roots, code_roots


_GENERATED_DOCSTRING_HEADER = "Requirement text (generated):"


def _generated_lines_in_span(lines: list[str], start: int, end: int) -> set[int]:
    """Return 0-based line indices of `Requirement text (generated):` blocks inside docstring `[start, end)`."""
    excluded: set[int] = set()
    i = start
    while i < end:
        if lines[i].strip() == _GENERATED_DOCSTRING_HEADER:
            header_indent = len(lines[i]) - len(lines[i].lstrip())
            k = i - 1
            while k >= start and not lines[k].strip():
                excluded.add(k)
                k -= 1
            excluded.add(i)
            j = i + 1
            while j < end and lines[j].strip() and (len(lines[j]) - len(lines[j].lstrip()) > header_indent):
                excluded.add(j)
                j += 1
            if j < end and not lines[j].strip() and j + 1 < end and lines[j + 1].strip():
                excluded.add(j)
            i = j
        else:
            i += 1
    return excluded


def count_prod_lines(text: str) -> int:
    """Count Python lines excluding generated `Requirement text (generated):` docstring blocks."""
    if not text:
        return 0
    lines = text.splitlines()
    if _GENERATED_DOCSTRING_HEADER not in text:
        return len(lines)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return len(lines)
    excluded: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                excluded |= _generated_lines_in_span(
                    lines, first.value.lineno - 1, (first.value.end_lineno or first.value.lineno) - 1
                )
    return len(lines) - len(excluded)


def _tree_prod_lines(repo: Path, rev: str) -> dict[str, int]:
    """Non-generated line counts of tracked `.py` files under `src/`, flat packages, and `scripts/` at `rev`, by path."""
    prod_roots, _ = _discover_git_roots(repo, rev)
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", rev, "--", *prod_roots).split("\0") if prod_roots else []
    return {path: count_prod_lines(subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True,
                                                  check=True).stdout.decode("utf-8", errors="replace"))
            for path in listed if path.endswith(".py")}


def _count_working_prod_lines(repo: Path) -> int:
    """Count non-generated lines of working-tree `.py` files under `src/`, flat packages, and `scripts/`."""
    roots = [repo / name for name in ("src", "scripts") if (repo / name).is_dir()] + [
        child for child in sorted(repo.iterdir())
        if child.is_dir() and _is_flat_package_dir(child.name) and (child / "__init__.py").is_file()]
    total = 0
    for root in roots:
        for py in root.rglob("*.py"):
            if any(part in _SKIP_WALK_PARTS for part in py.relative_to(repo).parts):
                continue
            blob = py.read_bytes()
            if blob:
                total += count_prod_lines(blob.decode("utf-8", errors="replace"))
    return total


def default_max_prod_lines(repo: Path) -> int:
    """Compute the default `maintainability.max_prod_lines` budget for a fresh `lockstep.yaml`."""
    lines = _count_working_prod_lines(repo)
    if lines == 0:
        return _DEFAULT_MAX_PROD_LINES
    buffered = ((int(lines * 1.05) + 499) // 500) * 500
    return max(_DEFAULT_MAX_PROD_LINES, buffered)


def _added_banned_src_files(repo: Path, base: str) -> list[str]:
    """Return newly added or renamed `.py` paths in production code whose stem names an eval/benchmark/experiment."""
    _, code_roots = _discover_git_roots(repo, "HEAD")
    if not code_roots:
        return []
    added = _git(
        repo, "diff", "--no-renames", "--diff-filter=A", "--name-only", "-z", base, "HEAD", "--", *code_roots
    ).split("\0")
    return sorted(
        path for path in added
        if path.endswith(".py") and _BANNED_SRC_STEM.search(Path(path).stem)
    )


def sprawl_refusal(run: Any, repo: Path) -> str | None:
    """Run ship's anti-sprawl gates (max_prod_lines budget + no new eval/benchmark files in production code)."""
    resolved = _default_branch_and_base(repo)
    if resolved is None:
        return None
    default_ref, base = resolved
    try:
        mode, max_prod_lines, addons, total_mode = _sprawl_settings(repo, default_ref=default_ref)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    if mode == "off":
        run.say("ship: sprawl gate: off (lockstep.yaml checks.maintainability: off)")
        return None

    problems: list[str] = []
    banned = _added_banned_src_files(repo, base)
    if banned:
        problems.append(
            "new evaluation/benchmark/experiment module(s) added in production code: "
            + ", ".join(banned)
            + " (keep experiments in gitignored scratch/ or a throwaway branch)"
        )
    hl, bl = _tree_prod_lines(repo, "HEAD"), _tree_prod_lines(repo, base)
    root = f"{addons[0]}/" if addons else None
    h, b = (sum(n for p, n in c.items() if not (root and p.startswith(root) and "/" in p[len(root):])) for c in (hl, bl))
    cap = f" of max_prod_lines {max_prod_lines} (total_mode: {total_mode})" if max_prod_lines else ""
    run.say(f"ship: size: core {h} lines (base {b}, {h - b:+d}){cap}")
    over = [f"{line}; delete superseded code in the same PR or raise the limit on the default branch deliberately"
            for line in budget_findings(hl, bl, max_prod_lines, addons)]
    problems += over if total_mode == "block" else []
    for line in [] if total_mode == "block" else over:
        run.say(f"ship: size report: {line}")
    if not problems:
        return None
    summary = "; ".join(problems)
    if mode == "warn":
        run.say(f"ship: warning: sprawl gate: {summary}; not refused (lockstep.yaml checks.maintainability: warn)")
        return None
    return f"{summary}; nothing was pushed"
