"""Check typed identities and declared, inferred and missing relationships in a local project."""

from pathlib import Path
import subprocess

import pytest

from lockstep.checks_domain.status_report import links, report


def _fixture(root: Path) -> set[str]:
    files = {
        ".agentic/repo.yaml": "repository: {id: case-project}\n",
        "openspec/specs/run/spec.md": (
            "# Run\n\n### Requirement: Start\n\nThe tool SHALL start.\n\n"
            "#### Scenario: Start\n\n- **WHEN** run\n- **THEN** it starts\n"
        ),
        "src/unit/app.py": '"""Start the application.\n\nImplements: run/start\n"""\nfrom . import helper\n',
        "src/unit/helper.py": '"""Help the application start."""\n',
        "tests/test_run.py": 'import pytest\n@pytest.mark.req("run/start")\ndef test_start(): pass\n',
        "pyproject.toml": '[project.scripts]\nstartup = "unit.app:main"\n[tool.lockstep]\ncomment_sources = ["copier.yml"]\n',
        "copier.yml": "# Implements: run/start\n",
        ".codex/hooks.json": '{"hooks":{"SessionStart":[{"hooks":[{"command":"uv run --no-sync startup"}]}]}}',
        "operations/sample.json": '{"items":[]}',
        "notes and examples.md": "# Examples\n",
        "docs/page.md": "# Page\n\n[Read](../notes%20and%20examples.md#examples)\n",
        "lockstep.yaml": "projections:\n- {id: one, source: src/unit/app.py, target: docs/page.md, fields: [description]}\n",
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    (root / "untracked.md").write_text("# Local", encoding="utf-8")
    return set(files)


@pytest.mark.req("system-graph/a-shared-name-keeps-both-facts")
def test_a_shared_name_keeps_both_facts(tmp_path: Path) -> None:
    expected = _fixture(tmp_path)
    result = report(tmp_path, use_results=False)
    data = links(result, tmp_path)
    old = {n["id"]: n for n in data["nodes"]}
    assert old["run/start"]["type"] == "requirement"
    assert "run/start" not in old["run/start"]["links"]
    assert any(old[i]["type"] == "scenario" for i in old["run/start"]["links"])
    from aes_addons.system_map.system_graph import build

    graph = build(tmp_path, result, data["nodes"])
    assert graph["repository"] == "case-project"
    assert graph == build(tmp_path, result, data["nodes"])
    nodes = {n["key"]: n for n in graph["nodes"]}
    assert len(nodes) == len(graph["nodes"])
    files = {n["id"]: n for n in nodes.values() if n["type"] == "file"}
    assert set(files) == expected
    assert files["operations/sample.json"]["purpose"] == ""
    assert files["src/unit/app.py"]["purpose"].startswith("Start the application")
    edges = set()
    for edge in graph["edges"]:
        start, end = nodes[edge["source"]], nodes[edge["target"]]
        assert start != end
        edges.add((start["type"], start["id"], edge["relation"], end["type"], end["id"]))
    assert {
        ("requirement", "run/start", "example", "scenario", "run/start"),
        ("file", "src/unit/app.py", "implements", "requirement", "run/start"),
        ("file", "copier.yml", "implements", "requirement", "run/start"),
        ("test", "tests/test_run.py::test_start", "tests", "scenario", "run/start"),
        ("test", "tests/test_run.py::test_start", "located-in", "file", "tests/test_run.py"),
        ("file", "src/unit/app.py", "imports", "file", "src/unit/helper.py"),
        ("file", "pyproject.toml", "registers", "file", "src/unit/app.py"),
        ("file", ".codex/hooks.json", "invokes", "file", "src/unit/app.py"),
        ("file", "docs/page.md", "references", "file", "notes and examples.md"),
        ("file", "docs/page.md", "generated-from", "file", "src/unit/app.py"),
    } <= edges
