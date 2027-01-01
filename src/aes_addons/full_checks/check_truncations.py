"""Silent truncation check: newly added `[:N]` slices (N >= 80) in non-test Python require `# truncate-ok: <reason>`.

Status: Available (opt-in; off by default); checks branch-added lines in non-test `.py` files only (zero legacy churn).

Implements: check-truncations/truncations-an-added-silent-slice-is-flagged
Implements: check-truncations/truncations-count-line-and-exit-status
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import io
from pathlib import Path
import re
import subprocess
import tokenize

from lockstep.plumbing.git_io import compare_with

MIN_SLICE_LIMIT = 80
REASON_WORDS = 3
TRUNCATE_OK = re.compile(r"#\s*truncate-ok\s*:(?P<reason>.*)$", re.IGNORECASE)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(?P<start>\d+)(?:,(?P<count>\d+))? @@")


@dataclass
class Result:
    """What the silent-truncation check found."""

    skipped: str = ""
    added: int = 0
    flagged: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when every added slice >= MIN_SLICE_LIMIT is explicitly reasoned."""
        return not self.flagged


def _is_test_path(rel: str) -> bool:
    """True when a relative path belongs to test code."""
    p = Path(rel)
    parts = {part.lower() for part in p.parts}
    return "tests" in parts or "test" in parts or p.name.startswith("test_") or p.name.endswith("_test.py")


def _has_truncate_reason(comment: str) -> bool:
    """True when a line's comment carries `# truncate-ok:` with at least three words."""
    match = TRUNCATE_OK.search(comment)
    if not match:
        return False
    return len(re.findall(r"[A-Za-z][\w'\-]*", match.group("reason"))) >= REASON_WORDS


def _added_python_lines(root: Path, base: str) -> dict[str, set[int]]:
    """Map each tracked non-test `.py` file changed since base to its added working-tree line numbers."""
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout

    names = git("diff", "--name-only", "-z", "-M", "--diff-filter=AMR", base, "--", "*.py").split("\0")
    added: dict[str, set[int]] = {}
    for rel in filter(None, names):
        if not rel.endswith(".py") or _is_test_path(rel):
            continue
        for line in git("diff", "-U0", "-M", "--no-color", "--no-ext-diff", base, "--", rel).splitlines():
            match = HUNK.match(line)
            if match:
                start = int(match["start"])
                count = int(match["count"] if match["count"] is not None else 1)
                added.setdefault(rel, set()).update(range(start, start + count))
    return added


def _comments(text: str) -> dict[int, str]:
    """Map each 1-based line number to its Python comment text."""
    found: dict[int, str] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                found[tok.start[0]] = tok.string
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return {}
    return found


def _is_zero_or_none(node: ast.AST | None) -> bool:
    return node is None or (isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool) and node.value == 0)


def _slice_upper_int(node: ast.Slice) -> int | None:
    if not _is_zero_or_none(node.lower) or node.step is not None:
        return None
    if isinstance(node.upper, ast.Constant) and isinstance(node.upper.value, int) and not isinstance(node.upper.value, bool):
        return node.upper.value
    return None


def _python_findings(text: str, lines: set[int]) -> tuple[int, list[tuple[int, int]]]:
    """Return (added_slices_ge_limit, [(lineno, upper)]) for added unreasoned slices."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return 0, []
    comments = _comments(text)
    count = 0
    bad: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            lineno = getattr(node, "lineno", 0)
            if lineno not in lines:
                continue
            upper = _slice_upper_int(node.slice)
            if upper is None or upper < MIN_SLICE_LIMIT:
                continue
            count += 1
            if not _has_truncate_reason(comments.get(lineno, "")):
                bad.append((lineno, upper))
    bad.sort()
    return count, bad


def check(root: Path, base: str) -> Result:
    """Check tracked non-test Python lines added since base for unreasoned `[:N]` truncations."""
    cmp_base = compare_with(root, base)
    if cmp_base is None:
        return Result(skipped=f"base {base} not found")
    added_map = _added_python_lines(root, cmp_base)
    total = 0
    flagged: list[str] = []
    for rel, lines in sorted(added_map.items()):
        path = root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        count, bad = _python_findings(text, lines)
        total += count
        for lineno, upper in bad:
            flagged.append(f"{rel}:{lineno} [:{upper}]")
    return Result(added=total, flagged=flagged)
