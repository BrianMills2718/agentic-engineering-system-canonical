"""Stdlib-only speed and resilience helpers for ship: doc-only fast lane, merge retry, push dedup, and sweep PYTHONPATH.

Implements: ship/run-fast-checks-on-a-separate-lane-for-doc-only-branches,
    ship/retry-transient-base-branch-modified-merge-races,
    ship/skip-duplicate-pre-push-lockstep-fast-and-pass-pythonpath-to-lane-sweep
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from lockstep.ship_planning import DEFAULT_CHECK, merge_base

FAST_CHECK_CMD = "make fast"
FAST_CHECK_SLOTS = 4
DEFAULT_MERGE_RETRIES = 2
DEFAULT_MERGE_RETRY_DELAY = 2.0
_FAST_TARGET_RE = re.compile(r"^fast\s*:", re.MULTILINE)
_BASE_MODIFIED_MARKER = "Base branch was modified"
_EXCLUDED_DOC_PREFIXES = ("tests/", "template/")


def _changed_files_from_base(repo: Path) -> list[str] | None:
    """Return changed relative paths from merge-base to HEAD, or None when base is unavailable."""
    base = merge_base(repo)
    if not base:
        return None
    done = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-only", f"{base}..HEAD"],
        capture_output=True, text=True,
    )
    if done.returncode != 0:
        return None
    return [line.strip() for line in done.stdout.splitlines() if line.strip()]


def _has_fast_target(repo: Path) -> bool:
    """Return True when the repository top-level Makefile defines a `fast:` target."""
    makefile = repo / "Makefile"
    if not makefile.is_file():
        return False
    try:
        return bool(_FAST_TARGET_RE.search(makefile.read_text(encoding="utf-8")))
    except OSError:
        return False


def _is_doc_only_path(rel_path: str) -> bool:
    """Return True when `rel_path` is a Markdown file outside `tests/` and `template/`."""
    return rel_path.endswith(".md") and not rel_path.startswith(_EXCLUDED_DOC_PREFIXES)


def resolve_doc_fast_check(run: Any, repo: Path, check_cmd: str) -> tuple[str, bool]:
    """Return `(effective_check_cmd, use_fast_slot)` using `make fast` for doc-only branches when available."""
    if check_cmd != DEFAULT_CHECK or os.environ.get("SHIP_DOC_FAST", "1") == "0":
        return check_cmd, False
    if not _has_fast_target(repo):
        return check_cmd, False
    changed = _changed_files_from_base(repo)
    if not changed or not all(_is_doc_only_path(path) for path in changed):
        return check_cmd, False
    run.say(f"ship: doc-only change ({len(changed)} .md files); using `{FAST_CHECK_CMD}` on fast lane")
    return FAST_CHECK_CMD, True


def merge_pr_with_retry(
    run: Any,
    number: str,
    method: str,
    head: str,
    gh: str = "gh",
) -> subprocess.CompletedProcess[str]:
    """Run `gh pr merge --match-head-commit` with bounded retries on transient `Base branch was modified` races."""
    retries = max(0, int(os.environ.get("SHIP_MERGE_RETRIES", str(DEFAULT_MERGE_RETRIES))))
    delay = max(0.0, float(os.environ.get("SHIP_MERGE_RETRY_DELAY", str(DEFAULT_MERGE_RETRY_DELAY))))
    cmd = [gh, "pr", "merge", number, f"--{method}", "--match-head-commit", head]
    max_attempts = retries + 1
    result = run.step(f"merge #{number} ({method})", cmd)
    for attempt in range(2, max_attempts + 1):
        if result.returncode == 0:
            break
        combined = (result.stdout or "") + (result.stderr or "")
        if _BASE_MODIFIED_MARKER not in combined:
            break
        run.say(f"ship: base branch moved during merge; retrying #{number} (attempt {attempt}/{max_attempts})")
        if delay > 0:
            time.sleep(delay)
        result = run.step(f"merge #{number} ({method}) retry {attempt}/{max_attempts}", cmd)
    return result


def push_env() -> dict[str, str]:
    """Return env additions for `ship`'s `git push` excluding duplicate `lockstep-fast` while keeping `secrets-push`."""
    existing = [item.strip() for item in os.environ.get("LEFTHOOK_EXCLUDE", "").split(",") if item.strip()]
    if "lockstep-fast" not in existing:
        existing.append("lockstep-fast")
    return {"LEFTHOOK_EXCLUDE": ",".join(existing)}


def sweep_env(ship_file: Path) -> dict[str, str]:
    """Return env additions placing the `lockstep` `src/` parent on `PYTHONPATH` for `lane_sweep.py`."""
    src_dir = str(ship_file.resolve().parents[1])
    existing = os.environ.get("PYTHONPATH", "")
    parts = [p for p in existing.split(os.pathsep) if p] if existing else []
    if src_dir not in parts:
        parts.insert(0, src_dir)
    return {"PYTHONPATH": os.pathsep.join(parts)}
