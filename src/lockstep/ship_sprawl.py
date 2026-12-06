"""Stdlib-only anti-sprawl merge gates for ship: max_prod_lines budget and no-eval-in-src.

Implements: ship/enforce-max-prod-lines-repository-budget-before-running-the-check,
    ship/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from lockstep.checks.changed import compare_with
from lockstep.checks.config import ConfigError

_BANNED_SRC_STEM = re.compile(r"(?:^|_)(evaluation|benchmark|experiment)(?:_|$)")
_VALID_MODES = ("block", "warn", "off")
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


def _parse_flow_mapping_scalar(flow_body: str, key: str) -> str | None:
    """Extract direct ``key: value`` from a single-line YAML flow mapping ``{...}``."""
    m = re.search(rf"(?:^|[,{{])\s*{re.escape(key)}\s*:\s*([^,}}#]+)", flow_body)
    return m.group(1).strip().strip("'\"") if m else None


def _section_header_state(line: str, section_re: re.Pattern[str], key: str) -> tuple[bool, str | None]:
    """Return ``(entered_block_section, inline_flow_value)`` for a column-0 YAML line."""
    m = section_re.match(line)
    if not m:
        return False, None
    rest = m.group(1).split("#", 1)[0].strip()
    if rest.startswith("{") and rest.endswith("}"):
        return False, _parse_flow_mapping_scalar(rest[1:-1], key)
    return not rest, None


def _parse_yaml_scalar_setting(text: str, section: str, key: str) -> str | None:
    """Read one direct child `section: { key: value }` scalar without PyYAML (ignores deeper nested mappings)."""
    in_section = False
    child_indent: int | None = None
    section_re = re.compile(rf"^{re.escape(section)}\s*:(.*)$")
    key_re = re.compile(rf"^{re.escape(key)}\s*:\s*([^#\n]+?)\s*(?:#.*)?$")
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        if indent == 0:
            in_section, flow_val = _section_header_state(line, section_re, key)
            if flow_val is not None:
                return flow_val
            child_indent = None
            continue
        if not in_section:
            continue
        child_indent = indent if child_indent is None else child_indent
        if indent == child_indent:
            km = key_re.match(stripped)
            if km:
                return km.group(1).strip().strip("'\"")
    return None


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
    mode_source = default_text if default_text is not None else (head_text or "")
    raw_mode = _parse_yaml_scalar_setting(mode_source, "checks", "maintainability") if mode_source else None
    mode = raw_mode if raw_mode is not None else "block"
    if mode not in _VALID_MODES:
        raise ConfigError(f"lockstep.yaml: checks.maintainability must be one of {_VALID_MODES}, got {mode!r}")
    budget_source = head_text if head_text is not None else (default_text or "")
    raw_budget = _parse_yaml_scalar_setting(budget_source, "maintainability", "max_prod_lines") if budget_source else None
    if raw_budget is None or raw_budget.lower() in ("null", "none", "~"):
        return mode, None
    try:
        budget = int(raw_budget)
    except ValueError as exc:
        raise ConfigError("lockstep.yaml: maintainability.max_prod_lines must be a positive integer") from exc
    if budget < 1:
        raise ConfigError("lockstep.yaml: maintainability.max_prod_lines must be a positive integer")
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
            if any(part in _SKIP_WALK_PARTS for part in py.parts):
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
