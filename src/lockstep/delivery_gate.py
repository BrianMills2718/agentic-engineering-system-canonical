"""Enforce `criteria-list.json` delivery evidence and cold-auditor receipts in `ship`.

A delivery read is recorded per criteria-bundle content hash in `$SHIP_STATE_DIR/delivery.jsonl`
(default `~/.local/state/ship/delivery.jsonl`), scoped to the repository origin URL so rebases
preserve valid receipts while any criteria edit invalidates stale receipts.

Implements: ship/enforce-criteria-delivery-evidence-and-report-row-counts-in-ship

Requirement text (generated):
    ship/enforce-criteria-delivery-evidence-and-report-row-counts-in-ship: When a repository
        contains `criteria-list.json` at its root, `ship` SHALL read every declared criteria list
        (top-level `files` and each entry of `lists`), print one status summary line (`ship:
        criteria <built> built, <partly> partly, <not_built> not built[, <cut> cut]`), and SHALL
        refuse before running the check with nothing pushed if any active (non-`cut`) row whose
        status starts with `built` or `accepted` lacks a non-empty `surface_link` or lacks an
        independent `judged_by` (non-empty and not `self`, `builder`, or `author`). When the branch
        adds or updates any active row to `built` or `accepted` relative to the default branch merge
        base, `ship` SHALL also require a recorded cold-delivery audit receipt in
        `$SHIP_STATE_DIR/delivery.jsonl` (default `~/.local/state/ship/delivery.jsonl`) keyed on the
        SHA-256 of the declared criteria files at `HEAD`, recorded via `ship --record-delivery-check
        <sha> --by <auditor>` (or bypassed with `--delivery-override <reason>`, which logs the
        override). Repositories without `criteria-list.json`, or branches with no newly-`built` or
        newly-`accepted` rows and no unverified `built` or `accepted` rows, SHALL pass without
        requiring a receipt.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

DECLARATION = "criteria-list.json"
_SELF_JUDGES = {"self", "builder", "author", "implementer"}


def _git(repo: Path, *args: str) -> bytes | None:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return done.stdout if done.returncode == 0 else None


def _origin(repo: Path) -> str:
    raw = _git(repo, "remote", "get-url", "origin")
    if raw:
        return re.sub(r"//[^/@]*@", "//", raw.decode(errors="replace").strip())
    return str(repo.resolve())


def _records_file() -> Path:
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship")) / "delivery.jsonl"


def _read_blob(repo: Path, rel: str, ref: str | None) -> bytes | None:
    if ref is None:
        p = repo / rel
        return p.read_bytes() if p.is_file() else None
    return _git(repo, "show", f"{ref}:{rel}")


def _declared_files(decl: dict[str, Any]) -> list[str]:
    entries = ([decl] if isinstance(decl.get("files"), list) else []) + [
        item for item in (decl.get("lists") or []) if isinstance(item, dict)
    ]
    out: list[str] = []
    for item in entries:
        for rel in item.get("files") or []:
            if isinstance(rel, str) and rel.strip() and rel.strip() not in out:
                out.append(rel.strip())
    return out


def _normalize_status(row: dict[str, Any]) -> str:
    if "cut" in row:
        return "cut"
    raw = str(row.get("status") or "not built").strip().lower()
    if raw.startswith(("built", "accepted")):
        return "built"
    if raw in ("partly", "partial", "unproven"):
        return "partly"
    return "not_built"


def _inspect_row(
    rel: str, idx: int, row: Any, counts: dict[str, int], errors: list[str], built_rows: dict[str, dict[str, Any]]
) -> None:
    if not isinstance(row, dict):
        errors.append(f"{rel}[{idx}]: row is not an object")
        return
    st = _normalize_status(row)
    counts[st] += 1
    if st != "built":
        return
    rid = str(row.get("id") or f"{rel}#{idx}")
    raw_status = str(row.get("status") or "built").strip() or "built"
    link = str(row.get("surface_link") or "").strip()
    judge = str(row.get("judged_by") or "").strip()
    if not link:
        errors.append(f"{rel}:{rid}: status {raw_status!r} requires a non-empty surface_link")
    if not judge or judge.lower() in _SELF_JUDGES:
        errors.append(f"{rel}:{rid}: status {raw_status!r} requires an independent judged_by (not empty or self)")
    built_rows[f"{rel}:{rid}"] = {
        "criterion": str(row.get("criterion") or row.get("what") or ""),
        "surface_link": link,
        "judged_by": judge,
    }


def _inspect_list_file(
    repo: Path, rel: str, ref: str | None, counts: dict[str, int], errors: list[str], built_rows: dict[str, dict[str, Any]], digest: Any
) -> None:
    raw = _read_blob(repo, rel, ref)
    if raw is None:
        errors.append(f"{rel}: declared criteria file is missing")
        return
    digest.update(b"\0" + rel.encode() + b"\0" + raw)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{rel}: invalid JSON ({exc})")
        return
    rows = (data.get("entries") or data.get("rows") or []) if isinstance(data, dict) else []
    for idx, row in enumerate(rows):
        _inspect_row(rel, idx, row, counts, errors, built_rows)


def inspect_criteria(repo: Path, ref: str | None = None) -> tuple[dict[str, int], list[str], dict[str, dict[str, Any]], str]:
    """Return `(counts, evidence_errors, built_rows_by_key, content_sha256)` for `criteria-list.json` at `ref` (or worktree)."""
    raw_decl = _read_blob(repo, DECLARATION, ref)
    if raw_decl is None:
        return {}, [], {}, ""
    try:
        decl = json.loads(raw_decl.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {}, [f"{DECLARATION}: invalid JSON ({exc})"], {}, ""
    if not isinstance(decl, dict):
        return {}, [f"{DECLARATION}: root must be a JSON object"], {}, ""

    counts = {"built": 0, "partly": 0, "not_built": 0, "cut": 0}
    errors: list[str] = []
    built_rows: dict[str, dict[str, Any]] = {}
    digest = hashlib.sha256(DECLARATION.encode() + b"\0" + raw_decl)
    for rel in sorted(_declared_files(decl)):
        _inspect_list_file(repo, rel, ref, counts, errors, built_rows, digest)
    return counts, errors, built_rows, digest.hexdigest()


def _base_ref(repo: Path, head: str) -> str | None:
    sym = _git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    named = sym.decode().strip() if sym else ""
    for candidate in (named, "origin/main", "origin/master"):
        if candidate and _git(repo, "rev-parse", "-q", "--verify", candidate) is not None:
            mb = _git(repo, "merge-base", candidate, head)
            if mb:
                return mb.decode().strip()
    return None


def _recorded_hashes(origin: str) -> set[str]:
    path = _records_file()
    if not path.is_file():
        return set()
    entries = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("origin") == origin and obj.get("kind") == "read":
            entries.append(obj.get("criteria_sha256"))
    return {h for h in entries if isinstance(h, str) and h}


def _write_receipt(record: dict[str, Any]) -> None:
    target = _records_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    stamped = {**record, "time": datetime.datetime.now().isoformat(timespec="seconds")}
    target.open("a", encoding="utf-8").write(json.dumps(stamped) + "\n")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add delivery-gate options (`--by` is shared with `privacy_gate`)."""
    parser.add_argument(
        "--record-delivery-check",
        metavar="SHA",
        help="record that an independent delivery auditor verified criteria-list.json at SHA, and ship nothing",
    )
    parser.add_argument(
        "--delivery-override",
        metavar="REASON",
        help="bypass delivery-gate refusal for criteria-list.json; the reason is recorded",
    )


def record_command(
    repo: Path, sha: str, by: str | None, say: Callable[[str], None], fail: Callable[[str], int]
) -> int:
    """Run `ship --record-delivery-check SHA --by AUDITOR`: validate criteria evidence and record receipt."""
    if not sha or not sha.strip():
        return fail("--record-delivery-check needs a commit SHA")
    resolved = _git(repo, "rev-parse", "-q", "--verify", f"{sha.strip()}^{{commit}}")
    if resolved is None:
        return fail(f"cannot resolve commit {sha!r}")
    commit = resolved.decode().strip()
    auditor = (by or "").strip()
    if not auditor or auditor.lower() in _SELF_JUDGES:
        return fail("--record-delivery-check requires --by with an independent auditor name (not self/builder)")
    counts, errors, _built, content_hash = inspect_criteria(repo, commit)
    if not counts:
        return fail(f"no {DECLARATION} found at {commit[:12]}")
    if errors:
        return fail("cannot record delivery check; fix criteria evidence errors first:\n  " + "\n  ".join(errors))
    _write_receipt({
        "kind": "read",
        "origin": _origin(repo),
        "commit": commit,
        "criteria_sha256": content_hash,
        "by": auditor,
        "counts": counts,
    })
    say(f"ship: recorded delivery check for {commit[:12]} ({content_hash[:12]}) by {auditor}; exit status 0")
    return 0


def refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None:
    """Enforce `criteria-list.json` delivery evidence and receipt on newly-`built` rows; None to proceed."""
    counts, errors, built_now, content_hash = inspect_criteria(repo, head)
    if not counts and not errors:
        return None
    if counts:
        cut_s = f", {counts['cut']} cut" if counts.get("cut") else ""
        say(f"ship: criteria {counts['built']} built, {counts['partly']} partly, {counts['not_built']} not built{cut_s}")
    base = _base_ref(repo, head)
    _bc, _be, built_base, _bh = inspect_criteria(repo, base) if base else ({}, [], {}, "")
    newly_built = sorted(k for k, v in built_now.items() if built_base.get(k) != v)
    problems = list(errors)
    if newly_built and content_hash not in _recorded_hashes(_origin(repo)):
        problems.append(
            f"newly built criteria ({', '.join(newly_built[:5])}) have no recorded independent delivery check; "
            f"run `ship --record-delivery-check {head} --by <auditor>` first"
        )
    if not problems:
        return None
    if override and override.strip():
        _write_receipt({
            "kind": "override",
            "origin": _origin(repo),
            "commit": head,
            "criteria_sha256": content_hash,
            "reason": override.strip(),
            "problems": problems,
        })
        say(f"ship: delivery gate overridden ({override.strip()})")
        return None
    return "delivery gate refused:\n  " + "\n  ".join(problems)
