"""Test-first check: a test for a scenario new since the base revision must fail on the base source,
and a scenario whose text changed needs at least one test that fails there.

Status: Optional full-profile check. Runs pytest on the extracted base with installed packages, isolates it from current sources and parent test settings, and matches full function and class test IDs.

Implements: check-test-first/test-first-a-changed-scenario-needs-a-test-that-fails-before-the-change
Implements: check-test-first/test-first-a-missing-base-revision-is-reported-not-crashed
Implements: check-test-first/test-first-a-test-run-that-cannot-start-fails-the-check
Implements: check-test-first/test-first-new-scenario-tests-fail-before-the-change
Implements: check-test-first/test-first-tests-for-existing-behavior-are-exempt-and-counted
Implements: check-test-first/test-first-the-base-run-keeps-installed-packages-but-not-the-current-source
"""

import argparse
from dataclasses import dataclass, field
import io
import os
from pathlib import Path
from lockstep.plumbing.checks_config import Config
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

from aes_addons.full_checks.check_changed import change_set, wording_only
from lockstep.plumbing.git_io import compare_with
from lockstep.plumbing.openspec_io import junit_key, req_markers, source_dirs, test_dirs
from lockstep.plumbing.openspec_io import effective_plan, normal, read_plan


class PytestUnavailable(RuntimeError):
    """pytest could not run in Lockstep's environment, so nothing was judged; the check must fail, not accept."""


@dataclass
class Result:
    """Which new-scenario tests were run on the base source, and which of them passed there; which
    changed scenarios were checked, and which of them had no test that failed there."""

    checked: list[str] = field(default_factory=list)
    passed_before: list[str] = field(default_factory=list)
    skipped: str = ""
    existing: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    no_failing_test: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when no new-scenario test passed on the base source and every changed scenario had one that failed."""
        return not self.passed_before and not self.no_failing_test


def _extract(root: Path, base: str, dest: Path) -> None:
    """Unpack the tracked files of revision base into dest."""
    archive = subprocess.run(["git", "-C", str(root), "archive", base], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")


def _scenarios(root: Path) -> set[str]:
    """Scenario IDs a revision defines, in its specs or its active changes.

    Reading both means a scenario still in a change is checked, and archiving a change, which only
    moves its scenarios into the specs, makes none of them new.

    Args:
        root: Repository root at that revision.

    Returns:
        The scenario IDs.
    """
    return set(read_plan(root).scenarios) | set(read_plan(root, changes=True).scenarios)


def _changed_scenarios(root: Path, old: Path, start: str = "") -> list[str]:
    """Scenario IDs both revisions' effective plans define with different text, minus those declared wording-only.

    Args:
        root: Repository root at the current revision.
        old: The base revision's files.
        start: Commit the branch started from; its `Wording-only:` commit-message lines count.

    Returns:
        The IDs, sorted.
    """
    now, before = effective_plan(root), effective_plan(old)
    declared = wording_only(change_set(root, old, start))
    return sorted(
        s for s in set(now.scenario_text) & set(before.scenario_text)
        if normal(now.scenario_text[s]) != normal(before.scenario_text[s])
        and s not in declared and now.parent.get(s) not in declared
    )


def _outcomes(report: Path, to_run: list[str]) -> tuple[set[str], set[str], set[str]]:
    """Match JUnit results to the exact requested nodes, including class methods."""
    passed, failed, skipped = set(), set(), set()
    by_test = {junit_key(n): n for n in to_run}
    for case in ET.parse(report).iter("testcase"):
        name = case.get("name", "")
        method = name.split("[")[0]
        if not (target := by_test.get((case.get("classname", ""), method))):
            continue
        node = target + name[len(method):]
        tags = {child.tag for child in case} - {"system-out", "system-err", "properties"}
        # Lockstep's pytest plugin reports a skip as a failure (an error when it skipped in setup) whose message
        # says "a skipped test proves nothing"; on the base that is still a skip, never evidence of the old behavior.
        bad = case.find("failure") if tags == {"failure"} else case.find("error") if tags == {"error"} else None
        turned = bad is not None and "a skipped test proves nothing" in (bad.get("message") or "")
        if not tags:
            passed.add(node)
        elif tags == {"skipped"} or turned:
            skipped.add(node.split("[")[0])
        else:
            failed.add(node.split("[")[0])
    return passed, failed, skipped


def check(root: Path, base: str) -> Result:
    """Run tests for scenarios added since base, and every test of a scenario changed since base, against base's source.

    Args:
        root: Repository root (the current revision's working tree).
        base: Git revision to compare with, such as `origin/main`.

    Returns:
        The tests checked and those that already passed on base.
    """
    root = Path(root)
    start = compare_with(root, base)  # where the branch started, so merges into base since then are not counted
    if start is None:
        return Result(skipped=f"base {base} not found")
    with tempfile.TemporaryDirectory() as tmp:
        # Stop pytest's upward configuration search outside the archive without masking the project's own settings.
        (Path(tmp) / "pytest.ini").touch()
        old = Path(tmp) / "base"
        old.mkdir()
        _extract(root, start, old)
        new_ids = _scenarios(root) - _scenarios(old)
        nodes = sorted({node for ident, _, node in req_markers(root, existing=False) if ident in new_ids})
        exempt = sorted({node for ident, _, node in req_markers(root, existing=True) if ident in new_ids})
        changed = _changed_scenarios(root, old, start)
        changed_tests = {sid: sorted({node for ident, _, node in req_markers(root) if ident == sid}) for sid in changed}
        result = Result(checked=nodes, existing=exempt, changed=changed)
        result.no_failing_test = [sid for sid, tests in changed_tests.items() if not tests]
        to_run = sorted(set(nodes) | {node for tests in changed_tests.values() for node in tests})
        if not to_run:
            return result
        for folder in test_dirs(root):
            destination = old / folder.relative_to(root)
            shutil.rmtree(destination, ignore_errors=True)
            if folder.is_dir():
                shutil.copytree(folder, destination)
        report = old / "report.xml"
        paths = [old / d.relative_to(root) for d in [*source_dirs(root), *test_dirs(root)]]
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(str(p) for p in paths)}
        env.pop("PYTEST_ADDOPTS", None)  # A caller's -k or -m can silently deselect the requested tests.
        # An editable install's .pth would load a package new since base from the current tree: drop its paths,
        # but keep the interpreter's own installation (a .venv inside the repository holds pytest's plugins).
        inside = f"p.startswith({str(root.resolve()) + os.sep!r}) and not p.startswith(sys.prefix + os.sep)"
        drop = f"import os, sys, pytest; sys.path[:] = [p for p in sys.path if not ({inside})]"
        try:
            ran = subprocess.run(
                [sys.executable, "-c", f"{drop}; sys.exit(pytest.main(sys.argv[1:]))",
                 "--rootdir=.", "--confcutdir=.", "--junit-prefix=", "-p", "no:cacheprovider", f"--junitxml={report}", *to_run],
                cwd=old,
                env=env,
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
            )
        except OSError as err:
            raise PytestUnavailable(f"pytest could not run: {sys.executable} cannot be started ({err})") from err
        if not report.exists():  # no report means no test ran (pytest missing, or a usage error): never "all failed"
            detail = (ran.stderr or ran.stdout).strip().splitlines()[-1:] or [f"exit {ran.returncode}"]
            raise PytestUnavailable(f"pytest could not run with {sys.executable}: {detail[0]}. "
                                    "Install pytest in Lockstep's environment.")
        passed, failed, skipped = _outcomes(report, to_run)
        result.passed_before = sorted(n for n in passed if n.split("[")[0] in set(nodes))  # new-scenario tests only
        # A changed scenario's test is evidence only when it failed or errored on the base, or was not reported
        # there at all (its file could not be imported). One whose every case passed (all parameters) or that was
        # skipped there shows nothing about the old behavior.
        passing = ({n.split("[")[0] for n in passed} | skipped) - failed
        result.no_failing_test = sorted(
            result.no_failing_test + [sid for sid, tests in changed_tests.items() if tests and set(tests) <= passing]
        )
        return result


def run(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print tests that passed on base and return the exit status."""
    try:
        result = check(root, args.base)
    except PytestUnavailable as err:
        print(err)
        print("RESULT test-first pytest_unavailable=1 exit=1")
        return 1
    if result.skipped:
        print(f"RESULT test-first skipped=\"{result.skipped}\" exit=0")
        return 0
    for node in result.passed_before:
        args.note(node, "passed-before", node)
        print(f"passed-before {node}  (it does not prove the new behavior)")
    for node in result.existing:
        print(f"existing      {node}  (marked existing=True; not run on the base)")
    for ident in result.no_failing_test:
        args.note(ident, "no-failing-test", ident)
        print(f"no-failing-test {ident}  (its text changed and no test marked for it fails on the base source; "
              "change a test, or add `Wording-only: <id>` to the plan)")
    print(f"RESULT test-first checked={len(result.checked)} existing={len(result.existing)} "
          f"passed_before={len(result.passed_before)} changed={len(result.changed)} "
          f"no_failing_test={len(result.no_failing_test)} exit={int(not result.ok)}")
    return int(not result.ok)
