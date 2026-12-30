"""Anti-sprawl merge gates for ship: line budgets (report by default), one-read file size, unused functions,
size estimates and no-eval-in-src.

Status: Active in ship; blocks newly unused code, file-cap growth, and total line budget (`total_mode: block` in canonical).

Implements: ship-sprawl/enforce-max-prod-lines-repository-budget-before-running-the-check
Implements: ship-sprawl/refuse-a-production-file-too-big-for-one-read
Implements: ship-sprawl/refuse-functions-nothing-uses
Implements: ship-sprawl/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src
Implements: ship-sprawl/report-files-over-their-size-estimate
"""
from __future__ import annotations

import ast
from collections import Counter
import re
import subprocess
from pathlib import Path
from typing import Any

from lockstep.plumbing.checks_config import ConfigError, MODES, _addon_budget, _max_prod_lines, _size_settings
from lockstep.plumbing.config_io import load_lockstep_yaml, parse_yaml_mapping as _load_yaml_mapping
from lockstep.plumbing.git_io import compare_with, git as _git
from lockstep.plumbing.sprawl_io import (
    _DEFAULT_MAX_PROD_LINES,
    _GENERATED_DOCSTRING_HEADER,
    _NON_PROD_DIRS,
    _SKIP_WALK_PARTS,
    _count_working_prod_lines,
    _generated_lines_in_span,
    _is_flat_package_dir,
    budget_findings,
    count_prod_lines,
    default_max_prod_lines,
)


_BANNED_SRC_STEM = re.compile(r"(?:^|_)(evaluation|benchmark|experiment)(?:_|$)")
_DIRECT_OPENROUTER_RE = re.compile(
    r"openrouter\.ai/api|os\.(?:environ(?:\.get)?|getenv)\s*[\(\[]\s*['\"]OPENROUTER_API_KEY['\"]"
)


def _direct_openrouter_findings(
    s: dict[str, Any], head: dict[str, bytes], before: dict[str, bytes], hprod: set[str]
) -> tuple[list[str], list[str]]:
    """Refuse newly added direct OpenRouter HTTP calls or raw OPENROUTER_API_KEY reads in prod Python."""
    mode = s.get("direct_openrouter_mode", "block")
    if mode == "off":
        return [], []
    allow: tuple[str, ...] = tuple(s.get("direct_openrouter_allow") or ())
    found: list[str] = []
    for path in sorted(hprod):
        if path.startswith("llm_client/") or any(path == a or path.startswith(a.rstrip("/") + "/") for a in allow):
            continue
        cur_txt = head[path].decode("utf-8", errors="replace")
        prev_txt = before.get(path, b"").decode("utf-8", errors="replace")
        if len(_DIRECT_OPENROUTER_RE.findall(cur_txt)) > len(_DIRECT_OPENROUTER_RE.findall(prev_txt)):
            found.append(
                f"direct OpenRouter call or OPENROUTER_API_KEY read added in {path}; "
                "route through llm_client instead (configure maintainability.direct_openrouter_mode "
                "or direct_openrouter_allow in lockstep.yaml)"
            )
    if mode == "block":
        return found, []
    return [], found


def _default_branch_and_base(repo: Path) -> tuple[str, str] | None:
    """Return ``(default_ref, merge_base_sha)`` for origin's default branch, or None when unavailable."""
    sym = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    candidates: list[str] = []
    if sym.returncode == 0 and sym.stdout.strip():
        candidates.append(sym.stdout.strip().removeprefix("refs/remotes/"))
    candidates.extend(["origin/main", "origin/master"])
    for ref in dict.fromkeys(candidates):
        base = compare_with(repo, ref)
        if base is not None:
            return ref, base
    return None


def _maintainability_mode(data: dict[str, Any]) -> str:
    """Read ``checks.maintainability`` from parsed ``lockstep.yaml``, normalizing YAML booleans like config.py."""
    checks = data.get("checks") or {}
    if not isinstance(checks, dict):
        raise ConfigError("lockstep.yaml: checks must map a check name to block, warn or off")
    if "maintainability" not in checks:
        return "block"
    raw = checks["maintainability"]
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES:
        raise ConfigError(f"lockstep.yaml: checks.maintainability must be one of {MODES}, got {mode!r}")
    return str(mode)


def _sprawl_settings(repo: Path, default_ref: str | None = None) -> dict[str, Any]:
    """Gate settings; budgets and size modes come from one file (the default branch's when it has a `maintainability`
    section, else HEAD's); `layout` rows (for size estimates, report only) come from HEAD."""
    default_data = load_lockstep_yaml(repo, ref=default_ref) if default_ref else None
    head = load_lockstep_yaml(repo)
    found = [d for d in (default_data, head) if d is not None]
    src = next((d for d in found if d.get("maintainability")), {})
    return {"mode": _maintainability_mode(found[0]) if found else "block", "max_prod_lines": _max_prod_lines(src),
            "addons": _addon_budget(src), **_size_settings(src), "layout": (head or {}).get("layout") or []}


def _discover_git_roots(repo: Path, rev: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return `(prod_roots, code_roots)` at `rev`: `src/` + flat Python packages (+ `scripts/` for prod_roots)."""
    listed = _git(repo, "ls-tree", "-r", "--name-only", "-z", rev).split("\0")
    has_src = False
    has_scripts = False
    flat_pkgs: set[str] = set()
    for path in listed:
        if not path or "/" not in path:
            continue
        top, rest = path.split("/", 1)
        if top == "src":
            has_src = True
        elif top == "scripts":
            has_scripts = True
        elif rest == "__init__.py" and _is_flat_package_dir(top):
            flat_pkgs.add(top)
    code_roots = tuple((["src"] if has_src else []) + sorted(flat_pkgs))
    prod_roots = code_roots + (("scripts",) if has_scripts else ())
    return prod_roots, code_roots


def _tree(repo: Path, rev: str) -> tuple[dict[str, bytes], set[str]]:
    """Files under the production roots, `template/` and `pyproject.toml` at `rev`, and the production `.py` paths."""
    prod_roots, _ = _discover_git_roots(repo, rev)
    blobs = tree_blobs(repo, rev, (*prod_roots, "template", "pyproject.toml"))
    return blobs, {p for p in blobs if p.endswith(".py") and p.split("/", 1)[0] in prod_roots}


def _core_total(counts: dict[str, int], addons: tuple | None) -> int:
    """Lines outside the add-on sub-folders (the core the total budget measures)."""
    root = addons[0] + "/" if addons else None
    return sum(n for p, n in counts.items() if not (root and p.startswith(root) and "/" in p[len(root):]))


def _size_findings(s: dict[str, Any], head: dict[str, bytes], before: dict[str, bytes], hprod: set[str],
                   bprod: set[str]) -> tuple[list[str], list[str]]:
    """`(blocking, reports)` from the one-read file size limit and the unused-function rule."""
    blocking: list[str] = []
    reports: list[str] = []
    limit = s["max_file_bytes"]
    for path in sorted(hprod) if limit and s["file_mode"] != "off" else []:
        size, was = len(head[path]), len(before.get(path, b""))
        if size > limit:
            grew = size > was and s["file_mode"] == "block"
            (blocking if grew else reports).append(f"file-too-big {path}: {size} bytes, over max_file_bytes {limit} "
                                                   f"(base {was}); split it by behavior")
    if s["unused_mode"] != "off":
        was_unused = {name for _, name in unused_definitions(before, bprod)}
        for path, name in sorted(unused_definitions(head, hprod)):
            new = name not in was_unused and s["unused_mode"] == "block"
            (blocking if new else reports).append(f"unused {path}: {name} (nothing in src/, scripts/, template/ or "
                                                  "pyproject.toml names it; delete it or use it)")
    return blocking, reports


def _estimate_findings(repo: Path, base: str, s: dict[str, Any], lines: dict[str, int]) -> tuple[int, list[str]]:
    """Sum of layout `size_estimate`s and report lines for changed files over `estimate_ratio` x estimate or too big."""
    rows = [r for r in s["layout"] if isinstance(r, dict) and "size_estimate" in r]
    for row in rows:
        est = row["size_estimate"]
        if isinstance(est, bool) or not isinstance(est, int) or est <= 0:
            raise ConfigError(f"lockstep.yaml: layout row {row.get('path')}: size_estimate must be a positive integer")
    changed = set(_git(repo, "diff", "--name-only", "-z", base, "HEAD").split("\0"))
    ratio, limit = s["estimate_ratio"], s["max_file_bytes"]
    reports: list[str] = []
    for row in (r for r in rows if r.get("path") in changed):
        path, est = row["path"], row["size_estimate"]
        if lines.get(path, 0) > ratio * est:
            reports.append(f"over-estimate {path}: {lines[path]} lines, over {ratio} x its size_estimate {est}")
        if limit and est * 60 > limit:
            reports.append(f"estimate-too-big {path}: size_estimate {est} lines x ~60 bytes is over max_file_bytes "
                           f"{limit}; plan a split")
    return sum(r["size_estimate"] for r in rows), reports


def _added_banned_src_files(repo: Path, base: str) -> list[str]:
    """Return newly added or renamed `.py` paths in production code whose stem names an eval/benchmark/experiment."""
    _, code_roots = _discover_git_roots(repo, "HEAD")
    if not code_roots:
        return []
    added = _git(
        repo, "diff", "--no-renames", "--diff-filter=A", "--name-only", "-z", base, "HEAD", "--", *code_roots
    ).split("\0")
    return sorted(
        path for path in added
        if path.endswith(".py") and _BANNED_SRC_STEM.search(Path(path).stem)
    )


def sprawl_refusal(run: Any, repo: Path) -> str | None:
    """Run ship's anti-sprawl gates: print sizes, report or refuse line budgets (`total_mode`), files too big for one
    read, unused functions, size estimates (report only), and new eval/benchmark files in production code."""
    resolved = _default_branch_and_base(repo)
    if resolved is None:
        return None
    default_ref, base = resolved
    try:
        s = _sprawl_settings(repo, default_ref=default_ref)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    mode = s["mode"]
    if mode == "off":
        run.say("ship: sprawl gate: off (lockstep.yaml checks.maintainability: off)")
        return None

    problems: list[str] = []
    banned = _added_banned_src_files(repo, base)
    if banned:
        problems.append(
            "new evaluation/benchmark/experiment module(s) added in production code: "
            + ", ".join(banned)
            + " (keep experiments in gitignored scratch/ or a throwaway branch)"
        )
    (head, hprod), (before, bprod) = _tree(repo, "HEAD"), _tree(repo, base)
    hl = {p: count_prod_lines(head[p].decode("utf-8", errors="replace")) for p in hprod}
    bl = {p: count_prod_lines(before[p].decode("utf-8", errors="replace")) for p in bprod}
    over = [f"{line}; delete superseded code in the same PR or raise the limit on the default branch deliberately"
            for line in budget_findings(hl, bl, s["max_prod_lines"], s["addons"])]
    refused = [line for line in over  # each limit by its own mode: add-on limits by addons.mode, the core by total_mode
               if s["addons_mode" if line.startswith("budget-exceeded add-on ") else "total_mode"] == "block"]
    reports = [line for line in over if line not in refused]
    problems += refused
    blocking, found = _size_findings(s, head, before, hprod, bprod)
    or_block, or_report = _direct_openrouter_findings(s, head, before, hprod)
    blocking = [*blocking, *or_block]
    found = [*found, *or_report]
    try:
        estimated, over_estimate = _estimate_findings(repo, base, s, hl)
    except ConfigError as exc:
        return f"{exc}; nothing was pushed"
    h, b = _core_total(hl, s["addons"]), _core_total(bl, s["addons"])
    cap = f" of max_prod_lines {s['max_prod_lines']} (total_mode: {s['total_mode']})" if s["max_prod_lines"] else ""
    run.say(f"ship: size: core {h} lines (base {b}, {h - b:+d}){cap}; size estimates sum {estimated} lines")
    for line in reports + found + over_estimate:
        run.say(f"ship: size report: {line}")
    problems += blocking
    if not problems:
        return None
    summary = "; ".join(problems)
    if mode == "warn":
        run.say(f"ship: warning: sprawl gate: {summary}; not refused (lockstep.yaml checks.maintainability: warn)")
        return None
    return f"{summary}; nothing was pushed"

_WORD = re.compile(r"[A-Za-z_]\w*")


def tree_blobs(repo: Path, rev: str, roots: tuple[str, ...]) -> dict[str, bytes]:
    """Tracked files under `roots` at `rev`, by path, read in one `git cat-file --batch` call (submodules skipped)."""
    if not roots:
        return {}
    git = ["git", "-C", str(repo)]
    listed = [p for p in subprocess.run([*git, "ls-tree", "-r", "--name-only", "-z", rev, "--", *roots], check=True,
                                        capture_output=True).stdout.decode("utf-8", "replace").split("\0") if p]
    out = subprocess.run([*git, "cat-file", "--batch"], input="".join(f"{rev}:{p}\n" for p in listed).encode(),
                         check=True, capture_output=True).stdout
    blobs: dict[str, bytes] = {}
    pos = 0
    for path in listed:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        if header[-1] == b"missing" or header[1] != b"blob":
            pos = end + 1 + (0 if header[-1] == b"missing" else int(header[2]) + 1)
            continue
        size = int(header[2])
        blobs[path] = out[end + 1:end + 1 + size]
        pos = end + 2 + size
    return blobs


def unused_definitions(blobs: dict[str, bytes], prod: set[str]) -> set[tuple[str, str]]:
    """`(path, name)` of each top-level function or class in a `prod` file whose name no word in `blobs` holds outside
    its own definition's lines (so recursion is not a use); dunder and `pytest_` names are exempt."""
    words: Counter[str] = Counter()
    texts = {path: blob.decode("utf-8", "replace") for path, blob in blobs.items()}
    for text in texts.values():
        words.update(_WORD.findall(text))
    found: set[tuple[str, str]] = set()
    for path in sorted(prod & texts.keys()):
        try:
            tree = ast.parse(texts[path])
        except SyntaxError:
            continue
        lines = texts[path].splitlines()
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            name = node.name
            if (name.startswith("__") and name.endswith("__")) or name.startswith("pytest_"):
                continue
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
            inside = sum(_WORD.findall(line).count(name) for line in lines[start:node.end_lineno or node.lineno])
            if words[name] <= inside:
                found.add((path, name))
    return found
