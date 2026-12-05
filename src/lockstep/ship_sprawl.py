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

_BANNED_SRC_STEM = re.compile(r"(_evaluation|_benchmark|_experiment)(_|$)")
_PROD_FOLDERS = ("src", "scripts")
_VALID_MODES = ("block", "warn", "off")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def _default_base_ref(repo: Path) -> str | None:
    """Return the merge-base commit SHA with origin's default branch, or None when unavailable."""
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
            return base
    return None


def _parse_yaml_scalar_setting(text: str, section: str, key: str) -> str | None:
    """Read one top-level `section: { key: value }` scalar without requiring PyYAML (stdlib-only)."""
    in_section = False
    section_re = re.compile(rf"^{re.escape(section)}\s*:\s*(?:#.*)?$")
    key_re = re.compile(rf"^[ \t]+{re.escape(key)}\s*:\s*([^#\n]+?)\s*(?:#.*)?$")
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            in_section = bool(section_re.match(line))
            continue
        if in_section:
            m = key_re.match(line)
            if m:
                return m.group(1).strip().strip("'\"")
    return None


def _sprawl_settings(repo: Path) -> tuple[str, int | None]:
    """Return `(mode, max_prod_lines)` from `lockstep.yaml`, defaulting to `('block', None)`."""
    side = repo / "lockstep.yaml"
    if not side.is_file():
        return "block", None
    text = side.read_text(encoding="utf-8")
    raw_mode = _parse_yaml_scalar_setting(text, "checks", "maintainability")
    mode = raw_mode if raw_mode is not None else "block"
    if mode not in _VALID_MODES:
        raise ConfigError(f"lockstep.yaml: checks.maintainability must be one of {_VALID_MODES}, got {mode!r}")
    raw_budget = _parse_yaml_scalar_setting(text, "maintainability", "max_prod_lines")
    if raw_budget is None or raw_budget.lower() in ("null", "none", "~"):
        return mode, None
    try:
        budget = int(raw_budget)
    except ValueError as exc:
        raise ConfigError("lockstep.yaml: maintainability.max_prod_lines must be a positive integer") from exc
    if budget < 1:
        raise ConfigError("lockstep.yaml: maintainability.max_prod_lines must be a positive integer")
    return mode, budget


def _count_tree_prod_lines(repo: Path, rev: str) -> int:
    """Count total lines of tracked `.py` files under `src/` and `scripts/` at `rev`."""
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", rev, "--", *_PROD_FOLDERS).split("\0")
    py_paths = [p for p in listed if p.endswith(".py")]
    if not py_paths:
        return 0
    total = 0
    for path in py_paths:
        blob = subprocess.run(
            ["git", "-C", str(repo), "show", f"{rev}:{path}"],
            capture_output=True, check=True,
        ).stdout
        if blob:
            total += blob.count(b"\n") + (0 if blob.endswith(b"\n") else 1)
    return total


def _added_banned_src_files(repo: Path, base: str) -> list[str]:
    """Return newly added `.py` paths under `src/` whose stem names an eval/benchmark/experiment."""
    added = _git(repo, "diff", "--diff-filter=A", "--name-only", "-z", base, "HEAD", "--", "src").split("\0")
    return sorted(
        path for path in added
        if path.endswith(".py") and _BANNED_SRC_STEM.search(Path(path).stem)
    )


def sprawl_refusal(run: Any, repo: Path) -> str | None:
    """Run ship's anti-sprawl gates (max_prod_lines budget + no new eval/benchmark files under src/)."""
    try:
        mode, max_prod_lines = _sprawl_settings(repo)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    if mode == "off":
        run.say("ship: sprawl gate: off (lockstep.yaml checks.maintainability: off)")
        return None
    base = _default_base_ref(repo)
    if base is None:
        return None

    problems: list[str] = []
    banned = _added_banned_src_files(repo, base)
    if banned:
        problems.append(
            "new evaluation/benchmark/experiment module(s) added under src/: "
            + ", ".join(banned)
            + " (keep experiments in gitignored scratch/ or a throwaway branch)"
        )
    if max_prod_lines is not None:
        base_lines = _count_tree_prod_lines(repo, base)
        head_lines = _count_tree_prod_lines(repo, "HEAD")
        if head_lines > max_prod_lines and head_lines >= base_lines:
            problems.append(
                f"budget-exceeded prod-lines: {head_lines} lines under src/+scripts/, "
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
