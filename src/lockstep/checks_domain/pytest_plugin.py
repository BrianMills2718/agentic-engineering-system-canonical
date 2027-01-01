"""pytest plugin: registers `req`/`skip_ok`, blocks unreasoned skips, and exposes `spec_examples` + `record_example_result`.

Status: Registers test markers, blocks unjustified skips and records observed example results for the same test run and working tree as the marked JUnit tests.

Implements: pytest-plugin/a-skipped-test-fails-unless-it-says-why-skipping-is-right
Implements: pytest-plugin/spec-examples-loader-and-tree-bound-result-recorder
Implements: pytest-plugin/the-pytest-plugin-ships-as-a-pytest11-entry-point
"""

from collections.abc import Generator
import json, os
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from lockstep.plumbing.git_io import tested_tree
from lockstep.plumbing.openspec_io import EXAMPLE_RESULTS, spec_examples as spec_examples

_RUN_ID = uuid4().hex

_HOW = ("a skipped test proves nothing, so it is not a pass; install what it needs, or mark it "
        '@pytest.mark.skip_ok("<why skipping is right here>")')


def record_example_result(
    scenario_id: str, case: str, actual: object, *, expected: object | None = None,
    passed: bool = True, repo: Path | None = None,
) -> Path:
    """Append one tree-bound spec-example outcome to `.code2check/example-results.json` and return its path."""
    root = (repo or Path.cwd()).resolve()
    if expected is None:
        expected = next((row.expected for row in spec_examples(scenario_id, root) if row.case == case), None)
        if expected is None:
            raise ValueError(f"Unknown example {scenario_id}/{case}")
    out = root / EXAMPLE_RESULTS
    out.parent.mkdir(parents=True, exist_ok=True)
    rec = {"run": _RUN_ID, "tree": tested_tree(root), "scenario": scenario_id, "case": case,
           "expected": str(expected), "actual": str(actual), "passed": passed is True and str(actual) == str(expected)}
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return out


def pytest_sessionstart(session: pytest.Session) -> None:
    """Share a run ID across pytest workers and renew it for each in-process session."""
    global _RUN_ID
    _RUN_ID = os.environ.get("PYTEST_XDIST_TESTRUNUID") or uuid4().hex


def pytest_configure(config: object) -> None:
    """Register the `req` and `skip_ok` markers so pytest does not warn about them."""
    for line in (
        'req(id, existing=False): the OpenSpec scenario this test verifies, as "<capability>/<scenario-slug>"; '
        "existing=True when the behavior already existed before the scenario was written",
        "skip_ok(reason): this test may skip, for the stated reason; without it Lockstep reports a skip as a failure",
    ):
        config.addinivalue_line("markers", line)  # type: ignore[attr-defined]  # config is typed object; pytest passes Config


def _skip_reason(report: pytest.TestReport | pytest.CollectReport) -> str:
    """Return the reason pytest recorded for a skip report."""
    longrepr = report.longrepr
    return str(longrepr[2]) if isinstance(longrepr, tuple) and len(longrepr) == 3 else str(longrepr)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Generator[None, Any, None]:
    """Report a skipped test (setup or call) as failed unless it carries a reasoned `skip_ok`; xfail is left alone."""
    outcome = yield
    report: pytest.TestReport = outcome.get_result()
    if report.when == "teardown" and item.get_closest_marker("req"):
        report.user_properties.append(("lockstep-run", _RUN_ID))
    if report.skipped and not hasattr(report, "wasxfail"):
        marker = item.get_closest_marker("skip_ok")
        reason = marker and (marker.args[0] if marker.args else marker.kwargs.get("reason"))
        if isinstance(reason, str) and reason.strip():
            return
        report.outcome = "failed"
        report.longrepr = f"{_skip_reason(report)}\n{_HOW}"


@pytest.hookimpl(hookwrapper=True)
def pytest_make_collect_report(collector: pytest.Collector) -> Generator[None, Any, None]:
    """Report a test file that skips at collection (module-level importorskip or skip) as a collection error."""
    outcome = yield
    report: pytest.CollectReport = outcome.get_result()
    if report.skipped and isinstance(collector, pytest.Module):
        report.outcome = "failed"
        report.longrepr = (f"{collector.nodeid} skipped at collection: {_skip_reason(report)}\n{_HOW}; "
                           "a whole-file skip cannot carry skip_ok, so move the import into the tests")
