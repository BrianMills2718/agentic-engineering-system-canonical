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


def _logs(state: Path, ship: Path, since: dt.date) -> Iterator[tuple[str, Path, bool]]:
    for pattern, folder, is_ship in [("*/hook-*.jsonl", state, False), ("*.jsonl", ship / "planning-verdicts", True)]:
        for path in sorted(folder.glob(pattern)):
            try:
                day = dt.date.fromisoformat(path.stem.removeprefix("hook-"))
            except ValueError:
                continue
            if since <= day <= dt.date.today():
                yield day.isoformat(), path, is_ship


def _source(row: Row, ship: bool) -> tuple[str, str]:
    if ship:
        return f"ship:{str(row.get('gate') or 'ship').replace(' ', '_')}", str(row.get("outcome"))
    event = row.get("event", "pre_tool")
    if event == "check_run":
        return f"check:{row.get('check') or 'unknown'}", str(row.get("outcome"))
    if event == "pre_tool":
        return f"guard:{row.get('why') or 'guard'}", str(row.get("decision"))
    return f"hook:{event}", str(row.get("outcome"))


def _findings(row: Row, outcome: str) -> list[Row]:
    if outcome == "error":
        return [{"target": "error", "code": "error", "detail": row.get("error") or row.get("detail")}]
    if "findings" in row:
        items = row["findings"]
        if not isinstance(items, list) or any(not isinstance(f, dict) or not f.get("target") or not f.get("code") for f in items):
            raise ValueError("malformed findings")
        if items:
            return items
    if outcome in ("deny", "would_block"):
        files = row.get("files") or [row.get("file") or ""]
        if not isinstance(files, list):
            raise ValueError("malformed file list")
        return [{"target": f"{row.get('tool', 'edit')}:{file}", "code": row.get("why"),
                 "detail": row.get("message")} for file in files]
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
        "category": "infra_error" if outcome == "error" else "governance",
        "sample": detail[:240], "first_day": ctx["day"], "count": 0, "observations": [],
    })
    case["latest_day"] = ctx["day"]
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
    if not rule.startswith("hook:") and rule != "guard:no_rule":
        runs[rule] += 1
    task = row.get("task_id")
    repo = str(row.get("repository") or row.get("repo") or path.parent.name)
    _trial_run(trials, row, repo, rule, outcome)
    fields = ("at", "time", "run_id", "mode", "exit_code", "effective_exit", "elapsed_ms",
              "base", "revision", "head", "trial_id", "trial_until", "trial_active")
    ctx = {"rule": rule, "repo": repo, "day": day, "outcome": outcome,
           "task_id": task.strip() if isinstance(task, str) else "",
           "origin": row.get("run_id") or [src, row.get("at") or row.get("time")],
           "observation": {"source": src, **{k: row[k] for k in fields if k in row}}}
    for item in items:
        _record(cases, ctx, item)


def scan(state_dir: Path, ship_dir: Path, days: int) -> Row:
    since = dt.date.today() - dt.timedelta(days=max(days, 1) - 1)
    cases: dict[str, Row] = {}
    trials: dict[tuple, Row] = {}
    runs: Counter[str] = Counter()
    observed: set[str] = set()
    bad = 0
    for day, path, ship in _logs(state_dir, ship_dir, since):
        with path.open(encoding="utf-8", errors="replace") as stream:
            for n, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError("expected an object")
                    _observe(cases, runs, trials, row, path, f"{path}:{n}", day, ship)
                    observed.add(day)
                except ValueError:
                    bad += 1
    return {"since": since.isoformat(), "days": days, "observed_days": len(observed),
            "trials": list(trials.values()), "clusters": cases, "runs_by_rule": dict(runs), "corrupt_lines": bad}


def _supported(case: Row, verdict: Row) -> bool:
    if case["task_id"] and verdict.get("task_id", case["task_id"]) != case["task_id"]:
        return False
    return all(isinstance(verdict.get(k), str) and verdict[k].strip() for k in ("reason", "evidence"))


def _votes(cases: list[Row], labels: dict[str, Row]) -> tuple[Counter[str], int]:
    tasks: dict[str, list[tuple[Row, Row]]] = defaultdict(list)
    totals: Counter[str] = Counter()
    for case in cases:
        verdict = labels.get(case["key"], {})
        task = case["task_id"] or verdict.get("task_id")
        if isinstance(task, str) and task.strip():
            tasks[task.strip()].append((case, verdict))
        else:
            totals["anonymous_cases"] += 1
    observed = set()
    for group in tasks.values():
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
    groups: dict[str, list[Row]] = defaultdict(list)
    for case in scan_result["clusters"].values():
        if case["category"] == "governance":
            groups[case["rule"]].append(case)
    rows = []
    for rule, cases in sorted(groups.items()):
        totals, days = _votes(cases, labels)
        n = totals["reviewed_tasks"]
        rate = totals["false_alarm"] / n if n else None
        raw = sum(c["count"] for c in cases)
        rows.append({
            "rule": rule, "runs": scan_result["runs_by_rule"].get(rule, 0),
            "firings": raw, "groups": len(cases), "retry_count": raw - len(cases),
            "unlabeled": sum(c["key"] not in labels for c in cases),
            "reviewed_tasks": n, "observed_days": days, "anonymous_cases": totals["anonymous_cases"],
            "incomplete_tasks": totals["incomplete_tasks"], "true_catch": totals["true_catch"],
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
