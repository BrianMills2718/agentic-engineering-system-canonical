"""Prove the layout wiki: navigational capability pages, stale check, no pages without the switch, and unplanned exemption."""

from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from lockstep.checks_domain.project_docstrings import project, wiki_problems
from lockstep.checks_domain.check_layout import unplanned_reason
import textwrap

SPEC = (
    "## Purpose\nExample.\n\n## Requirements\n### Requirement: Do the thing\n"
    "The tool SHALL do the thing. Extra normative details live only in the spec file and SHALL NOT be copied into the wiki.\n\n"
    "#### Scenario: It works\n- **THEN** it works\n"
)


def write(root: Path, rel: str, text: str) -> Path:
    """Write dedented text to a file under root, creating parent folders."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip())
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with one spec and nothing else."""
    write(tmp_path, "openspec/specs/core/spec.md", SPEC)
    (tmp_path / "src/pkg").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    return tmp_path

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


def layout_repo(repo: Path, switch: bool = True) -> Path:
    """The example repository as a layout repository holding an implementer and a test, with or without the switch."""
    plan = {"schema": "lockstep.side.v1", "governed": ["."], "layout": [
        {"path": "src/pkg/mod.py", "purpose": "the module", "implements": ["core/do-the-thing"], "tests": []}]}
    if switch:
        plan["generated_wiki"] = True
    write(repo, "lockstep.yaml", yaml.safe_dump(plan))
    write(repo, "src/pkg/mod.py", IMPL)
    write(repo, "tests/test_mod.py", TEST)
    project(repo)
    project(repo)
    return repo


@pytest.mark.req("project-wiki/a-capability-page-shows-requirement-code-and-tests")
def test_capability_page_shows_requirement_code_and_tests(repo):
    layout_repo(repo)
    index = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "[core](../openspec/specs/core/spec.md)" in index
    assert "[`mod.py`](../src/pkg/mod.py)" in index
    assert "[`test_mod.py`](../tests/test_mod.py)" in index
    assert "## Projection Flow Map (Source → Target)" in index
    assert not (repo / "docs/generated/wiki/core.md").exists()
    assert not (repo / "docs/generated/wiki/index.md").exists()
    assert project(repo, check=True) == []


@pytest.mark.req("project-wiki/a-repository-without-the-switch-gets-no-pages", existing=True)
def test_repository_without_the_switch_gets_no_pages(repo):
    layout_repo(repo, switch=False)
    assert not (repo / "docs/INDEX.md").exists() and not (repo / "docs/generated").exists()


@pytest.mark.req("project-wiki/a-capability-page-shows-requirement-code-and-tests", existing=True)
def test_stale_legacy_wiki_page_is_removed(repo):
    from lockstep.checks_domain.project_wiki import MARKER

    layout_repo(repo)
    legacy = write(repo, "docs/generated/wiki/old.md", f"# Old\n\n{MARKER}\n")
    assert "docs/generated/wiki/old.md" in project(repo, check=True)
    assert legacy.is_file()
    project(repo)
    assert not legacy.exists()


@pytest.mark.req("check-layout/a-generated-page-is-not-unplanned")
def test_generated_page_is_not_unplanned(repo):
    layout_repo(repo)
    assert unplanned_reason(repo, "docs/generated/wiki/core.md") is None
    assert unplanned_reason(repo, "generated/wiki/core.md") is None
    assert unplanned_reason(repo, "generated/other.md") is not None


def test_wiki_reach_cli_exits_zero(repo):
    layout_repo(repo)
    reach = subprocess.run([sys.executable, "-m", "lockstep.checks_domain.project_wiki"], cwd=repo, capture_output=True, text=True)
    assert reach.returncode == 0 and "problems=0" in reach.stdout


@pytest.mark.req("project-wiki/a-repository-without-the-switch-gets-no-pages", existing=True)
def test_switch_that_is_not_a_boolean_is_refused(repo):
    layout_repo(repo, switch=False)
    plan = yaml.safe_load((repo / "lockstep.yaml").read_text())
    plan["generated_wiki"] = "true"
    write(repo, "lockstep.yaml", yaml.safe_dump(plan))
    with pytest.raises(ValueError, match="true or false"):
        project(repo)


TWO_TESTS = '''
    import pytest

    @pytest.mark.req("core/it-works")
    def test_works():
        assert True

    @pytest.mark.req("core/it-fails")
    def test_fails():
        assert False
'''
TWO_SCENARIOS = SPEC + "\n#### Scenario: It fails\n- **THEN** it fails\n"
JUNIT = ('<testsuites><testsuite><testcase classname="tests.test_mod" name="test_works"/>'
         '<testcase classname="tests.test_mod" name="test_fails"><failure message="x"/></testcase></testsuite></testsuites>')


def git(repo: Path, *args: str) -> str:
    """Run git in repo and return its output; fail the test if git fails."""
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def results_repo(repo: Path) -> Path:
    """A committed layout repository with a passing and a failing scenario, a plan closing the failing one, and results at HEAD."""
    write(repo, "openspec/specs/core/spec.md", TWO_SCENARIOS)
    layout_repo(repo)
    write(repo, "tests/test_mod.py", TWO_TESTS)
    write(repo, "docs/plans/fix.md", "# Fix\n\nCloses: core/it-fails\n")
    write(repo, ".gitignore", ".code2check/\ndocs/generated/wiki/results.md\n")
    project(repo)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    write(repo, ".code2check/junit.xml", JUNIT)
    write(repo, ".code2check/run.json", '{"commit": "%s", "clean": true}' % git(repo, "rev-parse", "HEAD"))
    return repo


@pytest.mark.req("project-wiki/results-at-this-commit-show-on-the-page")
def test_results_at_this_commit_show_on_the_page(repo):
    results_repo(repo)
    project(repo)
    page = (repo / "docs/generated/wiki/results.md").read_text(encoding="utf-8")
    head = git(repo, "rev-parse", "HEAD")[:12]
    assert head in page
    assert "`core/it-works` | passing" in page and "`core/it-fails` | failing" in page
    assert "docs/plans/fix.md" in page and "`core/it-fails`: failing" in page


@pytest.mark.req("project-wiki/results-from-another-commit-are-not-used", existing=True)
def test_results_from_another_commit_are_not_used(repo):
    results_repo(repo)
    write(repo, ".code2check/run.json", '{"commit": "0123456789abcdef", "clean": true}')
    project(repo)
    page = (repo / "docs/generated/wiki/results.md").read_text(encoding="utf-8")
    assert "0123456789ab" in page
    assert "`core/it-works` | not run at this revision" in page


@pytest.mark.req("project-wiki/the-page-is-build-output", existing=True)
def test_results_page_is_build_output(repo):
    results_repo(repo)
    project(repo)
    write(repo, ".code2check/junit.xml", JUNIT.replace('<failure message="x"/>', ""))
    assert "docs/generated/wiki/results.md" not in project(repo, check=True)
    project(repo)
    assert (repo / "docs/generated/wiki/results.md").is_file()
    write(repo, ".gitignore", ".code2check/\n")  # without the ignore entry the page is not written
    (repo / "docs/generated/wiki/results.md").unlink()
    project(repo)
    assert not (repo / "docs/generated/wiki/results.md").exists()


@pytest.mark.req("project-wiki/a-capability-page-shows-requirement-code-and-tests", existing=True)
def test_wiki_and_file_index_work_without_layout_rows(repo):
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n")
    write(repo, "src/pkg/mod.py", IMPL)
    write(repo, "tests/test_mod.py", TEST)
    project(repo)
    assert (repo / "docs/INDEX.md").is_file()
    files_md = (repo / "docs/generated/files.md").read_text(encoding="utf-8")
    assert "## Source Code" in files_md and "## Configuration & Tooling" in files_md
    assert files_md.index("## Source Code") < files_md.index("## Configuration & Tooling")
    assert "[src/pkg/mod.py](../../src/pkg/mod.py)" in files_md
    assert "Core module." in files_md
    assert project(repo, check=True) == []


def test_brownfield_index_renders_code_map_and_files_md_lists_exports(tmp_path):
    """Repos without openspec/specs/ get a Code Map from src/ in docs/INDEX.md, and files.md lists public Python exports."""
    root = tmp_path / "brownfield"
    (root / "src/app/core").mkdir(parents=True)
    (root / "src/app/core/__init__.py").write_text('"""Core domain models and storage."""\n', encoding="utf-8")
    (root / "src/app/core/store.py").write_text(
        '"""SQLite store."""\n\nclass DataStore:\n    pass\n\ndef open_store():\n    pass\n\ndef _helper():\n    pass\n',
        encoding="utf-8",
    )
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n", encoding="utf-8")
    project(root)
    index = (root / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "## Code Map (Packages & Modules)" in index
    assert "Core domain models and storage" in index
    assert "`store.py`" in index
    files_md = (root / "docs/generated/files.md").read_text(encoding="utf-8")
    assert "Exports: `DataStore`, `open_store`" in files_md
    assert "_helper" not in files_md


def test_file_index_reads_module_docstring_from_large_python_file(tmp_path):
    """Files over 65 KB must not be truncated mid-statement before ast.parse extracts the module docstring."""
    from lockstep.checks_domain.project_wiki import _file_summary

    big = tmp_path / "big.py"
    big.write_text('"""Large module docstring survives indexing."""\n' + ("x = 1\n" * 12000), encoding="utf-8")
    assert big.stat().st_size > 65536
    assert _file_summary(tmp_path, "big.py", {}) == "Large module docstring survives indexing."


@pytest.mark.req("project-wiki/generated-wiki-index-links-pre-code-contracts-without-duplicating-prose")
def test_generated_wiki_index_links_pre_code_contracts(repo):
    layout_repo(repo)
    write(repo, "docs/architecture/model.c4", "// Architecture model for core service\nmodel {}\n")
    write(repo, "schemas/item.json", '{"description": "Schema for persisted item payloads."}\n')
    write(repo, "human-facing/ui-model.md", "# UI Object Model\n\nPrimary nouns and navigation slots.\nExtra prose not copied.\n")
    write(repo, "research/landscape.md", "# Market landscape\n\nSynthesis of prior tools.\n")
    write(repo, "research/raw/source.md", "# Raw source\n\nShould stay unindexed.\n")
    project(repo)
    index = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "[docs/architecture/model.c4](architecture/model.c4)" in index
    assert "[schemas/item.json](../schemas/item.json)" in index
    assert "Schema for persisted item payloads." in index
    assert "[human-facing/ui-model.md](../human-facing/ui-model.md)" in index
    assert "[research/landscape.md](../research/landscape.md)" in index
    assert "research/raw/source.md" not in index
    assert "Extra prose not copied." not in index
    assert project(repo, check=True) == []


@pytest.mark.req("routing-index/routing-index-projects-goal-open-questions-and-1-to-1-upward-docstring-status")
def test_routing_index_projects_goal_open_questions_and_upward_status(repo):
    import json

    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngoverned: ['.']\nlayout:\n  - path: src/pkg/mod.py\n    purpose: mod\n    implements: [core/do-the-thing]\n    tests: [tests/test_mod.py]\n  - path: src/other/helper.py\n    purpose: helper\n    implements: [helper/assist]\n    tests: []\nprojections:\n  - id: q-proj\n    source: docs/planning/open-questions.json\n    target: docs/architecture/arc42.md\n    items: questions\n    fields: [id, status]\ngenerated_wiki: true\nfile_index: true\n")
    write(repo, "openspec/specs/helper/spec.md", "## Purpose\nAssists the user in plain English.\n\n## Requirements\n### Requirement: Assist\nIt SHALL assist.\n\n#### Scenario: Helps\n- **THEN** ok\n")
    write(repo, "src/pkg/__init__.py", '"""Core features."""\n')
    write(repo, "src/other/__init__.py", '"""Helper features."""\n')
    write(repo, "docs/GOAL.md", "# Goal\n\nDeliver fast deterministic checks for coding agents.\n")
    write(repo, "docs/architecture/arc42.md", "# Architecture\n\n<!-- lockstep facts: q-proj -->\n<!-- /lockstep facts: q-proj -->\n")
    write(repo, "docs/decisions/DECISIONS.md", "# Decisions\n\n## Accepted Decisions\n")
    write(repo, "docs/planning/open-questions.json", json.dumps({
        "questions": [
            {"id": "Q1", "owner": "brian", "status": "open", "short": "Confirm release target"},
            {"id": "Q2", "owner": "agent", "status": "resolved", "short": "Old resolved item"},
        ]
    }))
    write(repo, "src/pkg/mod.py", '"""Core module.\n\nImplements: core/do-the-thing\nStatus: Core flow implemented and verified locally.\n"""\n')
    write(repo, "src/other/helper.py", '"""Helper module.\n\nImplements: helper/assist\nStatus: Helper active.\n"""\n')
    write(repo, "tests/test_mod.py", TEST)
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "Projected from the first paragraph of [docs/GOAL.md](GOAL.md)." in idx
    assert "Deliver fast deterministic checks for coding agents." in idx
    assert "## Start Reading (Architecture & Decisions)" in idx
    assert idx.index("## Start Reading (Architecture & Decisions)") < idx.index("## Capabilities & Behaviors")
    assert "### Core features" in idx and "### Helper features" in idx
    assert "**2 capabilities**" in idx and "*1 behavior · group heading projected from [`src/pkg/__init__.py`](../src/pkg/__init__.py).*" in idx
    assert "| Behavior | What it does (from spec) | Status (from code) | Coverage (computed) | Source links |" in idx
    assert "Assists the user in plain English." in idx
    assert 'Projected from active (`status: "open"`) items in [docs/planning/open-questions.json](planning/open-questions.json).' in idx
    assert "Q1" in idx and "Confirm release target" in idx and "Old resolved item" not in idx
    assert "Core flow implemented and verified locally." in idx
    assert "## Projection Flow Map (Source → Target)" in idx
    assert "```mermaid\nflowchart LR" in idx
    assert '["Python code (src/)"]' in idx and '["Tests (tests/)"]' in idx
    assert '["Behavior specs (openspec/specs/)"]' in idx
    assert "Verifies behavior" in idx
    assert "`q-proj`" in idx and "[`docs/planning/open-questions.json`](planning/open-questions.json)" in idx
    assert "[spec](../openspec/specs/core/spec.md)" in idx
    assert "[`mod.py`](../src/pkg/mod.py)" in idx
    assert "[`test_mod.py`](../tests/test_mod.py)" in idx
    assert "[docs/decisions/DECISIONS.md](decisions/DECISIONS.md)" in idx
    assert "[docs/generated/files.md](generated/files.md)" in idx
    # Start Reading docs are not duplicated inside Generated Views & Shared Contracts.
    key_links = idx.split("## Generated Views & Shared Contracts", 1)[1]
    assert "docs/GOAL.md" not in key_links and "docs/architecture/arc42.md" not in key_links
    assert unplanned_reason(repo, "docs/INDEX.md") is None
    assert unplanned_reason(repo, "docs/generated/files.md") is None
    assert project(repo, check=True) == []

    # Legacy `generated_dir: generated` stays supported cleanly.
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_dir: generated\ngenerated_wiki: true\nfile_index: true\n")
    project(repo)
    legacy = (repo / "generated/INDEX.md").read_text(encoding="utf-8")
    assert "[generated/files.md](files.md)" in legacy and "Core flow implemented and verified locally." in legacy


def test_routing_index_refuses_clobbering_hand_written_lowercase_docs_index_md(repo):
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\n")
    write(repo, "docs/index.md", "# Hand-written index without Lockstep marker\n")
    with pytest.raises(ValueError, match="collides with docs/INDEX.md"):
        project(repo)


@pytest.mark.req("routing-index/routing-index-flags-stale-1-to-1-status-when-an-active-spec-delta-changes-the-behavior")
def test_routing_index_flags_stale_status_on_active_spec_delta(repo):
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\n")
    write(repo, "src/pkg/mod.py", '"""Core module.\n\nImplements: core/do-the-thing\nStatus: Initial behavior ready.\n"""\n')
    write(repo, "tests/test_mod.py", TEST)
    write(
        repo,
        "openspec/changes/rework-core/specs/core/spec.md",
        "## MODIFIED Requirements\n\n### Requirement: Do the thing\n\nThe tool SHALL do a changed thing.\n\n#### Scenario: It works\n\n- **THEN** changed\n",
    )
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "changed, not archived" in idx
    assert "Initial behavior ready. *(spec changed — review Status:)*" in idx


@pytest.mark.req("routing-index/routing-index-degrades-gracefully-when-a-capability-spans-multiple-files")
def test_routing_index_degrades_gracefully_for_multifile_capability(repo):
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\n")
    write(repo, "openspec/specs/core/spec.md", SPEC + "\n### Requirement: Do second\nIt SHALL do second.\n\n#### Scenario: Second\n- **THEN** ok\n")
    write(repo, "src/pkg/a.py", '"""Part A.\n\nImplements: core/do-the-thing\nStatus: Part A status prose.\n"""\n')
    write(repo, "src/pkg/b.py", '"""Part B.\n\nImplements: core/do-second\nStatus: Part B status prose.\n"""\n')
    write(repo, "tests/test_mod.py", TEST)
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "Part A status prose" not in idx and "Part B status prose" not in idx
    assert "2 files; see [spec](../openspec/specs/core/spec.md)" in idx


@pytest.mark.req("routing-index/routing-index-stays-deterministic-without-live-pass-or-fail-results")
def test_routing_index_stays_deterministic_without_live_pass_or_fail(repo):
    results_repo(repo)
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    head = git(repo, "rev-parse", "HEAD")[:12]
    assert head not in idx
    assert "| passing |" not in idx and "| failing |" not in idx
    assert "lockstep status" in idx
    assert project(repo, check=True) == []


@pytest.mark.req("routing-index/routing-index-displays-configured-check-modes-from-lockstep-yaml")
def test_routing_index_displays_configured_check_modes(repo):
    write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\ngenerated_wiki: true\nchecks:\n  docs: block\n  seams: off\n",
    )
    write(
        repo,
        "openspec/specs/check-docs/spec.md",
        "## Purpose\nChecks docs.\n\n## Requirements\n### Requirement: Check docs\nIt SHALL check docs.\n\n#### Scenario: Checks\n- **THEN** ok\n",
    )
    write(
        repo,
        "openspec/specs/check-seams/spec.md",
        "## Purpose\nChecks seams.\n\n## Requirements\n### Requirement: Check seams\nIt SHALL check seams.\n\n#### Scenario: Checks\n- **THEN** ok\n",
    )
    write(repo, "src/pkg/check_docs.py", '"""Check docs.\n\nStatus: Active.\nImplements: check-docs/check-docs\n"""\n')
    write(repo, "src/pkg/check_seams.py", '"""Check seams.\n\nStatus: Opt-in.\nImplements: check-seams/check-seams\n"""\n')
    write(
        repo,
        "tests/test_checks.py",
        'import pytest\n\n@pytest.mark.req("check-docs/checks")\ndef test_d():\n    assert True\n\n@pytest.mark.req("check-seams/checks")\ndef test_s():\n    assert True\n',
    )
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "| implemented and tested (block) |" in idx
    assert "| implemented and tested (off) |" in idx
    assert project(repo, check=True) == []


def test_brownfield_projection_flow_map_omits_false_status_and_req_test_edges(tmp_path):
    repo = tmp_path / "brownfield_flow"
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\nfile_index: true\n")
    write(repo, "src/app/__init__.py", '"""Main app package."""\n')
    write(repo, "src/app/core.py", '"""Core helper."""\n\ndef run():\n    return 1\n')
    write(repo, "tests/test_core.py", "def test_ok():\n    assert True\n")
    project(repo)
    idx = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "## Code Map (Packages & Modules)" in idx
    assert "Package docstrings & Code Map" in idx
    assert "Upward `Status:`" not in idx
    assert "`@pytest.mark.req`" not in idx


@pytest.mark.req("routing-index/routing-index-lists-shared-plumbing-modules-and-their-exports")
def test_routing_index_lists_shared_plumbing_modules_and_exports(repo):
    write(repo, "lockstep.yaml", "schema: lockstep.side.v1\ngenerated_wiki: true\n")
    write(repo, "src/pkg/mod.py", '"""Core module.\n\nImplements: core/do-the-thing\nStatus: Active.\n"""\n')
    write(repo, "tests/test_mod.py", TEST)
    project(repo)
    without_plumbing = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "## Shared Plumbing" not in without_plumbing

    write(repo, "src/app/plumbing/__init__.py", '"""Shared plumbing."""\n')
    write(repo, "src/app/plumbing/config_io.py", '"""Single-owner configuration loader."""\n\ndef load_config():\n    return {}\n')
    project(repo)
    with_plumbing = (repo / "docs/INDEX.md").read_text(encoding="utf-8")
    assert "## Shared Plumbing" in with_plumbing
    assert with_plumbing.index("## Shared Plumbing") < with_plumbing.index("## Projection Flow Map")
    assert "[`config_io.py`](../src/app/plumbing/config_io.py)" in with_plumbing
    assert "Single-owner configuration loader." in with_plumbing
    assert "`load_config`" in with_plumbing
    assert "· Exports:" not in with_plumbing.split("## Shared Plumbing", 1)[1].split("## Projection Flow Map", 1)[0]
    assert project(repo, check=True) == []
