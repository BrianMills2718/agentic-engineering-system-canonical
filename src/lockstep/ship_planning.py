"""Shared planning helpers for `ship`: default check, environment, merge base, one-page-plan reading.

Implements: ship/check-every-one-page-plan-a-merge-adds-or-changes

Requirement text (generated):
    ship/check-every-one-page-plan-a-merge-adds-or-changes: A one-page plan is a `.md` file
        committed under `docs/plans/` that carries the line `Plan size: small`. Text inside a fenced
        code block is a quotation, not the page's own: the marker line, the headings and the read
        line count only outside code blocks. Before the planning gate and the check run,
        `scripts/ship.py` SHALL check every one-page plan that the merge (from the merge base with
        the default branch to HEAD) adds, changes or renames, whatever characters its file name
        holds; when no merge base is found it SHALL check every committed one-page plan. A one-page
        plan is complete when it has the five headings `## Goal`, `## How Brian judges it`, `## Cost
        and time`, `## Scoring fixed beforehand` and `## What already exists`, at most 150 lines,
        and a line that starts `Independent read: <YYYY-MM-DD>, pass` with a real date; when the
        page has more than one line that starts `Independent read:`, the last one counts. A page
        that starts with a byte-order mark or holds bytes that are not UTF-8 SHALL be checked, not
        skipped. ship SHALL refuse the merge, with nothing pushed, when a page it checked is not
        complete, naming the page, each thing it lacks and the rule; no exception for a plan repair
        or an upkeep-only change SHALL let that page merge. For each complete page it SHALL print
        and log one line naming it. Under this requirement ship SHALL not refuse a merge for a plan
        page that lacks the line `Plan size: small`, for a one-page plan the merge does not touch,
        or for one the merge deletes.
"""

from __future__ import annotations

import datetime
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from lockstep.gitio import default_branch, git_or_empty as _git_read

PLANS_DIR = "docs/plans/"
SMALL_PLAN = re.compile(r"^Plan size:[ \t]*small[ \t]*$", re.M)
SMALL_PLAN_PARTS = ("Goal", "How Brian judges it", "Cost and time", "Scoring fixed beforehand", "What already exists")
SMALL_PLAN_LINES = 150
SMALL_PLAN_READ = re.compile(r"^Independent read:.*$", re.M)
SMALL_PLAN_PASS = re.compile(r"Independent read:[ \t]*(\d{4}-\d{2}-\d{2}),[ \t]*pass\b")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SMALL_PLAN_READ_FORM = "Independent read: <YYYY-MM-DD>, pass (<who read it, and what was fixed>)"

class _Unavailable(str):
    """A planning-gate refusal that is not a plan verdict (no validator to run); `warn` still refuses it."""


class _Skipped(str):
    """A planning gate that did not run because nothing applicable changed; recorded as `skipped`, not `pass`."""


def merge_base(repo: Path) -> str:
    """The commit where this branch left the default branch, or "" when git cannot say."""
    return _git_read(repo, "merge-base", "HEAD", default_branch(repo))


def outside_fences(text: str) -> str:
    """Return text without its fenced code blocks: a page that quotes the format in a code block is not using it."""
    kept, fence = [], ""
    for line in text.splitlines():
        mark = FENCE.match(line)
        if not fence:
            if mark:
                fence = mark.group(1)
            else:
                kept.append(line)
        elif mark and mark.group(1).startswith(fence) and not line.strip().strip(fence[0]):
            fence = ""
    return "\n".join(kept)


def passing_read(text: str) -> bool:
    """Whether the last `Independent read:` line records a pass on a real date (a later read replaces an earlier one)."""
    reads = SMALL_PLAN_READ.findall(text)
    found = SMALL_PLAN_PASS.match(reads[-1]) if reads else None
    if not found:
        return False
    try:
        datetime.date.fromisoformat(found.group(1))
    except ValueError:
        return False
    return True


def one_page_plan_gaps(text: str) -> list[str] | None:
    """Return what a one-page plan lacks ([] when it is complete), or None when the page does not call itself small.

    The marker line, the headings and the read line count only outside fenced code blocks; the length is the whole file's.
    """
    own = outside_fences(text)
    if not SMALL_PLAN.search(own):
        return None
    gaps = [f"the heading `## {part}`" for part in SMALL_PLAN_PARTS
            if not re.search(rf"^## {re.escape(part)}[ \t]*$", own, re.M)]
    lines = len(text.splitlines())
    if lines > SMALL_PLAN_LINES:
        gaps.append(f"a length of at most {SMALL_PLAN_LINES} lines (it has {lines})")
    if not passing_read(own):
        gaps.append(f"the line `{SMALL_PLAN_READ_FORM}` recording an independent read that passed")
    return gaps


def committed_plan_pages(repo: Path) -> list[str]:
    """Every .md file git tracks under docs/plans/. A page git ignores is not on GitHub for Brian to read, so it does not count."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", PLANS_DIR], capture_output=True, text=True)
    return sorted(path for path in listed.stdout.split("\0") if path.endswith(".md")) if listed.returncode == 0 else []


def one_page_plans(repo: Path, paths: list[str] | None = None) -> dict[str, list[str]]:
    """Return {page: what it lacks} for the one-page plans among paths (default: every committed .md under docs/plans/).

    A byte-order mark is dropped and bytes that are not UTF-8 are replaced, so such a page is checked, not skipped.
    """
    if paths is None:
        paths = committed_plan_pages(repo)
    found = {}
    for path in paths:
        try:
            gaps = one_page_plan_gaps((repo / path).read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            continue
        if gaps is not None:
            found[path] = gaps
    return found


def incomplete_pages(pages: dict[str, list[str]]) -> str:
    """Name each incomplete one-page plan and what it lacks, for a refusal."""
    return "; ".join(f"{page} lacks {', '.join(gaps)}" for page, gaps in pages.items() if gaps)


DEFAULT_CHECK = "make check"

ENVIRONMENTS = [  # (files that call for it, what it creates, the command that creates it, only for a Makefile check)
    (("uv.lock", "pyproject.toml"), ".venv", ["uv", "sync", "--all-extras"], True),
    (("package-lock.json",), "node_modules", ["npm", "ci"], False),
]


def is_makefile_check(check: str) -> bool:
    """True when the check is a `make` command, which is the repository's own Makefile check."""
    try:
        words = shlex.split(check)
    except ValueError:
        return False
    while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0]):  # leading VAR=value words
        words = words[1:]
    return bool(words) and words[0] == "make"


def prepare_environment(run: Any, repo: Path, check: str = DEFAULT_CHECK) -> str | None:
    """Prepare .venv (via `uv sync --all-extras` for a Makefile check) and missing node_modules; return error or None."""
    for markers, made, cmd, makefile_only in ENVIRONMENTS:
        if not any((repo / m).is_file() for m in markers):
            continue
        existed = (repo / made).exists()
        if not makefile_only and existed:
            continue
        if makefile_only and not is_makefile_check(check):
            if not existed:
                run.say(f"ship: environment `{' '.join(cmd)}` skipped: the check `{check}` is not a Makefile check")
            continue
        result = run.step(f"environment `{' '.join(cmd)}`", cmd)
        if result.returncode != 0:
            print("\n".join((result.stdout + result.stderr).rstrip().splitlines()[-15:]))
            leftover = repo / made
            if not existed and leftover.is_dir() and not leftover.is_symlink():
                shutil.rmtree(leftover)
                run.write(f"ship: removed the {made} that the failed `{' '.join(cmd)}` left behind")
            return f"`{' '.join(cmd)}` exited {result.returncode}"
    return None
