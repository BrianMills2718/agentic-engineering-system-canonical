"""Exercise file justification against real local Git changes and the generated map."""

from pathlib import Path

import pytest

from aes_addons.system_map.system_graph import build
from aes_addons.system_map.file_purpose import check
from aes_addons.system_map.system_map import Lookup, snapshot
from lockstep.checks_domain.project_wiki import _file_index_page
from lockstep.checks_domain.status_report import links, report
from lockstep.plumbing.git_io import git
from lockstep_checks_support import repo, write  # noqa: F401

SAMPLE = "operations/sample.json"
DRILL = "operations/recovery.md"
EXCEPTION = """\
file_exceptions:
  - path: operations/sample.json
    purpose: Exercise empty-queue recovery safely
    used_by: operations/recovery.md#empty-queue
    lifetime: lasting
    separate_because: The operator passes a standalone JSON file to the recovery tool
"""


def _commit(root: Path) -> str:
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture")
    return git(root, "rev-parse", "HEAD").strip()


@pytest.fixture
def project(repo: Path) -> Path:
    git(repo, "init", "-q")
    write(repo, "lockstep.yaml", "profile: lean")
    write(repo, "old.json", "{}")
    write(repo, "docs/generated/files.md", "# Catalog")
    write(repo, DRILL, "# Recovery")
    write(repo, "src/main.py", "from pkg import helper")
    write(repo, "src/pkg/helper.py", '"""Repair a stalled job."""')
    _commit(repo)
    return repo


def _check(root: Path, base: str = "HEAD") -> list[str]:
    result = report(root, use_results=False)
    return check(root, base, build(root, result, links(result, root)["nodes"]))


@pytest.mark.req("file-purpose/an-unclaimed-json-addition-is-reported")
def test_an_unclaimed_json_addition_is_reported(project: Path) -> None:
    assert not _check(project)
    write(project, SAMPLE, '{"items":[]}')
    write(project, "docs/generated/files.md", "[JSON data](../../operations/sample.json)")
    write(project, "operations/valid.json", '{"description": "Example for a confirmed incident"}')
    write(project, DRILL, "[Recovery example](valid.json)")
    write(project, "src/main.py", 'from pkg import helper\nwith open("operations/valid.json") as f: print(f.read())')
    git(project, "add", "-A")
    for base in ("HEAD", "HEAD~1"):
        if base != "HEAD":
            _commit(project)
        findings = _check(project, base)
        assert len(findings) == 1 and SAMPLE in findings[0]
        assert "purpose" in findings[0] and "consumer" in findings[0]


def test_file_contains_metadata_but_has_no_reader(project: Path) -> None:
    write(project, SAMPLE, '{"description":"An empty operation queue"}')
    git(project, "add", SAMPLE)
    assert "consumer" in _check(project)[0]
    write(project, DRILL, "[Start from this queue](sample.json)")
    assert "consumer" in _check(project)[0]
    write(project, "src/main.py", 'from pkg import helper\nfrom pathlib import Path\nPath("operations/sample.json").read_bytes()')
    assert not _check(project)


def test_a_runbook_link_is_a_navigation_consumer(project: Path) -> None:
    write(project, "operations/restore.md", "# Restore from backup")
    write(project, DRILL, "[Restore steps](restore.md)")
    git(project, "add", "-A")
    assert not _check(project)
    write(project, DRILL, "# Recovery")
    assert "operations/restore.md" in _check(project)[0]


def test_helper_and_marked_test_need_no_exception(project: Path) -> None:
    write(project, "src/pkg/format.py", '"""Format a queue for display."""')
    write(project, "src/main.py", "import pkg.format\nfrom pkg import helper\n")
    write(project, "tests/test_main.py", """
        import pytest
        @pytest.mark.req('core/it-works')
        def test_drill():
            assert 2 + 2 == 4
    """)
    git(project, "add", "-A")
    assert not _check(project)


def test_move_checks_both_old_and_new_paths(project: Path) -> None:
    git(project, "mv", "src/pkg/helper.py", "src/pkg/unused.py")
    findings = _check(project)
    assert any("src/pkg/unused.py" in f for f in findings)
    assert any("src/main.py" in f and "src/pkg/helper.py" in f for f in findings)
    write(project, "src/main.py", "from pkg import unused")
    assert not _check(project)


def test_copy_does_not_inherit_a_caller(project: Path) -> None:
    write(project, "src/pkg/spare.py", (project / "src/pkg/helper.py").read_text())
    git(project, "add", "-A")
    assert "src/pkg/spare.py" in _check(project)[0]


def test_utf8_signature_keeps_exports_and_historical_imports(project: Path) -> None:
    from lockstep.checks_cli import run

    write(project, "lockstep.yaml", """
        profile: lean
        file_index: true
        generated_wiki: true
        addons: {system-map: {mode: warn}}
        project: {docstring_examples: [core/it-works]}
    """)
    source = project / "src/main.py"
    source.write_text(
        '"""Start jobs.\n\nStatus: Ready to run.\n\nImplements: core/do-the-thing\n"""\n'
        "from pkg import helper\ndef start(): pass\n",
        encoding="utf-8-sig",
    )
    command = ["project", "--repo", str(project)]
    assert run(command) == 0
    assert run([*command, "--check"]) == 0
    assert source.read_bytes().startswith(b'\xef\xbb\xbf"""Start jobs.')
    assert "The tool SHALL" in source.read_text(encoding="utf-8")
    assert "Ready to run" in (project / "docs/INDEX.md").read_text(encoding="utf-8")
    catalog = (project / "docs/generated/files.md").read_text(encoding="utf-8")
    row = next(line for line in catalog.splitlines() if "[src/main.py]" in line)
    assert "Start jobs" in row and "Exports: `start`" in row
    assert not _check(project)
    _commit(project)
    source.write_text("pass", encoding="utf-8-sig")
    assert "src/pkg/helper.py" in _check(project)[0]


def test_last_reference_lost_in_unstaged_change(project: Path) -> None:
    write(project, "src/main.py", "pass")
    assert "src/pkg/helper.py" in _check(project)[0]
    write(project, DRILL, "[Code](../src/pkg/helper.py)")
    assert "src/pkg/helper.py" in _check(project)[0]
    write(project, "src/main.py", "from pkg import helper")
    assert not _check(project)
    _commit(project)
    write(project, "src/main.py", "pass")
    (project / DRILL).unlink()
    assert "src/pkg/helper.py" in _check(project)[0]


def _exception(root: Path, config: str = EXCEPTION) -> None:
    write(root, SAMPLE, "{}")
    write(root, DRILL, "# Recovery\n## Empty queue\nPass operations/sample.json to the drill.")
    write(root, "lockstep.yaml", config)
    git(root, "add", "-A")


def test_exception_names_an_actual_consumer_and_section(project: Path) -> None:
    _exception(project)
    assert not _check(project)
    _commit(project)
    write(project, DRILL, "# Recovery\n## Empty queue\nNo inputs.\n## Other\noperations/sample.json")
    assert SAMPLE in _check(project)[0]
    write(project, DRILL, "# Recovery\n## Other\noperations/sample.json")
    assert SAMPLE in _check(project)[0]
    (project / DRILL).unlink()
    assert SAMPLE in _check(project)[0]


@pytest.mark.req("file-purpose/an-exception-inherits-the-owning-purpose")
@pytest.mark.parametrize("source", ["layout", "description"])
def test_exception_inherits_the_owning_purpose(project: Path, source: str) -> None:
    purpose = "Recovery defaults for production"
    layout = f"layout:\n  - path: {SAMPLE}\n    purpose: {purpose}\n" if source == "layout" else ""
    _exception(project, layout + EXCEPTION)
    if source == "description":
        write(project, SAMPLE, '{"description":"Recovery defaults for production"}')
    assert "remove the exception purpose" in _check(project)[0]
    for config in (EXCEPTION, EXCEPTION.replace("    purpose: Exercise empty-queue recovery safely\n", ""),
                   EXCEPTION.replace("Exercise empty-queue recovery safely", purpose)):
        write(project, "lockstep.yaml", layout + config)
        assert bool(_check(project)) == (config == EXCEPTION)
        assert next(n for n in snapshot(project)["nodes"] if n["id"] == SAMPLE)["purpose"] == purpose
        assert purpose in next(line for line in _file_index_page(project).splitlines() if SAMPLE in line)


@pytest.mark.req("file-purpose/a-mention-is-distinct-from-a-data-reader")
def test_a_mention_is_distinct_from_a_data_reader(project: Path) -> None:
    def change_view() -> dict:
        result = report(project, use_results=False)
        review = Lookup(project, snapshot(project, result), result).changes("HEAD")
        return next(change for change in review["changes"] if change["path"] == SAMPLE)

    write(project, SAMPLE, '{"description": "Recovery defaults"}')
    write(project, DRILL, "The legacy [defaults](sample.json) are unused.")
    stale = 'from pkg import helper\n# No longer load operations/sample.json\n'
    write(project, "src/main.py", stale)
    git(project, "add", "-A")
    assert "Linked but no reader" in _check(project)[0]
    assert change_view()["references"] == [DRILL]
    declaration = EXCEPTION.replace("Exercise empty-queue recovery safely", "Recovery defaults")
    write(project, "lockstep.yaml", declaration.replace(DRILL + "#empty-queue", "src/main.py"))
    assert "point used_by" in _check(project)[0]
    assert change_view()["consumers"] == []
    write(project, "lockstep.yaml", "profile: lean")
    for expression in ('"operations/sample.json"', 'open("operations/sample.json", "w")',
                       'Path("operations/sample.json").write_text("{}")'):
        write(project, "src/main.py", stale + expression)
        assert "consumer" in _check(project)[0]
    write(project, "src/main.py", 'from pkg import helper\nfrom pathlib import Path\nPath("operations/sample.json").read_text()')
    assert not _check(project)
    assert change_view()["consumers"] == ["src/main.py"]
    _commit(project)
    write(project, "src/main.py", stale)
    assert "last known consumer lost" in _check(project)[0]
    write(project, "src/main.py", stale + 'open("operations/sample.json", "rb")')
    assert not _check(project)
    git(project, "rm", "-q", SAMPLE)
    assert any(SAMPLE in item and "src/main.py" in item for item in _check(project))


@pytest.mark.parametrize("old,new", [
    (DRILL + "#empty-queue", SAMPLE),
    (DRILL + "#empty-queue", "../outside.md"),
    (DRILL + "#empty-queue", "docs/generated/files.md"),
    (SAMPLE, "operations/*"),
    ("separate_because", "spelling_error"),
    ("lifetime: lasting", "lifetime: temporary"),
    ("lifetime: lasting", "lifetime: temporary\n    end_condition: someday"),
    ("lifetime: lasting", "lifetime: temporary\n    end_condition: 2000-01-01"),
    ("lifetime: lasting", "lifetime: generated"),
])
def test_unresolved_file_exceptions_fail(project: Path, old: str, new: str) -> None:
    _exception(project, EXCEPTION.replace(old, new))
    assert _check(project)


def test_temporary_exception_expires_on_a_date(project: Path) -> None:
    _exception(project, EXCEPTION.replace("lifetime: lasting", "lifetime: temporary\n    end_condition: 2999-01-01"))
    assert not _check(project)


def test_ambiguous_exception_is_reported(project: Path) -> None:
    _exception(project, EXCEPTION + EXCEPTION.split("\n", 1)[1])
    assert "duplicate" in " ".join(_check(project))


def test_missing_base_cannot_silently_pass(project: Path) -> None:
    with pytest.raises(ValueError, match="base"):
        _check(project, "nonexistent-base")


def test_a_removed_exception_cannot_hide_a_gap(project: Path) -> None:
    _exception(project)
    _commit(project)
    write(project, "lockstep.yaml", "profile: lean")
    assert SAMPLE in _check(project)[0]


def test_unused_preexisting_data_does_not_block_a_valid_new_command(project: Path) -> None:
    write(project, "src/pkg/recover.py", '"""Operator recovery entry point."""\ndef cli(): pass')
    write(project, "pyproject.toml", '[project.scripts]\nrecover = "pkg.recover:cli"')
    _commit(project)
    write(project, "src/pkg/resume.py", '"""Operator resume entry point."""\ndef cli(): pass')
    write(project, "pyproject.toml", '[project.scripts]\nrecover = "pkg.recover:cli"\nresume = "pkg.resume:cli"')
    git(project, "add", "-A")
    assert not _check(project)


def test_linked_copy_still_has_to_explain_the_duplicate(project: Path) -> None:
    code = '"""Repair jobs.\n\nImplements: core/do-the-thing\n"""'
    write(project, "src/tool.py", code)
    _commit(project)
    write(project, "src/tool_copy.py", code)
    git(project, "add", "-A")
    assert any("src/tool_copy.py" in f and "src/tool.py" in f for f in _check(project))


def test_closing_a_known_requirement_justifies_the_proposal(project: Path) -> None:
    write(project, "openspec/changes/recover/proposal.md", "# Repair\n\nCloses: core/do-the-thing\n")
    git(project, "add", "-A")
    assert not _check(project)


def test_stale_reference_to_deleted_data_is_reported(project: Path) -> None:
    write(project, DRILL, "[Sample data](../old.json)")
    _commit(project)
    git(project, "rm", "-q", "old.json")
    assert any(DRILL in f and "old.json" in f for f in _check(project))
    write(project, DRILL, "# Manual recovery")
    assert not _check(project)


@pytest.mark.req("file-purpose/a-regression-test-has-a-declared-reader")
def test_configured_runner_selects_only_real_test_modules(project: Path) -> None:
    write(project, "pyproject.toml", '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
    _commit(project)
    write(project, "tests/test_order.py", '"""Test date ordering."""\ndef test_order(): assert 1 < 2\n')
    write(project, "tests/test_empty.py", '"""Test missing records."""\n')
    write(project, "notes/test_other.py", '"""Explain ordering."""\ndef test_other(): assert 2 > 1\n')
    git(project, "add", "-A")
    findings = _check(project)
    assert {item.partition(":")[0] for item in findings} == {"tests/test_empty.py", "notes/test_other.py"}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_class_only_module_has_a_reader_but_a_helper_class_does_not(project: Path, encoding: str) -> None:
    config = '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n'
    write(project, "pyproject.toml", config)
    _commit(project)
    module = '"""Check ordering."""\nclass TestExport:\n    def test_order(self): assert 1 < 2\n'
    (project / "tests/test_export.py").write_text(module, encoding=encoding)
    write(project, "tests/test_helper.py", module.replace("TestExport", "Helper"))
    write(project, "tests/test_init.py", module.replace("    def", "    def __init__(self): pass\n    def"))
    write(project, "tests/test_hidden.py", module.replace("    def", "    __test__ = False\n    def"))
    write(project, "tests/test_function.py", '"""Check ordering."""\ndef test_order(): assert 1 < 2\n')
    git(project, "add", "-A")
    unsupported = {"tests/test_helper.py", "tests/test_hidden.py", "tests/test_init.py"}
    assert {row.partition(":")[0] for row in _check(project)} == unsupported
    row = next(line for line in _file_index_page(project).splitlines() if "[tests/test_export.py]" in line)
    assert "Check ordering" in row

    # Nonstandard class naming requires direct evidence. Standalone tests are unchanged.
    write(project, "pyproject.toml", config + 'python_classes = ["Spec"]\n')
    assert {row.partition(":")[0] for row in _check(project)} == unsupported | {"tests/test_export.py"}
