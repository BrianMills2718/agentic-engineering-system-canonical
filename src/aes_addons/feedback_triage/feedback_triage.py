"""Offline feedback triage (`lockstep feedback review|label|log|close|digest`) for telemetry and local feedback items.

Status: Reviews specific findings, counts independent tasks for advisory cuts and manages the local evidence queue.

Implements: feedback-triage/local-feedback-triage-labels-telemetry-firings-enforces-provenanced-items-and-renders-a-cut-threshold-digest
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import datetime as dt
import json
import os
from pathlib import Path
import secrets
import sys
from typing import Any

from aes_addons.feedback_triage.feedback_cases import scan as _scan_firings, summarize
from lockstep.plumbing.ship_io import default_log_dir

EVENTS_SCHEMA = "agent-feedback.v1"
VALID_VERDICTS = ("true_catch", "paperwork", "false_alarm")
VALID_KINDS = ("friction", "correction", "skill_gap")
VALID_DISPOSITIONS = ("fixed", "wontfix", "kept")


def _state_root() -> Path:
    raw = os.environ.get("XDG_STATE_HOME", "").strip()
    return Path(raw).expanduser() if raw else Path.home() / ".local" / "state"


def _default_state_dir() -> Path:
    return _state_root() / "lockstep"


def _default_ship_dir() -> Path:
    return Path(env).expanduser() if (env := os.environ.get("SHIP_LOG_DIR", "").strip()) else default_log_dir("ship")


def _default_events_file() -> Path:
    return _state_root() / "agent-feedback" / "events.jsonl"


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _parse_json_dict(line: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(line)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _read_jsonl(path: Path) -> tuple[list[dict[str, Any]], int]:
    if not path.is_file():
        return [], 0
    rows, corrupt = [], 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        item = _parse_json_dict(line)
        if item is None:
            corrupt += 1
        else:
            rows.append(item)
    return rows, corrupt


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)


def _load_verdicts(path: Path) -> tuple[dict[str, dict[str, Any]], int]:
    rows, corrupt = _read_jsonl(path)
    folded: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row.get("key")
        label = row.get("label")
        if isinstance(key, str) and key and label in VALID_VERDICTS:
            folded[key] = row
        else:
            corrupt += 1
    return folded, corrupt


def _load_events(path: Path) -> tuple[dict[str, dict[str, Any]], int]:
    rows, corrupt = _read_jsonl(path)
    items: dict[str, dict[str, Any]] = {}
    for row in rows:
        rtype, ident = row.get("record_type"), row.get("id")
        if rtype in ("task_outcome", "intervention"):
            continue
        if not isinstance(ident, str) or not ident:
            corrupt += 1
            continue
        if rtype == "item":
            items[ident] = {**row, "status": "open"}
        elif rtype == "close" and ident in items:
            items[ident]["status"] = "closed"
            items[ident]["disposition"] = row.get("disposition")
            items[ident]["close_note"] = row.get("note")
            items[ident]["closed_at"] = row.get("at")
        else:
            corrupt += 1
    return items, corrupt


def _require_nonempty(value: str | None, flag: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{flag} must be non-empty")
    return cleaned


def _cmd_review(args: argparse.Namespace) -> int:
    verdicts_file = args.verdicts_file or (args.state_dir / "verdicts.jsonl")
    scan = _scan_firings(args.state_dir, args.ship_log_dir, args.days)
    verdicts, bad_v = _load_verdicts(verdicts_file)
    items: list[dict[str, Any]] = []
    for cl in sorted(scan["clusters"].values(), key=lambda c: (-c["count"], c["key"])):
        v = verdicts.get(cl["key"])
        label = str(v["label"]) if v else "unlabeled"
        if args.unlabeled and label != "unlabeled":
            continue
        items.append({**cl, **(v or {}), "label": label, "reason": v.get("reason") if v else None})
    payload = {
        "days": args.days, "since": scan["since"], "observed_days": scan["observed_days"],
        "corrupt_lines": scan["corrupt_lines"] + bad_v, "items": items,
    }
    if args.as_json:
        print(json.dumps(payload, indent=2))
        return 0
    print(f"Feedback review (last {args.days}d since {scan['since']}; {len(items)} group(s), corrupt={payload['corrupt_lines']})")
    for it in items:
        tag = f"[{it['label']}]"
        cat = " (infra)" if it["category"] == "infra_error" else ""
        print(f"  {it['count']:3d}x {tag:14s} {it['key']}{cat} {it['target']} — {it['sample']}")
    print(f"RESULT feedback-review groups={len(items)} corrupt={payload['corrupt_lines']} exit=0")
    return 0


def _cmd_label(args: argparse.Namespace) -> int:
    key = _require_nonempty(args.key, "key")
    if args.label not in VALID_VERDICTS:
        raise ValueError(f"label must be one of {', '.join(VALID_VERDICTS)}")
    reason = _require_nonempty(args.reason, "--reason")
    verdicts_file = args.verdicts_file or (args.state_dir / "verdicts.jsonl")
    scan = _scan_firings(args.state_dir, args.ship_log_dir, args.days)
    known = key in scan["clusters"]
    if not known and not args.force:
        raise ValueError(f"key not found in last {args.days}d telemetry: {key} (pass --force to label anyway)")
    if not known:
        print(f"warning: key {key} not found in last {args.days}d telemetry; recording due to --force", file=sys.stderr)
    row: dict[str, Any] = {"at": _utc_now(), "key": key, "label": args.label, "reason": reason}
    case = scan["clusters"].get(key, {})
    current = case.get("task_id")
    if known:
        row.update({k: case[k] for k in ("repo", "task_id", "target", "rule", "category")})
    if current and args.task_id.strip() and current != args.task_id.strip():
        raise ValueError("--task-id contradicts the recorded task")
    row.update({k: getattr(args, k).strip() for k in ("fix", "cause", "task_id", "evidence") if getattr(args, k).strip()})
    _append_jsonl(verdicts_file, row)
    print(f"RESULT feedback-label key={key} label={args.label} exit=0")
    return 0


def _cmd_log(args: argparse.Namespace) -> int:
    if args.kind not in VALID_KINDS:
        raise ValueError(f"--kind must be one of {', '.join(VALID_KINDS)}")
    target = _require_nonempty(args.target, "--target")
    summary = _require_nonempty(args.summary, "--summary")
    evidence = _require_nonempty(args.evidence, "--evidence")
    day_compact = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
    ident = f"fb-{day_compact}-{secrets.token_hex(3)}"
    row = {
        "schema": EVENTS_SCHEMA, "record_type": "item", "id": ident, "at": _utc_now(),
        "kind": args.kind, "target": target, "summary": summary, "evidence": evidence,
        "repo": (args.repo or Path.cwd().name).strip(),
    }
    row.update({k: getattr(args, k).strip() for k in ("cause", "task_id") if getattr(args, k).strip()})
    _append_jsonl(args.events_file, row)
    print(ident)
    print(f"RESULT feedback-log id={ident} exit=0")
    return 0


def _cmd_close(args: argparse.Namespace) -> int:
    ident = _require_nonempty(args.id, "id")
    if args.disposition not in VALID_DISPOSITIONS:
        raise ValueError(f"disposition must be one of {', '.join(VALID_DISPOSITIONS)}")
    note = _require_nonempty(args.note, "--note")
    items, _ = _load_events(args.events_file)
    if ident not in items:
        raise ValueError(f"unknown feedback id: {ident}")
    if items[ident]["status"] == "closed":
        raise ValueError(f"feedback id already closed: {ident}")
    row = {
        "schema": EVENTS_SCHEMA, "record_type": "close", "id": ident, "at": _utc_now(),
        "disposition": args.disposition, "note": note,
    }
    _append_jsonl(args.events_file, row)
    print(f"RESULT feedback-close id={ident} disposition={args.disposition} exit=0")
    return 0


def _cause_history(events: dict[str, dict], verdicts: dict[str, dict]) -> dict[str, dict]:
    """Connect corrections across repos. Closed history supplies context, never an extra vote."""
    groups: dict[str, list[dict]] = defaultdict(list)
    labels = [v for v in verdicts.values() if v.get("category") == "governance"]
    for row in [*events.values(), *labels]:
        if all(isinstance(row.get(k), str) and row[k].strip() for k in ("cause", "task_id", "evidence")):
            groups[row["cause"].strip()].append(row)
    return {cause: {"tasks": len(tasks), "incidents": rows} for cause, rows in sorted(groups.items())
            if len(tasks := {r["task_id"].strip() for r in rows}) >= 2}


def _print_history(d: dict[str, Any]) -> None:
    for cause, group in d["cause_history"].items():
        if any(r.get("status") == "open" or r.get("key") in d["active_labeled"] for r in group["incidents"]):
            print(f"Repeated cause on {group['tasks']} tasks: {cause}. Review prior decisions in digest --json.")


def _build_digest(state_dir: Path, ship_dir: Path, verdicts_file: Path, events_file: Path, days: int) -> dict[str, Any]:
    scan = _scan_firings(state_dir, ship_dir, days)
    verdicts, bad_v = _load_verdicts(verdicts_file)
    events, bad_e = _load_events(events_file)
    cases = list(scan["clusters"].values())
    infra = [c for c in cases if c["category"] == "infra_error"]
    unlabeled_groups = [c for c in cases if c["category"] == "governance" and c["key"] not in verdicts]
    rule_rows = summarize(scan, verdicts)
    cut_candidates = sum(row["status"].startswith("CUT CANDIDATE") for row in rule_rows)

    open_items = [it for it in events.values() if it["status"] == "open"]
    by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in open_items:
        by_target[str(it.get("target") or "general")].append(it)

    return {
        "days": days, "since": scan["since"], "observed_days": scan["observed_days"],
        "corrupt_lines": scan["corrupt_lines"] + bad_v + bad_e,
        "rules": rule_rows, "cut_candidates": cut_candidates, "trials": scan["trials"],
        "infra_errors": sorted(infra, key=lambda c: -c["count"]),
        "unlabeled_groups": sorted(unlabeled_groups, key=lambda c: (-c["count"], c["key"])),
        "open_items_count": len(open_items), "cause_history": _cause_history(events, verdicts),
        "active_labeled": sorted(scan["clusters"].keys() & verdicts.keys()),
        "open_by_target": {k: v for k, v in sorted(by_target.items())},
    }


def _print_trials(trials: list[dict[str, Any]]) -> None:
    for t in trials:
        state = "review due" if t["review_due"] else "review on"
        print(f"Trial {t['trial_id']} ({t['repo']} {t['rule']}) {state} {t['until']} UTC · "
              f"runs={t['active_runs']} blocked={t['blocks']} errors={t['errors']}. Compare task outcomes before renewing.")


def _print_digest_plain(d: dict[str, Any]) -> None:
    print(f"Feedback digest (last {d['days']}d since {d['since']}; observed_days={d['observed_days']}, corrupt={d['corrupt_lines']})")
    if d["rules"]:
        print("Governance signal:")
        for r in d["rules"]:
            fa = f"{r['false_alarm_rate'] * 100:.0f}%" if r["false_alarm_rate"] is not None else "-"
            flag = f" [{r['status']}]" if r["status"] != "ok" else ""
            print(f"  {r['rule']} findings={r['firings']} retries={r['retry_count']} reviewed_tasks={r['reviewed_tasks']} "
                  f"days={r['observed_days']} catch={r['true_catch']} paper={r['paperwork']} fa={r['false_alarm']} ({fa}) "
                  f"unlabeled={r['unlabeled']} anonymous={r['anonymous_cases']} prior={r['prior_tasks']} incomplete={r['incomplete_tasks']}{flag}")
    _print_history(d)
    _print_trials(d["trials"])
    if d["infra_errors"]:
        print("Runtime errors (separate from governance cuts):")
        for e in d["infra_errors"][:5]:
            print(f"  {e['count']:3d}x {e['key']} — {e['sample']}")
    if d["unlabeled_groups"]:
        print(f"Unlabeled groups ({len(d['unlabeled_groups'])} total; top 5):")
        for g in d["unlabeled_groups"][:5]:
            print(f"  {g['count']:3d}x {g['key']} {g['target']} — {g['sample']}")
    if d["open_by_target"]:
        print(f"Open qualitative feedback ({d['open_items_count']}):")
        for target, rows in d["open_by_target"].items():
            for it in rows:
                print(f"  [{target}] {it['id']} ({it['kind']}): {it['summary']} [{it['evidence']}]")
    print(f"RESULT feedback open={d['open_items_count']} unlabeled={len(d['unlabeled_groups'])} cut_candidates={d['cut_candidates']} exit=0")


def _cmd_digest(args: argparse.Namespace) -> int:
    verdicts_file = args.verdicts_file or (args.state_dir / "verdicts.jsonl")
    d = _build_digest(args.state_dir, args.ship_log_dir, verdicts_file, args.events_file, args.days)
    if args.as_json:
        print(json.dumps(d, indent=2))
        return 0
    _print_digest_plain(d)
    return 0


def _add_path_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--state-dir", type=Path, default=_default_state_dir())
    p.add_argument("--ship-log-dir", type=Path, default=_default_ship_dir())
    p.add_argument("--verdicts-file", type=Path, default=None)
    p.add_argument("--events-file", type=Path, default=_default_events_file())


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="lockstep feedback", description="Triage telemetry firings and provenanced local feedback items.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_rev = sub.add_parser("review", help="List non-pass Lockstep/ship firing clusters with current verdict")
    p_rev.add_argument("--days", type=int, default=7)
    p_rev.add_argument("--unlabeled", action="store_true")
    p_rev.add_argument("--json", action="store_true", dest="as_json")
    _add_path_args(p_rev)

    p_lab = sub.add_parser("label", help="Record catch/paperwork/false_alarm verdict for a firing cluster key")
    p_lab.add_argument("key")
    p_lab.add_argument("label")
    p_lab.add_argument("--reason", required=True)
    p_lab.add_argument("--fix", default="")
    p_lab.add_argument("--days", type=int, default=7)
    p_lab.add_argument("--force", action="store_true")
    p_lab.add_argument("--task-id", default="", help="Associate an anonymous observation with its actual task")
    p_lab.add_argument("--cause", default="")
    p_lab.add_argument("--evidence", default="", help="Reference required for a retirement vote")
    _add_path_args(p_lab)

    p_log = sub.add_parser("log", help="Append a provenanced agent-feedback.v1 item to events.jsonl")
    p_log.add_argument("--kind", required=True)
    p_log.add_argument("--target", required=True)
    p_log.add_argument("--summary", required=True)
    p_log.add_argument("--evidence", required=True)
    p_log.add_argument("--repo", default="")
    p_log.add_argument("--task-id", default=os.getenv("LOCKSTEP_TASK_ID", ""))
    p_log.add_argument("--cause", default="")
    _add_path_args(p_log)

    p_cls = sub.add_parser("close", help="Close an open feedback item so the queue drains to zero")
    p_cls.add_argument("id")
    p_cls.add_argument("disposition")
    p_cls.add_argument("--note", required=True)
    _add_path_args(p_cls)

    p_dig = sub.add_parser("digest", help="Render 1-screen digest of catch rates, cut candidates, and open feedback")
    p_dig.add_argument("--days", type=int, default=7)
    p_dig.add_argument("--json", action="store_true", dest="as_json")
    _add_path_args(p_dig)
    from aes_addons.feedback_triage import feedback_learning
    feedback_learning.register(sub)
    return ap


def main(argv: list[str] | None = None) -> int:
    """Entry point for `lockstep feedback <review|label|log|close|digest>`."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    dispatch = {"review": _cmd_review, "label": _cmd_label, "log": _cmd_log, "close": _cmd_close, "digest": _cmd_digest}
    try:
        if hasattr(args, "func"):
            return args.func(args)
        return dispatch[args.cmd](args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
