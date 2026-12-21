"""pytest plugin: registers the `req` marker and never lets a skipped test count as a pass.

Status: Active; registers `@pytest.mark.req` and `@pytest.mark.skip_ok` markers and rejects unreasoned skips.

Implements: pytest-plugin/a-skipped-test-fails-unless-it-says-why-skipping-is-right
Implements: pytest-plugin/the-pytest-plugin-ships-as-a-pytest11-entry-point

Requirement text (generated):
    pytest-plugin/a-skipped-test-fails-unless-it-says-why-skipping-is-right: Wherever Lockstep is
        installed, its pytest plugin SHALL report a test that skips (in setup or in the call) as
        failed, naming the skip reason, unless the test carries `@pytest.mark.skip_ok("<reason>")`
        with a non-empty reason. A test file that skips at collection SHALL be reported as a
        collection error. An expected failure (`xfail`) SHALL be reported as pytest reports it.
    pytest-plugin/the-pytest-plugin-ships-as-a-pytest11-entry-point: Installing Lockstep SHALL
        register the `req` marker with pytest through a `pytest11` entry point
        (`lockstep.checks.plugin`), and registering it SHALL stay compatible with a project that
        also declares `req` in its own pytest configuration.
"""

from collections.abc import Generator
from typing import Any

import pytest

_HOW = ("a skipped test proves nothing, so it is not a pass; install what it needs, or mark it "
        '@pytest.mark.skip_ok("<why skipping is right here>")')


def pytest_configure(config: object) -> None:
    """Register the `req` and `skip_ok` markers so pytest does not warn about them.

    Args:
        config: The pytest config object.
    """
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


def _skip_allowed(item: pytest.Item) -> bool:
    """Return whether the test carries `skip_ok` with a non-empty reason."""
    marker = item.get_closest_marker("skip_ok")
    if marker is None:
        return False
    reason = marker.args[0] if marker.args else marker.kwargs.get("reason", "")
    return isinstance(reason, str) and bool(reason.strip())


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Generator[None, Any, None]:
    """Report a skipped test (setup or call) as failed unless it carries a reasoned `skip_ok`; xfail is left alone."""
    outcome = yield
    report: pytest.TestReport = outcome.get_result()
    if report.skipped and not hasattr(report, "wasxfail") and not _skip_allowed(item):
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
