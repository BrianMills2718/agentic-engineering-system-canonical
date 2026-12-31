"""Tests for `concept-page` add-on (`lockstep concept render|check`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_addons.semantic_spectrum.concept_page import main


def _seed_repo(tmp_path: Path) -> Path:
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\n"
        "addons:\n"
        "  concept-page:\n"
        "    mode: block\n"
        "  boundaries:\n"
        "    mode: block\n"
        "    rules:\n"
        "      - id: single-telegram-gateway\n"
        "        description: Only relay.py may send Telegram messages\n"
        "        pattern: api\\.telegram\\.org\n"
        "        allowed: [apps/relay.py]\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "architecture").mkdir(parents=True)
    (tmp_path / "docs" / "model").mkdir(parents=True)
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "planning").mkdir(parents=True)
    (tmp_path / "openspec" / "specs" / "sample").mkdir(parents=True)
    (tmp_path / "docs" / "GOAL.md").write_text(
        "# Goal\n\n## Purpose\n\nDeliver reliable notifications.\n\n## Non-Goals\n\n- Mobile layouts.\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "model" / "glossary.yaml").write_text(
        "schema: lockstep.glossary.v1\n"
        "terms:\n"
        "  gateway:\n"
        "    kind: mechanism\n"
        "    definition: Single outbound channel for human alerts.\n"
        "    links: [worker]\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "architecture" / "model.c4").write_text(
        "model {\n"
        "  gateway = system 'Gateway' {\n"
        "    description 'Delivers approved human alerts'\n"
        "  }\n"
        "  worker = container 'Worker' {\n"
        "    description 'Runs background jobs'\n"
        "    runner = behavior 'Stage Runner' {\n"
        "      description 'Executes deterministic checks'\n"
        "    }\n"
        "  }\n"
        "  worker.runner -> gateway 'queues alerts'\n"
        "}\n"
        "views {\n"
        "  view system_overview {\n"
        "    title 'Whole System'\n"
        "    include gateway, worker\n"
        "    autoLayout LeftRight\n"
        "  }\n"
        "  view pipeline_detail {\n"
        "    title 'Pipeline Detail'\n"
        "    include gateway, worker.*\n"
        "    autoLayout LeftRight\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    (tmp_path / "openspec" / "specs" / "sample" / "spec.md").write_text(
        "# sample\n\n## Purpose\n\nFormats alerts in plain English.\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "decisions" / "DECISIONS.md").write_text(
        "# Decisions\n\n## 2026-12-30 — Keep one gateway\n\nAccepted.\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "planning" / "open-questions.json").write_text(
        json.dumps(
            {
                "questions": [
                    {"id": "Q1", "owner": "brian", "status": "open", "short": "Approve layout"},
                    {"id": "Q2", "owner": "agent", "status": "open", "short": "Check disk"},
                ]
            }
        ),
        encoding="utf-8",
    )
    return tmp_path


@pytest.mark.req("concept-page/rendering-produces-all-conceptual-sections-and-check-passes-when-fresh")
def test_concept_render_and_fresh_check(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    assert main(["render", "--repo", str(repo)]) == 0
    out = (repo / "docs" / "generated" / "concept.md").read_text(encoding="utf-8")
    assert "Deliver reliable notifications." in out
    assert "Mobile layouts." in out
    assert "flowchart LR" in out and 'worker -->|"queues alerts"| gateway' in out
    assert "## 3. Key Domain Terms" in out and "`gateway`" in out
    assert "`sample`" in out and "single-telegram-gateway" in out
    assert "2026-12-30 — Keep one gateway" in out
    assert "Open calls for you (1)" in out and "`Q1`" in out
    assert "Agent housekeeping questions (1)" in out and "`Q2`" in out

    payload = json.loads((repo / "docs" / "generated" / "concept.json").read_text(encoding="utf-8"))
    assert payload["schema"] == "lockstep.concept.v1"
    view_ids = [v["id"] for v in payload["views"]]
    assert "system_overview" in view_ids and "pipeline_detail" in view_ids
    overview_edges = payload["views"][0]["graph"]["edges"]
    assert any(e["source"] == "worker" and e["target"] == "gateway" and e["label"] == "queues alerts" for e in overview_edges)
    detail_nodes = {n["id"]: n for n in payload["views"][1]["graph"]["nodes"]}
    assert detail_nodes["worker.runner"]["explain"] == "Executes deterministic checks"
    assert detail_nodes["worker.runner"]["kind"] == "behavior"
    assert "all_components" in view_ids
    assert [q["id"] for q in payload["your_calls"]] == ["Q1"]
    assert [q["id"] for q in payload["agent_questions"]] == ["Q2"]
    assert len(payload["zones"]) == 2
    assert any(z["id"] == "container" and z["links"] for z in payload["zones"])
    assert main(["check", "--repo", str(repo)]) == 0


def test_concept_yaml_views_and_invalid_schema_refusal(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "docs" / "model" / "concept.yaml").write_text(
        "schema: lockstep.concept-views.v1\n"
        "zones:\n"
        "  - id: core\n"
        "    title: Core Zone\n"
        "    summary: Handles alerts.\n"
        "    tone: blue\n"
        "    parts:\n"
        "      - name: Worker\n"
        "        role: Runs jobs\n"
        "    links: []\n"
        "pipeline:\n"
        "  title: Alert Pipeline\n"
        "  stages:\n"
        "    - id: s1\n"
        "      title: Ingest\n"
        "      summary: Validates payload\n"
        "authority_matrix:\n"
        "  title: Rules\n"
        "  actions: [Send Alert]\n"
        "  actors:\n"
        "    - name: Worker\n"
        "      cells:\n"
        "        - level: blocked\n"
        "          label: Blocked\n"
        "          rule: Must route through gateway\n"
        "          boundary_ref: single-telegram-gateway\n",
        encoding="utf-8",
    )
    assert main(["render", "--repo", str(repo)]) == 0
    payload = json.loads((repo / "docs" / "generated" / "concept.json").read_text(encoding="utf-8"))
    assert payload["zones"][0]["id"] == "core"
    assert payload["pipeline"]["title"] == "Alert Pipeline"
    assert payload["authority_matrix"]["actors"][0]["name"] == "Worker"
    assert main(["check", "--repo", str(repo)]) == 0

    (repo / "docs" / "model" / "concept.yaml").write_text("bogus_key: 123\n", encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 2
    assert "unknown keys" in capsys.readouterr().err


@pytest.mark.req("concept-page/stale-or-missing-concept-page-is-blocked-in-block-mode")
def test_concept_check_blocks_missing_and_stale(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _seed_repo(tmp_path)
    assert main(["check", "--repo", str(repo)]) == 1
    assert "lockstep concept render" in capsys.readouterr().out
    assert main(["render", "--repo", str(repo)]) == 0
    (repo / "docs" / "GOAL.md").write_text("# Goal\n\n## Purpose\n\nChanged purpose.\n", encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 1
    assert "stale-concept-page" in capsys.readouterr().out
    assert main(["render", "--repo", str(repo)]) == 0
    (repo / "docs" / "generated" / "concept.json").unlink()
    assert main(["check", "--repo", str(repo)]) == 1
    assert "missing-concept-page" in capsys.readouterr().out


def test_isolated_node_findings_flags_orphan_and_ignores_parent_containers():
    from aes_addons.semantic_spectrum.concept_page import _isolated_node_findings

    data = {
        "views": [
            {
                "id": "v1",
                "graph": {
                    "nodes": [
                        {"id": "parent_box"},
                        {"id": "child_a", "parent": "parent_box"},
                        {"id": "connected_pkg"},
                        {"id": "inherited_child", "parent": "connected_pkg"},
                        {"id": "target_b"},
                        {"id": "floating_orphan"},
                    ],
                    "edges": [
                        {"source": "child_a", "target": "target_b"},
                        {"source": "connected_pkg", "target": "target_b"},
                    ],
                },
            }
        ]
    }
    findings = _isolated_node_findings(data)
    assert len(findings) == 1
    assert "v1:floating_orphan" in findings[0]


def test_post_tool_refresh_and_project_auto_regenerate_concept(tmp_path: Path) -> None:
    from lockstep.checks_cli import run as checks_run
    from lockstep.refresh_cli import refresh_cli

    repo = _seed_repo(tmp_path)
    assert main(["render", "--repo", str(repo)]) == 0
    (repo / "docs" / "GOAL.md").write_text("# Goal\n\n## Purpose\n\nAuto-refreshed by hooks.\n\n## Non-Goals\n\n- Mobile layouts.\n", encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 1
    assert refresh_cli(["--repo", str(repo)]) == 0
    assert "Auto-refreshed by hooks." in (repo / "docs" / "generated" / "concept.md").read_text(encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 0

    (repo / "docs" / "GOAL.md").write_text("# Goal\n\n## Purpose\n\nAuto-refreshed by ship project.\n\n## Non-Goals\n\n- Mobile layouts.\n", encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 1
    assert checks_run(["project", "--repo", str(repo)]) == 0
    assert "Auto-refreshed by ship project." in (repo / "docs" / "generated" / "concept.md").read_text(encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 0


def test_concept_integrity_blocks_broken_refs_and_stamps_evidence_status(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "tests").mkdir()
    (repo / "tests" / "real_test.py").write_text("assert True\n", encoding="utf-8")
    (repo / "docs" / "model" / "concept.yaml").write_text(
        "schema: lockstep.concept-views.v1\n"
        "zones:\n"
        "  - id: core\n"
        "    title: Core\n"
        "    summary: Main\n"
        "    parts: []\n"
        "    links:\n"
        "      - to: ghost_zone\n"
        "        label: broken link\n"
        "workflow:\n"
        "  lanes:\n"
        "    - id: human\n"
        "      title: Human\n"
        "  modes:\n"
        "    - id: m1\n"
        "      label: Main\n"
        "      steps:\n"
        "        - lane: ghost_lane\n"
        "          title: Step\n"
        "authority_matrix:\n"
        "  actions: [A1, A2]\n"
        "  actors:\n"
        "    - name: Bot\n"
        "      cells:\n"
        "        - level: blocked\n"
        "          label: Blocked\n"
        "          rule: Guarded\n"
        "          test: tests/real_test.py\n"
        "          boundary_ref: single-telegram-gateway\n"
        "        - level: allowed\n"
        "          label: Allowed\n"
        "          rule: Missing test path\n"
        "          test: tests/missing_test.py\n",
        encoding="utf-8",
    )
    assert main(["render", "--repo", str(repo)]) == 0
    payload = json.loads((repo / "docs" / "generated" / "concept.json").read_text(encoding="utf-8"))
    cells = payload["authority_matrix"]["actors"][0]["cells"]
    assert cells[0]["evidence_status"] == "verified_ref"
    assert cells[1]["evidence_status"] == "illustrative"
    assert main(["check", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "zone:core->ghost_zone" in out
    assert "workflow:m1:ghost_lane" in out
    assert "tests/missing_test.py" in out


@pytest.mark.req("concept-page/silent-empty-concept-sections-are-blocked-until-populated-or-justified")
def test_concept_empty_sections_require_justification_and_allow_workflow_plus_pipeline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "docs" / "model" / "glossary.yaml").unlink()
    assert main(["render", "--repo", str(repo)]) == 0
    assert main(["check", "--repo", str(repo)]) == 1
    assert "empty-concept-section" in capsys.readouterr().out

    (repo / "docs" / "model" / "concept.yaml").write_text(
        "schema: lockstep.concept-views.v1\n"
        "not_applicable:\n"
        "  glossary: Single-purpose tool with no domain jargon beyond shared AES terms.\n"
        "workflow:\n"
        "  title: Flow\n"
        "  lanes:\n"
        "    - id: human\n"
        "      title: Human\n"
        "  modes:\n"
        "    - id: main\n"
        "      label: Main\n"
        "      steps:\n"
        "        - lane: human\n"
        "          title: Review\n"
        "pipeline:\n"
        "  title: Concrete Pipeline\n"
        "  stages:\n"
        "    - id: s1\n"
        "      title: Parse\n"
        "      summary: Parses input\n",
        encoding="utf-8",
    )
    assert main(["render", "--repo", str(repo)]) == 0
    assert main(["check", "--repo", str(repo)]) == 0
    payload = json.loads((repo / "docs" / "generated" / "concept.json").read_text(encoding="utf-8"))
    assert payload["workflow"]["title"] == "Flow" and payload["pipeline"]["title"] == "Concrete Pipeline"
    assert "Single-purpose tool" in payload["not_applicable"]["glossary"]
    assert "Glossary not applicable: Single-purpose tool" in (repo / "docs" / "generated" / "concept.md").read_text(encoding="utf-8")

    # Stale not_applicable on a populated section is refused.
    (repo / "docs" / "model" / "concept.yaml").write_text(
        "schema: lockstep.concept-views.v1\n"
        "not_applicable:\n"
        "  glossary: Still no glossary.\n"
        "  decisions: Claimed empty despite DECISIONS.md.\n",
        encoding="utf-8",
    )
    assert main(["render", "--repo", str(repo)]) == 0
    assert main(["check", "--repo", str(repo)]) == 1
    assert "stale-not-applicable" in capsys.readouterr().out

    # Unknown not_applicable section key fails closed.
    (repo / "docs" / "model" / "concept.yaml").write_text(
        "schema: lockstep.concept-views.v1\nnot_applicable:\n  your_calls: Cannot excuse open calls.\n",
        encoding="utf-8",
    )
    assert main(["check", "--repo", str(repo)]) == 2
    assert "unknown not_applicable section" in capsys.readouterr().err


def test_concept_page_reads_undated_decisions_fallback(tmp_path: Path) -> None:
    repo = _seed_repo(tmp_path)
    (repo / "docs" / "decisions" / "DECISIONS.md").write_text(
        "# Decisions\n\n### Adopt SQLite for local queue\n\n- Status: accepted\n",
        encoding="utf-8",
    )
    assert main(["render", "--repo", str(repo)]) == 0
    payload = json.loads((repo / "docs" / "generated" / "concept.json").read_text(encoding="utf-8"))
    assert any("Adopt SQLite for local queue" in d for d in payload["decisions"])

