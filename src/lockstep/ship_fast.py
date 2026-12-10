"""Stdlib-only speed and resilience helpers for ship: doc-only fast lane, merge retry, push dedup, and sweep PYTHONPATH.

Implements: ship/run-fast-checks-on-a-separate-lane-for-doc-only-branches,
    ship/retry-transient-base-branch-modified-merge-races,
    ship/skip-duplicate-pre-push-lockstep-fast-and-pass-pythonpath-to-lane-sweep,
    ship/gate-ship-checks-on-memory-admission-and-cap-pytest-xdist-auto-workers,
    ship/rebase-and-recheck-when-the-default-branch-moves-during-the-check

Requirement text (generated):
    ship/run-fast-checks-on-a-separate-lane-for-doc-only-branches: When `ship` runs with the default
        check command (`make check`), `SHIP_DOC_FAST` is not `0`, and every file changed between the
        default branch merge-base and `HEAD` is a doc-only path — a retired OpenSpec archive path
        (`openspec/changes/archive/...`), an immutable note or source record (`raw/sources/...` or
        `notes/...`), or a `.md`, `.txt`, or `.rst` file outside `tests/`, `template/`, and
        `openspec/` — `ship` SHALL route the check onto the separate lightweight check-slot pool
        (`check-slots-fast`, capacity `$SHIP_FAST_SLOTS`, default `4`, skipping the heavy
        `check-slots` queue and memory admission wait), running `make fast` when the repository
        `Makefile` defines a `fast:` target or keeping `make check` on the fast lane when no `fast:`
        target exists. Explicit `--check` commands, non-doc changes (including `openspec/specs/...`,
        active `openspec/changes/<name>/...`, `tests/...`, `template/...`, and code or config files
        outside `raw/sources/`, `notes/`, and `openspec/changes/archive/`), or `SHIP_DOC_FAST=0`
        SHALL run on the normal check path.
    ship/retry-transient-base-branch-modified-merge-races: When `gh pr merge --match-head-commit
        <head>` fails with output containing `Base branch was modified`, `ship` SHALL retry the
        exact same merge command (still pinned to `<head>`) up to `$SHIP_MERGE_RETRIES` times
        (default `2`) with `$SHIP_MERGE_RETRY_DELAY` seconds between attempts (default `2.0`). Any
        other merge error SHALL fail immediately without retrying.
    ship/skip-duplicate-pre-push-lockstep-fast-and-pass-pythonpath-to-lane-sweep: When `ship` pushes
        a commit whose check just passed, it SHALL set `LEFTHOOK_EXCLUDE` to include
        `lockstep-fast`, `lockstep-full`, `lockstep`, and `lockstep-project` (preserving any
        existing exclusions and never excluding `secrets-push`). When `ship` invokes the
        worktree-cleanup add-on after a merge, it SHALL include the `src/` directory containing
        `lockstep` on `PYTHONPATH` so the add-on's launcher imports `aes_addons` from the same
        source tree as `ship` without `ModuleNotFoundError`.
    ship/gate-ship-checks-on-memory-admission-and-cap-pytest-xdist-auto-workers: Before acquiring a
        check slot for a non-fast repository check inside `ship`, `ship` SHALL wait while Linux
        reports memory pressure (`MemAvailable` below `$SHIP_MIN_MEM_GIB`, default `2.0` GiB, or
        `/proc/pressure/memory` `full avg10` at or above `$SHIP_MAX_MEM_STALL`, default `5.0`
        percent), polling up to `$SHIP_SLOT_WAIT` seconds and refusing without pushing if pressure
        does not clear, so processes sleeping on memory pressure never hold a check slot. Setting
        `SHIP_MIN_MEM_GIB=0` disables the available-memory threshold and `SHIP_MAX_MEM_STALL=0`
        disables the PSI check; missing `/proc` files are treated as clear. When invoking the
        repository check command, `ship` SHALL set `PYTEST_XDIST_AUTO_NUM_WORKERS` to
        `$SHIP_PYTEST_WORKERS` (default `2`) unless `PYTEST_XDIST_AUTO_NUM_WORKERS` is already set
        in the environment.
    ship/rebase-and-recheck-when-the-default-branch-moves-during-the-check: After the repository
        check passes and before pushing or merging, `ship` SHALL probe the remote default branch tip
        SHA (`git ls-remote origin refs/heads/<default>`). When the initial fetch failed and the
        probe cannot reach `origin`, `ship` SHALL preserve the existing offline behavior and
        proceed; when `origin` was reachable initially and the post-check probe fails, `ship` SHALL
        refuse with nothing pushed. When the remote default tip equals the default tip recorded
        before the check or is already an ancestor of `HEAD`, `ship` SHALL log that post-check
        freshness verified the default branch unchanged and proceed directly to merge without extra
        rebasing or re-checking. When the remote default tip moved ahead and is not an ancestor of
        `HEAD`, `ship` SHALL perform at most one (`MAX_POST_CHECK_REBASE = 1`) post-check catch-up
        rebase inside `privacy_gate.keeping_reads`, verify that the moved default tip is now an
        ancestor of the new `HEAD` (refusing with nothing pushed if rebasing conflicted, failed, or
        was skipped because the branch is already on the remote), re-run pre-check and privacy gates
        on the rebased `HEAD`, re-run the repository check on the rebased `HEAD`, and probe the
        remote default tip once more. If the remote default tip moved again after that single retry,
        `ship` SHALL refuse with nothing pushed, naming the moved SHA and instructing the caller to
        re-run `ship`.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from lockstep.ship_planning import DEFAULT_CHECK, merge_base

FAST_CHECK_CMD = "make fast"
FAST_CHECK_SLOTS = 4
DEFAULT_MERGE_RETRIES = 2
DEFAULT_MERGE_RETRY_DELAY = 2.0
DEFAULT_MIN_MEM_GIB = 2.0
DEFAULT_MAX_MEM_STALL = 5.0
DEFAULT_PYTEST_WORKERS = "2"
MAX_POST_CHECK_REBASE = 1
_FAST_TARGET_RE = re.compile(r"^fast\s*:", re.MULTILINE)
_BASE_MODIFIED_MARKER = "Base branch was modified"
_DOC_ONLY_PREFIXES = ("openspec/changes/archive/", "raw/sources/", "notes/")
_DOC_ONLY_SUFFIXES = (".md", ".txt", ".rst")
_EXCLUDED_DOC_PREFIXES = ("tests/", "template/", "openspec/")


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
    """Return True when `rel_path` is a retired archive, raw source/note, or doc text file outside excluded trees."""
    if rel_path.startswith(_DOC_ONLY_PREFIXES):
        return True
    return rel_path.endswith(_DOC_ONLY_SUFFIXES) and not rel_path.startswith(_EXCLUDED_DOC_PREFIXES)


def resolve_doc_fast_check(run: Any, repo: Path, check_cmd: str, committed: bool = False) -> tuple[str, bool]:
    """Return `(effective_check_cmd, use_fast_slot)` routing doc-only branches to the fast lane (and `make fast` when present).

    The fast slot applies to `make check` and, when `committed`, to the repository's own committed check; only
    `make check` is swapped for `make fast`. Any other command never takes the fast lane.
    """
    if (check_cmd != DEFAULT_CHECK and not committed) or os.environ.get("SHIP_DOC_FAST", "1") == "0":
        return check_cmd, False
    changed = _changed_files_from_base(repo)
    if not changed or not all(_is_doc_only_path(path) for path in changed):
        return check_cmd, False
    if check_cmd == DEFAULT_CHECK and _has_fast_target(repo):
        run.say(f"ship: doc-only change ({len(changed)} files); using `{FAST_CHECK_CMD}` on fast lane")
        return FAST_CHECK_CMD, True
    run.say(f"ship: doc-only change ({len(changed)} files); using `{check_cmd}` on fast lane")
    return check_cmd, True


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
    """Return env additions for `ship`'s `git push` excluding duplicate Lockstep pre-push jobs while keeping `secrets-push`."""
    existing = [item.strip() for item in os.environ.get("LEFTHOOK_EXCLUDE", "").split(",") if item.strip()]
    for job in ("lockstep-fast", "lockstep-full", "lockstep", "lockstep-project"):
        if job not in existing:
            existing.append(job)
    return {"LEFTHOOK_EXCLUDE": ",".join(existing)}


def sweep_env(ship_file: Path) -> dict[str, str]:
    """Return env additions placing the `lockstep` `src/` parent on `PYTHONPATH` for `lane_sweep.py`."""
    src_dir = str(ship_file.resolve().parents[1])
    existing = os.environ.get("PYTHONPATH", "")
    parts = [p for p in existing.split(os.pathsep) if p] if existing else []
    if src_dir not in parts:
        parts.insert(0, src_dir)
    return {"PYTHONPATH": os.pathsep.join(parts)}


def memory_pressure(
    meminfo: Path = Path("/proc/meminfo"),
    psi: Path = Path("/proc/pressure/memory"),
) -> str | None:
    """Return a human-readable pressure reason when host RAM or PSI stall exceeds thresholds, else None."""
    min_gib = float(os.environ.get("SHIP_MIN_MEM_GIB", str(DEFAULT_MIN_MEM_GIB)))
    if min_gib > 0 and meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                avail_gib = int(line.split()[1]) / (1024.0 * 1024.0)
                if avail_gib < min_gib:
                    return f"available memory is {avail_gib:.2f} GiB (need {min_gib:.2f} GiB)"
                break
    max_stall = float(os.environ.get("SHIP_MAX_MEM_STALL", str(DEFAULT_MAX_MEM_STALL)))
    if max_stall > 0 and psi.is_file():
        for line in psi.read_text(encoding="utf-8").splitlines():
            if line.startswith("full avg10="):
                stall = float(line.split()[1].removeprefix("avg10="))
                if stall >= max_stall:
                    return f"memory stalls averaged {stall:.2f}% over 10 s (limit {max_stall:.1f}%)"
                break
    return None


def wait_for_memory(
    run: Any,
    wait: float,
    poll: float,
    *,
    pressure_fn: Callable[[], str | None] = memory_pressure,
) -> str | None:
    """Wait until memory pressure clears (return None) or return the last pressure reason on timeout."""
    started, announced = time.monotonic(), False
    while True:
        reason = pressure_fn()
        if reason is None:
            if announced:
                run.say(f"ship: memory pressure cleared after {time.monotonic() - started:.0f} s")
            return None
        waited = time.monotonic() - started
        if waited >= wait:
            return reason
        if not announced:
            run.say(f"ship: deferring check under memory pressure ({reason}); waiting up to {wait:.0f} s")
            announced = True
        time.sleep(min(poll, max(0.0, wait - waited)))


def check_env() -> dict[str, str]:
    """Return env additions capping pytest-xdist auto workers unless explicitly overridden."""
    existing = os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", "").strip()
    if existing:
        return {"PYTEST_XDIST_AUTO_NUM_WORKERS": existing}
    workers = os.environ.get("SHIP_PYTEST_WORKERS", DEFAULT_PYTEST_WORKERS).strip() or DEFAULT_PYTEST_WORKERS
    return {"PYTEST_XDIST_AUTO_NUM_WORKERS": workers}


def default_branch_ref(repo: Path) -> tuple[str, str]:
    """Return `(tracking_ref, remote_head_ref)` for `origin`'s default branch (e.g. `('origin/main', 'refs/heads/main')`)."""
    head_ref = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True,
    )
    default = head_ref.stdout.strip() if head_ref.returncode == 0 and head_ref.stdout.strip() else "origin/main"
    branch = default.removeprefix("origin/")
    return default, f"refs/heads/{branch}"


def remote_ref_sha(repo: Path, remote_ref: str) -> str | None:
    """Return the 40-char SHA of `remote_ref` on `origin`, `''` if absent on a reachable remote, or `None` on error."""
    done = subprocess.run(
        ["git", "-C", str(repo), "ls-remote", "origin", remote_ref],
        capture_output=True, text=True,
    )
    if done.returncode != 0:
        return None
    for line in done.stdout.splitlines():
        parts = line.split("\t", 1)
        if len(parts) == 2 and parts[1].strip() == remote_ref:
            return parts[0].strip()
    return ""


def is_ancestor(repo: Path, ancestor: str, descendant: str = "HEAD") -> bool:
    """Return True when `ancestor` is an ancestor of `descendant` in `repo`."""
    return subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", ancestor, descendant],
        capture_output=True, text=True,
    ).returncode == 0


def post_check_default_status(
    repo: Path, head: str, checked_tip: str | None, fetch_ok: bool
) -> tuple[str, str, str]:
    """Probe `origin`'s default branch after a check: return `(status, default_ref, detail)`."""
    default, remote_ref = default_branch_ref(repo)
    remote_sha = remote_ref_sha(repo, remote_ref)
    if remote_sha is None:
        if not fetch_ok:
            return "offline", default, "origin is unreachable (initial fetch also failed)"
        return "error", default, f"could not verify whether {default} moved after the check (`git ls-remote` failed)"
    if not remote_sha:
        if checked_tip is None:
            return "fresh", default, ""
        return "error", default, f"{default} ({remote_ref}) is no longer present on origin after the check"
    if remote_sha == checked_tip or is_ancestor(repo, remote_sha, head):
        return "fresh", default, remote_sha
    return "moved", default, remote_sha


def _apply_post_check_rebase(
    run: Any,
    repo: Path,
    branch: str,
    default: str,
    moved_sha: str,
    *,
    catch_up_fn: Callable[[], str | None],
    recheck_gates: Callable[[str], str | None],
    head_fn: Callable[[], str],
) -> tuple[str, str | None]:
    """Rebase onto the moved default branch, verify ancestry, and re-run pre-check gates."""
    prev_tip = run.default_tip
    run.say(f"ship: {default} moved during check ({(prev_tip or '?')[:8]} -> {moved_sha[:8]}); rebasing and re-checking")
    if behind := catch_up_fn():
        return "", f"{behind}; nothing was pushed"
    head = head_fn()
    not_caught_up = (
        not run.fetch_ok
        or not run.default_tip
        or not is_ancestor(repo, run.default_tip, head)
        or (run.default_tip == prev_tip and not is_ancestor(repo, moved_sha, head))
    )
    if not_caught_up:
        return head, (
            f"{default} moved to {moved_sha[:12]} during the check, and {branch} could not be rebased "
            f"(already on the remote or fetch failed); update {branch} and re-run ship; nothing was pushed"
        )
    return head, recheck_gates(head)


def verify_post_check_freshness(
    run: Any,
    repo: Path,
    branch: str,
    head: str,
    *,
    run_check: Callable[[str, bool], str | None],
    catch_up_fn: Callable[[], str | None],
    recheck_gates: Callable[[str], str | None],
    head_fn: Callable[[], str],
) -> tuple[str, str | None]:
    """Run the tree check and retry at most once if `origin`'s default branch advances during the check."""
    for attempt in range(MAX_POST_CHECK_REBASE + 1):
        if check_err := run_check(head, attempt > 0):
            return head, check_err
        status, default, detail = post_check_default_status(repo, head, run.default_tip, run.fetch_ok)
        if status == "fresh":
            suffix = f" at {detail[:12]}" if detail else ""
            run.write(f"ship: post-check freshness: {default} unchanged{suffix}")
            return head, None
        if status == "offline":
            run.say(f"ship: post-check freshness skipped: {detail}")
            return head, None
        if status == "error":
            return head, f"{detail}; nothing was pushed"
        if attempt >= MAX_POST_CHECK_REBASE:
            return head, (
                f"{default} moved again during the re-check (now {detail[:12]}); "
                f"refusing stale merge after {MAX_POST_CHECK_REBASE} post-check rebase — re-run ship; nothing was pushed"
            )
        head, err = _apply_post_check_rebase(
            run, repo, branch, default, detail,
            catch_up_fn=catch_up_fn, recheck_gates=recheck_gates, head_fn=head_fn,
        )
        if err:
            return head, err
    return head, None
