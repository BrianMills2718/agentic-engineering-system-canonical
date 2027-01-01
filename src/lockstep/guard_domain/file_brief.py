"""Refresh the per-file edit brief when governing facts change (`guard.file_brief`, default off).

Status: Active when enabled. Resolve implementation, spec and test links on demand, dedupe unchanged facts and offer the full map within the 600-byte limit.

Implements: file-brief/once-per-session-per-file-brief-hands-over-governing-decisions-and-requirement-titles-on-allowed-edits
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shlex
import tempfile

from lockstep.checks_domain.check_sources import Decision, read_decisions
from lockstep.guard_domain.hook_telemetry import log_dir
from lockstep.plumbing.openspec_io import Plan, effective_plan, implementers, req_markers

MAX_BRIEF_BYTES = 600
_MAX_SEEN_KEYS = 200
_SEEN_FILENAME = "file-brief-seen.json"


def _rules(root: Path, path: Path) -> tuple[list[str], Plan]:
    """Resolve just the edited file and the capabilities it names, including active spec changes."""
    if not path.is_file() or not path.is_relative_to(root):
        return [], Plan()
    try:
        reqs = [rid for rid, _, _ in implementers(root, only=path)]
        cases = [sid for sid, _, _ in req_markers(root, only=path)]
        rel = path.relative_to(root)
        spec = rel.match("openspec/specs/*/spec.md") or (
            rel.match("openspec/changes/*/specs/*/spec.md") and rel.parts[-4] != "archive")
        caps = {rid.partition("/")[0] for rid in reqs + cases}
        if spec:
            caps.add(path.parent.name)
        plan = effective_plan(root, caps=caps) if caps else Plan()
        if cases:
            # For tests show only their marked examples, even when several share one requirement.
            plan.parent = {sid: rid for sid, rid in plan.parent.items() if sid in cases or rid in reqs}
            reqs.extend(plan.parent[sid] for sid in cases if sid in plan.parent)
        if spec:
            reqs.extend(plan.requirements)
        return list(dict.fromkeys(reqs)), plan
    except (OSError, SyntaxError, ValueError):
        return [], Plan()


def _matching_decisions(root: Path, rel: str, req_ids: list[str]) -> list[Decision]:
    """Return active (non-superseded) decisions governing `rel`, prioritizing exact/ID matches over broad folders."""
    known = set(req_ids) | {r.split("/", 1)[0] for r in req_ids if "/" in r}
    try:
        decisions = read_decisions(root, known_ids=known)
    except OSError:
        return []
    exact: list[Decision] = []
    folder: list[Decision] = []
    for dec in decisions:
        if dec.superseded:
            continue
        if any(p == rel for p in dec.paths) or any(i in known for i in dec.ids):
            exact.append(dec)
        elif any(p.endswith("/") and rel.startswith(p) for p in dec.paths):
            folder.append(dec)
    return [*exact, *folder]


def _format_brief(rel: str, decisions: list[Decision], req_ids: list[str], plan: Plan) -> str:
    """Reserve the full lookup and counts before adding whole references under the byte cap."""
    arg = shlex.quote("./" + rel if rel.startswith("-") else rel)
    header = f"Lockstep file brief · {len(req_ids)} requirements · {len(decisions)} decisions"
    lookup = f"lockstep map {arg}"
    if not rel.isprintable() or len((header + lookup).encode()) + 1 > MAX_BRIEF_BYTES:
        lookup = "lockstep map <edited path>"
    text = f"{header}\n{lookup}"
    labels = [f"Decision: {d.title}" for d in decisions]
    items = labels[:1] + req_ids
    if len(req_ids) == 1:
        rid = req_ids[0]
        items.extend([plan.titles.get(rid, ""), plan.text.get(rid, "")])
        items.extend(plan.scenario_text[sid] for sid, parent in plan.parent.items() if parent == rid)
    else:
        items.extend(plan.titles[rid] for rid in req_ids if rid in plan.titles)
    items.extend(labels[1:])
    for item in items:
        if item and item.isprintable() and len((text + "\n" + item).encode()) <= MAX_BRIEF_BYTES:
            text += "\n" + item
    return text


def _load_seen(state_path: Path) -> list[str]:
    if not state_path.is_file():
        return []
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(k) for k in data] if isinstance(data, list) else []


def _save_seen(state_path: Path, seen: list[str]) -> None:
    trimmed = seen[-_MAX_SEEN_KEYS:]
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".brief-", suffix=".tmp", dir=str(state_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(trimmed, fh)
            os.replace(tmp_name, state_path)
        except OSError:
            Path(tmp_name).unlink(missing_ok=True)
    except OSError:
        pass


def brief_for_edit(root: Path, path: Path, rel: str, *, session_id: str | None = None) -> str | None:
    """Emit on the first allowed edit and after a relevant change, including a reversion."""
    root = root.resolve()
    req_ids, plan = _rules(root, path.resolve())
    decisions = _matching_decisions(root, rel, req_ids)
    scope = str(session_id).strip() if session_id else dt.date.today().isoformat()
    prefix = json.dumps([scope, str(root), rel]) + ":"
    state_path = log_dir(root) / _SEEN_FILENAME
    seen = _load_seen(state_path)
    others = [key for key in seen if not key.startswith(prefix)]
    if not req_ids and not decisions:
        if others != seen:
            _save_seen(state_path, others)
        return None
    rules = [(rid, plan.titles.get(rid), plan.text.get(rid)) for rid in req_ids]
    examples = [(sid, rid, plan.scenario_text[sid]) for sid, rid in plan.parent.items() if rid in req_ids]
    key = prefix + hashlib.sha256(repr((rules, examples, decisions)).encode()).hexdigest()
    if key in seen:
        return None
    brief = _format_brief(rel, decisions, req_ids, plan)
    _save_seen(state_path, [*others, key])
    return brief
