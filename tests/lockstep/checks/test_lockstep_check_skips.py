"""Tests that Lockstep's pytest plugin never lets a skipped test count as a pass, run through a real pytest."""

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest


def run_pytest(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    """Write body as a test file in an empty project and run pytest on it with Lockstep's plugin loaded."""
    (tmp_path / "test_case.py").write_text(textwrap.dedent(body))
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-rA", "-p", "no:cacheprovider", "-p", "no:xdist",
                           str(tmp_path / "test_case.py")],
                          cwd=tmp_path, capture_output=True, text=True, timeout=60)


@pytest.mark.req("lockstep-checks/a-test-that-skips-because-a-tool-is-missing-fails")
def test_a_test_that_skips_because_a_tool_is_missing_fails(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        def test_worker():
            pytest.skip("node not installed")
    """)
    assert done.returncode != 0, done.stdout
    assert "node not installed" in done.stdout and "1 failed" in done.stdout


@pytest.mark.req("lockstep-checks/a-test-that-skips-because-a-tool-is-missing-fails")
def test_a_skip_marker_without_skip_ok_fails(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        @pytest.mark.skipif(True, reason="lefthook is not installed")
        def test_hooks():
            pass
    """)
    assert done.returncode != 0 and "lefthook is not installed" in done.stdout


@pytest.mark.req("lockstep-checks/a-reasoned-skip-ok-skip-stays-a-skip", existing=True)
def test_a_reasoned_skip_ok_skip_stays_a_skip(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        @pytest.mark.skip_ok("Windows-only behavior")
        def test_windows_paths():
            pytest.skip("not on Windows")
    """)
    assert done.returncode == 0, done.stdout
    assert "1 skipped" in done.stdout and "failed" not in done.stdout


@pytest.mark.req("lockstep-checks/a-skip-ok-with-no-reason-does-not-allow-the-skip")
def test_a_skip_ok_with_no_reason_does_not_allow_the_skip(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        @pytest.mark.skip_ok
        def test_thing():
            pytest.skip("node not installed")

        @pytest.mark.skip_ok("  ")
        def test_blank():
            pytest.skip("node not installed")
    """)
    assert done.returncode != 0 and "2 failed" in done.stdout


@pytest.mark.req("lockstep-checks/a-file-that-skips-at-collection-is-an-error")
def test_a_file_that_skips_at_collection_is_an_error(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        pytest.importorskip("a_module_that_is_missing")

        def test_never_runs():
            pass
    """)
    assert done.returncode != 0, done.stdout
    assert "a_module_that_is_missing" in done.stdout and "error" in done.stdout.lower()


@pytest.mark.req("lockstep-checks/an-expected-failure-is-unchanged", existing=True)
def test_an_expected_failure_is_unchanged(tmp_path):
    done = run_pytest(tmp_path, """
        import pytest

        @pytest.mark.xfail(reason="known bug")
        def test_known_bug():
            assert False
    """)
    assert done.returncode == 0 and "1 xfailed" in done.stdout
