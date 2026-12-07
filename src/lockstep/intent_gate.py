"""Opt-in pre-implementation intent-alignment gate for `ship`.

Checks added or modified `openspec/changes/**/proposal.md` files for non-empty `## Verbatim request`
and `## Shortcuts / Left Out` sections plus a content-hashed independent cold-read receipt stored in
`$SHIP_STATE_DIR/intent.jsonl` (default `~/.local/state/ship/intent.jsonl`). Executes zero LLM calls.

Implements: ship/opt-in-pre-implementation-intent-alignment-check-in-ship

Requirement text (generated):
    ship/opt-in-pre-implementation-intent-alignment-check-in-ship: `ship` SHALL read
        `planning.intent_check` (`off`, `warn`, or `block`, defaulting to `warn` when absent) from
        `lockstep.yaml` on the default branch at `origin` (never from the branch being shipped),
        executing zero LLM calls in `make check` or `ship` and running in gate order only after
        earlier planning gates pass. When `planning.intent_check` is `off`, `ship` SHALL skip the
        gate and record outcome `off` in `planning-verdicts/*.jsonl`. When `warn` or `block`, `ship`
        SHALL inspect every added or modified (`-z --no-renames --diff-filter=AM`, handling
        non-ASCII/special paths and renames without fail-open while excluding pure deletions)
        `openspec/changes/**/proposal.md` file since the merge base with the default branch; when
        none changed, it SHALL record outcome `skipped` and proceed. For each added or modified
        `proposal.md` (decoded with `utf-8-sig` and parsed outside fenced code blocks), `ship` SHALL
        require a non-empty `## Verbatim request` section, a non-empty `## Shortcuts / Left Out`
        section, and a matching content-hashed independent cold-read receipt in
        `$SHIP_STATE_DIR/intent.jsonl` recorded by `ship --record-intent-check <sha> --by
        <reviewer>` (refusing `self`, `builder`, `author`, or `implementer`, normalizing
        `archive/YYYY-MM-DD-` paths so pre-implementation receipts survive both rebases and
        `openspec archive` while any content edit invalidates them, and reporting `OSError` cleanly
        without a traceback). Under `warn`, missing sections or a missing receipt SHALL print a
        `ship: warning: intent check:` line, record outcome `warn`, and allow the merge; under
        `block`, `ship` SHALL refuse with nothing pushed and record outcome `refuse` unless
        `--intent-override "<reason>"` is given (which records the override in `intent.jsonl`, logs
        outcome `warn` with an `override:` reason in `planning-verdicts/*.jsonl`, and proceeds).
"""
from __future__ import annotations

import argparse
from collections.abc import Callable
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

from lockstep.checks.changed import outside_fences
from lockstep.checks.config import ConfigError, planning_setting
from lockstep.checks.gate_records import record_gate_verdict

_SELF_REVIEWERS = frozenset({"self", "builder", "author", "implementer"})
_HEADING = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.MULTILINE)
_ARCHIVE_PREFIX = re.compile(r"^openspec/changes/archive/\d{4}-\d{2}-\d{2}-")


def _canonical_proposal_key(rel: str) -> str:
    """Normalize archived proposal paths back to `openspec/changes/<name>/proposal.md` so receipts survive archive."""
    return _ARCHIVE_PREFIX.sub("openspec/changes/", rel)


def _git(repo: Path, *args: str) -> bytes | None:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return proc.stdout if proc.returncode == 0 else None


def _repo_origin(repo: Path) -> str:
    raw = _git(repo, "remote", "get-url", "origin")
    return re.sub(r"//[^/@]*@", "//", raw.decode(errors="replace").strip()) if raw else str(repo.resolve())


def _store_path() -> Path:
    return Path(os.environ.get("SHIP_STATE_DIR", Path.home() / ".local" / "state" / "ship")) / "intent.jsonl"


def _merge_base(repo: Path, head: str) -> str | None:
    sym = _git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    named = sym.decode().strip() if sym else ""
    for ref in (named, "origin/main", "origin/master"):
        if ref and _git(repo, "rev-parse", "-q", "--verify", ref) is not None:
            if mb := _git(repo, "merge-base", ref, head):
                return mb.decode().strip()
    return None


def changed_proposals(repo: Path, head: str) -> list[str]:
    """Return sorted repo-relative `openspec/changes/**/proposal.md` paths added or modified since merge-base."""
    base = _merge_base(repo, head)
    if base:
        out = _git(repo, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM", f"{base}..{head}", "--", "openspec/changes/")
    else:
        out = _git(repo, "ls-tree", "-r", "-z", "--name-only", head, "--", "openspec/changes/")
    if not out:
        return []
    return sorted(
        rel for rel in out.decode("utf-8", errors="replace").split("\0")
        if rel.startswith("openspec/changes/") and rel.endswith("/proposal.md")
    )


_BARE_FENCE = re.compile(r"^ {0,3}(?:`{3,}[^`]*|~{3,}.*)$")


def _sections(text: str) -> dict[str, str]:
    """Map normalized level-2 Markdown heading names outside fenced code blocks to their stripped body text."""
    raw_lines = text.splitlines()
    plain_lines = outside_fences(text).splitlines()
    headings: list[tuple[int, str]] = []
    for idx, line in enumerate(plain_lines):
        if match := _HEADING.match(line):
            name = re.sub(r"\s*/\s*", " / ", " ".join(match.group(1).strip().lower().split()))
            headings.append((idx, name))
    out: dict[str, str] = {}
    for pos, (start, name) in enumerate(headings):
        end = headings[pos + 1][0] if pos + 1 < len(headings) else len(raw_lines)
        body = [ln for ln in raw_lines[start + 1:end] if not _BARE_FENCE.match(ln)]
        out[name] = "\n".join(body).strip()
    return out


def inspect_proposals(repo: Path, head: str) -> tuple[list[str], list[str], str]:
    """Inspect changed proposals at `head`; return `(proposals, errors, proposals_sha256)`."""
    proposals = changed_proposals(repo, head)
    if not proposals:
        return [], [], ""
    errors: list[str] = []
    digest = hashlib.sha256()
    for key, rel in sorted((_canonical_proposal_key(p), p) for p in proposals):
        blob = _git(repo, "show", f"{head}:{rel}")
        if blob is None:
            errors.append(f"{rel}: cannot read proposal at {head[:12]}")
            continue
        digest.update(b"\0" + key.encode("utf-8") + b"\0" + blob)
        secs = _sections(blob.decode("utf-8-sig", errors="replace"))
        if not secs.get("verbatim request"):
            errors.append(f"{rel}: missing or empty `## Verbatim request` section")
        if not secs.get("shortcuts / left out"):
            errors.append(f"{rel}: missing or empty `## Shortcuts / Left Out` section")
    return proposals, errors, digest.hexdigest()


def _recorded_intent_hashes(origin: str) -> set[str]:
    path = _store_path()
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return set()
    found: set[str] = set()
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("origin") == origin and obj.get("kind") == "read":
            if isinstance(h := obj.get("proposals_sha256"), str) and h:
                found.add(h)
    return found


def _append_receipt(record: dict[str, Any]) -> None:
    target = _store_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    stamped = {**record, "time": datetime.datetime.now().isoformat(timespec="seconds")}
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(stamped) + "\n")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add intent-gate options to `ship` (`--by` is shared with `privacy_gate`)."""
    parser.add_argument(
        "--record-intent-check",
        metavar="SHA",
        help="record that an independent reviewer verified OpenSpec proposal intent alignment at SHA, and ship nothing",
    )
    parser.add_argument(
        "--intent-override",
        metavar="REASON",
        help="bypass intent-check refusal for OpenSpec proposals; the reason is recorded",
    )


def record_command(
    repo: Path, sha: str, by: str | None, say: Callable[[str], None], fail: Callable[[str], int]
) -> int:
    """Run `ship --record-intent-check SHA --by REVIEWER`: validate proposal sections and store receipt."""
    if not sha or not sha.strip():
        return fail("--record-intent-check needs a commit SHA")
    resolved = _git(repo, "rev-parse", "-q", "--verify", f"{sha.strip()}^{{commit}}")
    if resolved is None:
        return fail(f"cannot resolve commit {sha!r}")
    commit = resolved.decode().strip()
    reviewer = (by or "").strip()
    if not reviewer or reviewer.lower() in _SELF_REVIEWERS:
        return fail("--record-intent-check requires --by with an independent reviewer name (not self/builder)")
    proposals, errors, content_hash = inspect_proposals(repo, commit)
    if not proposals:
        return fail(f"no added or modified openspec/changes/**/proposal.md found at {commit[:12]}")
    if errors:
        return fail("cannot record intent check; fix proposal sections first:\n  " + "\n  ".join(errors))
    try:
        _append_receipt({
            "kind": "read",
            "origin": _repo_origin(repo),
            "commit": commit,
            "proposals": proposals,
            "proposals_sha256": content_hash,
            "by": reviewer,
        })
    except OSError as exc:
        return fail(f"the intent check was not recorded: {exc}")
    say(f"ship: recorded intent check for {commit[:12]} ({content_hash[:12]}) covering {len(proposals)} proposal(s) by {reviewer}; exit status 0")
    return 0


def _evaluate(repo: Path, head: str) -> tuple[list[str], list[str], str]:
    """Return `(proposals, problems, content_hash)` including missing cold-read receipt check."""
    proposals, errors, content_hash = inspect_proposals(repo, head)
    if not proposals:
        return [], [], ""
    problems = list(errors)
    if not problems and content_hash not in _recorded_intent_hashes(_repo_origin(repo)):
        problems.append(
            f"added/modified proposal(s) ({', '.join(proposals[:5])}) have no recorded independent intent check; "
            f"run a cold-read reviewer and then `ship --record-intent-check {head} --by <reviewer>`"
        )
    return proposals, problems, content_hash


def _resolve_refusal(
    repo: Path,
    head: str,
    proposals: list[str],
    problems: list[str],
    content_hash: str,
    override: str | None,
    say: Callable[[str], None],
) -> str | None:
    if not proposals:
        return None
    if not problems:
        say(f"ship: intent check passed for {len(proposals)} proposal(s) ({content_hash[:12]})")
        return None
    if override and override.strip():
        try:
            _append_receipt({
                "kind": "override",
                "origin": _repo_origin(repo),
                "commit": head,
                "proposals": proposals,
                "proposals_sha256": content_hash,
                "reason": override.strip(),
                "problems": problems,
            })
        except OSError as exc:
            return "intent check failed:\n  " + "\n  ".join(problems) + f"\nThe override could not be recorded: {exc}"
        say(f"ship: intent check overridden ({override.strip()})")
        return None
    return "intent check failed:\n  " + "\n  ".join(problems)


def refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None:
    """Return refusal message for changed OpenSpec proposals lacking required sections or receipt, or None."""
    proposals, problems, content_hash = _evaluate(repo, head)
    return _resolve_refusal(repo, head, proposals, problems, content_hash, override, say)


def check_gate(run: Any, repo: Path, head: str, override: str | None) -> str | None:
    """Run the configurable `planning.intent_check` gate from the default branch and record its verdict."""
    try:
        mode = planning_setting(repo, "intent_check")
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    if mode == "off":
        run.say("ship: intent check: off (lockstep.yaml planning.intent_check: off)")
        record_gate_verdict(run.log, repo, "intent check", mode, "off", None, on_error=run.write)
        return None
    proposals, problems, content_hash = _evaluate(repo, head)
    if not proposals:
        reason = "no OpenSpec proposal added or modified"
        run.say(f"ship: intent check: skipped ({reason})")
        record_gate_verdict(run.log, repo, "intent check", mode, "skipped", reason, on_error=run.write)
        return None
    problem = _resolve_refusal(repo, head, proposals, problems, content_hash, override, run.say)
    if problem is None:
        outcome = "warn" if problems and override and override.strip() else "pass"
        verdict_reason = f"override: {override.strip()}" if outcome == "warn" and override else None
        record_gate_verdict(run.log, repo, "intent check", mode, outcome, verdict_reason, on_error=run.write)
        return None
    if mode == "warn":
        run.say(f"ship: warning: intent check: {problem}; not refused (lockstep.yaml planning.intent_check: warn)")
        record_gate_verdict(run.log, repo, "intent check", mode, "warn", problem, on_error=run.write)
        return None
    record_gate_verdict(run.log, repo, "intent check", mode, "refuse", problem, on_error=run.write)
    return f"{problem}; nothing was pushed"
