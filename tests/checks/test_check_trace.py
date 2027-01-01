"""Tests for the trace check."""

import pytest

from lockstep.checks_domain.check_trace import check
from lockstep_checks_support import write, repo  # noqa: F401  # re-exported as pytest fixture


@pytest.mark.req("check-trace/trace-configured-test-folders-feed-trace")
def test_configured_test_folders_feed_trace(repo):
    from lockstep.plumbing.openspec_io import req_markers

    write(repo, "pyproject.toml", '[tool.lockstep]\nsource = ["knowledge"]\ntests = ["knowledge/tests"]\n')
    write(repo, "knowledge/core.py", IMPL)
    write(repo, "knowledge/tests/test_core.py", TEST)
    assert check(repo) == []
    assert [node for _, _, node in req_markers(repo)] == ["knowledge/tests/test_core.py::test_it"]


@pytest.mark.req("check-trace/trace-overlapping-test-folders-do-not-duplicate-markers")
def test_overlapping_test_folders_do_not_duplicate_markers(repo):
    from lockstep.plumbing.openspec_io import req_markers

    write(repo, "pyproject.toml", '[tool.lockstep]\ntests = ["checks", "checks/nested"]\n')
    write(repo, "checks/nested/test_core.py", TEST)
    assert len(req_markers(repo)) == 1


@pytest.mark.req("check-trace/trace-configured-test-folders-feed-trace")
def test_a_test_file_with_a_utf8_byte_order_mark_is_read(repo):
    from lockstep.plumbing.openspec_io import req_markers
    (repo / "tests").mkdir(exist_ok=True)
    body = 'import pytest\n\n@pytest.mark.req("core/it-works")\ndef test_it():\n    pass\n'
    (repo / "tests/test_bom.py").write_bytes(b"\xef\xbb\xbf" + body.encode())
    assert [node for _, _, node in req_markers(repo)] == ["tests/test_bom.py::test_it"]

IMPL = '''
    """Core module.

    Implements: core/do-the-thing
    """
'''
TEST = '''
    import pytest

    @pytest.mark.req("core/it-works")
    def test_it():
        assert True
'''


@pytest.mark.req("check-trace/trace-requirement-without-implementer-fails")
def test_requirement_without_implementer_fails(repo):
    write(repo, "tests/test_x.py", TEST)
    findings = check(repo)
    assert [f.id for f in findings] == ["core/do-the-thing"]
    assert findings[0].kind == "unimplemented"


@pytest.mark.req("check-trace/trace-implemented-requirement-passes")
def test_implemented_requirement_passes(repo):
    write(repo, "src/pkg/core.py", IMPL)
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-scenario-without-test-fails")
def test_scenario_without_test_fails(repo):
    write(repo, "src/pkg/core.py", IMPL)
    findings = check(repo)
    assert [(f.kind, f.id) for f in findings] == [("untested", "core/it-works")]


@pytest.mark.req("check-trace/trace-stale-marker-fails")
def test_stale_marker_fails(repo):
    write(repo, "src/pkg/core.py", IMPL)
    write(repo, "tests/test_x.py", TEST + '''
    @pytest.mark.req("core/renamed-away")
    def test_old():
        pass
    ''')
    findings = check(repo)
    assert [(f.kind, f.id) for f in findings] == [("unknown", "core/renamed-away")]
    assert findings[0].where.endswith("tests/test_x.py:7")


@pytest.mark.req("check-trace/trace-implemented-requirement-passes")
def test_implements_line_may_wrap(repo):
    write(repo, "openspec/specs/extra/spec.md", "## Requirements\n### Requirement: Second one\nThe tool SHALL.\n")
    write(repo, "src/pkg/core.py", '''
        """Core module.

        Implements: core/do-the-thing,
            extra/second-one
        """
    ''')
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-implemented-requirement-passes")
def test_stacked_implements_lines_in_a_function_are_separate(repo):
    write(repo, "openspec/specs/extra/spec.md", "## Requirements\n### Requirement: Second one\nThe tool SHALL.\n")
    write(repo, "src/pkg/core.py", '''
        def run():
            """Run it.

            Implements: core/do-the-thing
            Implements: extra/second-one
            """
    ''')
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-test-written-for-an-active-change-passes-trace")
def test_test_written_for_an_active_change_passes_trace(repo):
    write(repo, "src/pkg/core.py", IMPL)
    write(repo, "tests/test_x.py", TEST)
    write(repo, "openspec/changes/more/specs/core/spec.md", """
        ## ADDED Requirements
        ### Requirement: Also do it
        The tool SHALL also do it.

        #### Scenario: It also works
        - **WHEN** called
        - **THEN** it also works
    """)
    write(repo, "tests/test_more.py", TEST.replace("core/it-works", "core/it-also-works"))
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-implementer-outside-src-is-found")
def test_implementer_outside_src_is_found(repo):
    write(repo, "pyproject.toml", '[tool.lockstep]\nsource = ["scripts"]\n')
    write(repo, "scripts/tool.py", IMPL)
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-a-jinja-comment-in-a-configured-folder-implements-a-requirement")
def test_a_jinja_comment_in_a_configured_folder_implements_a_requirement(repo):
    write(repo, "pyproject.toml", '[tool.lockstep]\ncomment_sources = ["template"]\n')
    write(repo, "template/Makefile.jinja", "{# Implements: core/do-the-thing #}\nfast:\n\ttrue\n")
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-an-unconfigured-file-is-not-read")
def test_an_unconfigured_file_is_not_read(repo):
    write(repo, "copier.yml", "# Implements: core/do-the-thing\n_subdirectory: template\n")
    write(repo, "tests/test_x.py", TEST)
    assert [f.id for f in check(repo)] == ["core/do-the-thing"]


@pytest.mark.req("check-trace/trace-a-docstring-line-in-a-configured-folder-is-not-read")
def test_a_docstring_line_in_a_configured_folder_is_not_read(repo):
    write(repo, "pyproject.toml", '[tool.lockstep]\ncomment_sources = ["template"]\n')
    write(repo, "src/pkg/core.py", IMPL)
    write(repo, "template/core.py.jinja", '"""Starter.\n\nImplements: other/unknown\n"""\n')
    write(repo, "tests/test_x.py", TEST)
    assert check(repo) == []


@pytest.mark.req("check-trace/trace-a-req-marker-inside-pytest-param-is-reported-instead-of-silently-ignored")
def test_req_marker_inside_pytest_param_is_reported(repo):
    write(repo, "src/pkg/core.py", IMPL)
    write(
        repo,
        "tests/test_param.py",
        'import pytest\nfrom pytest import param\n\n'
        '@pytest.mark.parametrize("x", [\n'
        '    pytest.param(1, marks=pytest.mark.req("core/it-works")),\n'
        '    param(2, marks=pytest.mark.req("core/it-works")),\n'
        '])\n'
        'def test_param(x):\n    assert x >= 1\n',
    )
    findings = check(repo)
    param_findings = [f for f in findings if f.kind == "param-req-marker" and f.id == "core/it-works"]
    assert len(param_findings) == 2 and all("tests/test_param.py:" in f.where for f in param_findings), findings


@pytest.mark.req("check-trace/trace-reports-missing-source-dir-for-omitted-default-src-or-missing-configured-folder")
def test_trace_reports_missing_source_dir(tmp_path):
    from lockstep.checks_cli import run as check_run

    # Case 1: omitted [tool.lockstep] source (default src missing) alongside real top-level package my_pkg/
    r1 = tmp_path / "pkg_repo"
    write(r1, "openspec/specs/core/spec.md", "## Requirements\n### Requirement: Do the thing\nThe tool SHALL.\n")
    write(r1, "my_pkg/__init__.py", "")
    write(r1, "my_pkg/core.py", IMPL)
    write(r1, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  trace: block\n")
    f1 = [f for f in check(r1) if f.kind == "missing-source-dir"]
    assert len(f1) == 1 and f1[0].id == "src" and "my_pkg" in f1[0].where
    assert check_run(["trace", "--repo", str(r1)]) == 1

    # Case 2: explicitly configured missing source directory
    r2 = tmp_path / "cfg_missing"
    write(r2, "openspec/specs/core/spec.md", "## Requirements\n### Requirement: Do the thing\nThe tool SHALL.\n")
    write(r2, "pyproject.toml", '[tool.lockstep]\nsource = ["missing_dir"]\n')
    write(r2, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  trace: block\n")
    f2 = [f for f in check(r2) if f.kind == "missing-source-dir"]
    assert len(f2) == 1 and f2[0].id == "missing_dir"
    assert check_run(["trace", "--repo", str(r2)]) == 1


@pytest.mark.req("check-trace/per-spec-trace-overrides-block-finished-specs-while-warning-on-others")
def test_per_spec_trace_overrides(tmp_path, capsys):
    from lockstep.checks_cli import run as check_run

    r = tmp_path / "staged"
    write(r, "openspec/specs/alpha/spec.md", "## Requirements\n### Requirement: Alpha req\nThe tool SHALL.\n#### Scenario: Alpha works\n- **WHEN** run\n- **THEN** ok\n")
    write(r, "openspec/specs/beta/spec.md", "## Requirements\n### Requirement: Beta req\nThe tool SHALL.\n")
    write(r, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  trace: warn\ntrace:\n  specs:\n    alpha: block\n    beta: warn\n")
    (r / "src").mkdir(parents=True)

    # Alpha unimplemented -> blocks with exit 1 despite checks.trace: warn
    assert check_run(["trace", "--repo", str(r)]) == 1
    out1 = capsys.readouterr().out
    assert "alpha/alpha-req" in out1 and "beta/beta-req" in out1

    # Implement & test alpha (beta still unimplemented) -> warns on beta and exits 0
    write(r, "src/alpha.py", '"""Alpha.\n\nImplements: alpha/alpha-req\n"""\n')
    write(r, "tests/test_alpha.py", 'import pytest\n@pytest.mark.req("alpha/alpha-works")\ndef test_a(): assert True\n')
    assert check_run(["trace", "--repo", str(r)]) == 0
    out2 = capsys.readouterr().out
    assert "beta/beta-req" in out2 and "RESULT trace findings=0 exit=0" in out2

    # Negative control: malformed trace.specs mode fails closed with exit 2
    write(r, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  trace: warn\ntrace:\n  specs:\n    alpha: bogus\n")
    assert check_run(["trace", "--repo", str(r)]) == 2


@pytest.mark.req("check-trace/trace-refuses-an-unexecuted-scenario-example-table-and-passes-when-spec-examples-loads-it")
def test_trace_refuses_unexecuted_scenario_example_table_and_passes_when_loaded(tmp_path):
    from lockstep.checks.plugin import record_example_result, spec_examples

    # Dogfood canonical's own Example Table in openspec/specs/check-trace/spec.md!
    sid = "check-trace/trace-refuses-an-unexecuted-scenario-example-table-and-passes-when-spec-examples-loads-it"
    own_rows = spec_examples(sid)
    assert [ex.input for ex in own_rows] == ["unexecuted", "executed"]

    r = tmp_path / "exrepo"
    write(r, "openspec/specs/demo/spec.md", (
        "# Demo\n\n### Requirement: Parse text\nParses text.\n\n"
        "#### Scenario: Handles edge cases\n\n"
        "| Case | Input | Expected |\n| --- | --- | --- |\n"
        "| Empty | `` | `[]` |\n| Unicode minus | `-.5` | `['-.5']` |\n"
    ))
    write(r, "src/demo.py", '"""Demo.\n\nImplements: demo/parse-text\n"""\n')
    write(r, "tests/test_demo.py", 'import pytest\n@pytest.mark.req("demo/handles-edge-cases")\ndef test_empty(): assert True\n')
    bad = check(r)
    assert [f.kind for f in bad] == ["unexecuted-example"] and bad[0].id == "demo/handles-edge-cases"

    example = write(r, "tests/test_demo.py", (
        'import pytest\nfrom lockstep.checks.plugin import spec_examples\n'
        '@pytest.mark.req("demo/handles-edge-cases")\n'
        'def test_loaded(): assert spec_examples("demo/handles-edge-cases")\n'
    ))
    loaded = check(r)
    assert loaded == []
    for ex in own_rows:
        findings = {"unexecuted": bad, "executed": loaded}[ex.input]
        actual = ", ".join(f.kind for f in findings) or "0"
        record_example_result(sid, ex.case, actual, expected=ex.expected)
        assert actual == ex.expected

    example.write_bytes(b"\xef\xbb\xbf" + example.read_bytes())
    assert check(r) == []

    # Negative controls: comments, docstrings, accidental expected-value substrings, and wrong scenario IDs must NOT pass.
    for fake_test in (
        'import pytest\n@pytest.mark.req("demo/handles-edge-cases")\ndef test_comment():\n    # spec_examples("demo/handles-edge-cases")\n    assert "[]" and "[\'-.5\']"\n',
        'import pytest\nfrom lockstep.checks.plugin import spec_examples\n@pytest.mark.req("demo/handles-edge-cases")\ndef test_wrong_id(): assert spec_examples("demo/other")\n',
    ):
        write(r, "tests/test_demo.py", fake_test)
        assert [f.kind for f in check(r)] == ["unexecuted-example"]

    # Positive control: @pytest.mark.parametrize calling spec_examples(sid) passes cleanly.
    write(r, "tests/test_demo.py", (
        'import pytest\nfrom lockstep.checks.plugin import spec_examples\n'
        'SID = "demo/handles-edge-cases"\n'
        '@pytest.mark.req("demo/handles-edge-cases")\n'
        '@pytest.mark.parametrize("ex", spec_examples(SID))\n'
        'def test_param(ex): assert ex\n'
    ))
    assert check(r) == []

    # Positive control: tree-bound .code2check/example-results.json satisfies trace while stale tree fails.
    import subprocess
    write(r, ".gitignore", ".code2check/\n")
    write(r, "tests/test_demo.py", 'import pytest\n@pytest.mark.req("demo/handles-edge-cases")\ndef test_recorded(): assert True\n')
    subprocess.run(["git", "-C", str(r), "init", "-q", "-b", "main"], check=True)
    demo = "demo/handles-edge-cases"
    record_example_result(demo, "Empty", [], expected="[]", repo=r)
    assert [f.kind for f in check(r)] == ["unexecuted-example"]
    record_example_result(demo, "Unicode minus", ["-.5"], expected="['-.5']", repo=r)
    assert check(r) == []
    write(r, "src/version.py", "X = 1")
    assert [f.kind for f in check(r)] == ["unexecuted-example"]

    # Active OpenSpec delta example tables are scanned by check_trace and loadable via spec_examples.
    write(r, "openspec/changes/add-delta/specs/demo/spec.md", (
        "## ADDED Requirements\n### Requirement: Extra\nExtra.\n\n"
        "#### Scenario: Delta case\n\n| Case | Input | Expected |\n| --- | --- | --- |\n| one | `1` | `2` |\n"
    ))
    write(r, "tests/test_delta.py", 'import pytest\n@pytest.mark.req("demo/delta-case")\ndef test_d(): assert True\n')
    assert any(f.kind == "unexecuted-example" and f.id == "demo/delta-case" for f in check(r))
    assert len(spec_examples("demo/delta-case", repo=r)) == 1
