#!/usr/bin/env python3
"""Refuse a commit when a listed ask has no written requirement behind it and no quoted, dated cut.

Brian, 2026-11-28 ("yes"): requirements he gave in chat sat in a document nothing checked, the spec omitted the main
one, and the tests passed. Rule: agents/topics/criteria-and-status.md; Policy `requirements-list-covered`.

A project declares lists in its root criteria-list.json (top-level keys, and each entry of "lists"); only a list with
"coverage": true is checked, and a folder with none passes silently. A row is
{"id", "criterion": their words, "source": where said, "covered_by": ["<capability>/<requirement>"]} or, instead of
covered_by, {"cut": {"quote", "date": "YYYY-MM-DD"}}. A row at the base revision may be dropped or reworded only with
a new "cut" or "changed" record of that shape; a row already cut there may be removed. No text is judged for meaning: whether a requirement really says what
the row asks is the pre-build review's job.

The requirement ID rule (capability, then the heading as lowercase words joined by hyphens) is Lockstep's
`lockstep.openspec_text.requirement_slug`. Moved from code2-workspace scripts/ on 2026-12-08 so ship can run it at merge
time without a private checkout.

Usage: lockstep criteria-coverage [--repo DIR] [--list FILE] [--base REF]
Exit 0 pass, 1 refuse, 2 cannot run (including a named --base that is not a commit). Writes nothing.

Implements: ship/coverage-is-opted-into-for-each-list,
    ship/every-listed-item-has-a-written-requirement-or-an-approved-cut,
    ship/a-recorded-item-is-not-dropped-or-reworded-silently

Requirement text (generated):
    ship/coverage-is-opted-into-for-each-list: A project's root `criteria-list.json` SHALL be able
        to declare more than one list: the list in its top-level keys and each entry of its `lists`
        array. `lockstep criteria-coverage` (`src/lockstep/criteria_coverage.py`) SHALL check only a
        list that has `"coverage": true`, and SHALL exit 0 and print nothing in a folder with no
        `criteria-list.json` or no such list. With `--repo DIR --list FILE` it SHALL check that rows
        file against that folder's specs whether or not it is declared, writing nothing. A `--base`
        that does not resolve to a commit SHALL exit 2, never pass.
    ship/every-listed-item-has-a-written-requirement-or-an-approved-cut: For each checked list the
        check SHALL exit 1, naming the file and row id, unless each row has an id unique in its
        list, its `criterion` words, where they were said (`source` or `said`), and either
        `covered_by`, a non-empty array of `<capability>/<requirement>` IDs each defined by a `###
        Requirement:` heading in `openspec/specs/<capability>/spec.md` or in an open change's spec
        delta, or `cut`, an object with a non-empty `quote` and a `YYYY-MM-DD` `date`. A heading in
        a code fence, in an archived change or under `## REMOVED Requirements` SHALL NOT count, and
        a requirement an open change removes SHALL NOT count. A list with no rows, or a list file
        that is missing or not valid JSON, SHALL fail. The check SHALL NOT judge what any text
        means.
    ship/a-recorded-item-is-not-dropped-or-reworded-silently: In declaration mode the check SHALL
        compare the checked rows with those at the base revision (`HEAD`, or `--base REF`) and exit
        1 for a row whose id and words are no longer in any checked list, including a list whose
        `coverage` was turned off or removed, unless the row with that id in the same file carries a
        `cut` or `changed` record (quote and date) that the base row did not. A row that already
        carried a valid `cut` at the base MAY be removed, which is how a list is retired.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

from lockstep.openspec_text import requirement_slug

DECLARATION = "criteria-list.json"


def git_env() -> dict[str, str]:
    """The environment without the GIT_ variables a hook exports, so `git -C` reads the folder it is given."""
    return {k: v for k, v in os.environ.items()
            if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR")}


def _git(repo, *args):
    """Output of a git command in repo, or None when it fails."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=git_env())
    return done.stdout if done.returncode == 0 else None


def _checked_lists(decl):
    """The declared lists that opted into coverage, from the top-level keys and the "lists" array."""
    return [d for d in [decl, *decl.get("lists", [])] if isinstance(d, dict) and d.get("coverage") is True]


def _read_rows(read, rel):
    """The rows of one list file, through `read` (a path to its text)."""
    data = json.loads(read(rel))
    rows = data.get("entries") or data.get("rows") or []
    if not all(isinstance(r, dict) for r in rows):
        raise ValueError("a row is not an object")
    return rows


def _requirement_ids(repo):
    """IDs defined by the specs and open changes, less those an open change removes."""
    base = repo / "openspec"
    specs = [(p, False) for p in sorted(base.glob("specs/*/spec.md"))]
    specs += [(p, True) for p in sorted(base.glob("changes/*/specs/**/spec.md"))
              if p.relative_to(base).parts[1] != "archive"]
    found, removed_ids = set(), set()
    for path, delta in specs:
        fenced = removed = False
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lstrip().startswith(("```", "~~~")):
                fenced = not fenced
            elif fenced:
                continue
            elif line.startswith("## "):
                removed = delta and line[3:].strip().upper().startswith("REMOVED")
            elif line.startswith("### Requirement:"):
                name = line.split(":", 1)[1]
                slug = requirement_slug(name)  # a heading's ID, not its meaning
                (removed_ids if removed else found).add(f"{path.parent.name}/{slug}")
    return found - removed_ids


def _quoted(record):
    """True when record holds a non-empty quote and a YYYY-MM-DD date."""
    if not isinstance(record, dict) or not _text_of(record.get("quote")):
        return False
    day = _text_of(record.get("date"))
    try:
        return len(day) == 10 and bool(datetime.date.fromisoformat(day))
    except ValueError:
        return False


def _text_of(value):
    """A stripped string, or "" for anything else."""
    return value.strip() if isinstance(value, str) else ""


def _row_problems(row, known):
    """What is wrong with one row (empty when it is fine)."""
    out = []
    if not _text_of(row.get("criterion")):
        out.append("no `criterion` (their words)")
    if not (_text_of(row.get("source")) or _text_of(row.get("said"))):
        out.append("no `source` (where they said it)")
    for key in ("cut", "changed"):
        if key in row and not _quoted(row[key]):
            out.append(f"`{key}` needs their `quote` and a `date` (YYYY-MM-DD)")
    if "cut" in row:
        return out
    covered = row.get("covered_by")
    if not isinstance(covered, list) or not covered:
        return out + ["no `covered_by` requirement and no `cut`"]
    return out + [f"`covered_by` names no requirement in openspec/: {c!r}" for c in covered
                  if not isinstance(c, str) or c not in known]


def _check_list(repo, files, known):
    """(problems, rows as (file, row)) for the rows of one list."""
    problems, rows, seen = [], [], set()
    for rel in files:
        try:
            got = _read_rows(lambda r: (repo / r).read_text(encoding="utf-8"), rel)
        except (OSError, ValueError, TypeError, AttributeError) as err:
            problems.append(f"{rel}: cannot read this list file ({type(err).__name__})")
            continue
        for row in got:
            ident = _text_of(row.get("id"))
            label = f"{rel}: {ident or '(no id)'}"
            if not ident:
                problems.append(f"{label}: no `id`")
            elif ident in seen:
                problems.append(f"{label}: id used twice")
            seen.add(ident)
            problems += [f"{label}: {p}" for p in _row_problems(row, known)]
            rows.append((rel, row))
    if not rows and not problems:
        problems.append(f"{', '.join(files) or DECLARATION}: the list has no rows")
    return problems, rows


def _base_rows(repo, base):
    """The checked rows as (file, row) at the base revision; unreadable ones are skipped."""
    show = lambda rel: _git(repo, "show", f"{base}:./{rel}") or ""  # noqa: E731  # one-line reader kept beside its only use
    try:
        lists = _checked_lists(json.loads(show(DECLARATION)))
    except (ValueError, AttributeError, TypeError):
        return []
    rows = []
    for decl in lists:
        for rel in decl.get("files", []):
            try:
                rows += [(rel, r) for r in _read_rows(show, rel)]
            except (ValueError, TypeError, AttributeError):
                pass
    return rows


def _dropped(old, new):
    """Rows of `old`, not already cut, that are gone or reworded in `new` without a new `cut` or `changed` record."""
    words = lambda r: (_text_of(r.get("id")), _text_of(r.get("criterion")))  # noqa: E731  # one-line key kept beside its only use
    present = {words(r) for _, r in new}
    problems = []
    for rel, row in old:
        if words(row) in present or _quoted(row.get("cut")):
            continue
        ident = words(row)[0]
        recorded = any(f == rel and words(r)[0] == ident
                       and any(_quoted(r.get(k)) and r.get(k) != row.get(k) for k in ("cut", "changed"))
                       for f, r in new)
        if not recorded:
            problems.append(f"{rel}: {ident}: dropped, reworded or no longer coverage-checked; keep the row and record "
                            "`cut` or `changed` with their quote and date")
    return problems


def main(argv: list[str] | None = None) -> int:
    """Run the check and return its exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".", help="project folder (default: the current one)")
    parser.add_argument("--list", help="check this rows file, declared or not (relative to --repo, or absolute)")
    parser.add_argument("--base", help="revision a row may not be dropped from (default: HEAD)")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"criteria-coverage: no such folder: {repo}", file=sys.stderr)
        return 2
    if args.base is not None and _git(repo, "rev-parse", "--verify", "--quiet", f"{args.base}^{{commit}}") is None:
        print(f"criteria-coverage: no such revision: {args.base}", file=sys.stderr)
        return 2
    old = []
    if args.list:
        if not (repo / args.list).is_file():
            print(f"criteria-coverage: no such list file: {repo / args.list}", file=sys.stderr)
            return 2
        groups = [[args.list]]
    else:
        old = _base_rows(repo, args.base or "HEAD")
        path = repo / DECLARATION
        try:
            decl = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            groups = [list(d.get("files", [])) for d in _checked_lists(decl)]
        except (OSError, ValueError, AttributeError, TypeError) as err:
            print(f"criteria-coverage: refused: {DECLARATION} cannot be read ({type(err).__name__})", file=sys.stderr)
            return 1
    if not groups and not old:
        return 0
    known = _requirement_ids(repo)
    problems, rows = [], []
    for files in groups:
        got_problems, got_rows = _check_list(repo, files, known)
        problems += got_problems
        rows += got_rows
    problems += _dropped(old, rows)
    cut = sum("cut" in r for _, r in rows)
    if problems:
        print(f"criteria-coverage: refused, {len(problems)} problem(s) in {len(rows)} row(s) of {len(groups)} list(s):",
              file=sys.stderr)
        print("\n".join(f"  {p}" for p in problems), file=sys.stderr)
        print("Each row needs `covered_by` naming a requirement (<capability>/<heading-as-slug>) or `cut` with their "
              "quoted words and date. Rule: ~/code2/workspace/agents/topics/criteria-and-status.md", file=sys.stderr)
        return 1
    print(f"criteria-coverage: {len(rows)} row(s) in {len(groups)} list(s): {len(rows) - cut} covered, {cut} cut")
    return 0


if __name__ == "__main__":
    sys.exit(main())
