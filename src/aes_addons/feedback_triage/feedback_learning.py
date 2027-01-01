"""Compare delivery costs and review the causes of related incidents across repositories.

Status: Offline outcome, learn and results commands use the local feedback log across repositories. Records never modify enforcement.

Implements: feedback-learning/compare-task-outcomes-and-review-common-causes
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
import secrets
from statistics import mean
from typing import Any

MEASURES = ("correction_minutes", "delivery_minutes", "violations", "avoidable_minutes", "maintenance_minutes")
ACTIONS = ("simplify", "design", "tool", "context", "generalize", "new-rule")
COHORTS = ("baseline", "trial")
STAGES = ("proposed", "provisional", "verified")
CHECKS = ("original", "ordinary", "preserved")
Row = dict[str, Any]


def _record(args: argparse.Namespace, kind: str, fields: Row) -> int:
    from .feedback_triage import EVENTS_SCHEMA, _append_jsonl, _utc_now

    ident = "fb-" + secrets.token_hex(8)
    row = {"schema": EVENTS_SCHEMA, "record_type": kind, "id": ident, "at": _utc_now(), **fields}
    _append_jsonl(args.events_file, row)
    print(f"Recorded {kind.replace('_', ' ')} {ident}.")
    return 0


def _required(args: argparse.Namespace, *names: str) -> Row:
    from .feedback_triage import _require_nonempty

    return {name: _require_nonempty(getattr(args, name), "--" + name) for name in names}


def _valid_number(name: str, value: Any) -> bool:
    if name == "violations":
        return type(value) is int and value >= 0
    return type(value) in (int, float) and value >= 0 and math.isfinite(value)


def _outcome(args: argparse.Namespace) -> int:
    row = _required(args, "comparison", "cohort", "repo", "task", "goal", "strategy", "result", "evidence")
    for name in MEASURES:
        value = getattr(args, name)
        if value is not None and not _valid_number(name, value):
            raise ValueError(f"--{name.replace('_', '-')} must be finite and nonnegative. Omit unknown values.")
        row[name] = value
    return _record(args, "task_outcome", row)


def _incidents(args: argparse.Namespace) -> list[Row]:
    """Preserve what was reviewed even if a rolling telemetry file later expires."""
    from .feedback_triage import _load_events, _load_verdicts, _scan_firings

    if args.days < 1:
        raise ValueError("--days must be positive")
    items, _ = _load_events(args.events_file)
    findings = _scan_firings(args.state_dir, args.ship_log_dir, args.days)["clusters"]
    labels, _ = _load_verdicts(args.verdicts_file or args.state_dir / "verdicts.jsonl")
    linked = []
    for key in dict.fromkeys(ref.strip() for ref in args.incident):
        if key in items:
            item = items[key]
            if not _has_text(item, "summary", "evidence"):
                raise ValueError(f"Feedback {key!r} has no usable summary or evidence.")
            linked.append({"key": key, "repo": item.get("repo"), "target": item.get("target"),
                           "sample": item["summary"], "evidence": item["evidence"],
                           "task_id": item.get("task_id"), "cause": item.get("cause")})
        elif key in findings:
            case = {field: findings[key].get(field) for field in
                    ("key", "repo", "task_id", "rule", "target", "sample", "latest_day")}
            verdict = labels.get(key, {})
            for name in ("task_id", "cause", "label", "reason", "evidence", "fix"):
                if verdict.get(name):
                    case[name] = verdict[name]
            linked.append(case)
        else:
            raise ValueError(f"Unknown incident {key!r}. Use an item ID or a key from feedback review, or extend --days.")
    return linked


def _require_checks(row: Row) -> None:
    if row["stage"] == "verified":
        if row["action"] != ACTIONS[0] and not _has_text(row, "simpler"):
            raise ValueError("Explain why a simpler intervention would fail with --simpler.")
        if not _has_text(row, *CHECKS) or len({row[name].strip() for name in CHECKS}) != len(CHECKS):
            raise ValueError("Give distinct evidence references for --original, --ordinary and --preserved.")


def _learn(args: argparse.Namespace) -> int:
    row = _required(args, "cause", "action", "change", "evidence", "stage")
    row["simpler"] = args.simpler.strip()
    row["comparison"] = args.comparison.strip()
    row.update((name, getattr(args, name).strip()) for name in CHECKS)
    _require_checks(row)
    row["incidents"] = _incidents(args)
    return _record(args, "intervention", row)


def _aggregate(rows: list[Row]) -> Row:
    measures: Row = {"tasks": len(rows)}
    for name in MEASURES:
        known = [row[name] for row in rows if row.get(name) is not None]
        measures[name] = {"known": len(known), "mean": mean(known) if known else None}
    return measures


def _rows(args: argparse.Namespace) -> Row:
    """One observation per comparison and task across repositories. A correction replaces the entire observation."""
    from .feedback_triage import _read_jsonl

    raw, corrupt = _read_jsonl(args.events_file)
    current: dict[tuple[str, str], Row] = {}
    actions = []
    for row in raw:
        if args.comparison and row.get("comparison") != args.comparison:
            continue
        if row.get("record_type") == "task_outcome":
            if not _valid_task(row):
                corrupt += 1
                continue
            current[row["comparison"], row["task"]] = row
        elif row.get("record_type") == "intervention":
            if not _valid_action(row):
                corrupt += 1
                continue
            actions.append(row)

    groups: dict[str, dict[str, list[Row]]] = defaultdict(lambda: {c: [] for c in COHORTS})
    for row in current.values():
        groups[row["comparison"]][row["cohort"]].append(row)
    return {"comparisons": {name: {c: _aggregate(tasks) for c, tasks in entries.items()}
                            for name, entries in groups.items()},
            "outcomes": list(current.values()), "interventions": actions, "corrupt_lines": corrupt,
            "scope": "Observed tasks only. Differences between cohorts do not establish causation."}


def _has_text(row: Row, *fields: str) -> bool:
    return all(isinstance(row.get(f), str) and row[f].strip() for f in fields)


def _valid_task(row: Row) -> bool:
    return (row.get("cohort") in COHORTS and
            _has_text(row, "comparison", "repo", "task", "goal", "strategy", "result", "evidence") and
            all(row.get(k) is None or _valid_number(k, row[k]) for k in MEASURES))


def _valid_action(row: Row) -> bool:
    if row.get("stage") not in STAGES or row.get("action") not in ACTIONS:
        return False
    try:
        _require_checks(row)
    except ValueError:
        return False
    return (_has_text(row, "cause", "change", "evidence")
            and isinstance(row.get("incidents"), list) and bool(row["incidents"])
            and all(isinstance(i, dict) and _has_text(i, "key") for i in row["incidents"]))


def _show(group: Row) -> None:
    for cohort, measures in group.items():
        print(f"  {cohort} ({measures['tasks']} tasks)")
        for name in MEASURES:
            stat = measures[name]
            value = f"{stat['mean']:.2f}" if stat["known"] else "unknown"
            print(f"    {name.replace('_', ' ')}  {value} ({stat['known']} measured)")


def _results(args: argparse.Namespace) -> int:
    data = _rows(args)
    if args.as_json:
        print(json.dumps(data, indent=2))
        return 0
    print(data["scope"])
    if data["corrupt_lines"]:
        print(f"Unreadable records: {data['corrupt_lines']}")
    for name, group in data["comparisons"].items():
        print(f"{name} · means per measured task")
        _show(group)
    for row in data["interventions"]:
        refs = ", ".join(i["key"] for i in row["incidents"])
        print(f"[{row['stage']}] {row['cause']} → {row['action']} · {row['change']} ({row['evidence']})")
        print(f"  Incidents: {refs}")
    if not data["outcomes"] and not data["interventions"]:
        print("No outcomes or interventions recorded for this selection.")
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    """Register these commands alongside the existing feedback review and digest."""
    from .feedback_triage import _add_path_args

    outcome = sub.add_parser("outcome", help="Record a task outcome or a full correction",
                             description="Reuse comparison and task to replace the whole measurement, even across repositories. Omit unknowns.")
    for name in ("comparison", "repo", "task", "goal", "strategy", "result", "evidence"):
        outcome.add_argument("--" + name, required=True)
    outcome.add_argument("--cohort", choices=COHORTS, required=True)
    for name in MEASURES:
        outcome.add_argument("--" + name.replace("_", "-"), type=int if name == "violations" else float)
    outcome.set_defaults(func=_outcome)

    learn = sub.add_parser("learn", help="Link incidents to a shared cause and intervention",
                           description="Prefer removing a constraint before design, tools, context, broader rules or new rules.")
    learn.add_argument("--incident", action="append", required=True, help="Feedback ID or review key. Repeat for related incidents.")
    learn.add_argument("--days", type=int, default=7, help="Lookback for review keys")
    learn.add_argument("--comparison", default="")
    for name in ("cause", "change", "evidence"):
        learn.add_argument("--" + name, required=True)
    learn.add_argument("--action", choices=ACTIONS, required=True)
    learn.add_argument("--simpler", default="", help="Why simpler changes cannot address the cause")
    learn.add_argument("--stage", choices=STAGES, default="proposed",
                       help="Use provisional for urgent containment. Verified records require three evidence references.")
    learn.add_argument("--original", default="", help="Evidence of the repair on the original failure")
    learn.add_argument("--ordinary", default="", help="Evidence on a different ordinary case")
    learn.add_argument("--preserved", default="", help="Evidence that previously working behavior still works")
    learn.set_defaults(func=_learn)

    results = sub.add_parser("results", help="Compare observed outcomes and review interventions")
    results.add_argument("--comparison", default="")
    results.add_argument("--json", action="store_true", dest="as_json")
    results.set_defaults(func=_results)
    for parser in (outcome, learn, results):
        _add_path_args(parser)
