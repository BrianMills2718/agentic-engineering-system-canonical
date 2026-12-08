"""SHA-bound Cold-Start UX Critic receipt gate for structural frontend UI changes in `ship`.

Inspects files added or modified since the merge base with the default branch for structural
frontend UI source files. When any match, requires a PASS receipt bound to the exact `HEAD`
commit SHA in `$SHIP_STATE_DIR/ui_critic.jsonl` (default `~/.local/state/ship/ui_critic.jsonl`),
recorded via `ship --record-ui-critic <sha> --by <reviewer>`, or an explicit
`--ui-critic-override "<reason>"`. Executes zero LLM or browser calls.

Implements: ship/enforce-sha-bound-cold-start-ux-critic-receipt-for-structural-ui-changes

Requirement text (generated):
    ship/enforce-sha-bound-cold-start-ux-critic-receipt-for-structural-ui-changes: Before running
        the repository check, `ship` SHALL inspect files added or modified since the merge base with
        the default branch (`origin/main..HEAD`, or all tracked files at `HEAD` when no merge base
        exists) for structural frontend UI source files: `*.tsx`, `*.jsx`, `*.vue`, `*.svelte`,
        `ui/src/**/*.js`, `ui/src/**/*.ts`, `workbench/frontend/src/**/*.ts`, or
        `workbench/frontend/src/**/*.js`, excluding test files (`*.test.*`, `*.spec.*`,
        `*.stories.*`, `__tests__/`), style-only files (`*.css`, `*.scss`), and generated type or
        schema files (`types/api.ts`, `openapi.json`, `*.d.ts`). When no structural UI files
        changed, `ship` SHALL print `ship: ui-critic check: skipped (no structural UI files
        changed)` and proceed. When at least one structural UI file changed, `ship` SHALL require a
        recorded Cold-Start UX Critic `PASS` receipt in `$SHIP_STATE_DIR/ui_critic.jsonl` (default
        `~/.local/state/ship/ui_critic.jsonl`) scoped to the repository origin and bound to the
        exact `HEAD` commit SHA, recorded via `ship --record-ui-critic <sha> --by <reviewer>`
        (refusing empty or self-reviewer names `self`, `builder`, `author`, `implementer`). When a
        receipt matches `HEAD`, `ship` SHALL print `ship: ui-critic check: recorded for <short_sha>
        (by <reviewer>)` and proceed; when no receipt matches `HEAD` (including after a new commit
        advances `HEAD` past an earlier receipt), `ship` SHALL block the merge with exit code 1,
        push nothing, and print an actionable message naming the changed UI file count, sample
        paths, `ship --record-ui-critic <head_sha> --by cold-start-ux-critic`, and
        `--ui-critic-override "<reason>"`. Passing `--ui-critic-override "<reason>"` SHALL record
        the override in `ui_critic.jsonl`, log the override, and allow `ship` to proceed.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Any

from lockstep.passed_checks import state_dir

_SELF_REVIEWERS = frozenset({"self", "builder", "author", "implementer"})
_UI_EXTENSIONS = (".tsx", ".jsx", ".vue", ".svelte")
_SCOPED_JS_TS_PREFIXES = ("ui/src/", "workbench/frontend/src/")


def _git(repo: Path, *args: str) -> bytes | None:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    return proc.stdout if proc.returncode == 0 else None


def _origin(repo: Path) -> str:
    raw = _git(repo, "remote", "get-url", "origin")
    return re.sub(r"//[^/@]*@", "//", raw.decode(errors="replace").strip()) if raw else str(repo.resolve())


def _records_file() -> Path:
    return state_dir() / "ui_critic.jsonl"


def _default_merge_base(repo: Path, head: str) -> str | None:
    sym = _git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    candidates = (sym.decode().strip() if sym else "", "origin/main", "origin/master")
    for ref in candidates:
        mb = _git(repo, "merge-base", ref, head) if ref else None
        if mb:
            return mb.decode().strip()
    return None


def is_structural_ui_file(path: str) -> bool:
    """Return True when `path` is a structural frontend UI source file (excluding tests, styles, and generated types)."""
    norm = path.replace("\\", "/").lstrip("./")
    if not norm:
        return False
    parts = PurePosixPath(norm).parts
    name = parts[-1].lower()
    if "__tests__" in parts:
        return False
    if any(marker in name for marker in (".test.", ".spec.", ".stories.")):
        return False
    if name.endswith((".css", ".scss", ".d.ts")) or name == "openapi.json":
        return False
    norm_lower = norm.lower()
    if norm_lower == "types/api.ts" or norm_lower.endswith("/types/api.ts"):
        return False
    if name.endswith(_UI_EXTENSIONS):
        return True
    if name.endswith((".js", ".ts")):
        return any(norm.startswith(prefix) or f"/{prefix}" in norm for prefix in _SCOPED_JS_TS_PREFIXES)
    return False


def changed_ui_files(repo: Path, head: str) -> list[str]:
    """Return sorted repo-relative structural frontend UI files added or modified since the merge base."""
    base = _default_merge_base(repo, head)
    cmd = (
        ("diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM", f"{base}..{head}")
        if base
        else ("ls-tree", "-r", "-z", "--name-only", head)
    )
    out = _git(repo, *cmd)
    if not out:
        return []
    return sorted(rel for rel in out.decode("utf-8", errors="replace").split("\0") if rel and is_structural_ui_file(rel))


def _recorded_reviewer(origin: str, commit: str) -> str | None:
    """Return the latest recorded independent reviewer for exact `commit` in `origin`, or None."""
    try:
        lines = _records_file().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    reviewer: str | None = None
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if (
            isinstance(obj, dict)
            and obj.get("origin") == origin
            and obj.get("kind") == "pass"
            and obj.get("commit") == commit
            and isinstance(by := obj.get("by"), str)
            and by.strip()
        ):
            reviewer = by.strip()
    return reviewer


def _append_receipt(record: dict[str, Any]) -> None:
    target = _records_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    stamped = {**record, "time": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")}
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(stamped) + "\n")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add UI critic gate options to `ship` (`--by` is shared with `privacy_gate`)."""
    parser.add_argument(
        "--record-ui-critic",
        metavar="SHA",
        help="record a Cold-Start UX Critic PASS receipt for exact commit SHA, and ship nothing",
    )
    parser.add_argument(
        "--ui-critic-override",
        metavar="REASON",
        help="bypass UI critic gate refusal for structural frontend UI changes; the reason is recorded",
    )


def record_command(
    repo: Path, sha: str, by: str | None, say: Callable[[str], None], fail: Callable[[str], int]
) -> int:
    """Run `ship --record-ui-critic SHA --by REVIEWER`: store a SHA-bound PASS receipt."""
    reviewer = (by or "").strip()
    if not reviewer or reviewer.lower() in _SELF_REVIEWERS:
        return fail("--record-ui-critic requires --by with an independent reviewer name (not self/builder)")
    ref = (sha or "").strip()
    resolved = _git(repo, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}") if ref else None
    if resolved is None:
        return fail(f"--record-ui-critic needs a valid commit SHA (got {sha!r})")
    commit = resolved.decode().strip()
    entry = {"kind": "pass", "origin": _origin(repo), "commit": commit, "by": reviewer, "files": changed_ui_files(repo, commit)}
    try:
        _append_receipt(entry)
    except OSError as exc:
        return fail(f"the ui-critic receipt was not recorded: {exc}")
    say(f"ship: recorded ui-critic PASS for {commit[:12]} by {reviewer}; exit status 0")
    return 0


def refusal(repo: Path, head: str, override: str | None, say: Callable[[str], None]) -> str | None:
    """Enforce a SHA-bound Cold-Start UX Critic receipt when structural frontend UI files changed."""
    ui_files = changed_ui_files(repo, head)
    if not ui_files:
        say("ship: ui-critic check: skipped (no structural UI files changed)")
        return None
    origin = _origin(repo)
    if reviewer := _recorded_reviewer(origin, head):
        say(f"ship: ui-critic check: recorded for {head[:12]} (by {reviewer})")
        return None
    if override and override.strip():
        try:
            _append_receipt({
                "kind": "override",
                "origin": origin,
                "commit": head,
                "reason": override.strip(),
                "files": ui_files,
            })
        except OSError as exc:
            return f"ui-critic override could not be recorded: {exc}; nothing was pushed"
        say(f"ship: ui-critic check: OVERRIDDEN ({override.strip()})")
        return None
    sample = ", ".join(ui_files[:3]) + (", ..." if len(ui_files) > 3 else "")
    unit = "file" if len(ui_files) == 1 else "files"
    say(
        f"ship: blocked: structural UI files changed ({len(ui_files)} {unit}, e.g. {sample}); "
        "run a read-only Cold-Start UX Critic on a post-fix screenshot and record PASS with: "
        f"ship --record-ui-critic {head} --by cold-start-ux-critic "
        '(or pass --ui-critic-override "<reason>")'
    )
    return "ui-critic check failed; nothing was pushed"
