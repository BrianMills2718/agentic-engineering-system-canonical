"""Offline feedback triage (`lockstep feedback review|label|log|close|digest`) for telemetry and local feedback items.

Status: Active opt-in CLI add-on (`lockstep feedback`); labels non-pass Lockstep/ship firings (honoring `$SHIP_LOG_DIR`) against `docs/GOAL.md` cut thresholds, distinguishes reviewed groups and mixed-reason clusters from raw firing counts, and manages the local `agent-feedback.v1` provenanced friction/correction queue.

Implements: feedback-triage/local-feedback-triage-labels-telemetry-firings-enforces-provenanced-items-and-renders-a-cut-threshold-digest
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import datetime as dt
import json
import os
from pathlib import Path
import secrets
import sys
from typing import Any

from lockstep.plumbing.ship_io import default_log_dir

EVENTS_SCHEMA = "agent-feedback.v1"
VALID_VERDICTS = ("true_catch", "paperwork", "false_alarm")
VALID_KINDS = ("friction", "correction", "skill_gap")
VALID_DISPOSITIONS = ("fixed", "wontfix", "kept")
MIN_FA_SAMPLE = 5
ZERO_CATCH_MIN_FIRINGS = 20
FA_CUT_THRESHOLD = 0.30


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


def _clean_part(text: str) -> str:
    return text.replace("|", "/").strip() or "unknown"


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


def _iter_dated_files(folder: Path, prefix: str, since: dt.date) -> list[tuple[str, Path]]:
    if not folder.is_dir():
        return []
    matched: list[tuple[str, Path]] = []
    for fpath in sorted(folder.glob(f"{prefix}*.jsonl")):
        stamp = fpath.stem.removeprefix(prefix)
        if len(stamp) == 10 and stamp[4] == "-" and stamp[7] == "-" and stamp >= since.isoformat():
            matched.append((stamp, fpath))
    return matched


def _normalize_pre_tool(row: dict[str, Any]) -> tuple[str, str, str, str] | None:
    dec = str(row.get("decision") or "")
    if dec not in ("deny", "would_block"):
        return None
    why = _clean_part(str(row.get("why") or "guard"))
    tool = _clean_part(str(row.get("tool") or "edit"))
    files = row.get("files") if isinstance(row.get("files"), list) else ([row["file"]] if row.get("file") else [])
    first_file = _clean_part(str(files[0])) if files else ""
    target = f"{tool}:{first_file}" if first_file else tool
    msg = str(row.get("message") or "").splitlines()
    detail = (msg[0] if msg else f"{why} {dec}")[:140]
    return ("governance", f"guard:{why}", target, detail)


def _normalize_hook_row(row: dict[str, Any]) -> tuple[str, str, str, str] | None:
    ev = str(row.get("event") or "pre_tool")
    if ev == "check_run":
        out = str(row.get("outcome") or "")
        cname = _clean_part(str(row.get("check") or "unknown"))
        if out in ("block", "warn"):
            return ("governance", f"check:{cname}", out, str(row.get("detail") or f"{cname} {out}")[:140])
        if out == "error":
            return ("infra_error", f"check:{cname}", "error", str(row.get("detail") or f"{cname} error")[:140])
        return None
    if ev in ("post_refresh", "session_start"):
        if str(row.get("outcome") or "") == "error":
            return ("infra_error", f"hook:{ev}", "error", str(row.get("error") or f"{ev} error")[:140])
        return None
    return _normalize_pre_tool(row)


def _rule_of_hook_row(row: dict[str, Any]) -> str | None:
    ev = str(row.get("event") or "pre_tool")
    if ev == "check_run":
        return f"check:{_clean_part(str(row.get('check') or 'unknown'))}"
    if ev == "pre_tool":
        why = str(row.get("why") or "")
        return f"guard:{_clean_part(why)}" if why and why != "no_rule" else None
    return None


def _normalize_ship_row(row: dict[str, Any]) -> tuple[str, str, str, str, str] | None:
    out = str(row.get("outcome") or "")
    if out not in ("refuse", "warn"):
        return None
    repo = _clean_part(str(row.get("repo") or "unknown").split("/")[-1])
    gate = _clean_part(str(row.get("gate") or "ship").replace(" ", "_"))
    return (repo, "governance", f"ship:{gate}", out, str(row.get("reason") or f"{gate} {out}")[:140])


def _record_cluster(
    clusters: dict[str, dict[str, Any]], repo: str, day: str, norm: tuple[str, str, str, str],
) -> None:
    cat, rule, target, detail = norm
    key = f"{_clean_part(repo)}|{rule}|{_clean_part(target)}"
    entry = clusters.get(key)
    if entry is None:
        clusters[key] = {
            "key": key, "repo": repo, "category": cat, "rule": rule,
            "target": target, "count": 1, "latest_day": day, "sample": detail,
            "distinct_samples": [detail] if detail else [],
        }
    else:
        entry["count"] += 1
        if detail and detail not in entry["distinct_samples"]:
            entry["distinct_samples"].append(detail)
        if day >= entry["latest_day"]:
            entry["latest_day"] = day
            if detail:
                entry["sample"] = detail


def _scan_ship_verdicts(
    ship_dir: Path, since: dt.date, clusters: dict[str, dict[str, Any]],
    runs_by_rule: Counter[str], observed_days: set[str],
) -> int:
    corrupt = 0
    for day, path in _iter_dated_files(ship_dir / "planning-verdicts", "", since):
        observed_days.add(day)
        rows, bad = _read_jsonl(path)
        corrupt += bad
        for row in rows:
            gate = _clean_part(str(row.get("gate") or "ship").replace(" ", "_"))
            if str(row.get("outcome") or "") not in ("off", "skipped"):
                runs_by_rule[f"ship:{gate}"] += 1
            if s_norm := _normalize_ship_row(row):
                _record_cluster(clusters, s_norm[0], day, s_norm[1:])
    return corrupt


def _scan_firings(state_dir: Path, ship_dir: Path, days: int) -> dict[str, Any]:
    since = dt.date.today() - dt.timedelta(days=max(days, 1) - 1)
    clusters: dict[str, dict[str, Any]] = {}
    runs_by_rule: Counter[str] = Counter()
    observed_days: set[str] = set()
    corrupt = 0

    if state_dir.is_dir():
        for repo_dir in sorted(p for p in state_dir.iterdir() if p.is_dir()):
            for day, path in _iter_dated_files(repo_dir, "hook-", since):
                observed_days.add(day)
                rows, bad = _read_jsonl(path)
                corrupt += bad
                for row in rows:
                    if rname := _rule_of_hook_row(row):
                        runs_by_rule[rname] += 1
                    if norm := _normalize_hook_row(row):
                        _record_cluster(clusters, repo_dir.name, day, norm)

    corrupt += _scan_ship_verdicts(ship_dir, since, clusters, runs_by_rule, observed_days)
    return {
        "since": since.isoformat(), "days": days, "observed_days": len(observed_days),
        "clusters": clusters, "runs_by_rule": dict(runs_by_rule), "corrupt_lines": corrupt,
    }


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
        items.append({**cl, "label": label, "reason": v.get("reason") if v else None})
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
        print(f"  {it['count']:3d}x {tag:14s} {it['key']}{cat} — {it['sample']}")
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
    if args.fix and args.fix.strip():
        row["fix"] = args.fix.strip()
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


def _rule_status(stats: dict[str, int]) -> tuple[float | None, str]:
    labeled = stats["true_catch"] + stats["paperwork"] + stats["false_alarm"]
    if labeled == 0:
        return None, "unlabeled"
    fa_rate = stats["false_alarm"] / labeled
    if (stats["true_catch"] == 0 and labeled >= ZERO_CATCH_MIN_FIRINGS) or (fa_rate > FA_CUT_THRESHOLD and labeled >= MIN_FA_SAMPLE):
        return fa_rate, "CUT CANDIDATE (confirm >=10 tasks)"
    if fa_rate > FA_CUT_THRESHOLD:
        return fa_rate, "low-sample"
    return fa_rate, "ok"


def _build_digest(state_dir: Path, ship_dir: Path, verdicts_file: Path, events_file: Path, days: int) -> dict[str, Any]:
    scan = _scan_firings(state_dir, ship_dir, days)
    verdicts, bad_v = _load_verdicts(verdicts_file)
    events, bad_e = _load_events(events_file)
    rules: dict[str, dict[str, int]] = defaultdict(lambda: {
        "runs": 0, "firings": 0, "groups": 0, "mixed_reason_groups": 0,
        "true_catch": 0, "paperwork": 0, "false_alarm": 0, "unlabeled": 0,
    })
    infra: list[dict[str, Any]] = []
    unlabeled_groups: list[dict[str, Any]] = []

    for rule, cnt in scan["runs_by_rule"].items():
        rules[rule]["runs"] = cnt
    for cl in scan["clusters"].values():
        if cl["category"] == "infra_error":
            infra.append(cl)
            continue
        st = rules[cl["rule"]]
        st["firings"] += cl["count"]
        st["groups"] += 1
        if len(cl.get("distinct_samples") or []) > 1:
            st["mixed_reason_groups"] += 1
        v = verdicts.get(cl["key"])
        if v:
            st[str(v["label"])] += cl["count"]
        else:
            st["unlabeled"] += cl["count"]
            unlabeled_groups.append(cl)

    rule_rows: list[dict[str, Any]] = []
    cut_candidates = 0
    for rule, st in sorted(rules.items()):
        if st["firings"] == 0:
            continue
        fa_rate, flag = _rule_status(st)
        if flag.startswith("CUT CANDIDATE"):
            cut_candidates += 1
        rule_rows.append({"rule": rule, **st, "false_alarm_rate": round(fa_rate, 3) if fa_rate is not None else None, "status": flag})

    open_items = [it for it in events.values() if it["status"] == "open"]
    by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in open_items:
        by_target[str(it.get("target") or "general")].append(it)

    return {
        "days": days, "since": scan["since"], "observed_days": scan["observed_days"],
        "corrupt_lines": scan["corrupt_lines"] + bad_v + bad_e,
        "rules": rule_rows, "cut_candidates": cut_candidates,
        "infra_errors": sorted(infra, key=lambda c: -c["count"]),
        "unlabeled_groups": sorted(unlabeled_groups, key=lambda c: (-c["count"], c["key"])),
        "open_items_count": len(open_items),
        "open_by_target": {k: v for k, v in sorted(by_target.items())},
    }


def _print_digest_plain(d: dict[str, Any]) -> None:
    print(f"Feedback digest (last {d['days']}d since {d['since']}; observed_days={d['observed_days']}, corrupt={d['corrupt_lines']})")
    if d["rules"]:
        print("Governance signal:")
        for r in d["rules"]:
            fa = f"{r['false_alarm_rate'] * 100:.0f}%" if r["false_alarm_rate"] is not None else "-"
            flag = f" [{r['status']}]" if r["status"] != "ok" else ""
            mixed = f" mixed_groups={r['mixed_reason_groups']}" if r.get("mixed_reason_groups") else ""
            print(f"  {r['rule']:24s} firings={r['firings']:3d} groups={r.get('groups', 0):2d} catch={r['true_catch']} paper={r['paperwork']} fa={r['false_alarm']} ({fa}) unlab={r['unlabeled']}{mixed}{flag}")
    if d["infra_errors"]:
        print("Runtime errors (separate from governance cuts):")
        for e in d["infra_errors"][:5]:
            print(f"  {e['count']:3d}x {e['key']} — {e['sample']}")
    if d["unlabeled_groups"]:
        print(f"Unlabeled groups ({len(d['unlabeled_groups'])} total; top 5):")
        for g in d["unlabeled_groups"][:5]:
            print(f"  {g['count']:3d}x {g['key']} — {g['sample']}")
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
    _add_path_args(p_lab)

    p_log = sub.add_parser("log", help="Append a provenanced agent-feedback.v1 item to events.jsonl")
    p_log.add_argument("--kind", required=True)
    p_log.add_argument("--target", required=True)
    p_log.add_argument("--summary", required=True)
    p_log.add_argument("--evidence", required=True)
    p_log.add_argument("--repo", default="")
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
        return dispatch[args.cmd](args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
