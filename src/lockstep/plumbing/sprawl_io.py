"""Pure production line-counting and budget helpers shared by maintainability, init-repo, and ship-sprawl."""

from __future__ import annotations

import ast
from pathlib import Path

_DEFAULT_MAX_PROD_LINES = 3000
_GENERATED_DOCSTRING_HEADER = "Requirement text (generated):"
_NON_PROD_DIRS = frozenset({
    "tests", "test", "docs", "doc", "examples", "example", "benchmarks", "benchmark",
    "experiments", "experiment", "evals", "eval", "scratch", "runs", "proposals",
    "openspec", "template", "worktrees", "build", "dist", "site", "node_modules",
    "frontend", "data", "fixtures", "generated", "research", "evidence",
})
_SKIP_WALK_PARTS = frozenset({".git", ".venv", "__pycache__", "node_modules", "worktrees"})


def _is_flat_package_dir(name: str) -> bool:
    return bool(name) and not name.startswith(".") and name not in _NON_PROD_DIRS and name not in ("src", "scripts")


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
