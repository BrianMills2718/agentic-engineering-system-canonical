"""Anti-sprawl merge gates for ship: max_prod_lines budget and no-eval-in-src.

Implements: ship/enforce-max-prod-lines-repository-budget-before-running-the-check,
    ship/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks.changed import compare_with
from lockstep.checks.config import ConfigError, MODES, _max_prod_lines

_BANNED_SRC_STEM = re.compile(r"(?:^|_)(evaluation|benchmark|experiment)(?:_|$)")
_DEFAULT_MAX_PROD_LINES = 3000
_NON_PROD_DIRS = frozenset({
    "tests", "test", "docs", "doc", "examples", "example", "benchmarks", "benchmark",
    "experiments", "experiment", "evals", "eval", "scratch", "runs", "proposals",
    "openspec", "template", "worktrees", "build", "dist", "site", "node_modules",
    "frontend", "data", "fixtures", "generated", "research", "evidence",
})
_SKIP_WALK_PARTS = frozenset({".git", ".venv", "__pycache__", "node_modules", "worktrees"})


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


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
    done = subprocess.run(
        ["git", "-C", str(repo), "show", f"{ref}:lockstep.yaml"],
        capture_output=True, text=True,
    )
    return done.stdout if done.returncode == 0 else None


def _sprawl_settings(repo: Path, default_ref: str | None = None) -> tuple[str, int | None]:
    """Return ``(mode, max_prod_lines)``: mode from default branch (cannot be weakened by branch), budget from HEAD."""
    default_text = _read_lockstep_at_ref(repo, default_ref) if default_ref else None
    side = repo / "lockstep.yaml"
    head_text = side.read_text(encoding="utf-8") if side.is_file() else None
    mode_text = default_text if default_text is not None else head_text
    mode = _maintainability_mode(_load_yaml_mapping(mode_text, "lockstep.yaml")) if mode_text is not None else "block"
    budget_text = head_text if head_text is not None else default_text
    budget = _max_prod_lines(_load_yaml_mapping(budget_text, "lockstep.yaml")) if budget_text is not None else None
    return mode, budget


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


def _count_tree_prod_lines(repo: Path, rev: str) -> int:
    """Count total lines of tracked `.py` files under `src/`, flat packages, and `scripts/` at `rev`."""
    prod_roots, _ = _discover_git_roots(repo, rev)
    if not prod_roots:
        return 0
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", rev, "--", *prod_roots).split("\0")
    py_paths = [p for p in listed if p.endswith(".py")]
    total = 0
    for path in py_paths:
        blob = subprocess.run(
            ["git", "-C", str(repo), "show", f"{rev}:{path}"],
            capture_output=True, check=True,
        ).stdout
        if blob:
            total += blob.count(b"\n") + (0 if blob.endswith(b"\n") else 1)
    return total


def _count_working_prod_lines(repo: Path) -> int:
    """Count lines of working-tree `.py` files under `src/`, flat packages, and `scripts/`."""
    roots: list[Path] = []
    for name in ("src", "scripts"):
        cand = repo / name
        if cand.is_dir():
            roots.append(cand)
    for child in sorted(repo.iterdir()):
        if child.is_dir() and _is_flat_package_dir(child.name) and (child / "__init__.py").is_file():
            roots.append(child)
    total = 0
    for root in roots:
        for py in root.rglob("*.py"):
            if any(part in _SKIP_WALK_PARTS for part in py.relative_to(repo).parts):
                continue
            blob = py.read_bytes()
            if blob:
                total += blob.count(b"\n") + (0 if blob.endswith(b"\n") else 1)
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
        mode, max_prod_lines = _sprawl_settings(repo, default_ref=default_ref)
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
    if max_prod_lines is not None:
        base_lines = _count_tree_prod_lines(repo, base)
        head_lines = _count_tree_prod_lines(repo, "HEAD")
        if head_lines > max_prod_lines and head_lines > base_lines:
            problems.append(
                f"budget-exceeded prod-lines: {head_lines} lines under production code/scripts, "
                f"over maintainability.max_prod_lines {max_prod_lines} (base {base_lines}); "
                "delete superseded code in the same PR or raise max_prod_lines deliberately"
            )
    if not problems:
        return None
    summary = "; ".join(problems)
    if mode == "warn":
        run.say(f"ship: warning: sprawl gate: {summary}; not refused (lockstep.yaml checks.maintainability: warn)")
        return None
    return f"{summary}; nothing was pushed"
