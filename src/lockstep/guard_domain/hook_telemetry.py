"""Unified hook lifecycle telemetry writer and cross-repo `lockstep telemetry` summary.

Status: Active; records per-event hook latency and decisions outside the checkout and summarizes cross-repo dogfood metrics via `lockstep telemetry`.

Implements: hook-telemetry/hook-lifecycle-telemetry-records-client-latency-refresh-session-start-and-aggregates-cross-repo-summaries

Requirement text (generated):
    hook-telemetry/hook-lifecycle-telemetry-records-client-latency-refresh-session-start-and-aggregates-cross-repo-summaries:
        `lockstep-hook`, `lockstep refresh --client`, and `lockstep session-start --client` SHALL
        append one JSON line per invocation to the repository's daily `hook-<YYYY-MM-DD>.jsonl` log
        (`$LOCKSTEP_LOG_DIR`, else `${XDG_STATE_HOME:-~/.local/state}/lockstep/<repo>/`) through
        shared helper `src/lockstep/telemetry.py`, recording `event` (`pre_tool`, `post_refresh`, or
        `session_start`), `client`, and non-negative integer `elapsed_ms` alongside `pre_tool`
        decision fields, `post_refresh` `outcome` (`rewrote`, `noop`, `error`) plus
        `rewrote`/`rewrote_count`, and `session_start` `outcome` (`emitted`, `empty`, `error`) plus
        `context_bytes`. Write failures SHALL never fail or block a hook. `lockstep telemetry
        [--days 7] [--state-dir DIR] [--ship-log-dir DIR] [--json]` (dispatched lazily by
        `lockstep.cli:cli` without importing legacy `agentic_engineering_system`) SHALL aggregate
        hook events across repositories (treating older rows lacking `event` or `client` as
        `pre_tool` and `unknown`) alongside existing `ship` `planning-verdicts/<YYYY-MM-DD>.jsonl`
        records, printing a summary table (or JSON) ending with `RESULT telemetry repos=<n>
        hook_events=<m> gate_verdicts=<k> exit=0`.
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

LOG_DIR_ENV = "LOCKSTEP_LOG_DIR"
_DECISIONS = ("pass", "allow", "would_block", "deny")


def main_checkout(root: Path) -> Path:
    """Return the repository's primary checkout path, shared across all linked worktrees."""
    dot_git = root / ".git"
    if dot_git.is_file():
        line = dot_git.read_text(encoding="utf-8", errors="replace").strip()
        if line.startswith("gitdir:"):
            gitdir = Path(line.removeprefix("gitdir:").strip())
            if not gitdir.is_absolute():
                gitdir = (root / gitdir).resolve()
            common = gitdir.parent.parent
            if gitdir.parent.name == "worktrees":
                if common.name == ".git":
                    return common.parent
                if common.name.endswith(".git"):
                    return common.parent / common.name.removesuffix(".git")
    return root.resolve()


def _default_state_dir() -> Path:
    state = os.environ.get("XDG_STATE_HOME", "").strip() or str(Path.home() / ".local" / "state")
    return Path(state).expanduser() / "lockstep"


def _default_ship_log_dir() -> Path:
    if env := os.environ.get("SHIP_LOG_DIR", "").strip():
        return Path(env).expanduser()
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / ".ship-logs"
    state = os.environ.get("XDG_STATE_HOME", "").strip() or str(Path.home() / ".local" / "state")
    return Path(state).expanduser() / "ship" / "logs"


def log_dir(root: Path) -> Path:
    """Return the hook log directory for `root` (`$LOCKSTEP_LOG_DIR`, else `$XDG_STATE_HOME/lockstep/<repo>`)."""
    override = os.environ.get(LOG_DIR_ENV, "").strip()
    if override:
        folder = Path(override).expanduser()
        return folder if folder.is_absolute() else root / folder
    return _default_state_dir() / main_checkout(root).name


def append_event(root: Path, record: dict[str, Any], *, stderr_prefix: str = "lockstep-hook") -> None:
    """Append one JSONL telemetry event for `root`; I/O errors warn on stderr and never fail the hook."""
    payload = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "project": str(root),
        "repository": str(main_checkout(root)),
        **record,
    }
    try:
        folder = log_dir(root)
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f"hook-{dt.date.today().isoformat()}.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")
    except (OSError, RuntimeError) as exc:
        print(f"{stderr_prefix}: could not write the guard log ({exc}); set {LOG_DIR_ENV} to a writable folder",
              file=sys.stderr)


def log_refresh(
    root: Path | None,
    client: str | None,
    tool: str | None,
    changed: list[str] | None,
    elapsed_ms: int,
    *,
    error: str | None = None,
) -> None:
    """Append one `post_refresh` telemetry event when invoked via a client hook inside a repository."""
    if not client or root is None:
        return
    rewrote = list(changed or [])
    outcome = "error" if error else ("rewrote" if rewrote else "noop")
    record: dict[str, Any] = {
        "event": "post_refresh",
        "client": client,
        "tool": tool,
        "outcome": outcome,
        "rewrote": rewrote,
        "rewrote_count": len(rewrote),
        "elapsed_ms": max(0, elapsed_ms),
    }
    if error:
        record["error"] = error
    append_event(root, record, stderr_prefix="lockstep refresh")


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


def _summarize_repo(rows: list[dict[str, Any]], clients: Counter[str], all_ms: list[int]) -> dict[str, Any]:
    pre: Counter[str] = Counter()
    refresh: Counter[str] = Counter()
    rewrote_files = 0
    ss_count = 0
    ss_bytes: list[int] = []
    repo_ms: list[int] = []

    for row in rows:
        event = str(row.get("event") or "pre_tool")
        client = str(row.get("client") or "unknown")
        clients[client] += 1
        ms = row.get("elapsed_ms")
        if isinstance(ms, int) and ms >= 0:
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
        else:
            pre[str(row.get("decision") or "other")] += 1

    return {
        "events": len(rows),
        "pre_tool": {k: pre[k] for k in _DECISIONS if pre[k]} | {k: v for k, v in pre.items() if k not in _DECISIONS},
        "post_refresh": {"rewrote": refresh["rewrote"], "noop": refresh["noop"], "error": refresh["error"], "rewrote_files": rewrote_files},
        "session_start": {"count": ss_count, "avg_bytes": round(sum(ss_bytes) / len(ss_bytes)) if ss_bytes else 0},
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
    repos: dict[str, dict[str, Any]] = {}
    hook_events = 0

    if state_dir.is_dir():
        for repo_dir in sorted(p for p in state_dir.iterdir() if p.is_dir()):
            rows = _iter_recent_rows(repo_dir, "hook-", since)
            if not rows:
                continue
            hook_events += len(rows)
            repos[repo_dir.name] = _summarize_repo(rows, clients, all_ms)

    gate_verdicts, gates = _summarize_gates(ship_log_dir or _default_ship_log_dir(), since)
    return {
        "days": days,
        "since": since.isoformat(),
        "state_dir": str(state_dir),
        "hook_events": hook_events,
        "gate_verdicts": gate_verdicts,
        "clients": dict(sorted(clients.items())),
        "latency": _latency_summary(all_ms),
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
