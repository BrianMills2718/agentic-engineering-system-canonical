"""Single-owner JSONL gate-receipt IO and origin URL normalization for `ship` gates."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from lockstep.plumbing.ship_io import state_dir


def repo_origin(repo: Path, *, strict: bool = False) -> str:
    """Return `origin` remote URL with embedded credentials stripped; fallback to resolved path unless `strict=True`."""
    done = subprocess.run(
        ["git", "-C", str(repo), "remote", "get-url", "origin"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if done.returncode == 0 and done.stdout.strip():
        return re.sub(r"//[^/@]*@", "//", done.stdout.strip())
    if strict:
        raise RuntimeError(f"git remote failed: {done.stderr.strip()}")
    return str(repo.resolve())


def receipt_path(filename: str) -> Path:
    """Path to `$SHIP_STATE_DIR/<filename>` (default `~/.local/state/ship/<filename>`)."""
    return state_dir() / filename


def read_receipts(filename: str, *, origin: str | None = None, kind: str | None = None) -> list[dict[str, Any]]:
    """Read valid JSON object records from `$SHIP_STATE_DIR/<filename>`, optionally filtered by `origin` and `kind`."""
    try:
        lines = receipt_path(filename).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        if origin is not None and obj.get("origin") != origin:
            continue
        if kind is not None and obj.get("kind") != kind:
            continue
        out.append(obj)
    return out


def append_receipt(filename: str, record: dict[str, Any], *, utc: bool = False) -> None:
    """Append one timestamped JSONL receipt record to `$SHIP_STATE_DIR/<filename>`."""
    target = receipt_path(filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.UTC) if utc else datetime.datetime.now()
    stamped = {**record, "time": now.isoformat(timespec="seconds")}
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(stamped) + "\n")
