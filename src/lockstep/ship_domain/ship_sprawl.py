"""Anti-sprawl merge gates for ship: line budgets (report by default), one-read file size, unused functions,
size estimates and no-eval-in-src.

Status: Active in ship; blocks newly unused code, file-cap growth, total line budget (`total_mode: block`), direct OpenRouter calls outside `llm_client` (flat or `src/`), and AST-checked `maintainability.subsystems` sprawl contracts & simplification checkpoints (`subsystem_mode: block`; checkpoint line counts exclude store data files such as `.json`/`.jsonl`/`.db`).

Implements: ship-sprawl/enforce-max-prod-lines-repository-budget-before-running-the-check
Implements: ship-sprawl/refuse-a-production-file-too-big-for-one-read
Implements: ship-sprawl/refuse-functions-nothing-uses
Implements: ship-sprawl/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src
Implements: ship-sprawl/report-files-over-their-size-estimate
Implements: ship-sprawl/enforce-subsystem-sprawl-contract-and-simplification-checkpoints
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
_DIRECT_OR = re.compile(r"openrouter\.ai/api|os\.(?:environ(?:\.get)?|getenv)\s*[\(\[]\s*['\"]OPENROUTER_API_KEY['\"]")
_SCHEDULER_SUFFIXES, _STORE_SUFFIXES = (".service", ".timer", ".plist"), (".json", ".jsonl", ".db", ".sqlite", ".sqlite3")
_BRAIN_MODS = frozenset({"llm_client", "anthropic", "openai", "openrouter", "fastmcp"})


def _imports_brain(source: str) -> bool:
    try: tree = ast.parse(source)
    except SyntaxError: return False
    for n in ast.walk(tree):
        if isinstance(n, ast.Import) and any(a.name.split(".", 1)[0].lower() in _BRAIN_MODS for a in n.names): return True
        if isinstance(n, ast.ImportFrom) and (((n.module or "").split(".", 1)[0].lower() in _BRAIN_MODS) or any(a.name == "FastMCP" for a in n.names)): return True
    return False


def _matches_declared(rel_path: str, sub_path: str, declared: list[str]) -> bool:
    sub_rel = rel_path[len(sub_path) + 1:] if rel_path.startswith(sub_path + "/") else rel_path
    return any(c == e or c.startswith(e + "/") for raw in declared if (e := str(raw).strip().lstrip("./").rstrip("/")) for c in (rel_path, sub_rel))


def _net_line_delta(repo: Path, rev_a: str, rev_b: str, sub_path: str) -> int:
    return sum(int(p[0]) - int(p[1]) for ln in _git(repo, "diff", "--numstat", rev_a, rev_b, "--", sub_path).splitlines() if len(p := ln.split("\t")) >= 3 and p[0].isdigit() and p[1].isdigit() and not p[2].endswith(_STORE_SUFFIXES))


def _check_one_subsystem(repo: Path, base: str, sub: Any) -> list[str]:
    res = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{sub.contract}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0: return [f"subsystem-contract missing {sub.contract} for {sub.path}"]
    try: contract = _load_yaml_mapping(res.stdout, sub.contract)
    except ConfigError as exc: return [f"subsystem-contract invalid {exc}"]
    if not isinstance(contract, dict) or any(not isinstance(contract.get(k), list) for k in ("store", "brain", "sender")):
        return [f"subsystem-contract {sub.contract} must declare list keys: store, brain, sender"]
    out: list[str] = []
    for path in sorted(p for p in _git(repo, "diff", "--no-renames", "--diff-filter=A", "--name-only", "-z", base, "HEAD", "--", sub.path).split("\0") if p and p != sub.contract):
        if path.endswith(_SCHEDULER_SUFFIXES) and not _matches_declared(path, sub.path, contract["sender"]):
            out.append(f"undeclared-scheduler {path}: declare in {sub.contract} sender and retire superseded timers")
        elif path.endswith(_STORE_SUFFIXES) and not _matches_declared(path, sub.path, contract["store"]):
            out.append(f"undeclared-store {path}: consolidate into {sub.contract} store or update contract")
        elif path.endswith(".py") and not _matches_declared(path, sub.path, contract["brain"]) and _imports_brain(subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{path}"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout):
            out.append(f"undeclared-brain {path}: expand existing brain in {sub.contract} or update contract")
    return out + _checkpoint_finding(repo, base, sub, str(contract.get("last_simplification_sha") or "").strip())


def _checkpoint_finding(repo: Path, base: str, sub: Any, sha: str) -> list[str]:
    if not sha or subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True).returncode != 0 or _net_line_delta(repo, base, "HEAD", sub.path) <= 0:
        return []
    commits, net = int((_git(repo, "rev-list", "--count", f"{sha}..HEAD", "--", sub.path) or "0").strip()), _net_line_delta(repo, sha, "HEAD", sub.path)
    return [f"simplification-checkpoint {sub.path}: {commits} commits (max {sub.max_commits}), {net:+d} net lines (max {sub.max_net_lines}) since {sha[:8]}; run /code-vs-agent and update last_simplification_sha in {sub.contract}"] if (commits > sub.max_commits or net > sub.max_net_lines) else []


def _subsystem_findings(repo: Path, base: str, s: dict[str, Any]) -> list[str]:
    """Check configured `maintainability.subsystems` contracts (store/brain/sender + simplification checkpoints)."""
    subsystems = s.get("subsystems") or ()
    if not subsystems or s.get("subsystem_mode", "block") == "off": return []
    changed = [p for p in _git(repo, "diff", "--name-only", "-z", base, "HEAD").split("\0") if p]
    return [f for sub in subsystems if any(p == sub.path or p.startswith(sub.path + "/") or p == sub.contract for p in changed) for f in _check_one_subsystem(repo, base, sub)]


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
    if (or_mode := s.get("direct_openrouter_mode", "block")) != "off":
        allow = s.get("direct_openrouter_allow") or ()
        or_hits = [f"direct OpenRouter call or OPENROUTER_API_KEY read added in {p}; route through llm_client instead"
                   for p in sorted(hprod) if not (p in ("llm_client.py", "src/llm_client.py") or p.startswith(("llm_client/", "src/llm_client/"))) and not any(p == a or p.startswith(a.rstrip("/") + "/") for a in allow)
                   and len(_DIRECT_OR.findall(head[p].decode("utf-8", "replace"))) > len(_DIRECT_OR.findall(before.get(p, b"").decode("utf-8", "replace")))]
        (blocking if or_mode == "block" else found).extend(or_hits)
    (blocking if s.get("subsystem_mode", "block") == "block" else found).extend(_subsystem_findings(repo, base, s))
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
