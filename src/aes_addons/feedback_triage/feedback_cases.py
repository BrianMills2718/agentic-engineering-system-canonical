"""Read check, hook and ship observations without transferring reviews across unrelated findings.

Status: Separate attempts, review cases and independent task decisions. Historical log rows remain readable.

Implements: feedback-cases/preserve-individual-findings-and-separate-retries-from-decisions
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
import time
from uuid import uuid4
from collections import Counter, defaultdict
from collections.abc import Iterator
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.hook_io import log_check_run

Row = dict[str, Any]
_WARNING_PREFIX = "Lockstep would block this edit (warn mode): "
_OUTCOMES = {
    "ship": ("pass", "warn", "refuse", "block", "unavailable", "error", "off", "skipped"),
    "check_run": ("pass", "warn", "block", "error", "off", "skipped"),
    "pre_tool": ("pass", "allow", "deny", "would_block", "error"),
    "post_refresh": ("noop", "rewrote", "error"),
    "session_start": ("emitted", "empty", "error"),
}


def _logs(state: Path, ship: Path, since: dt.date) -> Iterator[tuple[str, Path, bool]]:
    for pattern, folder, is_ship in [("*/hook-*.jsonl", state, False), ("*.jsonl", ship / "planning-verdicts", True)]:
        for path in sorted(folder.glob(pattern)):
            try:
                day = dt.date.fromisoformat(path.stem.removeprefix("hook-"))
            except ValueError:
                continue
            if since <= day <= dt.date.today():
                yield day.isoformat(), path, is_ship


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_result(row: Row, outcome: str) -> None:
    expected = {"pass": (0, 0), "warn": (1, 0), "block": (1, 1)}
    if not _text(row.get("check")):
        raise ValueError("missing check")
    if outcome in expected:
        for field, code in zip(("exit_code", "effective_exit"), expected[outcome]):
            if field in row and (type(row[field]) is not int or row[field] != code):
                raise ValueError("check outcome contradicts exit code")


def _source(row: Row, ship: bool) -> tuple[str, str]:
    event = "ship" if ship else row.get("event", "pre_tool")
    outcome = row.get("decision" if event == "pre_tool" else "outcome")
    if not isinstance(event, str) or (event == "ship") != ship or outcome not in _OUTCOMES.get(event, ()):
        raise ValueError("missing or invalid event outcome")
    if ship:
        if not _text(row.get("gate")):
            raise ValueError("missing gate")
        return f"ship:{row['gate'].replace(' ', '_')}", str(outcome)
    if event == "check_run":
        _check_result(row, str(outcome))
        return f"check:{row['check']}", str(outcome)
    if event == "pre_tool":
        return f"guard:{row.get('why') or 'guard'}", str(outcome)
    return f"hook:{event}", str(outcome)


def _valid_finding(item: Any, outcome: str) -> bool:
    if not isinstance(item, dict) or not all(_text(item.get(k)) for k in ("target", "code")):
        return False
    # A passing check may still report explicit per-finding warnings.
    if outcome == "pass":
        return item.get("outcome") == "warn"
    return outcome in ("warn", "block", "deny", "would_block", "refuse") and item.get("outcome", outcome) in (outcome, "warn")


def _findings(row: Row, outcome: str) -> list[Row]:
    if outcome in ("error", "unavailable"):
        return [{"target": "error", "code": "error", "detail": row.get("error") or row.get("detail") or row.get("reason")}]
    if "findings" in row:
        items = row["findings"]
        if not isinstance(items, list) or any(not _valid_finding(f, outcome) for f in items):
            raise ValueError("malformed findings")
        if items:
            return items
    if outcome in ("deny", "would_block"):
        files = row.get("files") or [row.get("file") or ""]
        if not _text(row.get("why")) or not isinstance(files, list) or not all(_text(file) for file in files):
            raise ValueError("malformed file list")
        message = str(row.get("message") or "").removeprefix(_WARNING_PREFIX)
        return [{"target": f"{row.get('tool', 'edit')}:{file}", "code": row.get("why"),
                 "detail": message} for file in files]
    if outcome in ("warn", "block", "refuse"):
        return [{"target": "run", "code": "summary", "detail": row.get("reason") or row.get("detail")}]
    return []


def _record(cases: dict[str, Row], ctx: Row, item: Row) -> None:
    rule, repo, task = ctx["rule"], ctx["repo"], ctx["task_id"]
    target, code = str(item["target"]), str(item.get("code") or rule)
    detail = str(item.get("detail") or code).strip()
    outcome = item.get("outcome") or ctx["outcome"]
    # A verdict describes one specific finding. Neither severity nor retry number defines it.
    identity = [repo, rule, task or ctx["origin"], target, code, detail]
    suffix = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24]
    key = f"{repo}|{rule}|case:{suffix}"
    case = cases.setdefault(key, {
        "key": key, "repo": repo, "rule": rule, "task_id": task, "target": target, "code": code,
        "category": "infra_error" if outcome in ("error", "unavailable") else "governance",
        "sample": detail[:240], "first_day": ctx["day"], "latest_day": ctx["day"], "count": 0, "observations": [],
    })
    case["first_day"] = min(case["first_day"], ctx["day"])
    case["latest_day"] = max(case["latest_day"], ctx["day"])
    case["count"] += 1
    case["observations"].append({**ctx["observation"], "outcome": outcome})


def _trial_run(trials: dict[tuple, Row], row: Row, repo: str, rule: str, outcome: str) -> None:
    """Include successful attempts. Even a trial that never fires needs a decision."""
    name = row.get("trial_id")
    if not isinstance(name, str) or not name.strip():
        return
    end = dt.date.fromisoformat(str(row.get("trial_until")))
    trial = trials.setdefault((repo, rule, name, end), {
        "repo": repo, "rule": rule, "trial_id": name, "until": end.isoformat(),
        "review_due": dt.datetime.now(dt.timezone.utc).date() >= end,
        "active_runs": 0, "blocks": 0, "errors": 0,
    })
    if row.get("trial_active") is True:
        trial["active_runs"] += 1
        trial["blocks"] += int(outcome == "block")
        trial["errors"] += int(outcome == "error")


def _observe(cases: dict[str, Row], runs: Counter[str], trials: dict[tuple, Row],
             row: Row, path: Path, src: str, day: str, ship: bool) -> None:
    rule, outcome = _source(row, ship)
    if outcome in ("off", "skipped"):
        return
    items = _findings(row, outcome)
    task = row.get("task_id")
    repo = str(row.get("repository") or row.get("repo") or path.parent.name)
    _trial_run(trials, row, repo, rule, outcome)
    if not rule.startswith("hook:") and rule != "guard:no_rule":
        runs[rule] += 1
    if not items:
        return
    fields = ("at", "time", "run_id", "mode", "exit_code", "effective_exit", "elapsed_ms",
              "base", "revision", "head", "trial_id", "trial_until", "trial_active")
    ctx = {"rule": rule, "repo": repo, "day": day, "outcome": outcome,
           "task_id": task.strip() if isinstance(task, str) else "",
           "origin": row.get("run_id") or [src, row.get("at") or row.get("time")],
           "observation": {"source": src, **{k: row[k] for k in fields if k in row}}}
    for item in items:
        _record(cases, ctx, item)


def _entries(path: Path) -> Iterator[tuple[str, Row]]:
    with path.open(encoding="utf-8", errors="replace") as stream:
        for n, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                row = None
            # An empty record also fails _source, so malformed lines count exactly once.
            yield f"{path}:{n}", row if isinstance(row, dict) else {}


def scan(state_dir: Path, ship_dir: Path, days: int) -> Row:
    since = dt.date.today() - dt.timedelta(days=max(days, 1) - 1)
    cases: dict[str, Row] = {}
    trials: dict[tuple, Row] = {}
    runs: Counter[str] = Counter()
    observed: set[str] = set()
    bad = 0
    for day, path, ship in _logs(state_dir, ship_dir, since):
        for src, row in _entries(path):
            try:
                _observe(cases, runs, trials, row, path, src, day, ship)
                observed.add(day)
            except ValueError:
                bad += 1
    return {"since": since.isoformat(), "days": days, "observed_days": len(observed),
            "_state_dir": str(state_dir), "_ship_dir": str(ship_dir),
            "trials": list(trials.values()), "clusters": cases, "runs_by_rule": dict(runs), "corrupt_lines": bad}


def _task(case: Row, labels: dict[str, Row]) -> str:
    task = case["task_id"] or labels.get(case["key"], {}).get("task_id")
    return task.strip() if isinstance(task, str) else ""


def _earlier_cases(scan_result: Row) -> Iterator[Row]:
    """Reuse the case decoder so manual task links and retry keys work across window boundaries."""
    state, logs = Path(scan_result["_state_dir"]), Path(scan_result["_ship_dir"])
    for day, path, ship in _logs(state, logs, dt.date.min):
        if day >= scan_result["since"]:
            continue
        for src, row in _entries(path):
            cases: dict[str, Row] = {}
            try:
                _observe(cases, Counter(), {}, row, path, src, day, ship)
            except ValueError:
                continue
            yield from (case for case in cases.values() if case["category"] == "governance")


def _history(scan_result: Row, labels: dict[str, Row]) -> tuple[set[tuple[str, str]], set[str]]:
    """Retain only prior tasks and finding keys relevant to this window, never historical attempts."""
    current = scan_result["clusters"]
    wanted = {(c["rule"], task) for c in current.values()
              if c["category"] == "governance" and (task := _task(c, labels))}
    prior: set[tuple[str, str]] = set()
    repeated: set[str] = set()
    if wanted:
        for case in _earlier_cases(scan_result):
            pair = case["rule"], _task(case, labels)
            if pair in wanted:
                prior.add(pair)
            if case["key"] in current:
                repeated.add(case["key"])
    return prior, repeated


def _supported(case: Row, verdict: Row) -> bool:
    if case["task_id"] and verdict.get("task_id", case["task_id"]) != case["task_id"]:
        return False
    return all(isinstance(verdict.get(k), str) and verdict[k].strip() for k in ("reason", "evidence"))


def _votes(cases: list[Row], labels: dict[str, Row], prior: set[tuple[str, str]]) -> tuple[Counter[str], int]:
    tasks: dict[str, list[tuple[Row, Row]]] = defaultdict(list)
    totals: Counter[str] = Counter()
    for case in cases:
        if task := _task(case, labels):
            tasks[task].append((case, labels.get(case["key"], {})))
        else:
            totals["anonymous_cases"] += 1
    observed = set()
    for task, group in tasks.items():
        if (group[0][0]["rule"], task) in prior:
            totals["prior_tasks"] += 1
            continue
        votes = {v.get("label") for _, v in group}
        if len(votes) != 1 or not all(_supported(c, v) for c, v in group):
            totals["incomplete_tasks"] += 1
            continue
        totals[group[0][1]["label"]] += 1
        totals["reviewed_tasks"] += 1
        observed.add(min(c["first_day"] for c, _ in group))
    return totals, len(observed)


def _status(tasks: int, days: int, catches: int, rate: float | None) -> str:
    if rate is None:
        return "unreviewed"
    if tasks < 10 or days < 7:
        return "low-sample"
    if rate > 0.30 or (tasks >= 20 and catches == 0):
        return "CUT CANDIDATE (review before changing)"
    return "ok"


def summarize(scan_result: Row, labels: dict[str, Row]) -> list[Row]:
    prior, repeated = _history(scan_result, labels)
    groups: dict[str, list[Row]] = defaultdict(list)
    for case in scan_result["clusters"].values():
        if case["category"] == "governance":
            groups[case["rule"]].append(case)
    rows = []
    for rule, cases in sorted(groups.items()):
        totals, days = _votes(cases, labels, prior)
        n = totals["reviewed_tasks"]
        rate = totals["false_alarm"] / n if n else None
        raw = sum(c["count"] for c in cases)
        rows.append({
            "rule": rule, "runs": scan_result["runs_by_rule"].get(rule, 0),
            "firings": raw, "groups": len(cases), "retry_count": raw - sum(c["key"] not in repeated for c in cases),
            "unlabeled": sum(c["key"] not in labels for c in cases),
            "reviewed_tasks": n, "observed_days": days, "anonymous_cases": totals["anonymous_cases"],
            "prior_tasks": totals["prior_tasks"], "incomplete_tasks": totals["incomplete_tasks"], "true_catch": totals["true_catch"],
            "paperwork": totals["paperwork"], "false_alarm": totals["false_alarm"],
            "false_alarm_rate": round(rate, 3) if rate is not None else None,
            "status": _status(n, days, totals["true_catch"], rate),
        })
    return rows


class _Tee:
    def __init__(self, real) -> None: self._real, self.buf = real, io.StringIO()
    def write(self, s: str) -> int: self.buf.write(s); return int(self._real.write(s))
    def flush(self) -> None: self._real.flush()
    def __getattr__(self, name: str): return getattr(self._real, name)


def _detail_from_output(text: str) -> str | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    parts = [p for p in (next((ln for ln in reversed(lines) if ln.startswith("RESULT ")), ""),
                         next((ln for ln in lines if not ln.startswith("RESULT ")), "")) if p]
    return " | ".join(parts)[:200] if parts else None


def _trial(root: Path, name: str, mode: str) -> Row:
    if mode != "warn":
        return {}
    addons = (load_lockstep_yaml(root) or {}).get("addons") or {}
    config = addons.get("feedback-triage", {}) if isinstance(addons, dict) else {}
    trials = config.get("trials", {}) if isinstance(config, dict) else None
    if not isinstance(trials, dict):
        raise ValueError("addons.feedback-triage.trials must map check names to {id, until}")
    if name not in trials:
        return {}
    trial = trials[name]
    if not isinstance(trial, dict) or set(trial) != {"id", "until"}:
        raise ValueError(f"trial for {name} requires only id and until (YYYY-MM-DD)")
    ident, end = trial["id"], str(trial["until"])
    if not isinstance(ident, str) or not ident.strip() or len(ident.splitlines()) != 1:
        raise ValueError("trial id must be a nonempty name")
    expires = dt.date.fromisoformat(end)
    if end != expires.isoformat():
        raise ValueError("trial until must be a UTC date (YYYY-MM-DD)")
    return {"trial_id": ident.strip(), "trial_until": end, "trial_active": dt.datetime.now(dt.timezone.utc).date() < expires}


def _revision(root: Path) -> str | None:
    if not (root / ".git").exists():
        return None  # A plain directory must not inherit a parent checkout's revision.
    try:
        return (git_read(root, "rev-parse", "--verify", "--quiet", "HEAD") or "").strip() or None
    except OSError:
        return None


def run_check(root: Path, args: argparse.Namespace, cfg: Any, runner: Callable[..., int],
              mode: str, parser_error: type[Exception]) -> int:
    """Apply the configured mode once and log the raw and effective results of the same attempt."""
    started, tee = time.monotonic(), _Tee(sys.stdout)
    args.findings = []
    args.note = lambda target, code, detail, **extra: args.findings.append(
        {"target": str(target), "code": str(code), "detail": str(detail), **extra})
    trial: Row = {}
    try:
        trial = _trial(root, args.name, mode)
        args.trial_active = bool(trial.get("trial_active"))
        with contextlib.redirect_stdout(tee):  # type: ignore[arg-type]
            status = runner(root, args, cfg)
        detail = _detail_from_output(tee.buf.getvalue()) if status else None
    except (ValueError, TypeError, OSError, SyntaxError, parser_error) as err:
        print(f"error: {err}", file=sys.stderr)
        status, detail = 2, str(err)
    effective = 0 if status == 1 and mode == "warn" and not trial.get("trial_active") else status
    log_check_run(root, args.name, mode, status, effective, round((time.monotonic() - started) * 1000),
                  detail=detail, run_id=uuid4().hex, findings=args.findings, revision=_revision(root), **trial)
    if status == 1 and effective == 0:
        print(f"warning: {args.name} failed (mode warn in lockstep.yaml); not blocking")
    elif status == 1 and trial.get("trial_active"):
        print(f"blocking trial {trial['trial_id']} for {args.name} expires {trial['trial_until']} UTC")
    return effective
