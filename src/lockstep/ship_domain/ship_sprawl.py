"""Anti-sprawl merge gates for ship: line budgets (report by default), one-read file size, unused functions,
size estimates and no-eval-in-src.

Status: Active; enforces per-file byte cap, unused-definition block, eval-harness guard, and total/add-on prod-line budgets.

Implements: ship-sprawl/enforce-max-prod-lines-repository-budget-before-running-the-check
Implements: ship-sprawl/refuse-a-production-file-too-big-for-one-read
Implements: ship-sprawl/refuse-functions-nothing-uses
Implements: ship-sprawl/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src
Implements: ship-sprawl/report-files-over-their-size-estimate

Requirement text (generated):
    ship-sprawl/enforce-max-prod-lines-repository-budget-before-running-the-check: When a
        repository's `lockstep.yaml` defines `maintainability.max_prod_lines` and
        `checks.maintainability` on the remote default branch is not `off`, `ship` SHALL count
        tracked non-generated Python lines (excluding generated `Requirement text (generated):`
        docstring blocks) under `src/`, `scripts/`, and any top-level flat-layout Python package
        directory (a top-level directory containing `__init__.py` outside non-production directories
        such as `tests/` or `docs/`) on `HEAD` against the merge base with the remote default branch
        before running the repository check. `maintainability.max_prod_lines`, like every other
        `maintainability` setting, SHALL be read from the remote default branch's `lockstep.yaml`
        when that file has a `maintainability` section (falling back to `HEAD`'s when it has none,
        so initial adoption applies the new budget). `ship` SHALL print the core total, its base
        count and its growth on every run (also when no `max_prod_lines` is set). When `head_lines >
        max_prod_lines` and `head_lines > base_lines`, `ship` SHALL refuse and push nothing when
        `maintainability.total_mode` is `block`, and SHALL instead report the `budget-exceeded` line
        and continue when it is `report` (values `report` or `block`, default `block`, read from the
        same `lockstep.yaml` as `max_prod_lines`; any other value is a configuration error); under
        `block` a `checks.maintainability: warn` on the default branch turns the refusal into a
        warning. A branch that does not increase total lines (`head_lines <= base_lines`) SHALL be
        allowed even while over budget, and a feature branch SHALL NOT disable or raise the sprawl
        gate by setting `checks.maintainability: off` or raising or removing
        `maintainability.max_prod_lines` locally. When `lockstep.yaml` also sets
        `maintainability.addons: {root: <folder at least two levels deep, such as src/aes_addons>,
        max_prod_lines: <positive int, default 2500>, caps: {<add-on folder name>: <positive int>}}`
        (read from the same `lockstep.yaml` as `max_prod_lines`, so a feature branch cannot declare
        its own add-on folder to move core code out of the core budget), files under that root's
        sub-folders SHALL NOT count toward `max_prod_lines` (files directly in the root still do);
        each sub-folder of the root (one add-on) SHALL instead be counted alone and refused or
        reported by its own `maintainability.addons.mode` (`block` default, or `report`; any other
        value is a configuration error), not by `total_mode`, when its head count exceeds its limit
        (its `caps` entry, else the add-on `max_prod_lines`) and its base count, naming the add-on
        folder. Source of the add-on budgets: Brian, 2026-12-08, harness plan step 1
        (`src/aes_addons/` counts outside the core's 15,000-line budget; each add-on folder gets its
        own cap, default 2,500 production lines, settable). Source of the `block` defaults for
        `total_mode` and `addons.mode`: Brian, 2026-12-10, "i trust your judgement on the default
        settings"; his "Option B" made AES's own core total report-only, which AES's `lockstep.yaml`
        sets explicitly, so no other repository or add-on limit stops refusing without its own
        committed setting. Source of `total_mode`: Brian, 2026-12-10, chose "Option B" (AES's
        total-size budget stops blocking merges and only reports; `ship` blocks files too big for
        one read and unused functions instead).
    ship-sprawl/refuse-a-production-file-too-big-for-one-read: When `lockstep.yaml` sets
        `maintainability.max_file_bytes: <positive int>` (read from the same `lockstep.yaml` as
        `max_prod_lines`: the default branch's when it has a `maintainability` section, else
        `HEAD`'s) and `checks.maintainability` on the default branch is not `off`, `ship` SHALL
        compare the byte size of every tracked production `.py` file (the same file set the line
        counter reads: `src/`, `scripts/` and top-level flat-layout packages, add-on folders
        included) on `HEAD` with its size at the merge base. A file larger than `max_file_bytes` on
        `HEAD` and larger than at the base (a new file has base size 0) SHALL refuse the merge,
        naming the file, its size and the limit, with the remedy "split it by behavior". A file
        already over the limit at the base that the branch did not grow SHALL be reported, not
        refused. `maintainability.file_mode` (`block` default, `report`, `off`) SHALL make the
        refusal a report or skip the check; `checks.maintainability: warn` turns a refusal into a
        warning. A non-positive or non-integer `max_file_bytes`, or an unknown `file_mode`, SHALL be
        a configuration error. AES's own `lockstep.yaml` sets `max_file_bytes: 80000`: the Claude
        Code read tool returns at most 25,000 tokens, which at about 4 bytes per token is about
        100,000 bytes, less headroom (worked out, not measured on agents).
    ship-sprawl/refuse-functions-nothing-uses: When `maintainability.unused_mode` (read from the
        same `lockstep.yaml` as `max_prod_lines`; values `block`, `report`, `off`, default `report`)
        is not `off` and `checks.maintainability` on the default branch is not `off`, `ship` SHALL
        list every top-level function or class defined in a tracked production `.py` file (the line
        counter's file set) whose name appears as a word nowhere in the tracked files under `src/`,
        `scripts/` and `template/` or in `pyproject.toml` outside the lines of its own definition
        (so a recursive call is not a use). Tests SHALL NOT count as a use. Dunder names and names
        starting with `pytest_` SHALL be exempt; an entry point named in `pyproject.toml` counts as
        used because its name appears there. Names are compared by bare name between `HEAD` and the
        merge base: a name unused on `HEAD` that was unused on the base too SHALL be reported only;
        a name unused on `HEAD` that the branch added, or that was used on the base (the branch
        removed its last use), SHALL refuse the merge under `block`, naming the file and the name,
        and be reported under `report`; `checks.maintainability: warn` turns a refusal into a
        warning. A name that appears only in a comment, a docstring or as another file's same-named
        definition counts as used: the check errs toward letting a merge through. AES's own
        `lockstep.yaml` sets `unused_mode: block`.
    ship-sprawl/refuse-newly-added-evaluation-or-benchmark-harnesses-under-src: Unless
        `checks.maintainability` on the remote default branch is `off` in `lockstep.yaml`, `ship`
        SHALL inspect newly added or renamed `.py` files (`--no-renames`) under `src/` and any
        top-level flat-layout Python package directory relative to the merge base with the remote
        default branch and SHALL refuse any newly added or renamed module whose stem matches
        `(?:^|_)(evaluation|benchmark|experiment)(?:_|$)` (or print a warning and continue when
        `checks.maintainability` is `warn`). Pre-existing matching files on the base commit SHALL
        NOT be refused.
    ship-sprawl/report-files-over-their-size-estimate: A `layout:` row in `lockstep.yaml` MAY carry
        `size_estimate: <positive int>`, the number of counted production lines the file is expected
        to hold (a non-positive or non-integer value SHALL be a configuration error). On every run
        where `checks.maintainability` is not `off`, `ship` SHALL print the sum of all rows'
        `size_estimate` next to the actual total. For each file the branch changed whose row has an
        estimate, `ship` SHALL report (never refuse) a file whose counted lines exceed
        `maintainability.estimate_ratio` (a positive number, default 1.5) times its estimate, and
        SHALL report a row whose estimate times 60 bytes per line (worked out from the repository's
        average line length) exceeds `max_file_bytes` as "plan a split". Rows are read from `HEAD`'s
        `lockstep.yaml`, since nothing here refuses.
"""
from __future__ import annotations

import ast
from collections import Counter
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from lockstep.checks_domain.check_changed import compare_with
from lockstep.plumbing.checks_config import ConfigError, MODES, _addon_budget, _max_prod_lines, _size_settings
from lockstep.plumbing.git_io import git as _git


_BANNED_SRC_STEM = re.compile(r"(?:^|_)(evaluation|benchmark|experiment)(?:_|$)")
_DEFAULT_MAX_PROD_LINES = 3000
_NON_PROD_DIRS = frozenset({
    "tests", "test", "docs", "doc", "examples", "example", "benchmarks", "benchmark",
    "experiments", "experiment", "evals", "eval", "scratch", "runs", "proposals",
    "openspec", "template", "worktrees", "build", "dist", "site", "node_modules",
    "frontend", "data", "fixtures", "generated", "research", "evidence",
})
_SKIP_WALK_PARTS = frozenset({".git", ".venv", "__pycache__", "node_modules", "worktrees"})


def _default_branch_and_base(repo: Path) -> tuple[str, str] | None:
    """Return ``(default_ref, merge_base_sha)`` for origin's default branch, or None when unavailable."""
    sym = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True,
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


def _load_yaml_mapping(text: str, label: str) -> dict[str, Any]:
    """Parse ``lockstep.yaml`` text into a top-level dict; raises ConfigError on malformed YAML or non-mapping."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{label} is not valid YAML ({exc})") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"{label} must hold a mapping")
    return data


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


def _read_lockstep_at_ref(repo: Path, ref: str) -> str | None:
    """Read ``lockstep.yaml`` from git ref ``ref``, or return None if absent."""
    done = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:lockstep.yaml"], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def _sprawl_settings(repo: Path, default_ref: str | None = None) -> dict[str, Any]:
    """Gate settings; budgets and size modes come from one file (the default branch's when it has a `maintainability`
    section, else HEAD's); `layout` rows (for size estimates, report only) come from HEAD."""
    default_text = _read_lockstep_at_ref(repo, default_ref) if default_ref else None
    side = repo / "lockstep.yaml"
    head = _load_yaml_mapping(side.read_text(encoding="utf-8"), "lockstep.yaml") if side.is_file() else None
    found = [d for d in (_load_yaml_mapping(default_text, "lockstep.yaml") if default_text is not None else None, head)
             if d is not None]
    src = next((d for d in found if d.get("maintainability")), {})
    return {"mode": _maintainability_mode(found[0]) if found else "block", "max_prod_lines": _max_prod_lines(src),
            "addons": _addon_budget(src), **_size_settings(src), "layout": (head or {}).get("layout") or []}


def budget_findings(head: dict[str, int], base: dict[str, int], max_prod_lines: int | None, addons: tuple | None,
                    grow: int = 1) -> list[str]:
    """`budget-exceeded` lines for core and each add-on folder over its limit that grew by `grow` lines or more."""
    root, default, caps = addons if addons else ("", None, {})

    def part(path: str) -> str | None:
        rest = path[len(root) + 1:] if root and path.startswith(root + "/") else ""
        return f"{root}/{rest.split('/', 1)[0]}" if "/" in rest else None

    h: dict[str | None, int] = {None: 0}
    b: dict[str | None, int] = {}
    for counts, into in ((head, h), (base, b)):
        for path, n in counts.items():
            into[part(path)] = into.get(part(path), 0) + n
    limits = {name: (max_prod_lines if name is None else caps.get(name.rsplit("/", 1)[1], default)) for name in h}
    return [f"budget-exceeded {'prod-lines' if name is None else 'add-on ' + name}: {h[name]} lines, over max_prod_lines "
            f"{cap} (base {b.get(name, 0)})" for name, cap in limits.items() if cap is not None and h[name] > cap
            and h[name] - b.get(name, 0) >= grow]


def _is_flat_package_dir(name: str) -> bool:
    return bool(name) and not name.startswith(".") and name not in _NON_PROD_DIRS and name not in ("src", "scripts")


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


_GENERATED_DOCSTRING_HEADER = "Requirement text (generated):"


def _generated_lines_in_span(lines: list[str], start: int, end: int) -> set[int]:
    """Return 0-based line indices of `Requirement text (generated):` blocks inside docstring `[start, end)`."""
    excluded: set[int] = set()
    i = start
    while i < end:
        if lines[i].strip() == _GENERATED_DOCSTRING_HEADER:
            header_indent = len(lines[i]) - len(lines[i].lstrip())
            k = i - 1
            while k >= start and not lines[k].strip():
                excluded.add(k)
                k -= 1
            excluded.add(i)
            j = i + 1
            while j < end and lines[j].strip() and (len(lines[j]) - len(lines[j].lstrip()) > header_indent):
                excluded.add(j)
                j += 1
            if j < end and not lines[j].strip() and j + 1 < end and lines[j + 1].strip():
                excluded.add(j)
            i = j
        else:
            i += 1
    return excluded


def count_prod_lines(text: str) -> int:
    """Count Python lines excluding generated `Requirement text (generated):` docstring blocks."""
    if not text:
        return 0
    lines = text.splitlines()
    if _GENERATED_DOCSTRING_HEADER not in text:
        return len(lines)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return len(lines)
    excluded: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                excluded |= _generated_lines_in_span(
                    lines, first.value.lineno - 1, (first.value.end_lineno or first.value.lineno) - 1
                )
    return len(lines) - len(excluded)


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


def _count_working_prod_lines(repo: Path) -> int:
    """Count non-generated lines of working-tree `.py` files under `src/`, flat packages, and `scripts/`."""
    roots = [repo / name for name in ("src", "scripts") if (repo / name).is_dir()] + [
        child for child in sorted(repo.iterdir())
        if child.is_dir() and _is_flat_package_dir(child.name) and (child / "__init__.py").is_file()]
    total = 0
    for root in roots:
        for py in root.rglob("*.py"):
            if any(part in _SKIP_WALK_PARTS for part in py.relative_to(repo).parts):
                continue
            blob = py.read_bytes()
            if blob:
                total += count_prod_lines(blob.decode("utf-8", errors="replace"))
    return total


def default_max_prod_lines(repo: Path) -> int:
    """Compute the default `maintainability.max_prod_lines` budget for a fresh `lockstep.yaml`."""
    lines = _count_working_prod_lines(repo)
    if lines == 0:
        return _DEFAULT_MAX_PROD_LINES
    buffered = ((int(lines * 1.05) + 499) // 500) * 500
    return max(_DEFAULT_MAX_PROD_LINES, buffered)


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
