"""Tests for src/lockstep/contract_lock.py: refuse silent deletion or weakening of user-visible contract tests."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "src" / "lockstep" / "ship_domain" / "contract_lock.py"


def _git(repo: Path, *args: str) -> str:
    """Run git in a throwaway test repository and fail on non-zero exit."""
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return proc.stdout


def _init_repo(tmp_path: Path) -> Path:
    """Create a minimal git repository with one initial commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "README.md").write_text("# test\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _run_lock(repo: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    """Invoke src/lockstep/contract_lock.py against a test repo."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.req("contract-lock/repository-without-contract-tests-is-silent", existing=True)
def test_repository_without_contract_tests_is_silent(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    (repo / "tests" / "test_unit.py").write_text("def test_ok():\n    assert 1 == 1\n", encoding="utf-8")
    res = _run_lock(repo)
    assert res.returncode == 0
    assert res.stdout == "" and res.stderr == ""


@pytest.mark.req("contract-lock/adding-a-first-contract-test-file-passes", existing=True)
def test_adding_first_contract_test_file_passes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    (repo / "tests" / "test_user_contract.py").write_text(
        "def test_question_visible():\n    assert 'Research Question' in 'Research Question'\n",
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 0, res.stderr


@pytest.mark.req("contract-lock/adding-a-new-test-and-appending-an-assertion-both-pass", existing=True)
def test_adding_new_test_and_appending_assertion_passes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    cf = repo / "tests" / "test_user_contract.py"
    cf.write_text(
        "def test_research_question_visible():\n"
        "    html = 'Research Question'\n"
        "    assert 'Research Question' in html\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    cf.write_text(
        "def test_research_question_visible():\n"
        "    html = 'Research Question'\n"
        "    assert 'Research Question' in html\n"
        "    assert len(html) > 0\n\n"
        "def test_desktop_layout():\n"
        "    assert 1440 >= 1200\n",
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 0, res.stderr


@pytest.mark.req("contract-lock/deleting-or-weakening-an-existing-test-is-refused", existing=True)
def test_deleting_or_weakening_existing_test_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    cf = repo / "tests" / "test_user_contract.py"
    cf.write_text(
        "def test_keep_question():\n"
        "    assert 'question' == 'question'\n"
        "    assert 'hypotheses' == 'hypotheses'\n\n"
        "def test_keep_links():\n"
        "    assert 'https://example.org'.startswith('https://')\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    # Delete test_keep_links and remove an assert from test_keep_question
    cf.write_text(
        "def test_keep_question():\n"
        "    assert 'question' == 'question'\n",
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 1
    out = res.stdout + res.stderr
    assert "test_keep_question" in out
    assert "test_keep_links" in out


@pytest.mark.req("contract-lock/skipping-an-existing-contract-test-is-refused", existing=True)
def test_skipping_existing_contract_test_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    cf = repo / "tests" / "test_user_contract.py"
    cf.write_text(
        "import pytest\n\n"
        "def test_nav_works():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    cf.write_text(
        "import pytest\n\n"
        "@pytest.mark.skip(reason='later')\n"
        "def test_nav_works():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 1
    assert "test_nav_works" in (res.stdout + res.stderr)


@pytest.mark.req("contract-lock/changing-a-contract-test-with-a-quoted-dated-approval-passes", existing=True)
def test_changing_contract_test_with_approval_passes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    cf = repo / "tests" / "test_user_contract.py"
    cf.write_text(
        "def test_header_layout():\n"
        "    assert 'old' == 'old'\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    cf.write_text(
        '# CONTRACT-CHANGE: "switch to Option A" (2026-12-04)\n'
        "def test_header_layout():\n"
        "    assert 'new' == 'new'\n",
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 0, res.stderr


@pytest.mark.req("contract-lock/deleting-a-contract-file-without-a-retirement-record-is-refused", existing=True)
def test_deleting_contract_file_without_retirement_record_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    cf = repo / "tests" / "test_user_contract.py"
    cf.write_text("def test_one():\n    assert True\n", encoding="utf-8")
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    cf.unlink()
    res = _run_lock(repo)
    assert res.returncode == 1
    assert "tests/test_user_contract.py" in (res.stdout + res.stderr)

    # Adding a dated retirement record quoting approval allows file deletion
    (repo / "docs" / "retired").mkdir(parents=True)
    (repo / "docs" / "retired" / "2026-12-04.md").write_text(
        '# Retired\n- tests/test_user_contract.py — CONTRACT-CUT: "retire prototype" (2026-12-04)\n',
        encoding="utf-8",
    )
    res_ok = _run_lock(repo)
    assert res_ok.returncode == 0, res_ok.stderr


@pytest.mark.req("contract-lock/js-contract-spec-weakening-is-refused-unless-approved", existing=True)
def test_js_contract_spec_weakening_refused_unless_approved(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    jf = repo / "tests" / "user_contract.spec.ts"
    jf.write_text(
        'test("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '});\n',
        encoding="utf-8",
    )
    _git(repo, "add", "tests/user_contract.spec.ts")
    _git(repo, "commit", "-q", "-m", "add js contract")

    jf.write_text(
        'test.skip("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '});\n',
        encoding="utf-8",
    )
    res_bad = _run_lock(repo)
    assert res_bad.returncode == 1
    assert "desktop nav" in (res_bad.stdout + res_bad.stderr)

    jf.write_text(
        '// CONTRACT-CHANGE: "temporarily pause nav check" (2026-12-04)\n'
        'test.skip("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '});\n',
        encoding="utf-8",
    )
    res_ok = _run_lock(repo)
    assert res_ok.returncode == 0, res_ok.stderr


@pytest.mark.req("contract-lock/a-base-that-is-not-a-commit-cannot-pass-the-contract-lock", existing=True)
def test_a_base_that_is_not_a_commit_cannot_pass(tmp_path: Path) -> None:
    """ship passes the merge base; an empty or wrong one used to exit 0 and let a deletion merge."""
    repo = _init_repo(tmp_path)
    for base in ("", "no-such-ref"):
        res = _run_lock(repo, "--base", base)
        assert res.returncode == 2, (base, res.stderr)
        assert "cannot run" in res.stderr
    assert _run_lock(repo, "--base", "HEAD").returncode == 0


@pytest.mark.req("check-layout/the-cli-dispatches-the-deletion-guards")
def test_lockstep_cli_runs_the_contract_lock(tmp_path: Path) -> None:
    """`lockstep contract-lock` is how the shared commit hook calls it."""
    repo = _init_repo(tmp_path)
    res = subprocess.run([sys.executable, "-c", "import sys; from lockstep.cli import cli; sys.argv=['lockstep', *sys.argv[1:]]; raise SystemExit(cli())",
                          "contract-lock", "--repo", str(repo), "--base", "nope"], capture_output=True, text=True, check=False)
    assert res.returncode == 2 and "cannot run" in res.stderr


@pytest.mark.req("check-layout/retired-plan-subcommand-exits-2-naming-git-786ab0cd6")
def test_lockstep_cli_retired_plan_subcommand_names_commit() -> None:
    """Retired `lockstep plan` exits 2 naming git 786ab0cd6 instead of printing generic usage."""
    res = subprocess.run([sys.executable, "-c", "import sys; from lockstep.cli import cli; sys.argv=['lockstep', *sys.argv[1:]]; raise SystemExit(cli())",
                          "plan", "check"], capture_output=True, text=True, check=False)
    assert res.returncode == 2
    assert "786ab0cd6" in (res.stdout + res.stderr)


@pytest.mark.req("contract-lock/deleting-or-weakening-an-existing-test-is-refused", existing=True)
def test_early_return_before_original_assertions_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    tf = repo / "tests" / "test_user_contract.py"
    tf.write_text("def test_core():\n    assert 1 == 1\n    assert 2 == 2\n", encoding="utf-8")
    _git(repo, "add", "tests/test_user_contract.py")
    _git(repo, "commit", "-q", "-m", "add contract")

    tf.write_text("def test_core():\n    return\n    assert 1 == 1\n    assert 2 == 2\n", encoding="utf-8")
    res = _run_lock(repo)
    assert res.returncode == 1
    assert "test_core" in (res.stdout + res.stderr)


def test_syntax_error_in_base_contract_file_fails_closed() -> None:
    from lockstep.ship_domain.contract_lock import check_python_file

    problems = check_python_file("tests/test_user_contract.py", "def test_broken(:\n    pass\n", "def test_broken():\n    pass\n")
    assert problems and "syntax error" in problems[0].lower()


def test_deleting_contract_file_with_remaining_file_or_multiline_retirement_passes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    f1 = repo / "tests" / "test_user_contract_a.py"
    f2 = repo / "tests" / "test_user_contract_b.py"
    f1.write_text("def test_a():\n    assert 1 == 1\n", encoding="utf-8")
    f2.write_text("def test_b():\n    assert 2 == 2\n", encoding="utf-8")
    _git(repo, "add", "tests/test_user_contract_a.py", "tests/test_user_contract_b.py")
    _git(repo, "commit", "-q", "-m", "add two contract files")

    # Deleting f1 without approval fails.
    f1.unlink()
    assert _run_lock(repo).returncode == 1

    # Unrelated approval in remaining f2 that does not name f1 must NOT authorize deleting f1.
    f2.write_text('# CONTRACT-CHANGE: "tweaked b" (2026-12-26)\ndef test_b():\n    assert 2 == 2\n', encoding="utf-8")
    assert _run_lock(repo).returncode == 1

    # Adding a new dated CONTRACT-CUT approval naming f1 in remaining f2 allows deleting f1.
    f2.write_text('# CONTRACT-CUT: "retired test_user_contract_a.py" (2026-12-26)\ndef test_b():\n    assert 2 == 2\n', encoding="utf-8")
    assert _run_lock(repo).returncode == 0

    # Multi-line docs/retired/*.md record also allows deleting f1 even when f2 is untouched.
    f2.write_text("def test_b():\n    assert 2 == 2\n", encoding="utf-8")
    ret = repo / "docs" / "retired"
    ret.mkdir(parents=True)
    (ret / "old.md").write_text('Retired tests/test_user_contract_a.py.\n\nCONTRACT-CUT: "retired a" (2026-12-26)\n', encoding="utf-8")
    assert _run_lock(repo).returncode == 0


def test_js_contract_assertion_rewrite_and_each_weakening_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    jf = repo / "tests" / "user_contract.spec.ts"
    jf.write_text(
        'test("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '});\n'
        'test.each([1, 2])("case %s", (n) => {\n'
        '  expect(n).toBeGreaterThan(0);\n'
        '});\n',
        encoding="utf-8",
    )
    _git(repo, "add", "tests/user_contract.spec.ts")
    _git(repo, "commit", "-q", "-m", "add js contract")

    # Rewriting an expect() while keeping count equal must be refused.
    jf.write_text(
        'test("desktop nav", async ({ page }) => {\n'
        '  expect(true).toBe(true);\n'
        '});\n'
        'test.each([1, 2])("case %s", (n) => {\n'
        '  expect(n).toBeGreaterThan(0);\n'
        '});\n',
        encoding="utf-8",
    )
    res_rewrite = _run_lock(repo)
    assert res_rewrite.returncode == 1 and "desktop nav" in (res_rewrite.stdout + res_rewrite.stderr)

    # Deleting a test.each() case must be refused.
    jf.write_text(
        'test("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '});\n',
        encoding="utf-8",
    )
    res_each = _run_lock(repo)
    assert res_each.returncode == 1 and "case %s" in (res_each.stdout + res_each.stderr)

    # Appending a stronger assertion passes.
    jf.write_text(
        'test("desktop nav", async ({ page }) => {\n'
        '  expect(page).toBeTruthy();\n'
        '  expect(1440).toBeGreaterThanOrEqual(1200);\n'
        '});\n'
        'test.each([1, 2])("case %s", (n) => {\n'
        '  expect(n).toBeGreaterThan(0);\n'
        '});\n',
        encoding="utf-8",
    )
    assert _run_lock(repo).returncode == 0


def test_js_multiline_expect_weakening_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / "tests").mkdir()
    jf = repo / "tests" / "user_contract.spec.ts"
    jf.write_text(
        'test("multi", async ({ page }) => {\n'
        '  await expect(\n'
        '    page.getByRole("heading")\n'
        '  ).toHaveText("Inbox");\n'
        '});\n',
        encoding="utf-8",
    )
    _git(repo, "add", "tests/user_contract.spec.ts")
    _git(repo, "commit", "-q", "-m", "add multiline js contract")

    jf.write_text(
        'test("multi", async ({ page }) => {\n'
        '  await expect(\n'
        '    page.getByRole("heading")\n'
        '  ).toBeDefined();\n'
        '});\n',
        encoding="utf-8",
    )
    res = _run_lock(repo)
    assert res.returncode == 1 and "multi" in (res.stdout + res.stderr)

