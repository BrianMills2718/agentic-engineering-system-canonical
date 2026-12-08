"""Require the prior-art record before code: the edit hook refuses code writes, and ship checks commit order.

Brian, 2026-12-08 ("2 i aprpve"): the record is required when the OpenSpec proposal is written, before any code,
and ship then only confirms it was committed before the change's first code commit. Which change needs a record,
and whether a record is decided, come from `prior_art.py`; this module adds only the timing.

Implements: lockstep-guard/the-edit-hook-refuses-code-until-the-proposal-records-its-prior-art-search
Implements: ship/ship-confirms-the-prior-art-record-came-before-the-change-s-code

Requirement text (generated):
    lockstep-guard/the-edit-hook-refuses-code-until-the-proposal-records-its-prior-art-search: When
        an agent writes a code file (through the Edit/Write tools or a shell write the hook can
        parse) in a repository where an unarchived OpenSpec change needs a prior-art record (by the
        rules of `src/lockstep/prior_art.py`: dated on or after its start date and adding a
        requirement) and has no decided record committed at HEAD, the edit hook SHALL refuse the
        write when `checks.prior-art` is `block` (the default), let it through with a warning and
        log `would_block` when it is `warn`, and skip this check when it is `off`. The message SHALL
        name each change lacking a record and say where to record it. A code file is any file
        outside `openspec/` and `generated/` whose suffix is not `.md`, `.txt` or `.rst`; writes to
        other files SHALL not be checked, so the proposal and its record can be written first.
    ship/ship-confirms-the-prior-art-record-came-before-the-change-s-code: After Lockstep's
        prior-art check passes, `ship` SHALL refuse the merge (inside the same `checks.prior-art`
        gate, so `warn` warns and `off` skips) when a change in the merge that needs a record had
        its record first committed later than the first non-merge commit in the merge (merge base to
        HEAD) that touches a code file (as the edit hook defines it). The record is present at a
        commit when `prior-art.json` exists in the change's folder (unarchived, or archived as
        `openspec/changes/archive/<date>-<name>/`) or its `proposal.md` has a `## Prior art` section
        naming a decision. A record present at the merge base, or first committed in the same commit
        as the first code change, SHALL pass. The refusal SHALL name the change and both commits.
"""
import json
import re
import subprocess
from pathlib import Path

from lockstep import prior_art

DOC_DIRS = ("openspec/", "generated/")
DOC_SUFFIXES = {".md", ".txt", ".rst"}
CHANGES = "openspec/changes/"


def is_code(rel: str) -> bool:
    """True for a file the record must come before: anything outside `openspec/`/`generated/` that is not prose."""
    return not rel.startswith(DOC_DIRS) and Path(rel).suffix.lower() not in DOC_SUFFIXES


def _needs_record(change: Path) -> bool:
    if not prior_art.adds_requirement(change):
        return False
    created = prior_art.created_date(change)
    return created is None or created >= prior_art.ENFORCED_FROM


def _missing(root: Path) -> list[str]:
    """What is wrong with each unarchived change that needs a record and lacks a decided, committed one."""
    pending = [c for c in prior_art.changes_in(root, None) if _needs_record(c)]
    if not pending:
        return []
    from jsonschema import Draft202012Validator
    validator = Draft202012Validator(json.loads(prior_art.SCHEMA.read_text(encoding="utf-8")))
    found: list[str] = []
    for change in pending:
        rel = change.relative_to(root).as_posix()
        found += prior_art.problems(change, root, validator) or (
            [] if _present(root, "HEAD", (rel,)) else
            [f"{change.name}: commit the prior-art record before writing code (git add {rel} && git commit), "
             "so ship sees it came first"])
    return found


def edit_refusal(root: Path, rels: list[str]) -> tuple[str, str] | None:
    """`(mode, reason)` when writing these files is code written before a change's record, else None (also when off)."""
    from lockstep.checks.config import ConfigError, check_setting
    base = root / CHANGES
    if not any(is_code(rel) for rel in rels) or not base.is_dir() or not any(
            d.is_dir() and d.name != "archive" for d in base.iterdir()):
        return None
    note = ""
    try:
        mode = check_setting(root, "prior-art")
    except ConfigError as exc:
        mode, note = "block", f" (lockstep.yaml on the default branch is unreadable, so this blocks: {exc})"
    if mode == "off" or not (found := _missing(root)):
        return None
    return mode, ("Write and commit the prior-art record before any code (Brian, 2026-12-08: the search for existing "
                  "tools comes with the proposal, not after the build). " + "; ".join(found) + note)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _present(repo: Path, commit: str, folders: tuple[str, ...]) -> bool:
    """True when the record exists at `commit` in one of `folders`: `prior-art.json`, or a decided `## Prior art`."""
    for folder in folders:
        if _git(repo, "cat-file", "-e", f"{commit}:{folder}/prior-art.json").returncode == 0:
            return True
        text = _git(repo, "show", f"{commit}:{folder}/proposal.md").stdout
        if m := prior_art._PRIOR_ART_HEADING.search(text):
            body = re.split(r"^##\s", text[m.end():], maxsplit=1, flags=re.M)[0]
            if prior_art._DECISION_LINE.search(body) and not prior_art._UNDECIDED.search(body):
                return True
    return False


def _files(repo: Path, commit: str) -> list[str]:
    out = _git(repo, "diff-tree", "-z", "--no-commit-id", "-r", "--name-only", commit).stdout
    return [p for p in out.split("\0") if p]


def order_refusal(repo: Path, base: str) -> str | None:
    """Why a change's record was committed after the merge's first code commit, or None when every record came first."""
    if not base:
        return None
    listed = _git(repo, "rev-list", "--reverse", "--no-merges", f"{base}..HEAD")
    if listed.returncode != 0:
        return f"cannot read the branch history from {base[:9]} to check the prior-art record's timing: {listed.stderr.strip()}"
    commits = listed.stdout.split()
    first_code = next((c for c in commits if any(is_code(p) for p in _files(repo, c))), None)
    if first_code is None:
        return None
    touched = _git(repo, "diff", "--name-only", base, "HEAD", "--", CHANGES).stdout.splitlines()
    folders = {"/".join(p.split("/")[:4 if p.startswith(CHANGES + "archive/") else 3]) for p in touched}
    problems = []
    for folder in sorted(folders):
        if not (repo / folder).is_dir() or folder.endswith("/archive") or not _needs_record(repo / folder):
            continue
        name = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", folder.rsplit("/", 1)[1])
        candidates = (CHANGES + name, folder)
        stamp = next((c for c in [base, *commits] if _present(repo, c, candidates)), None)
        if stamp is not None and stamp != base and commits.index(stamp) > commits.index(first_code):
            problems.append(f"{name}: its prior-art record was first committed in {stamp[:9]}, after the first code "
                            f"commit {first_code[:9]}; squash the branch into one commit "
                            f"(git reset --soft {base[:9]} && git commit) and ship again")
    return "; ".join(problems) or None
