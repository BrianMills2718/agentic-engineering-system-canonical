"""Fail only on maintainability findings this branch adds (plus configurable banned_imports and repo line budgets).

Status: Active in verify and ship; blocks 500-line file growth, enforces repo line-ceiling growth (`grow=1`, `total_mode: block`), records individual findings, and enforces configurable `banned_imports`.

Implements: check-maintainability/maintainability-defaults-to-block-with-500-line-file-cap-and-honors-warn-or-off
Implements: check-maintainability/maintainability-enforces-an-opt-in-max-prod-lines-repository-budget
Implements: check-maintainability/maintainability-enforces-configurable-banned-imports-rules
Implements: check-maintainability/maintainability-only-findings-the-branch-adds-fail
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import tokenize
from collections import Counter, defaultdict
from pathlib import Path

from lockstep.plumbing.checks_config import BannedImportRule
from lockstep.plumbing.git_io import compare_with, extract, git as _git
from lockstep.plumbing.sprawl_io import budget_findings, count_prod_lines

RUFF = ["uvx", "ruff@0.14.0", "check", "--isolated", "--select", "BLE,S110,S112,C901", "--output-format", "json", "--exit-zero"]
WINDOW = 6  # code lines in a duplicate window
SKIPPED = {tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}
COMPLEX = re.compile(r"^`(?P<name>[^`]+)` is too complex \((?P<n>\d+) > \d+\)$")


class _ToolFailed(RuntimeError):
    pass


def _python_files(root: Path, folders: list[str]) -> list[str]:
    listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *folders).split("\0")
    return sorted(p for p in set(listed) if p.endswith(".py") and (root / p).is_file())


def _renames(root: Path, base: str) -> dict[str, str]:
    """Base path -> working-tree path for files renamed on the branch (staged or committed)."""
    parts, renamed, i = _git(root, "diff", "-M", "--name-status", "-z", base).split("\0"), {}, 0
    while i < len(parts) and parts[i]:
        if parts[i].startswith(("R", "C")):  # a copy is listed but keeps its original
            if parts[i].startswith("R"):
                renamed[parts[i + 1]] = parts[i + 2]
            i += 3
        else:
            i += 2
    return renamed


def _json_output(name: str, done: subprocess.CompletedProcess) -> list:
    try:
        found = json.loads(done.stdout)
    except json.JSONDecodeError as exc:
        raise _ToolFailed(f"{name} exit {done.returncode}: {(done.stderr or done.stdout).strip()[-300:]}") from exc
    if not isinstance(found, list):
        raise _ToolFailed(f"{name} printed JSON that is not a list")
    return found


def _ruff(cwd: Path, files: list[str]) -> list[dict]:
    if not files:
        return []
    done = subprocess.run([*RUFF, *files], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:  # --exit-zero: findings exit 0, so anything else is a failed run
        raise _ToolFailed(f"ruff exit {done.returncode}: {done.stderr.strip()[-300:]}")
    found = _json_output("ruff", done)
    for item in found:
        item["filename"] = Path(item["filename"]).resolve().relative_to(cwd.resolve()).as_posix()
    return found


def _code_lines(text: str) -> list[str]:
    """Code lines as token text: no blank, comment, import or docstring lines (generated plan copies sit in
    docstrings, so the same requirement text in two files is not duplicate code)."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):  # not parseable: fall back to the plain lines
        return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    rows: dict = defaultdict(list)
    statement_start, in_import = True, False
    for tok in tokens:
        if tok.type == tokenize.NEWLINE:
            statement_start, in_import = True, False
        elif in_import or tok.type in SKIPPED or (tok.type == tokenize.STRING and statement_start):
            continue  # a whole import statement, or a string that starts one (docstring, bare string)
        elif statement_start and tok.string in ("import", "from"):
            in_import = True
        else:
            statement_start = False
            rows[tok.start[0]].append(tok.string)
    return [" ".join(row) for _, row in sorted(rows.items())]


def _duplicates(cwd: Path, files: list[str]) -> dict[str, list[str]]:
    """Each window of WINDOW code lines that occurs more than once, with the file of every occurrence.

    pylint duplicate-code was tried first and dropped: with three identical blocks it reports only one
    pair, so a third copy of existing code passed, and it took 6 to 13 seconds a tree (measured
    2026-11-24 on AES).
    """
    seen: dict = defaultdict(list)
    for name in files:
        lines = _code_lines((cwd / name).read_text(errors="replace", encoding="utf-8"))
        for i in range(len(lines) - WINDOW + 1):
            seen[hashlib.sha1("\n".join(lines[i:i + WINDOW]).encode()).hexdigest()[:16]].append(name)
    return {key: sorted(where) for key, where in seen.items() if len(where) > 1}


def _findings(cwd: Path, files: list[str]) -> dict:
    """Plain ruff findings with their paths, complexity per function name, duplicate blocks, line counts."""
    plain: dict = defaultdict(list)
    complexity: dict = defaultdict(list)
    for item in _ruff(cwd, files):
        hit = COMPLEX.match(item["message"]) if item["code"] == "C901" else None
        if hit:
            complexity[hit.group("name")].append([int(hit.group("n")), item["filename"]])
        else:
            plain[f"{item['code']} {item['message']}"].append(item["filename"])
    lines = {f: count_prod_lines((cwd / f).read_text(errors="replace", encoding="utf-8")) for f in files}
    return {"plain": dict(plain), "cx": dict(complexity), "dup": _duplicates(cwd, files), "lines": lines}


def _base_findings(root: Path, base: str, folders: list[str]) -> dict:
    """Findings for the base tree, cached under the git folder by commit, folders and this script's hash."""
    sha = _git(root, "rev-parse", base).strip()
    common = Path(_git(root, "rev-parse", "--git-common-dir").strip())
    common = common if common.is_absolute() else root / common
    from lockstep.plumbing import sprawl_io
    script = hashlib.sha256(Path(__file__).read_bytes() + Path(sprawl_io.__file__).read_bytes() + ",".join(folders).encode()).hexdigest()[:16]
    cached = common / "maintainability-ratchet" / f"{sha}-{script}.json"
    try:
        return json.loads(cached.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        pass  # no cache yet, or a damaged one: compute again and overwrite it
    with tempfile.TemporaryDirectory() as tmp:
        base_root = Path(tmp)
        extract(root, sha, base_root, folders)
        files = sorted(p.relative_to(base_root).as_posix() for p in base_root.rglob("*.py"))
        found = _findings(base_root, files)
    cached.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=cached.parent, suffix=".tmp")
    os.close(fd)
    try:
        Path(temp).write_text(json.dumps(found), encoding="utf-8")
        os.replace(temp, cached)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise
    return found


def _plain(head: dict, base: dict) -> list[str]:
    new = []
    for key, paths in sorted(head.items()):
        before = base.get(key, [])
        if len(paths) > len(before):
            grew = sorted(p for p, n in Counter(paths).items() if n > Counter(before)[p]) or sorted(set(paths))
            new.append(f"new {key} in {', '.join(grew)} (base {len(before)}, now {len(paths)})")
    return new


def _complexity(head: dict, base: dict) -> list[str]:
    """Functions of one name are compared most complex first; one more complex than its base pair is new."""
    new = []
    for name, entries in sorted(head.items()):
        before = sorted((n for n, _ in base.get(name, [])), reverse=True)
        for i, (value, path) in enumerate(sorted(entries, key=lambda e: e[0], reverse=True)):
            if i >= len(before) or value > before[i]:
                was = before[i] if i < len(before) else "at or under the limit"
                new.append(f"new C901 {path}: `{name}` complexity {value} (base {was})")
    return new


def _copies(windows: dict[str, list[str]]) -> int:
    """Repeated windows: every occurrence after the first of each window of code lines."""
    return sum(len(where) - 1 for where in windows.values())


def _duplicates_added(head: dict[str, list[str]], base: dict[str, list[str]]) -> list[str]:
    if _copies(head) <= _copies(base):
        return []
    grew = sorted({", ".join(sorted(set(where))) for key, where in head.items() if len(where) > len(base.get(key, [None]))})
    return [f"new duplicate code: {_copies(base)} repeated {WINDOW}-line windows on the base, {_copies(head)} now; in "
            + ("; ".join(grew) if grew else "files already sharing code")]


def _growth(head: dict, base: dict, renamed: dict, max_lines: int) -> list[str]:
    before = {renamed.get(p, p): n for p, n in base.items()}
    return [f"new file-growth {path}: {n} lines, over {max_lines} (base {before.get(path, 'absent')})"
            for path, n in sorted(head.items()) if n > max_lines and n > before.get(path, 0)]


def _imported_modules(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
    except (OSError, SyntaxError):
        return set()
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module)
    return mods


def _in_folder(rel: str, folder: str) -> bool:
    return rel == folder or rel.startswith(folder + "/")


def _banned_import_findings(root: Path, rules: tuple[BannedImportRule, ...]) -> list[str]:
    if not rules:
        return []
    folders = sorted({f for r in rules for f in r.folders})
    files = _python_files(root, folders)
    findings: list[str] = []
    for rel in files:
        imported: set[str] | None = None
        for rule in rules:
            if not any(_in_folder(rel, f) for f in rule.folders) or any(_in_folder(rel, a) for a in rule.allow):
                continue
            imported = _imported_modules(root / rel) if imported is None else imported
            hits = sorted(b for b in rule.modules if any(m == b or m.startswith(b + ".") for m in imported))
            suffix = f" ({rule.reason})" if rule.reason else ""
            findings.extend(f"banned-import {rel} imports {mod}{suffix}" for mod in hits)
    return findings


def _compare(root: Path, base: str, folders: list[str], max_lines: int,
             max_prod_lines: int | None = None, addons: tuple | None = None,
             total_mode: str = "block", addons_mode: str = "block",
             banned_imports: tuple[BannedImportRule, ...] = ()) -> tuple[list[str], int, int]:
    """Return the new findings as printable lines (`report: ` lines never fail), and the base and head finding totals."""
    b = _base_findings(root, base, folders)
    h = _findings(root, _python_files(root, folders))
    new = _plain(h["plain"], b["plain"]) + _complexity(h["cx"], b["cx"]) + _duplicates_added(h["dup"], b["dup"])
    new += _growth(h["lines"], b["lines"], _renames(root, base), max_lines)
    new += _banned_import_findings(root, banned_imports)
    for line in budget_findings(h["lines"], b["lines"], max_prod_lines, addons, grow=1):
        mode = addons_mode if line.startswith("budget-exceeded add-on ") else total_mode
        new.append(("" if mode == "block" else "report: ") + line)
    return new, _total(b), _total(h)


def _total(found: dict) -> int:
    return sum(map(len, found["plain"].values())) + sum(map(len, found["cx"].values())) + _copies(found["dup"])


def run(root: Path, base_rev: str = "origin/main", folders: tuple[str, ...] = ("src", "scripts"),
        max_lines: int = 500, max_prod_lines: int | None = None, addons: tuple | None = None,
        total_mode: str = "block", addons_mode: str = "block",
        banned_imports: tuple[BannedImportRule, ...] = (), *, findings: list[dict] | None = None) -> int:
    """Print the new findings and the RESULT line; return 0 (nothing new or no base), 1 (new) or 2 (a tool failed)."""
    root = root.resolve()
    kept = [f for f in folders if f]
    base = compare_with(root, base_rev)
    if base is None:
        print(f"RESULT maintainability skipped=base-missing base={base_rev} exit=0")
        return 0
    changed = [p for p in _git(root, "diff", "--name-only", "-z", base, "--", *kept).split("\0") if p.endswith(".py")]
    untracked = [p for p in _git(root, "ls-files", "-z", "--others", "--exclude-standard", "--", *kept).split("\0") if p.endswith(".py")]
    if not changed and not untracked:
        if banned := _banned_import_findings(root, banned_imports):
            if findings is not None:
                findings.extend({"target": line, "code": "banned-import", "detail": line} for line in banned)
            for line in banned:
                print(line)
            print(f"RESULT maintainability new={len(banned)} base_findings=0 head_findings={len(banned)} exit=1")
            return 1
        print("RESULT maintainability skipped=no-python-change exit=0")
        return 0
    try:
        new, base_total, head_total = _compare(root, base, kept, max_lines, max_prod_lines, addons, total_mode,
                                                   addons_mode, banned_imports)
    except (_ToolFailed, subprocess.CalledProcessError, OSError) as exc:
        print(f"maintainability: a tool failed: {exc}")
        print("RESULT maintainability tool-failed exit=2")
        return 2
    for line in new:
        print(line)
    new = [line for line in new if not line.startswith("report: ")]
    if findings is not None:
        findings.extend({"target": line, "code": "maintainability", "detail": line} for line in new)
    code = 1 if new else 0
    print(f"RESULT maintainability new={len(new)} base_findings={base_total} head_findings={head_total} exit={code}")
    return code


def main(argv: list[str] | None = None) -> int:
    """The same check with no `lockstep.yaml` mode applied: `python -m lockstep.checks_domain.check_maintainability`."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--folders", default="src,scripts", help="comma-separated folders to read")
    parser.add_argument("--max-lines", type=int, default=500)
    args = parser.parse_args(argv)
    return run(Path(args.repo), args.base, tuple(args.folders.split(",")), args.max_lines)


if __name__ == "__main__":
    raise SystemExit(main())
