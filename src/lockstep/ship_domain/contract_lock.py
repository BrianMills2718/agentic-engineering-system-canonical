#!/usr/bin/env python3
"""Refuse a commit that silently deletes, skips, or weakens a user-visible contract test.

Brian, 2026-12-04 ("i approve your recommendations"): built features repeatedly vanished during
later redesigns because ordinary unit tests checked hidden substrings or were silently rewritten to
pass. Rule: agents/topics/criteria-and-status.md; Policy `user-contract-lock`.

Inspects contract test files matching `tests/test_user_contract.py`,
`tests/test_user_contract_*.py`, or `tests/user_contract.spec.{js,mjs,ts}` (at any directory depth)
against a base git revision (`HEAD` or `--base REF`). Silent (exit 0, prints nothing) in
repositories with no contract test file.

Adding new contract files, new `test_*` functions / `test(...)` cases, or appending extra
assertions to an existing contract test always passes. Deleting a contract file, deleting/renaming
an existing test, marking an existing test skipped/xfail, or removing/modifying existing statements
inside an existing test is refused (exit 1) unless paired with a new dated approval comment
(`# CONTRACT-CHANGE: "<quote>" (YYYY-MM-DD)` or `# CONTRACT-CUT: "<quote>" (YYYY-MM-DD)` in Python;
`// CONTRACT-CHANGE:` or `// CONTRACT-CUT:` in JS/TS) or, for whole-file deletion, a matching
`docs/retired/` record containing the file path, quote, and valid ISO date.

Usage: lockstep contract-lock [--repo DIR] [--base REF]
Exit 0 pass, 1 refuse, 2 cannot run (a named --base that is not a commit). Writes nothing.
Moved from code2-workspace scripts/ on 2026-12-08 so ship can run it at merge time without a private checkout.

Status: Active; blocks unapproved user-contract test deletions/weakenings and runs both deletion guards at `ship` time.

Implements: contract-lock/deleting-or-weakening-a-contract-test-requires-dated-approval
Implements: contract-lock/lock-applies-only-when-contract-tests-exist
Implements: contract-lock/new-contract-tests-and-stronger-assertions-pass
Implements: contract-lock/ship-runs-the-deletion-guards-against-the-merge-base

Requirement text (generated):
    contract-lock/deleting-or-weakening-a-contract-test-requires-dated-approval: Compared against
        the base revision (`HEAD` or `--base REF`), `lockstep contract-lock` SHALL exit 1, naming
        the file and test name, whenever an existing contract test file is deleted, an existing
        `test_*` function (Python) or `test(...)`/`it(...)` case (JS/TS) is deleted or renamed, an
        existing test is newly marked skipped or expected-fail (`skip`, `skipif`, `xfail`,
        `pytest.skip`, `test.skip`, `it.skip`), or any existing statement inside an existing
        contract test is modified or removed — unless the current file adds a new dated approval
        comment (`# CONTRACT-CUT: "<quote>" (YYYY-MM-DD)` or `# CONTRACT-CHANGE: "<quote>"
        (YYYY-MM-DD)` in Python; `// CONTRACT-CUT:` or `// CONTRACT-CHANGE:` in JS/TS) with a
        non-empty quote and valid ISO date that was not present at the base revision. Deleting an
        entire contract file requires a matching approval comment in a remaining contract file or an
        explicit `--allow-file-delete-record` retirement doc under `docs/retired/` naming the
        deleted file, a non-empty quote, and a valid ISO date.
    contract-lock/lock-applies-only-when-contract-tests-exist: `lockstep contract-lock`
        (`src/lockstep/contract_lock.py`) SHALL inspect user-visible contract test files matching
        `tests/test_user_contract.py`, `tests/test_user_contract_*.py`, or
        `tests/user_contract.spec.{js,mjs,ts}` (at any subdirectory depth). In a repository with no
        such file at either the base revision (`HEAD`, or `--base REF`) or the current working
        tree/index, it SHALL exit 0 and print nothing. A `--base` that does not resolve to a commit
        SHALL exit 2, never pass.
    contract-lock/new-contract-tests-and-stronger-assertions-pass: When a contract test file already
        exists at the base revision, `lockstep contract-lock` SHALL allow adding new `test_*`
        functions (Python) or `test(...)`/`it(...)` cases (JS/TS), adding helper code outside
        existing test functions, and appending additional `assert` or `expect` statements to an
        existing contract test while keeping all prior statements intact.
    contract-lock/ship-runs-the-deletion-guards-against-the-merge-base: Before the planning gates
        and the check, `ship` SHALL run the contract lock and criteria coverage in-process with
        `--repo` the repository and `--base` the commit where the branch left the default branch. It
        SHALL refuse the merge, pushing nothing, when either guard exits 1 (showing what it
        printed), when either exits 2 or raises (saying the guard could not run, which is not a
        verdict), and when git cannot name a merge base. A repository with no contract test and no
        opted-in criteria list SHALL pass silently. No `checks:` setting SHALL turn this gate off,
        and it SHALL run on every `ship`, whether or not the tree check is reused from an earlier
        pass.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import datetime
from collections.abc import Callable
from pathlib import Path
import re
import sys

from lockstep.plumbing.git_io import git_read as git

CONTRACT_PATH_RE = re.compile(
    r"(?:^|/)tests/(?:test_user_contract(?:_[A-Za-z0-9_]+)?\.py|user_contract\.spec\.(?:js|mjs|ts))$"
)
APPROVAL_RE = re.compile(
    r'(?:(?:#|//)\s*|\b)CONTRACT-(?:CUT|CHANGE):\s*"([^"]+)"\s*\((\d{4}-\d{2}-\d{2})\)'
)
JS_TEST_START_RE = re.compile(
    r"""(?m)^[ \t]*(test|it)(\.(?:skip|fixme|only))?\s*\(\s*(['"`])(.+?)\3\s*,"""
)


def is_contract_path(rel: str) -> bool:
    """Return True when `rel` (POSIX-style relative path) is a protected user-contract test file."""
    return bool(CONTRACT_PATH_RE.search(rel.replace("\\", "/")))


def valid_approvals(text: str) -> set[tuple[str, str]]:
    """Extract all valid `(quote, date)` approval markers with non-empty quotes and valid ISO dates."""
    found: set[tuple[str, str]] = set()
    for quote, day in APPROVAL_RE.findall(text):
        q = quote.strip()
        if not q:
            continue
        try:
            datetime.date.fromisoformat(day)
        except ValueError:
            continue
        found.add((q, day))
    return found


def has_new_approval(base_text: str, curr_text: str) -> bool:
    """Return True when `curr_text` adds at least one valid dated approval not present in `base_text`."""
    return bool(valid_approvals(curr_text) - valid_approvals(base_text))


def _decorator_is_skip_or_xfail(dec: ast.expr) -> bool:
    """Return True when a decorator node represents pytest skip, skipif, or xfail."""
    dumped = ast.dump(dec)
    return any(tok in dumped for tok in ("'skip'", "'skipif'", "'xfail'"))


def _stmt_is_skip_call(stmt: ast.stmt) -> bool:
    """Return True when a statement calls `pytest.skip(...)` or `pytest.xfail(...)`."""
    for node in ast.walk(stmt):
        if isinstance(node, ast.Call):
            dumped = ast.dump(node.func)
            if "'skip'" in dumped or "'xfail'" in dumped:
                return True
    return False


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    """Drop a leading string-literal docstring statement from a function body for stable AST checks."""
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def parse_python_tests(source: str) -> dict[str, tuple[bool, list[str]]]:
    """Parse Python contract tests into `{qualname: (is_skipped, [ast_dump_per_stmt])}`."""
    tree = ast.parse(source)
    out: dict[str, tuple[bool, list[str]]] = {}

    def _record(qualname: str, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Record skip status and normalized AST statements for one test function."""
        stmts = _strip_docstring(list(fn.body))
        skipped = any(_decorator_is_skip_or_xfail(d) for d in fn.decorator_list) or any(
            _stmt_is_skip_call(s) for s in stmts
        )
        dumps = [ast.dump(s, include_attributes=False) for s in stmts]
        out[qualname] = (skipped, dumps)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            _record(node.name, node)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    _record(f"{node.name}.{item.name}", item)
    return out


def _is_append_only_stronger(base_stmts: list[str], curr_stmts: list[str]) -> bool:
    """Return True when every statement from `base_stmts` remains reachable in order inside `curr_stmts`."""
    matched: set[int] = set()
    pos = 0
    for b in base_stmts:
        while pos < len(curr_stmts) and curr_stmts[pos] != b:
            pos += 1
        if pos >= len(curr_stmts):
            return False
        matched.add(pos)
        pos += 1
    if not matched:
        return True
    last = max(matched)
    return not any(
        i not in matched and curr_stmts[i].startswith(("Return(", "Raise("))
        for i in range(last)
    )


def check_python_file(rel: str, base_text: str, curr_text: str) -> list[str]:
    """Compare one Python contract test file against base and return violation messages."""
    if has_new_approval(base_text, curr_text):
        return []
    try:
        base_tests = parse_python_tests(base_text)
    except SyntaxError as exc:
        return [f"{rel}: syntax error in base contract test file ({exc})"]
    try:
        curr_tests = parse_python_tests(curr_text)
    except SyntaxError as exc:
        return [f"{rel}: syntax error in modified contract test file ({exc})"]

    problems: list[str] = []
    for name, (base_skip, base_stmts) in sorted(base_tests.items()):
        if name not in curr_tests:
            problems.append(f"{rel}::{name}: contract test deleted or renamed without CONTRACT-CUT/CONTRACT-CHANGE approval")
            continue
        curr_skip, curr_stmts = curr_tests[name]
        if curr_skip and not base_skip:
            problems.append(f"{rel}::{name}: contract test marked skip/xfail without CONTRACT-CHANGE approval")
            continue
        if not _is_append_only_stronger(base_stmts, curr_stmts):
            problems.append(
                f"{rel}::{name}: existing contract assertions/statements modified or removed without CONTRACT-CHANGE approval"
            )
    return problems


def parse_js_tests(source: str) -> dict[str, tuple[bool, int]]:
    """Parse JS/TS contract spec into `{test_title: (is_skipped, expect_count)}`."""
    matches = list(JS_TEST_START_RE.finditer(source))
    out: dict[str, tuple[bool, int]] = {}
    for idx, m in enumerate(matches):
        mod = m.group(2) or ""
        title = m.group(4)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(source)
        block = source[start:end]
        skipped = mod in (".skip", ".fixme")
        expect_n = len(re.findall(r"\bexpect\s*\(", block))
        out[title] = (skipped, expect_n)
    return out


def check_js_file(rel: str, base_text: str, curr_text: str) -> list[str]:
    """Compare one JS/TS contract spec against base and return violation messages."""
    if has_new_approval(base_text, curr_text):
        return []
    base_tests = parse_js_tests(base_text)
    curr_tests = parse_js_tests(curr_text)
    problems: list[str] = []
    for title, (base_skip, base_exp) in sorted(base_tests.items()):
        if title not in curr_tests:
            problems.append(f"{rel}::{title}: JS contract test deleted or renamed without CONTRACT-CUT/CONTRACT-CHANGE approval")
            continue
        curr_skip, curr_exp = curr_tests[title]
        if curr_skip and not base_skip:
            problems.append(f"{rel}::{title}: JS contract test marked skip/fixme without CONTRACT-CHANGE approval")
            continue
        if curr_exp < base_exp:
            problems.append(
                f"{rel}::{title}: JS contract expect() count dropped ({base_exp} -> {curr_exp}) without CONTRACT-CHANGE approval"
            )
    return problems


def has_retirement_record(repo: Path, rel: str) -> bool:
    """Return True when `docs/retired/*.md` names `rel` alongside a valid quoted, dated CONTRACT-CUT/CHANGE."""
    retired_dir = repo / "docs" / "retired"
    if not retired_dir.is_dir():
        return False
    for md in sorted(retired_dir.glob("*.md")):
        txt = md.read_text(encoding="utf-8", errors="replace")
        for line in txt.splitlines():
            if rel in line and valid_approvals(line):
                return True
    return False


def base_contract_files(repo: Path, base_ref: str) -> list[str]:
    """Return sorted relative paths of contract test files present at `base_ref`."""
    listed = git(repo, "ls-tree", "-r", "--name-only", base_ref)
    if not listed:
        return []
    return sorted(p for p in listed.splitlines() if is_contract_path(p))


def check_repo(repo: Path, base_ref: str = "HEAD") -> list[str]:
    """Check every contract test file in `repo` against `base_ref` and return any violations."""
    base_files = base_contract_files(repo, base_ref)
    if not base_files:
        return []

    problems: list[str] = []
    for rel in base_files:
        base_text = git(repo, "show", f"{base_ref}:{rel}")
        if base_text is None:
            continue
        curr_path = repo / rel
        if not curr_path.is_file():
            if not has_retirement_record(repo, rel):
                problems.append(
                    f"{rel}: contract test file deleted without a docs/retired/*.md CONTRACT-CUT record (quote + YYYY-MM-DD)"
                )
            continue
        curr_text = curr_path.read_text(encoding="utf-8", errors="replace")
        if curr_text == base_text:
            continue
        if rel.endswith(".py"):
            problems.extend(check_python_file(rel, base_text, curr_text))
        else:
            problems.extend(check_js_file(rel, base_text, curr_text))
    return problems


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: check contract tests in `--repo` against `--base`."""
    parser = argparse.ArgumentParser(description="Refuse silent deletion or weakening of user-visible contract tests.")
    parser.add_argument("--repo", default=".", help="Repository path (default: current directory)")
    parser.add_argument("--base", help="Git revision to compare against (default: HEAD)")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    if args.base is not None:
        # A base someone named must resolve: ship passes the merge base, and a wrong one is not a pass.
        if git(repo, "rev-parse", "--verify", "--quiet", f"{args.base}^{{commit}}") is None:
            sys.stderr.write(f"contract-lock: cannot run: --base {args.base!r} is not a commit in {repo}\n")
            return 2
    elif git(repo, "rev-parse", "--git-dir") is None or git(repo, "rev-parse", "--verify", "HEAD") is None:
        return 0  # not a repository, or its first commit: nothing to compare against

    problems = check_repo(repo, base_ref=args.base or "HEAD")
    if not problems:
        return 0
    sys.stderr.write("contract-lock refused commit — user-visible contract test(s) deleted, skipped, or weakened:\n")
    for p in problems:
        sys.stderr.write(f"  - {p}\n")
    sys.stderr.write(
        'To change or retire a protected contract test intentionally, add a dated user-approval comment:\n'
        '  # CONTRACT-CHANGE: "<user quote>" (YYYY-MM-DD)   or   # CONTRACT-CUT: "<user quote>" (YYYY-MM-DD)\n'
    )
    return 1


def _run_deletion_guard(guard_main: Callable[[list[str]], int], argv: list[str]) -> tuple[int, str]:
    """Call one deletion guard in-process; return `(exit_code, output)` where crashes count as exit 2."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = int(guard_main(argv) or 0)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
        except Exception as exc:  # noqa: BLE001  # any crash means could not run, never a pass
            print(f"{type(exc).__name__}: {exc}")
            code = 2
    return code, out.getvalue().strip()


def deletion_guards_refusal(repo: Path, say: Callable[[str], None]) -> str | None:
    """Run `contract-lock` and `criteria-coverage` against the merge base inside `ship`."""
    from lockstep.plumbing.ship_io import merge_base
    from lockstep.ship_domain import criteria_coverage

    base = merge_base(repo)
    if not base:
        return ("deletion guards could not run: git found no merge base with the default branch, so a deleted contract "
                "test or listed ask could not be checked (this is not a verdict); fetch origin and ship again")
    for name, guard_main in (("contract-lock", main), ("criteria-coverage", criteria_coverage.main)):
        code, said = _run_deletion_guard(guard_main, ["--repo", str(repo), "--base", base])
        if code == 0:
            if said:
                say(f"ship: {said.splitlines()[-1]}")
            continue
        if code == 1:
            return f"{name} refused this merge (compared with merge base {base[:8]}):\n{said}"
        return f"{name} could not run (exit {code}); this is not a verdict, and nothing merges unchecked:\n{said}"
    say(f"ship: deletion guards passed against merge base {base[:8]}")
    return None


if __name__ == "__main__":
    sys.exit(main())
