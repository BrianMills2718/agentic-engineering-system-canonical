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
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "planning").mkdir(parents=True)
    (tmp_path / "openspec" / "specs" / "sample").mkdir(parents=True)
    (tmp_path / "docs" / "GOAL.md").write_text(
        "# Goal\n\n## Purpose\n\nDeliver reliable notifications.\n\n## Non-Goals\n\n- Mobile layouts.\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "architecture" / "model.c4").write_text(
        "model {\n"
        "  gateway = package 'Gateway' {}\n"
        "  worker = package 'Worker' {}\n"
        "  worker -> gateway 'queues alerts'\n"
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
        json.dumps({"questions": [{"id": "Q1", "owner": "brian", "status": "open", "short": "Approve layout"}]}),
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
    assert "`sample`" in out and "single-telegram-gateway" in out
    assert "2026-12-30 — Keep one gateway" in out
    assert "`Q1`" in out
    assert main(["check", "--repo", str(repo)]) == 0


@pytest.mark.req("concept-page/stale-or-missing-concept-page-is-blocked-in-block-mode")
def test_concept_check_blocks_missing_and_stale(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _seed_repo(tmp_path)
    assert main(["check", "--repo", str(repo)]) == 1
    assert "lockstep concept render" in capsys.readouterr().out
    assert main(["render", "--repo", str(repo)]) == 0
    (repo / "docs" / "GOAL.md").write_text("# Goal\n\n## Purpose\n\nChanged purpose.\n", encoding="utf-8")
    assert main(["check", "--repo", str(repo)]) == 1
    assert "stale-concept-page" in capsys.readouterr().out
