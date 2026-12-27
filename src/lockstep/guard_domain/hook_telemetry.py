"""Unified hook lifecycle telemetry writer and cross-repo `lockstep telemetry` summary.

Status: Active; logs hook decisions, `would_block` daily counts, and `lockstep check` pass/block/warn firings (with compact failure details) outside the repo (excluding check_run duration from hook latency).

Implements: hook-telemetry/hook-lifecycle-telemetry-records-client-latency-refresh-session-start-and-aggregates-cross-repo-summaries
"""

from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
import os
from pathlib import Path
import sys
from typing import Any

from lockstep.plumbing.hook_io import (
    LOG_DIR_ENV,
    _default_state_dir,
    append_event,
    log_dir,
    log_refresh,
    main_checkout,
)

_DECISIONS = ("pass", "allow", "would_block", "deny")
LOG_DIR = ".lockstep"  # the guard's old in-checkout log folder (Q23); `--would-block` still counts what is there
OLD_LOG_DIR = ".pcw"  # where it logged before that; still counted


def would_block_counts(root: Path, days: int = 14) -> dict[str, int]:
    """Per day (ISO date), how many hook decisions in the last `days` days were would_block; days with none are left out."""
    since = dt.date.today() - dt.timedelta(days=days - 1)
    counts: dict[str, int] = {}
    repository = str(main_checkout(root))
    folders = dict.fromkeys(f.resolve() for f in (log_dir(root), root / LOG_DIR, root / OLD_LOG_DIR))
    for path in sorted(p for folder in folders for p in folder.glob("hook-*.jsonl")):
        day = path.stem.removeprefix("hook-")
        try:
            if dt.date.fromisoformat(day) < since:
                continue
        except ValueError:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
                if rec.get("decision") == "would_block" and rec.get("repository", repository) == repository:
                    counts[day] = counts.get(day, 0) + 1
            except (ValueError, AttributeError):
                continue
    return counts


def print_would_block_counts(argv: list[str], root: Path) -> int:
    """Print per-day `would_block` totals for `lockstep-hook --would-block [--days N]`."""
    parser = argparse.ArgumentParser(prog="lockstep-hook --would-block",
                                     description="Per-day count of edits the hook would have refused (warn mode).")
    parser.add_argument("--would-block", action="store_true")
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args(argv)
    counts = would_block_counts(root, args.days)
    today = dt.date.today()
    for back in range(args.days - 1, -1, -1):
        day = (today - dt.timedelta(days=back)).isoformat()
        print(f"{day} {counts.get(day, 0)}")
    print(f"total {sum(counts.values())} would_block in {args.days} days ({log_dir(root)})")
    return 0


def _default_ship_log_dir() -> Path:
    if env := os.environ.get("SHIP_LOG_DIR", "").strip():
        return Path(env).expanduser()
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / ".ship-logs"
    state = os.environ.get("XDG_STATE_HOME", "").strip() or str(Path.home() / ".local" / "state")
    return Path(state).expanduser() / "ship" / "logs"


def log_session_start(
    root: Path,
    client: str,
    context: str,
    elapsed_ms: int,
    *,
    error: str | None = None,
) -> None:
    """Append one `session_start` telemetry event when `root` is a repository."""
    if not ((root / "lockstep.yaml").is_file() or (root / ".git").exists()):
        return
    outcome = "error" if error else ("emitted" if context else "empty")
    record: dict[str, Any] = {
        "event": "session_start",
        "client": client,
        "outcome": outcome,
        "context_bytes": len(context.encode("utf-8")),
        "elapsed_ms": max(0, elapsed_ms),
    }
    if error:
        record["error"] = error
    append_event(root, record, stderr_prefix="lockstep session-start")


def _iter_recent_rows(folder: Path, prefix: str, since: dt.date) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not folder.is_dir():
        return rows
    for path in sorted(folder.glob(f"{prefix}*.jsonl")):
        day_raw = path.stem.removeprefix(prefix)
        try:
            if dt.date.fromisoformat(day_raw) < since:
                continue
        except ValueError:
            continue
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _latency_summary(samples: list[int]) -> dict[str, int] | None:
    if not samples:
        return None
    ordered = sorted(samples)
    mid = ordered[len(ordered) // 2]
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    return {"count": len(ordered), "median_ms": mid, "p95_ms": p95}


def _summarize_repo(
    rows: list[dict[str, Any]],
    clients: Counter[str],
    all_ms: list[int],
    all_checks: dict[str, Counter[str]],
    all_details: dict[str, list[str]],
) -> dict[str, Any]:
    pre: Counter[str] = Counter()
    refresh: Counter[str] = Counter()
    checks: dict[str, Counter[str]] = {}
    rewrote_files = 0
    ss_count = 0
    check_runs = 0
    ss_bytes: list[int] = []
    repo_ms: list[int] = []

    for row in rows:
        event = str(row.get("event") or "pre_tool")
        client = str(row.get("client") or "unknown")
        clients[client] += 1
        ms = row.get("elapsed_ms")
        if event != "check_run" and isinstance(ms, int) and ms >= 0:
            repo_ms.append(ms)
            all_ms.append(ms)
        if event == "post_refresh":
            refresh[str(row.get("outcome") or "noop")] += 1
            count = row.get("rewrote_count")
            if isinstance(count, int) and count > 0:
                rewrote_files += count
        elif event == "session_start":
            ss_count += 1
            size = row.get("context_bytes")
            if isinstance(size, int) and size >= 0:
                ss_bytes.append(size)
        elif event == "check_run":
            check_runs += 1
            cname = str(row.get("check") or "unknown")
            outcome = str(row.get("outcome") or "error")
            checks.setdefault(cname, Counter())[outcome] += 1
            all_checks.setdefault(cname, Counter())[outcome] += 1
            if isinstance(det := row.get("detail"), str) and det and outcome != "pass" and det not in (b := all_details.setdefault(cname, [])):
                b.append(det)
        else:
            pre[str(row.get("decision") or "other")] += 1

    return {
        "events": len(rows),
        "pre_tool": {k: pre[k] for k in _DECISIONS if pre[k]} | {k: v for k, v in pre.items() if k not in _DECISIONS},
        "post_refresh": {"rewrote": refresh["rewrote"], "noop": refresh["noop"], "error": refresh["error"], "rewrote_files": rewrote_files},
        "session_start": {"count": ss_count, "avg_bytes": round(sum(ss_bytes) / len(ss_bytes)) if ss_bytes else 0},
        "check_runs": check_runs,
        "checks": {c: dict(sorted(cnt.items())) for c, cnt in sorted(checks.items())},
        "latency": _latency_summary(repo_ms),
    }


def _summarize_gates(ship_log_dir: Path, since: dt.date) -> tuple[int, dict[str, dict[str, int]]]:
    rows = _iter_recent_rows(ship_log_dir / "planning-verdicts", "", since)
    gates: dict[str, Counter[str]] = {}
    for row in rows:
        gate = str(row.get("gate") or "unknown")
        outcome = str(row.get("outcome") or "unknown")
        gates.setdefault(gate, Counter())[outcome] += 1
    return len(rows), {g: dict(sorted(counts.items())) for g, counts in sorted(gates.items())}


def summarize(state_dir: Path, ship_log_dir: Path | None = None, days: int = 7) -> dict[str, Any]:
    """Aggregate hook telemetry under `state_dir` and ship gate verdicts under `ship_log_dir` for the last `days` days."""
    since = dt.date.today() - dt.timedelta(days=max(days, 1) - 1)
    clients: Counter[str] = Counter()
    all_ms: list[int] = []
    all_checks: dict[str, Counter[str]] = {}
    all_details: dict[str, list[str]] = {}
    repos: dict[str, dict[str, Any]] = {}
    hook_events = 0

    if state_dir.is_dir():
        for repo_dir in sorted(p for p in state_dir.iterdir() if p.is_dir()):
            rows = _iter_recent_rows(repo_dir, "hook-", since)
            if not rows:
                continue
            hook_events += len(rows)
            repos[repo_dir.name] = _summarize_repo(rows, clients, all_ms, all_checks, all_details)

    gate_verdicts, gates = _summarize_gates(ship_log_dir or _default_ship_log_dir(), since)
    return {
        "days": days,
        "since": since.isoformat(),
        "state_dir": str(state_dir),
        "hook_events": hook_events,
        "gate_verdicts": gate_verdicts,
        "clients": dict(sorted(clients.items())),
        "latency": _latency_summary(all_ms),
        "checks": {c: dict(sorted(cnt.items())) for c, cnt in sorted(all_checks.items())},
        "check_details": {c: vals[-3:] for c, vals in sorted(all_details.items()) if vals},
        "repos": repos,
        "gates": gates,
    }


def _print_plain(summary: dict[str, Any]) -> None:
    print(f"Lockstep telemetry (last {summary['days']}d since {summary['since']}; {summary['state_dir']})")
    if summary["clients"]:
        parts = ", ".join(f"{k}={v}" for k, v in summary["clients"].items())
        print(f"clients: {parts}")
    if lat := summary["latency"]:
        print(f"latency: median={lat['median_ms']}ms p95={lat['p95_ms']}ms (n={lat['count']})")
    for name, info in summary["repos"].items():
        pre = info["pre_tool"]
        pre_txt = f"pass={pre.get('pass', 0)} allow={pre.get('allow', 0)} warn={pre.get('would_block', 0)} deny={pre.get('deny', 0)}"
        ref = info["post_refresh"]
        ss = info["session_start"]
        lat_txt = f" p95={info['latency']['p95_ms']}ms" if info["latency"] else ""
        print(f"  {name}: pre({pre_txt}) refresh(rewrote={ref['rewrote']}/{ref['rewrote_files']}f noop={ref['noop']} err={ref['error']}) start(n={ss['count']} avg={ss['avg_bytes']}B){lat_txt}")
    if summary.get("checks"):
        print("check firings:")
        details = summary.get("check_details") or {}
        for cname, counts in summary["checks"].items():
            parts = ", ".join(f"{k}={v}" for k, v in counts.items())
            sample = f"  (recent: {details[cname][-1]})" if details.get(cname) else ""
            print(f"  {cname}: {parts}{sample}")
    if summary["gates"]:
        print("ship planning verdicts:")
        for gate, counts in summary["gates"].items():
            parts = ", ".join(f"{k}={v}" for k, v in counts.items())
            print(f"  {gate}: {parts}")
    print(f"RESULT telemetry repos={len(summary['repos'])} hook_events={summary['hook_events']} gate_verdicts={summary['gate_verdicts']} exit=0")


def telemetry_cli(argv: list[str]) -> int:
    """Run `lockstep telemetry [--days 7] [--state-dir DIR] [--ship-log-dir DIR] [--json]`."""
    parser = argparse.ArgumentParser(prog="lockstep telemetry", description="Summarize Lockstep hook and ship gate telemetry.")
    parser.add_argument("--days", type=int, default=7, help="number of days to include (default 7)")
    parser.add_argument("--state-dir", type=Path, default=None, help="override lockstep state directory")
    parser.add_argument("--ship-log-dir", type=Path, default=None, help="override ship log directory")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit JSON summary")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    summary = summarize(args.state_dir or _default_state_dir(), args.ship_log_dir, days=args.days)
    if args.as_json:
        print(json.dumps(summary, indent=2))
    else:
        _print_plain(summary)
    return 0
