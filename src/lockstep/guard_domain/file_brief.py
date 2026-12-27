"""Once-per-session per-file context handover (`guard.file_brief: on | off`, default `off`).

Status: Active when enabled via `guard.file_brief: on`; emits a <=600-byte reminder of governing `DECISIONS.md` titles and `Implements:` requirement titles once per session on allowed file edits.

Implements: file-brief/once-per-session-per-file-brief-hands-over-governing-decisions-and-requirement-titles-on-allowed-edits
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import re
import tempfile

from lockstep.checks_domain.check_sources import Decision, read_decisions
from lockstep.guard_domain.hook_telemetry import log_dir
from lockstep.plumbing.openspec_io import implementers, slug

MAX_BRIEF_BYTES = 600
_MAX_SEEN_KEYS = 200
_SEEN_FILENAME = "file-brief-seen.json"
_REQ_HEADING_RE = re.compile(r"^###\s+Requirement:\s*(.+?)\s*$")
_FENCE_RE = re.compile(r"^[ \t]*(?:```|~~~)")


def _req_titles_for_caps(root: Path, caps: set[str]) -> dict[str, str]:
    """Read requirement titles ONLY from the referenced capability spec files (never scanning all specs)."""
    titles: dict[str, str] = {}
    for cap in sorted(caps):
        spec = root / "openspec" / "specs" / cap / "spec.md"
        if not spec.is_file():
            continue
        fenced = False
        try:
            lines = spec.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if _FENCE_RE.match(line):
                fenced = not fenced
                continue
            if not fenced and (m := _REQ_HEADING_RE.match(line)):
                title = m.group(1).strip()
                titles[f"{cap}/{slug(title)}"] = title
    return titles


def _file_req_ids(root: Path, path: Path) -> list[str]:
    if not path.is_file():
        return []
    try:
        refs = implementers(root.resolve(), only=path.resolve())
    except (OSError, SyntaxError, ValueError):
        return []
    return list(dict.fromkeys(r[0] for r in refs))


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


def _truncate_utf8(text: str, limit: int = MAX_BRIEF_BYTES) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    suffix = "..."
    cut = raw[: max(0, limit - len(suffix))].decode("utf-8", errors="ignore").rstrip()
    return cut + suffix


def _format_brief(rel: str, decisions: list[Decision], req_ids: list[str], titles: dict[str, str]) -> str:
    lines = [f"Lockstep file brief ({rel}):"]
    if decisions:
        items = "; ".join(d.title for d in decisions[:3])
        lines.append(f"- Governing decisions: {items}")
    if req_ids:
        items = "; ".join(f"{rid} ({titles[rid]})" if rid in titles else rid for rid in req_ids[:4])
        lines.append(f"- Implements: {items}")
    return _truncate_utf8("\n".join(lines), MAX_BRIEF_BYTES)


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
    """Return a <=600-byte context brief once per session for an allowed file edit, else None."""
    resolved_root = root.resolve()
    req_ids = _file_req_ids(resolved_root, path)
    decisions = _matching_decisions(resolved_root, rel, req_ids)
    if not req_ids and not decisions:
        return None
    scope = str(session_id).strip() if session_id else dt.date.today().isoformat()
    key = f"{scope}|{resolved_root.as_posix().lower()}|{rel}"
    state_path = log_dir(resolved_root) / _SEEN_FILENAME
    seen = _load_seen(state_path)
    if key in seen:
        return None
    caps = {r.split("/", 1)[0] for r in req_ids if "/" in r}
    titles = _req_titles_for_caps(resolved_root, caps) if caps else {}
    brief = _format_brief(rel, decisions, req_ids, titles)
    seen.append(key)
    _save_seen(state_path, seen)
    return brief
