"""Tests for the generated docs status page."""

from pathlib import Path

import pytest

from lockstep.checks_domain.project_docstrings import project
from lockstep.checks_domain.status_report import STATUS_PAGE, report
from lockstep_checks_support import write, repo  # noqa: F401  # re-exported as pytest fixture

IMPL = '''
    """Core module."""


    def run():
        """Run the thing.

        Implements: core/do-the-thing
        """
'''
TEST = '''
    import pytest

    @pytest.mark.req("core/it-works")
    def test_works():
        assert True
'''


@pytest.fixture
def documented(repo: Path) -> Path:
    """The example repository with a docs folder, an implementer and a test."""
    write(repo, "docs/index.md", "# Docs\n")
    write(repo, "src/pkg/mod.py", IMPL)
    write(repo, "tests/test_mod.py", TEST)
    return repo


@pytest.mark.req("status-report/status-page-lists-every-requirement-with-its-coverage-state", existing=True)
def test_status_page_lists_every_requirement_with_its_coverage_state(documented):
    assert "docs/status.md" in project(documented)
    page = (documented / STATUS_PAGE).read_text()
    data = report(documented, use_results=False)
    assert "| `core/do-the-thing` | not run at this revision | `pkg.mod.run` (`src/pkg/mod.py:4`) |" in page
    assert "| `core/it-works` | `core/do-the-thing` | not run at this revision | `tests/test_mod.py::test_works` |" in page
    for ident, row in {**data.requirements, **data.scenarios}.items():
        assert f"| `{ident}` |" in page and row.state in page
    assert "tests not run at this revision" in page
    assert project(documented, check=True) == []


@pytest.mark.req("status-report/stale-status-page-fails-the-check", existing=True)
def test_stale_status_page_fails_the_check(documented):
    project(documented)
    write(documented, "tests/test_more.py", TEST.replace("test_works", "test_again"))
    assert project(documented, check=True) == ["docs/status.md", "docs/links.json"]
    project(documented)
    assert "`tests/test_mod.py::test_works`, `tests/test_more.py::test_again`" in (documented / STATUS_PAGE).read_text()


@pytest.mark.req("status-report/status-page-lists-every-requirement-with-its-coverage-state", existing=True)
def test_no_page_without_a_docs_folder(repo):
    write(repo, "src/pkg/mod.py", IMPL)
    project(repo)
    assert not (repo / STATUS_PAGE).exists()


@pytest.mark.req("status-report/status-page-lists-every-requirement-with-its-coverage-state", existing=True)
def test_cli_status_md(documented, capsys):
    from lockstep.checks_cli import run_status

    assert run_status(["--repo", str(documented), "--md"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# Requirement status")
    assert "| `core/do-the-thing` |" in out


@pytest.mark.req("status-report/an-ignored-status-page-is-not-reported-stale", existing=True)
def test_an_ignored_status_page_is_not_reported_stale(documented):
    import subprocess

    subprocess.run(["git", "init", "-q", str(documented)], check=True)
    write(documented, ".gitignore", "docs/status.md\n")
    project(documented)
    write(documented, "tests/test_more.py", TEST.replace("test_works", "test_again"))
    assert "docs/status.md" not in project(documented, check=True)
    assert "docs/status.md" in project(documented)
    assert "`tests/test_more.py::test_again`" in (documented / STATUS_PAGE).read_text()
