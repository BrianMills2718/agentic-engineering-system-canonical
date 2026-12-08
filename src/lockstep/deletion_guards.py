"""Run the contract lock and criteria coverage against the merge base inside `ship`, so a merge cannot drop a contract test or a listed ask.

The two guards also run as commit hooks, but a repository without lefthook, or a `--no-verify` commit, skips those;
this is the gate that cannot be skipped. Both guards use the standard library only and are called in-process.

Implements: ship/ship-runs-the-deletion-guards-against-the-merge-base

Requirement text (generated):
    ship/ship-runs-the-deletion-guards-against-the-merge-base: Before the planning gates and the
        check, `ship` SHALL run the contract lock and criteria coverage in-process with `--repo` the
        repository and `--base` the commit where the branch left the default branch. It SHALL refuse
        the merge, pushing nothing, when either guard exits 1 (showing what it printed), when either
        exits 2 or raises (saying the guard could not run, which is not a verdict), and when git
        cannot name a merge base. A repository with no contract test and no opted-in criteria list
        SHALL pass silently. No `checks:` setting SHALL turn this gate off, and it SHALL run on
        every `ship`, whether or not the tree check is reused from an earlier pass.
"""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
from typing import Callable

from lockstep import contract_lock, criteria_coverage
from lockstep.ship_planning import merge_base

_GUARDS: tuple[tuple[str, Callable[[list[str]], int]], ...] = (
    ("contract-lock", contract_lock.main),
    ("criteria-coverage", criteria_coverage.main),
)


def _run_guard(main: Callable[[list[str]], int], argv: list[str]) -> tuple[int, str]:
    """Call one guard's main with argv; return (exit code, what it printed). A crash counts as exit 2."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = int(main(argv) or 0)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 2
        except Exception as exc:  # noqa: BLE001  # any crash means could not run, never a pass
            print(f"{type(exc).__name__}: {exc}")
            code = 2
    return code, out.getvalue().strip()


def refusal(repo: Path, say: Callable[[str], None]) -> str | None:
    """Return why the deletion guards stop the merge, or None when both pass against the merge base."""
    base = merge_base(repo)
    if not base:
        return ("deletion guards could not run: git found no merge base with the default branch, so a deleted contract "
                "test or listed ask could not be checked (this is not a verdict); fetch origin and ship again")
    for name, main in _GUARDS:
        code, said = _run_guard(main, ["--repo", str(repo), "--base", base])
        if code == 0:
            if said:
                say(f"ship: {said.splitlines()[-1]}")
            continue
        if code == 1:
            return f"{name} refused this merge (compared with merge base {base[:8]}):\n{said}"
        return f"{name} could not run (exit {code}); this is not a verdict, and nothing merges unchecked:\n{said}"
    say(f"ship: deletion guards passed against merge base {base[:8]}")
    return None
