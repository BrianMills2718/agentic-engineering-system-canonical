#!/usr/bin/env python3
"""Refuse an OpenSpec change that adds a requirement but has no decided prior-art record.

Brian, 2026-11-17: "every cpaability/featuer shoul dhave a prior art search so that we are only buidling what
we need to. that needs to be ienforced. the cost is weeks/months workign ont his and nto really making any
progress because nothing is anything mroe than text"

A change needs an inline `## Prior art` section in `proposal.md` (with `Decision: adopt|combine|fork|modify|build`
and candidate/rationale prose) or a `prior-art.json` in its folder when it is `openspec/changes/<name>/` (under `archive/` only when
`--files` names it),
its `.openspec.yaml` `created` date is on or after `--since` (a missing or unreadable date falls back to the
date git first committed a file in the change folder; a change with neither counts as needing one), and a `specs/**/spec.md` in it has a line that is exactly `## ADDED Requirements`.
This script only decides which changes need a record; every rule about the record's content is in
`prior-art.schema.json` (beside this file) and is applied with the `jsonschema` package.

Usage: lockstep check prior-art, or prior_art.py [--repo DIR] [--since YYYY-MM-DD] [--files PATH ...]
Exit 0 when no change fails, 1 when any fails, 2 when it cannot run. Run it without the package installed:
uv run --no-project --with jsonschema python src/lockstep/prior_art.py

Ported from code2-workspace scripts/prior_art_check.py at ec500633 (2026-11-20) so the check is public and `ship`
can run it on any machine (docs/planning/minimal-core-2026-11-20.md, section 7). Standard library plus jsonschema
only, so it runs as a plain file.

Status: Active in verify and ship; runs only when a branch adds new OpenSpec requirements.

Implements: prior-art/a-candidate-cannot-be-left-undecided-and-the-decision-must-follow-from-the-candidates
Implements: prior-art/a-change-that-adds-a-requirement-carries-a-prior-art-record
Implements: prior-art/only-a-change-that-adds-a-requirement-from-the-start-date-needs-a-record

Requirement text (generated):
    prior-art/a-candidate-cannot-be-left-undecided-and-the-decision-must-follow-from-the-candidates:
        `src/lockstep/prior-art.schema.json` SHALL state every rule about the record's content, and
        the check SHALL apply it with the `jsonschema` package, not with rules written again in
        Python: each candidate's verdict is one of adopt, combine, fork or reject; the search lists
        at least one place in our own work and one outside it; a decision of adopt, combine or fork
        needs a candidate with that verdict; a decision of build needs a non-empty gap and every
        candidate rejected.
    prior-art/a-change-that-adds-a-requirement-carries-a-prior-art-record:
        `src/lockstep/prior_art.py` (`lockstep check prior-art`) SHALL fail (exit 1) for each
        unarchived OpenSpec change that needs a record and has neither a valid `prior-art.json` nor
        a decided inline `## Prior art` section in `proposal.md`, naming the change and where to
        record it, and for a `prior-art.json` that is not valid JSON or that breaks
        `src/lockstep/prior-art.schema.json`, printing each violation with its place in the file. An
        inline `## Prior art` section in `proposal.md` SHALL pass when it contains at least one
        substantive line naming a decision (`adopt`, `combine`, `fork`, `modify`, or `build`) and
        SHALL fail when empty, placeholder (`TBD`/`TODO`), or undecided (`not yet evaluated`). It
        SHALL exit 0 when every change that needs a record passes.
    prior-art/only-a-change-that-adds-a-requirement-from-the-start-date-needs-a-record: The check
        SHALL require a record only for a change whose date is on or after `--since` (default
        2026-11-18) and whose spec deltas hold a line exactly `## ADDED Requirements`. A change's
        date is its `.openspec.yaml` `created` date; when that is missing or unreadable, it is the
        date git first committed a file in the change folder; a change with neither counts as
        needing a record. Without `--files` it SHALL look only at unarchived changes. With `--files`
        it SHALL look only at the changes those paths belong to, archived
        (`openspec/changes/archive/<name>/`) or not. It SHALL print one summary line with counts and
        exit 2 when it cannot run.
"""
import argparse
import importlib.resources
import json
import re
import subprocess
import sys
from pathlib import Path

ENFORCED_FROM = "2026-11-18"
SCHEMA = (
    p if (p := Path(__file__).resolve().parent.parent / "prior-art.schema.json").is_file()
    else Path(str(importlib.resources.files("lockstep").joinpath("prior-art.schema.json")))
)
RUN_HINT = "uv run --no-project --with jsonschema python " + str(Path(__file__).resolve())


def changes_in(repo: Path, files: list[str] | None) -> list[Path]:
    """Return the change folders to look at: every unarchived one, or those the given paths belong to, archived or not."""
    base = repo / "openspec" / "changes"
    if files is None:
        return sorted(d for d in base.iterdir() if d.is_dir() and d.name != "archive")
    found = set()
    for f in files:
        p = Path(f)
        try:
            parts = (p.resolve().relative_to(repo.resolve()) if p.is_absolute() else p).parts
        except ValueError:
            continue
        if len(parts) >= 4 and parts[:2] == ("openspec", "changes") and parts[2] != "archive":
            if (base / parts[2]).is_dir():
                found.add(base / parts[2])
        elif len(parts) >= 5 and parts[:3] == ("openspec", "changes", "archive"):
            # An archived change counts only when named: `ship` checks a merge after its change was archived.
            if (base / "archive" / parts[3]).is_dir():
                found.add(base / "archive" / parts[3])
    return sorted(found)


def first_commit_date(change: Path) -> str | None:
    """Return the date git first committed a file in the change folder, or None when it never did."""
    try:
        out = subprocess.run(["git", "-C", str(change), "log", "--diff-filter=A", "--format=%cs", "--", "."],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    dates = out.stdout.split() if out.returncode == 0 else []
    return min(dates) if dates else None


def created_date(change: Path) -> str | None:
    """Return the change's `created` date, else git's first commit date, or None when it has neither."""
    try:
        text = (change / ".openspec.yaml").read_text(encoding="utf-8")
    except OSError:
        text = ""
    m = re.search(r"^created:\s*['\"]?(\d{4}-\d{2}-\d{2})", text, re.M)
    return m.group(1) if m else first_commit_date(change)


def adds_requirement(change: Path) -> bool:
    """Return True when a spec delta in the change has a line exactly `## ADDED Requirements`."""
    for spec in (change / "specs").glob("**/spec.md"):
        try:
            if "## ADDED Requirements" in spec.read_text(encoding="utf-8").splitlines():
                return True
        except OSError:
            continue
    return False


def where(error) -> str:
    """Return the place of a schema violation in plain words."""
    return "the record" if not error.absolute_path else "the record, at " + " > ".join(str(p) for p in error.absolute_path)


_PRIOR_ART_HEADING = re.compile(r"^##\s+Prior\s+art\s*$", re.MULTILINE | re.IGNORECASE)
_DECISION_LINE = re.compile(r"\bdecision[*`]*\s*:[*`\s]*\b(adopt|combine|fork|modify|build)\b", re.IGNORECASE)
_UNDECIDED = re.compile(r"\b(?:tbd|todo|not yet evaluated|undecided|not decided)\b", re.IGNORECASE)


def _inline_prior_art_problems(change: Path, repo: Path) -> list[str] | None:
    """Validate an inline `## Prior art` section in `proposal.md`; return None if no such section exists."""
    proposal = change / "proposal.md"
    if not proposal.is_file():
        return None
    text = proposal.read_text(encoding="utf-8", errors="replace")
    m = _PRIOR_ART_HEADING.search(text)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##\s+", rest, re.MULTILINE)
    body = (rest[:nxt.start()] if nxt else rest).strip()
    shown = proposal.relative_to(repo).as_posix() if proposal.is_relative_to(repo) else proposal.as_posix()
    if not body or _UNDECIDED.search(body):
        return [f"{change.name}: {shown}: `## Prior art` section is empty or undecided (remove TBD/TODO/not yet evaluated)"]
    dm = _DECISION_LINE.search(body)
    if not dm:
        return [f"{change.name}: {shown}: `## Prior art` section must state an explicit `Decision: adopt|combine|fork|modify|build`"]
    remainder = re.sub(r"[\W_]+", " ", body[:dm.start()] + " " + body[dm.end():]).strip()
    if len(remainder) < 12:
        return [f"{change.name}: {shown}: `## Prior art` section must name at least one candidate or rationale alongside `Decision:`"]
    return []


def problems(change: Path, repo: Path, validator) -> list[str]:
    """Return what is wrong with the change's prior-art record (`prior-art.json` or inline `proposal.md`), or [] when valid."""
    record = change / "prior-art.json"
    shown = record.relative_to(repo).as_posix() if record.is_relative_to(repo) else record.as_posix()
    if not record.is_file():
        inline = _inline_prior_art_problems(change, repo)
        if inline is not None:
            return inline
        return [f"{change.name}: no prior-art record; add a `## Prior art` section to `proposal.md` or create {shown} (schema: {SCHEMA})"]
    try:
        data = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return [f"{change.name}: {shown} is not valid JSON ({err})"]
    return [f"{change.name}: {shown}: {where(e)}: {e.message}" for e in sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.absolute_path)))]


def main(argv: list[str] | None = None) -> int:
    """Check the changes that need a record and return the exit code."""
    ap = argparse.ArgumentParser(description="Refuse a change that adds a requirement but has no prior-art record.")
    ap.add_argument("--repo", default=".", help="repository root (default: the current folder)")
    ap.add_argument("--since", default=ENFORCED_FROM, help=f"first creation date that needs a record (default {ENFORCED_FROM})")
    ap.add_argument("--files", nargs="*", default=None, help="check only the changes these paths belong to")
    args = ap.parse_args(argv)
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        print(f"prior-art: cannot run, the jsonschema package is missing. Run: {RUN_HINT}", file=sys.stderr)
        return 2
    try:
        validator = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    except (OSError, ValueError) as err:
        print(f"prior-art: cannot read {SCHEMA} ({err}). Run: {RUN_HINT}", file=sys.stderr)
        return 2
    repo = Path(args.repo).resolve()
    if not (repo / "openspec" / "changes").is_dir():
        print("prior-art: 0 changes looked at, 0 need a record, 0 passes, 0 fails")
        return 0
    looked = needing = failing = 0
    for change in changes_in(repo, args.files):
        looked += 1
        created = created_date(change)
        if (created is not None and created < args.since) or not adds_requirement(change):
            continue
        needing += 1
        found = problems(change, repo, validator)
        failing += bool(found)
        for line in found:
            print(line)
    print(f"prior-art: {looked} changes looked at, {needing} need a record, {needing - failing} passes, {failing} fails")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
