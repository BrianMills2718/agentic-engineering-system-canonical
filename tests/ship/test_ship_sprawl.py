"""Tests for ship's stdlib-only anti-sprawl gates (max_prod_lines budget + no eval harnesses in src)."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from lockstep.ship_domain.ship_sprawl import sprawl_refusal


class _FakeRun:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def say(self, text: str) -> None:
        self.lines.append(text)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-b", "feat/test")
    return repo


@pytest.mark.req("ship-sprawl/a-branch-exceeding-max-prod-lines-is-refused", existing=True)
def test_branch_exceeding_max_prod_lines_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\n",
        },
    )
    (repo / "src/pkg/app.py").write_text("a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "grow over budget")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "budget-exceeded prod-lines: 6" in refused
    assert "max_prod_lines 5" in refused


@pytest.mark.req("ship-sprawl/a-branch-shrinking-an-over-budget-repository-passes", existing=True)
def test_branch_shrinking_over_budget_repo_passes(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 4\n",
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n",
        },
    )
    (repo / "src/pkg/app.py").write_text("a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "shrink by one line")

    assert sprawl_refusal(_FakeRun(), repo) is None


@pytest.mark.req("ship-sprawl/a-repository-without-max-prod-lines-skips-the-budget-gate", existing=True)
def test_repo_without_max_prod_lines_skips_budget(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {"src/pkg/app.py": "a = 1\n"},
    )
    (repo / "src/pkg/app.py").write_text("\n".join(f"x{i} = {i}" for i in range(50)) + "\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "grow without cap")

    assert sprawl_refusal(_FakeRun(), repo) is None


@pytest.mark.req("ship-sprawl/a-newly-added-evaluation-module-under-src-is-refused", existing=True)
def test_newly_added_evaluation_module_under_src_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"src/pkg/app.py": "a = 1\n"})
    target = repo / "src/pkg/foo_evaluation_runner.py"
    target.write_text("def run():\n    return 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "add eval runner in src")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "src/pkg/foo_evaluation_runner.py" in refused


@pytest.mark.req("ship-sprawl/a-pre-existing-evaluation-module-under-src-is-not-refused", existing=True)
def test_pre_existing_evaluation_module_under_src_passes(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "src/pkg/app.py": "a = 1\n",
            "src/pkg/foo_evaluation_runner.py": "def run():\n    return 1\n",
        },
    )
    (repo / "src/pkg/app.py").write_text("a = 2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "edit normal file")

    assert sprawl_refusal(_FakeRun(), repo) is None


@pytest.mark.req("ship-sprawl/a-flat-layout-package-exceeding-max-prod-lines-is-refused", existing=True)
def test_flat_layout_package_exceeding_max_prod_lines_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 4\n",
            "llm_client/__init__.py": "VERSION = '1'\n",
            "llm_client/core.py": "a = 1\n",
        },
    )
    (repo / "llm_client/core.py").write_text("a = 1\nb = 2\nc = 3\nd = 4\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "grow flat package over budget")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "budget-exceeded prod-lines: 5" in refused
    assert "max_prod_lines 4" in refused


@pytest.mark.req("ship-sprawl/a-newly-added-evaluation-module-under-a-flat-layout-package-is-refused", existing=True)
def test_newly_added_evaluation_module_under_flat_package_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "llm_client/__init__.py": "VERSION = '1'\n",
            "llm_client/core.py": "a = 1\n",
        },
    )
    (repo / "llm_client/foo_benchmark_runner.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "add benchmark runner in flat package")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "llm_client/foo_benchmark_runner.py" in refused


@pytest.mark.req("ship-sprawl/a-feature-branch-cannot-disable-the-sprawl-gate-via-checks-maintainability", existing=True)
def test_feature_branch_cannot_disable_sprawl_gate_and_yaml_parser_handles_flow_and_nesting(tmp_path: Path) -> None:
    from lockstep.plumbing.checks_config import _max_prod_lines
    from lockstep.ship_domain.ship_sprawl import _load_yaml_mapping, _maintainability_mode

    assert _maintainability_mode(_load_yaml_mapping("checks: {maintainability: off}\n", "lockstep.yaml")) == "off"
    assert _maintainability_mode(_load_yaml_mapping('checks: {"maintainability": "off"}\n', "lockstep.yaml")) == "off"
    assert _maintainability_mode(_load_yaml_mapping("checks:\n  'maintainability': off\n", "lockstep.yaml")) == "off"
    assert _maintainability_mode(_load_yaml_mapping("checks: {\n  maintainability: off\n}\n", "lockstep.yaml")) == "off"
    assert _maintainability_mode(_load_yaml_mapping("checks:\n  maintainability: false\n", "lockstep.yaml")) == "off"
    assert _maintainability_mode(_load_yaml_mapping("checks: {other: {maintainability: off}}\n", "lockstep.yaml")) == "block"
    assert _max_prod_lines(_load_yaml_mapping("maintainability:\n  other:\n    max_prod_lines: 999\n", "lockstep.yaml")) is None
    assert _max_prod_lines(_load_yaml_mapping("maintainability: {other: {max_prod_lines: 999}}\n", "lockstep.yaml")) is None

    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nchecks:\n  maintainability: block\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\n",
        },
    )
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nchecks: {maintainability: off}\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n")
    (repo / "src/pkg/foo_evaluation.py").write_text("\n".join(f"x{i} = {i}" for i in range(10)) + "\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "try to disable sprawl gate on branch")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "foo_evaluation.py" in refused


@pytest.mark.req("ship-sprawl/unprefixed-and-renamed-evaluation-modules-under-src-are-refused", existing=True)
def test_unprefixed_and_renamed_evaluation_modules_are_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"src/pkg/app.py": "a = 1\n", "src/pkg/helper.py": "b = 2\n"})
    (repo / "src/pkg/evaluation.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "src/pkg/benchmark_runner.py").write_text("y = 2\n", encoding="utf-8")
    _git(repo, "mv", "src/pkg/helper.py", "src/pkg/helper_evaluation.py")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "add unprefixed eval/benchmark and rename helper")

    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None
    assert "src/pkg/evaluation.py" in refused
    assert "src/pkg/benchmark_runner.py" in refused
    assert "src/pkg/helper_evaluation.py" in refused


@pytest.mark.req("ship-sprawl/a-zero-prod-line-branch-on-an-over-budget-repository-passes", existing=True)
def test_zero_prod_line_branch_on_over_budget_repo_passes(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 3\n",
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n",
            "README.md": "# Title\n",
        },
    )
    (repo / "README.md").write_text("# Title\nUpdated docs.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "docs only edit while over prod line budget")

    assert sprawl_refusal(_FakeRun(), repo) is None


def test_count_working_prod_lines_works_inside_worktrees_parent_dir(tmp_path: Path) -> None:
    """A repo checked out under a parent folder named `worktrees/` must still count its own prod lines."""
    from lockstep.ship_domain.ship_sprawl import _count_working_prod_lines, default_max_prod_lines

    repo = tmp_path / "worktrees" / "feature-lane"
    (repo / "src" / "pkg").mkdir(parents=True)
    (repo / "src" / "pkg" / "app.py").write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
    (repo / "scripts").mkdir()
    (repo / "scripts" / "cli.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    # Nested worktrees/ inside the repo itself is still skipped.
    (repo / "src" / "worktrees").mkdir()
    (repo / "src" / "worktrees" / "ignored.py").write_text("z = 1\n", encoding="utf-8")

    assert _count_working_prod_lines(repo) == 5
    assert default_max_prod_lines(repo) == 3000


@pytest.mark.req("ship-sprawl/generated-docstring-requirement-blocks-do-not-count-against-max-prod-lines", existing=True)
def test_generated_docstring_requirement_blocks_do_not_count_against_max_prod_lines(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": '"""App.\n\nImplements: core/do\n"""\na = 1\n',
        },
    )
    (repo / "src/pkg/app.py").write_text(
        '"""App.\n\nImplements: core/do\n\n'
        'Requirement text (generated):\n'
        '    core/do: The app SHALL do the thing cleanly across\n'
        '        multiple wrapped lines inside the docstring.\n'
        '"""\na = 1\n',
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "sync generated requirement docstring block")

    assert sprawl_refusal(_FakeRun(), repo) is None


@pytest.mark.req("ship-sprawl/a-feature-branch-cannot-bypass-max-prod-lines-by-raising-or-removing-it-locally", existing=True)
def test_feature_branch_cannot_bypass_max_prod_lines_by_raising_or_removing_it_locally(tmp_path: Path) -> None:
    def _case(name: str, base_files: dict[str, str], branch_files: dict[str, str | None], msg: str) -> str | None:
        sub = tmp_path / name
        sub.mkdir()
        repo = _init_repo(sub, base_files)
        for rel, content in branch_files.items():
            target = repo / rel
            if content is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8", newline="\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", msg)
        return sprawl_refusal(_FakeRun(), repo)

    # 1. Raising max_prod_lines locally on a feature branch cannot bypass the default-branch budget.
    refused_raise = _case(
        "raise",
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nchecks:\n  maintainability: block\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\n",
        },
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nchecks:\n  maintainability: block\nmaintainability:\n  total_mode: block\n  max_prod_lines: 999\n",
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n",
        },
        "try raising max_prod_lines locally",
    )
    assert refused_raise is not None
    assert "budget-exceeded prod-lines: 6" in refused_raise
    assert "max_prod_lines 5" in refused_raise

    # 2. Removing max_prod_lines (or deleting lockstep.yaml) locally cannot bypass the default-branch budget.
    refused_remove = _case(
        "remove",
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\n",
        },
        {
            "lockstep.yaml": None,
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n",
        },
        "try deleting lockstep.yaml locally",
    )
    assert refused_remove is not None
    assert "max_prod_lines 5" in refused_remove

    # 3. Initial adoption (default branch has lockstep.yaml without max_prod_lines) still enforces HEAD's new budget.
    refused_adopt = _case(
        "adopt",
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nchecks:\n  layout: block\n",
            "src/pkg/app.py": "a = 1\nb = 2\n",
        },
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nchecks:\n  layout: block\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n",
        },
        "adopt max_prod_lines on branch",
    )
    assert refused_adopt is not None
    assert "max_prod_lines 5" in refused_adopt

    # 4. Dedicated config-only PR raising max_prod_lines with zero prod-line growth passes.
    assert _case(
        "bump",
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n",
        },
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 10\n",
        },
        "deliberately raise max_prod_lines without growing code",
    ) is None

    # 5. A branch that declares its own add-on folder still has every line counted as core.
    refused_addon = _case(
        "addon",
        {
            "lockstep.yaml": "schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n",
            "src/pkg/app.py": "a = 1\nb = 2\n",
        },
        {
            "lockstep.yaml": ("schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 5\n"
                              "  addons:\n    root: src/addons\n"),
            "src/addons/one/run.py": "c = 3\nd = 4\ne = 5\nf = 6\n",
        },
        "declare an add-on folder on the branch",
    )
    assert refused_addon is not None
    assert "budget-exceeded prod-lines: 6" in refused_addon


@pytest.mark.req("ship-sprawl/add-on-folders-are-counted-apart-from-the-core-budget", existing=True)
def test_add_on_folders_are_counted_apart_from_the_core_budget(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {
        "lockstep.yaml": ("schema: lockstep.side.v1\nmaintainability:\n  total_mode: block\n  max_prod_lines: 10\n"
                          "  addons:\n    root: src/addons\n    max_prod_lines: 6\n"),
        "src/pkg/app.py": "".join(f"a{i} = {i}\n" for i in range(8)),
    })
    addon = repo / "src/addons/one/run.py"
    addon.parent.mkdir(parents=True)
    addon.write_text("".join(f"b{i} = {i}\n" for i in range(5)), encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "add an add-on")
    assert sprawl_refusal(_FakeRun(), repo) is None
    addon.write_text("".join(f"b{i} = {i}\n" for i in range(7)), encoding="utf-8")
    _git(repo, "commit", "-am", "grow the add-on")
    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None and "add-on src/addons/one: 7 lines, over max_prod_lines 6" in refused
    addon.write_text("".join(f"b{i} = {i}\n" for i in range(5)), encoding="utf-8")
    (repo / "src/pkg/app.py").write_text("".join(f"a{i} = {i}\n" for i in range(11)), encoding="utf-8")
    _git(repo, "commit", "-am", "grow core instead")
    refused = sprawl_refusal(_FakeRun(), repo)
    assert refused is not None and "budget-exceeded prod-lines: 11" in refused and "add-on" not in refused


def _commit(repo: Path, files: dict[str, str | None], msg: str = "branch change") -> None:
    for rel, content in files.items():
        target = repo / rel
        if content is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", msg)


def _side(**settings: object) -> str:
    return "schema: lockstep.side.v1\nmaintainability:\n" + "".join(f"  {k}: {v}\n" for k, v in settings.items())


_USED_APP = "from pkg.util import helper\n\n\ndef main():\n    return helper()\n"
_PYPROJECT = '[project.scripts]\napp = "pkg.app:main"\n'


@pytest.mark.req("ship-sprawl/the-total-budget-refuses-unless-total-mode-is-report", existing=True)
def test_total_budget_refuses_unless_total_mode_is_report(tmp_path: Path) -> None:
    grown = {"src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n"}
    blocked = _init_repo(tmp_path / "b", {"lockstep.yaml": _side(max_prod_lines=5), "src/pkg/app.py": "a = 1\nb = 2\n"})
    _commit(blocked, grown)
    assert "budget-exceeded prod-lines: 6" in (sprawl_refusal(_FakeRun(), blocked) or "")
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_prod_lines=5, total_mode="report"),
                                 "src/pkg/app.py": "a = 1\nb = 2\n"})
    _commit(repo, grown)
    run = _FakeRun()
    assert sprawl_refusal(run, repo) is None
    said = "\n".join(run.lines)
    assert "core 6 lines (base 2, +4)" in said and "budget-exceeded prod-lines: 6" in said, said
    bad = _init_repo(tmp_path / "c", {"lockstep.yaml": _side(max_prod_lines=5, total_mode="sometimes")})
    assert "maintainability.total_mode must be" in (sprawl_refusal(_FakeRun(), bad) or "")


@pytest.mark.req("ship-sprawl/an-add-on-limit-keeps-refusing-when-the-total-only-reports", existing=True)
def test_add_on_limit_keeps_refusing_when_the_total_only_reports(tmp_path: Path) -> None:
    def side(addon_mode: str) -> str:
        mode = f"    mode: {addon_mode}\n" if addon_mode else ""
        return (_side(max_prod_lines=100, total_mode="report")
                + "  addons:\n    root: src/addons\n    max_prod_lines: 6\n" + mode)
    for addon_mode, refused in (("", True), ("report", False)):
        repo = _init_repo(tmp_path / (addon_mode or "default"),
                          {"lockstep.yaml": side(addon_mode), "src/addons/one/run.py": "a = 1\n"})
        _commit(repo, {"src/addons/one/run.py": "".join(f"v{i} = {i}\n" for i in range(7))})
        run = _FakeRun()
        result = sprawl_refusal(run, repo)
        assert ("budget-exceeded add-on src/addons/one: 7" in (result or "")) is refused, (addon_mode, result)
        if not refused:
            assert any("budget-exceeded add-on src/addons/one: 7" in line for line in run.lines), run.lines
    bad = _init_repo(tmp_path / "bad", {"lockstep.yaml": side("sometimes")})
    assert "maintainability.addons.mode must be" in (sprawl_refusal(_FakeRun(), bad) or "")


@pytest.mark.req("ship-sprawl/a-feature-branch-cannot-switch-the-total-budget-to-report-only", existing=True)
def test_feature_branch_cannot_switch_the_total_budget_to_report_only(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_prod_lines=5, total_mode="block"),
                                 "src/pkg/app.py": "a = 1\nb = 2\n"})
    _commit(repo, {"lockstep.yaml": _side(max_prod_lines=5, total_mode="report"),
                   "src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n"})
    assert "budget-exceeded prod-lines: 6" in (sprawl_refusal(_FakeRun(), repo) or "")


@pytest.mark.req("ship-sprawl/a-branch-growing-a-file-past-max-file-bytes-is-refused", existing=True)
def test_branch_growing_a_file_past_max_file_bytes_is_refused(tmp_path: Path) -> None:
    for mode, refused in (("block", True), ("report", False)):
        repo = _init_repo(tmp_path / mode, {"lockstep.yaml": _side(max_file_bytes=200, file_mode=mode),
                                            "src/pkg/big.py": "x = 1\n" * 16})
        _commit(repo, {"src/pkg/big.py": "x = 1\n" * 50})
        run = _FakeRun()
        result = sprawl_refusal(run, repo)
        if refused:
            assert result is not None and "src/pkg/big.py: 300 bytes" in result and "split it by behavior" in result
        else:
            assert result is None and "src/pkg/big.py: 300 bytes" in "\n".join(run.lines), run.lines


@pytest.mark.req("ship-sprawl/a-file-already-over-max-file-bytes-that-the-branch-did-not-grow-is-only-reported", existing=True)
def test_file_already_over_max_file_bytes_is_only_reported(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_file_bytes=200), "src/pkg/big.py": "x = 1\n" * 50,
                                 "src/pkg/other.py": "y = 1\n"})
    _commit(repo, {"src/pkg/other.py": "y = 2\n"})
    run = _FakeRun()
    assert sprawl_refusal(run, repo) is None
    assert any("src/pkg/big.py: 300 bytes" in line for line in run.lines), run.lines


@pytest.mark.req("ship-sprawl/a-branch-adding-a-function-nothing-uses-is-refused", existing=True)
def test_branch_adding_an_unused_function_is_refused(tmp_path: Path) -> None:
    for mode, refused in (("block", True), ("report", False)):
        repo = _init_repo(tmp_path / mode, {"lockstep.yaml": _side(unused_mode=mode), "pyproject.toml": _PYPROJECT,
                                            "src/pkg/app.py": _USED_APP, "src/pkg/util.py": "def helper():\n    return 1\n"})
        _commit(repo, {"src/pkg/app.py": _USED_APP + "\n\ndef orphan():\n    return orphan\n",
                       "tests/test_app.py": "from pkg.app import orphan\n\n\ndef test_orphan():\n    assert orphan()\n"})
        run = _FakeRun()
        result = sprawl_refusal(run, repo)
        if refused:
            assert result is not None and "src/pkg/app.py: orphan" in result, result
            assert ": main" not in result and ": helper" not in result, result
        else:
            assert result is None and any("src/pkg/app.py: orphan" in line for line in run.lines), run.lines


@pytest.mark.req("ship-sprawl/removing-the-last-caller-of-a-function-is-refused", existing=True)
def test_removing_the_last_caller_is_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(unused_mode="block"), "pyproject.toml": _PYPROJECT,
                                 "src/pkg/app.py": _USED_APP, "src/pkg/util.py": "def helper():\n    return 1\n"})
    _commit(repo, {"src/pkg/app.py": "def main():\n    return 1\n"})
    assert "src/pkg/util.py: helper" in (sprawl_refusal(_FakeRun(), repo) or "")


@pytest.mark.req("ship-sprawl/a-function-already-unused-on-the-base-is-only-reported", existing=True)
def test_function_already_unused_on_base_is_only_reported(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(unused_mode="block"), "pyproject.toml": _PYPROJECT,
                                 "src/pkg/app.py": _USED_APP + "\n\ndef stale():\n    return 2\n",
                                 "src/pkg/util.py": "def helper():\n    return 1\n"})
    _commit(repo, {"src/pkg/util.py": "def helper():\n    return 3\n"})
    run = _FakeRun()
    assert sprawl_refusal(run, repo) is None
    assert any("src/pkg/app.py: stale" in line for line in run.lines), run.lines


@pytest.mark.req("ship-sprawl/a-feature-branch-cannot-turn-the-new-size-rules-off", existing=True)
def test_feature_branch_cannot_turn_the_new_size_rules_off(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_prod_lines=100, unused_mode="block", max_file_bytes=200),
                                 "pyproject.toml": _PYPROJECT, "src/pkg/app.py": _USED_APP,
                                 "src/pkg/util.py": "def helper():\n    return 1\n"})
    _commit(repo, {"lockstep.yaml": _side(max_prod_lines=100, unused_mode="off"),
                   "src/pkg/util.py": "def helper():\n    return 1\n\n\ndef orphan():\n    return 2\n" + "# pad\n" * 40})
    refused = sprawl_refusal(_FakeRun(), repo) or ""
    assert "src/pkg/util.py: orphan" in refused and "split it by behavior" in refused, refused


@pytest.mark.req("ship-sprawl/a-file-over-its-estimate-is-reported-and-the-estimates-are-summed", existing=True)
def test_file_over_its_estimate_is_reported_and_estimates_summed(tmp_path: Path) -> None:
    rows = ("layout:\n- path: src/pkg/app.py\n  purpose: app\n  size_estimate: 2\n"
            "- path: src/pkg/util.py\n  purpose: util\n  size_estimate: 10\n")
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_prod_lines=100) + rows, "src/pkg/app.py": "a = 1\n",
                                 "src/pkg/util.py": "b = 1\n"})
    _commit(repo, {"src/pkg/app.py": "a = 1\nb = 2\nc = 3\nd = 4\n"})
    run = _FakeRun()
    assert sprawl_refusal(run, repo) is None
    said = "\n".join(run.lines)
    assert "estimates sum 12" in said and "src/pkg/app.py: 4 lines, over 1.5 x its size_estimate 2" in said, said
    assert "src/pkg/util.py: " not in said, said


@pytest.mark.req("ship-sprawl/an-estimate-too-big-for-one-read-is-reported-as-plan-a-split", existing=True)
def test_estimate_too_big_for_one_read_is_reported_as_plan_a_split(tmp_path: Path) -> None:
    rows = "layout:\n- path: src/pkg/app.py\n  purpose: app\n  size_estimate: 20\n"
    repo = _init_repo(tmp_path, {"lockstep.yaml": _side(max_file_bytes=600) + rows, "src/pkg/app.py": "a = 1\n"})
    _commit(repo, {"src/pkg/app.py": "a = 2\n"})
    run = _FakeRun()
    assert sprawl_refusal(run, repo) is None
    assert any("src/pkg/app.py" in line and "plan a split" in line for line in run.lines), run.lines


def test_direct_openrouter_bypass_is_refused_and_configurable(tmp_path: Path) -> None:
    """Known-bad direct OpenRouter HTTP calls or raw OPENROUTER_API_KEY reads are blocked unless configured."""
    # 1. Default block mode refuses a known-bad direct OpenRouter caller
    bad_repo = _init_repo(
        tmp_path / "block",
        {"lockstep.yaml": _side(max_prod_lines=100), "src/pkg/app.py": "a = 1\n"},
    )
    _commit(
        bad_repo,
        {
            "src/pkg/client.py": (
                'import os, urllib.request\n'
                'def call():\n'
                '    k = os.environ.get("OPENROUTER_API_KEY")\n'
                '    return urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": f"Bearer {k}"})\n'
            )
        },
    )
    refused = sprawl_refusal(_FakeRun(), bad_repo) or ""
    assert "direct OpenRouter call or OPENROUTER_API_KEY read added in src/pkg/client.py" in refused

    # 2. Committed lockstep.yaml direct_openrouter_allow permits declared transport paths
    allow_repo = _init_repo(
        tmp_path / "allow",
        {
            "lockstep.yaml": (
                "schema: lockstep.side.v1\nchecks:\n  maintainability: block\n"
                "maintainability:\n  max_prod_lines: 100\n  direct_openrouter_allow:\n    - src/pkg/transport.py\n"
            ),
            "src/pkg/app.py": "a = 1\n",
        },
    )
    _commit(allow_repo, {"src/pkg/transport.py": 'URL = "https://openrouter.ai/api/v1/batches"\n'})
    assert sprawl_refusal(_FakeRun(), allow_repo) is None

    # 3. Committed lockstep.yaml direct_openrouter_mode: off disables the gate cleanly
    off_repo = _init_repo(
        tmp_path / "off",
        {
            "lockstep.yaml": (
                "schema: lockstep.side.v1\nchecks:\n  maintainability: block\n"
                "maintainability:\n  max_prod_lines: 100\n  direct_openrouter_mode: off\n"
            ),
            "src/pkg/app.py": "a = 1\n",
        },
    )
    _commit(off_repo, {"src/pkg/raw.py": 'URL = "https://openrouter.ai/api/v1/chat/completions"\n'})
    assert sprawl_refusal(_FakeRun(), off_repo) is None


def _sub_side(mode: str = "block", max_commits: int = 15, max_net_lines: int = 1500) -> str:
    return (
        "schema: lockstep.side.v1\nchecks:\n  maintainability: block\n"
        f"maintainability:\n  subsystem_mode: {mode}\n  subsystems:\n"
        f"    - path: tools/foia\n      contract: tools/foia/SYSTEM.yaml\n"
        f"      max_commits_since_simplification: {max_commits}\n"
        f"      max_net_lines_since_simplification: {max_net_lines}\n"
    )


def _sub_contract(sha: str = "") -> str:
    extra = f"last_simplification_sha: {sha}\n" if sha else ""
    return (
        "store:\n  - foia.db\n"
        "brain:\n  - agent/hermes.py\n"
        "sender:\n  - send.py\n  - systemd/foia.timer\n"
        + extra
    )


@pytest.mark.req("ship-sprawl/an-undeclared-new-scheduler-state-file-or-llm-brain-under-a-contracted-subsystem-is-refused", existing=True)
def test_undeclared_subsystem_scheduler_store_and_brain_are_refused(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": _sub_side("block"),
            "tools/foia/SYSTEM.yaml": _sub_contract(),
            "tools/foia/send.py": "def send():\n    return True\n",
        },
    )
    _commit(
        repo,
        {
            "tools/foia/systemd/extra.timer": "[Timer]\nOnCalendar=hourly\n",
            "tools/foia/rogue_state.json": "{}\n",
            "tools/foia/second_brain.py": "import llm_client\ndef judge():\n    return llm_client\n",
        },
    )
    refused = sprawl_refusal(_FakeRun(), repo) or ""
    assert "undeclared-scheduler tools/foia/systemd/extra.timer" in refused
    assert "undeclared-store tools/foia/rogue_state.json" in refused
    assert "undeclared-brain tools/foia/second_brain.py" in refused


@pytest.mark.req("ship-sprawl/exceeding-the-simplification-checkpoint-commits-or-net-lines-refuses-growing-branches", existing=True)
def test_simplification_checkpoint_refuses_growing_and_allows_shrinking(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path,
        {
            "lockstep.yaml": _sub_side("block", max_commits=2, max_net_lines=100),
            "tools/foia/SYSTEM.yaml": _sub_contract(),
            "tools/foia/send.py": "a = 1\nb = 2\nc = 3\n",
        },
    )
    base_sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    _commit(repo, {"tools/foia/SYSTEM.yaml": _sub_contract(base_sha), "tools/foia/send.py": "a = 1\nb = 2\nc = 3\nd = 4\n"})
    _commit(repo, {"tools/foia/send.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"})
    _commit(repo, {"tools/foia/send.py": "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n"})
    refused = sprawl_refusal(_FakeRun(), repo) or ""
    assert "simplification-checkpoint tools/foia" in refused

    # A branch that shrinks net lines under the subsystem is NOT blocked by the simplification checkpoint
    _commit(repo, {"tools/foia/send.py": "a = 1\n"})
    assert sprawl_refusal(_FakeRun(), repo) is None

    # Pure store-data growth (.json / .jsonl) in a declared store does not count as code churn for simplification-checkpoint
    _commit(
        repo,
        {
            "tools/foia/SYSTEM.yaml": _sub_contract(base_sha).replace("  - foia.db\n", "  - foia.db\n  - ledger.json\n"),
            "tools/foia/ledger.json": "{\n" + "".join(f'  "k{i}": {i},\n' for i in range(150)) + '  "end": true\n}\n',
        },
    )
    assert sprawl_refusal(_FakeRun(), repo) is None


@pytest.mark.req("ship-sprawl/declared-subsystem-changes-and-report-or-off-modes-pass", existing=True)
def test_declared_subsystem_and_report_or_off_modes_pass(tmp_path: Path) -> None:
    # 1. Updating SYSTEM.yaml alongside a new file passes
    repo = _init_repo(
        tmp_path / "declared",
        {
            "lockstep.yaml": _sub_side("block"),
            "tools/foia/SYSTEM.yaml": _sub_contract(),
            "tools/foia/send.py": "def send():\n    return True\n",
        },
    )
    _commit(
        repo,
        {
            "tools/foia/SYSTEM.yaml": _sub_contract() + "  - systemd/sync.timer\n",
            "tools/foia/systemd/sync.timer": "[Timer]\nOnCalendar=daily\n",
        },
    )
    assert sprawl_refusal(_FakeRun(), repo) is None

    # 2. subsystem_mode: report reports without refusing
    rep_repo = _init_repo(
        tmp_path / "report",
        {
            "lockstep.yaml": _sub_side("report"),
            "tools/foia/SYSTEM.yaml": _sub_contract(),
            "tools/foia/send.py": "a = 1\n",
        },
    )
    _commit(rep_repo, {"tools/foia/extra.json": "{}\n"})
    run = _FakeRun()
    assert sprawl_refusal(run, rep_repo) is None
    assert any("undeclared-store tools/foia/extra.json" in line for line in run.lines)

    # 3. subsystem_mode: off skips cleanly
    off_repo = _init_repo(
        tmp_path / "off",
        {
            "lockstep.yaml": _sub_side("off"),
            "tools/foia/send.py": "a = 1\n",
        },
    )
    _commit(off_repo, {"tools/foia/extra.json": "{}\n"})
    assert sprawl_refusal(_FakeRun(), off_repo) is None


def test_ship_sprawl_allows_src_llm_client_and_ast_brain_check_ignores_comments(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path / "ast_brain",
        {
            "lockstep.yaml": _sub_side("block"),
            "tools/foia/SYSTEM.yaml": _sub_contract(),
            "tools/foia/send.py": "a = 1\n",
        },
    )
    _commit(
        repo,
        {
            "src/llm_client.py": 'import os\nKEY = os.environ.get("OPENROUTER_API_KEY")\nURL = "https://openrouter.ai/api/v1"\n',
            "tools/foia/notes.py": '"""Mentions openai and anthropic only in docstring prose."""\n# import openai\ndef ok() -> int:\n    return 1\n',
        },
    )
    assert sprawl_refusal(_FakeRun(), repo) is None

