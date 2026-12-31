"""Tests for `src/aes_addons/semantic_spectrum/spectrum_project.py` (11-rung upward projection & grounded concept checks)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_addons.semantic_spectrum.concept_page import main as concept_main
from aes_addons.semantic_spectrum.semantic_spectrum import load_config as load_spectrum_config
from aes_addons.semantic_spectrum.semantic_spectrum import main as spectrum_main
from aes_addons.semantic_spectrum.spectrum_project import extract_spectrum, render_spectrum_markdown
from lockstep.checks_domain.pytest_plugin import record_example_result, spec_examples


def _w(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _seed_full_spectrum_repo(root: Path) -> Path:
    _w(
        root,
        "lockstep.yaml",
        "schema: lockstep.side.v1\n"
        "seams: arch\n"
        "checks:\n"
        "  docs: block\n"
        "addons:\n"
        "  semantic-spectrum:\n"
        "    mode: block\n"
        "    glossary: docs/model/glossary.yaml\n"
        "    rungs:\n"
        "      glossary: on\n"
        "      kinds: on\n"
        "      domain_model:\n"
        "        enabled: true\n"
        "        sources: [src/app/contracts.py, src/app/schema.py]\n"
        "      schema:\n"
        "        enabled: true\n"
        "        sources: [config/settings.toml, src/app/schema.py]\n"
        "      rules: on\n"
        "      instances: on\n"
        "      architecture: on\n"
        "      behavior_models: on\n"
        "      interface_contracts: on\n"
        "      executable_specs: on\n"
        "      simulation:\n"
        "        enabled: true\n"
        "        sources: [evals/replay.proto]\n"
        "  concept-page:\n"
        "    mode: block\n"
        "  boundaries:\n"
        "    mode: block\n"
        "    rules:\n"
        "      - id: mail-gateway-only\n"
        "        description: Only mailer.py may talk to SMTP\n"
        "        pattern: smtplib\n"
        "        allowed: [src/app/mailer.py]\n",
    )
    _w(root, "pyproject.toml", '[project]\nname = "app"\n[project.scripts]\napp-cli = "app.cli:main"\n')
    _w(root, "config/settings.toml", '[foia]\nweekly_cap = 5\nsecret_api_token = "SUPER_SECRET_DO_NOT_PROJECT"\n')
    _w(root, "src/app/contracts.py", "from dataclasses import dataclass\nfrom enum import Enum\n\nclass Kind(Enum):\n    A = 'a'\n\n@dataclass\nclass Record:\n    record_id: str\n")
    _w(root, "src/app/schema.py", 'DDL = "CREATE TABLE records (id TEXT); CREATE TRIGGER ro BEFORE DELETE ON records BEGIN SELECT 1; END;"\n')
    _w(root, "src/app/mailer.py", "# Implements: outbox/send-mail\ndef send_mail() -> None:\n    pass\n")
    _w(root, "tests/test_mailer.py", "def test_send() -> None:\n    assert True\n")
    _w(root, "evals/replay.proto", "syntax = 'proto3';\nmessage ReplayEvent { string id = 1; }\n")
    _w(root, "Dockerfile", "FROM python:3.12-slim\nUSER nonroot\n")
    _w(root, "docs/GOAL.md", "# Goal\n\n## Purpose\n\nAutomate records safely.\n\n## Non-Goals\n\n- Unapproved external sends.\n")
    _w(root, "docs/decisions/DECISIONS.md", "# Decisions\n\n## 2026-12-30 — Keep mailer isolated\n\nAccepted.\n")
    _w(root, "docs/planning/open-questions.json", '{"questions": []}\n')
    _w(
        root,
        "docs/model/glossary.yaml",
        "schema: lockstep.glossary.v1\n"
        "terms:\n"
        "  record:\n"
        "    kind: artifact\n"
        "    definition: Immutable source record.\n"
        "    source: 'Owner, 2026-12-30: approved'\n",
    )
    _w(
        root,
        "docs/architecture/model.c4",
        "specification {\n  element system\n  element container\n}\n"
        "model {\n"
        "  ext_smtp = system 'External Mail' {\n    description 'External SMTP host'\n  }\n"
        "  core = container 'Core Engine' {\n    description 'Stores immutable records'\n  }\n"
        "  mailer = container 'Mail Gateway' {\n    description 'Sends approved messages'\n  }\n"
        "  core -> mailer 'hands off approved mail'\n"
        "  mailer -> ext_smtp 'delivers via SMTP'\n"
        "}\n",
    )
    _w(
        root,
        "openspec/specs/outbox/spec.md",
        "# outbox\n\n## Purpose\n\nSends gated outbound messages.\n\n## Requirements\n\n"
        "### Requirement: Send mail\n\nOnly approved or routine FOIA mail leaves.\n\n"
        "#### Scenario: Mail gate example\n\n"
        "- **GIVEN** an outbox item\n- **WHEN** evaluated\n- **THEN** it routes cleanly\n\n"
        "| Case | Input | Expected |\n| --- | --- | --- |\n| routine-foia | kind=foia | auto |\n",
    )
    _w(
        root,
        "docs/model/concept.yaml",
        "schema: lockstep.concept-views.v1\n"
        "zones:\n"
        "  - id: engine\n"
        "    title: Core & Outbox\n"
        "    summary: Owns records and outbound mail.\n"
        "    tone: blue\n"
        "    nodes: [core, mailer]\n"
        "    links: []\n"
        "workflow:\n"
        "  title: Mail Flow\n"
        "  lanes:\n"
        "    - id: app\n"
        "      title: App\n"
        "  modes:\n"
        "    - id: main\n"
        "      label: Main\n"
        "      steps:\n"
        "        - lane: app\n"
        "          title: Send mail\n"
        "          spec_ref: outbox/send-mail\n"
        "          node: mailer\n"
        "authority_matrix:\n"
        "  actions: [Send SMTP, Approve Human Mail, Isolate Container]\n"
        "  actors:\n"
        "    - name: Core Engine\n"
        "      cells:\n"
        "        - level: blocked\n"
        "          label: Blocked\n"
        "          rule: Cannot talk to SMTP directly\n"
        "          boundary_ref: mail-gateway-only\n"
        "          test: config/settings.toml#foia.weekly_cap\n"
        "        - level: needs_brian\n"
        "          label: Needs Owner\n"
        "          rule: Human approval required for non-FOIA mail\n"
        "          spec_ref: outbox/send-mail\n"
        "        - level: blocked\n"
        "          label: Non-Root Only\n"
        "          rule: Runs under nonroot user in container\n"
        "          test: Dockerfile\n",
    )
    return root


@pytest.mark.req("spectrum-project/active-rungs-extract-real-artifacts-and-fail-closed-when-empty-or-missing-sources")
def test_extract_and_verify_all_eleven_rungs_and_examples(tmp_path: Path) -> None:
    sid = "spectrum-project/active-rungs-extract-real-artifacts-and-fail-closed-when-empty-or-missing-sources"
    examples = spec_examples(sid)
    assert examples

    for index, ex in enumerate(examples):
        repo = _seed_full_spectrum_repo(tmp_path / str(index))
        if ex.input == "architecture=on with empty model {}":
            _w(repo, "docs/architecture/model.c4", "model {}\n")
        elif ex.input == "simulation sources=[evals/missing.py]":
            config = (repo / "lockstep.yaml").read_text(encoding="utf-8")
            _w(repo, "lockstep.yaml", config.replace("[evals/replay.proto]", "[evals/missing.py]"))
        elif ex.input == "instances=on with 0 examples and 0 fixtures":
            _w(
                repo,
                "openspec/specs/outbox/spec.md",
                "# outbox\n\n## Requirements\n\n### Requirement: Send mail\n\n#### Scenario: Plain\n",
            )
        elif ex.input != "all active rungs backed by real artifacts":
            pytest.fail(f"Unknown example input: {ex.input}")
        cfg = load_spectrum_config(repo)
        payload, findings = extract_spectrum(repo, cfg.mode, cfg.glossary_path, cfg.rungs)
        actual = ", ".join(f"{rule}:{target}" for rule, target, _ in findings) or "findings=0"
        record_example_result(sid, ex.case, actual, expected=ex.expected)
        assert actual == ex.expected, findings
        if ex.input == "all active rungs backed by real artifacts":
            assert findings == []
            assert payload["active_count"] == 11 and payload["skipped_count"] == 0
            # Secret values in config/*.toml MUST NEVER appear in projected spectrum JSON or Markdown.
            dumped = json.dumps(payload) + "\n".join(render_spectrum_markdown(payload))
            assert "foia.weekly_cap" in dumped
            assert "SUPER_SECRET_DO_NOT_PROJECT" not in dumped
            assert spectrum_main(["check", "--repo", str(repo)]) == 0
            assert concept_main(["render", "--repo", str(repo)]) == 0
            assert concept_main(["check", "--repo", str(repo)]) == 0
            md = (repo / "docs/generated/concept.md").read_text(encoding="utf-8")
            cj = json.loads((repo / "docs/generated/concept.json").read_text(encoding="utf-8"))
            assert "## 6. Semantic Spectrum (Source-Projected)" in md
            assert cj["spectrum"]["active_count"] == 11

    # Empty openspec/specs/ directory also fails executable_specs.
    empty_spec_repo = _seed_full_spectrum_repo(tmp_path / "empty-specs")
    (empty_spec_repo / "openspec/specs/outbox/spec.md").unlink()
    assert spectrum_main(["check", "--repo", str(empty_spec_repo)]) == 1


@pytest.mark.req("spectrum-project/grounded-authority-and-c4-linked-zones-pass-while-illustrative-cells-unenforced-block-claims-and-uncovered-c4-nodes-fail")
def test_grounded_authority_and_c4_linked_zones(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _seed_full_spectrum_repo(tmp_path / "ok")
    assert concept_main(["render", "--repo", str(repo)]) == 0
    cj = json.loads((repo / "docs/generated/concept.json").read_text(encoding="utf-8"))
    # Zones auto-projected from model.c4 via `nodes: [core, mailer]`; external `ext_smtp` (system) excluded by default.
    part_names = [p["name"] for p in cj["zones"][0]["parts"]]
    assert part_names == ["Core Engine", "Mail Gateway"]
    cells = cj["authority_matrix"]["actors"][0]["cells"]
    assert cells[0]["evidence_status"] == "verified_ref"
    assert cells[1]["evidence_status"] == "policy_ref"
    assert cells[2]["evidence_status"] == "verified_ref"
    assert concept_main(["check", "--repo", str(repo)]) == 0

    # Negative controls: illustrative cell, blocked cell citing policy doc only, broken spec_ref, broken TOML anchor, unknown node, uncovered owned C4 node.
    bad = _seed_full_spectrum_repo(tmp_path / "bad")
    _w(
        bad,
        "docs/model/concept.yaml",
        "schema: lockstep.concept-views.v1\n"
        "zones:\n"
        "  - id: engine\n"
        "    title: Core Only\n"
        "    summary: Misses mailer and cites missing node.\n"
        "    nodes: [core, ghost_node]\n"
        "    links: []\n"
        "workflow:\n"
        "  lanes:\n"
        "    - id: app\n"
        "      title: App\n"
        "  modes:\n"
        "    - id: m1\n"
        "      label: Main\n"
        "      steps:\n"
        "        - lane: app\n"
        "          title: Bad refs\n"
        "          spec_ref: outbox/missing-req\n"
        "          node: ghost_node\n"
        "authority_matrix:\n"
        "  actions: [A1, A2, A3]\n"
        "  actors:\n"
        "    - name: Agent\n"
        "      cells:\n"
        "        - level: allowed\n"
        "          label: Allowed\n"
        "          rule: Pure prose with no backing\n"
        "        - level: blocked\n"
        "          label: Blocked\n"
        "          rule: Policy doc only cannot prove blocked\n"
        "          test: docs/GOAL.md\n"
        "        - level: conditional\n"
        "          label: Config\n"
        "          rule: Bad TOML anchor\n"
        "          test: config/settings.toml#foia.missing_key\n",
    )
    assert concept_main(["render", "--repo", str(bad)]) == 0
    assert concept_main(["check", "--repo", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "ungrounded-authority-cell" in out
    assert "unenforced-block-claim" in out
    assert "uncovered-c4-node" in out and "zone:mailer" in out
    assert "broken-concept-ref" in out and "ghost_node" in out and "outbox/missing-req" in out and "missing_key" in out

    # Explicit opt-out in lockstep.yaml disables grounding and C4 coverage checks cleanly (still keeping real broken refs blocked).
    _w(
        bad,
        "docs/model/concept.yaml",
        "schema: lockstep.concept-views.v1\n"
        "not_applicable:\n"
        "  boundaries: Opt-out fixture with no external boundaries.\n"
        "zones:\n"
        "  - id: engine\n"
        "    title: Core Only\n"
        "    summary: Misses mailer.\n"
        "    nodes: [core]\n"
        "    links: []\n"
        "authority_matrix:\n"
        "  actions: [A1, A2]\n"
        "  actors:\n"
        "    - name: Agent\n"
        "      cells:\n"
        "        - level: allowed\n"
        "          label: Allowed\n"
        "          rule: Draft prose\n"
        "        - level: blocked\n"
        "          label: Blocked\n"
        "          rule: Policy only\n"
        "          test: docs/GOAL.md\n",
    )
    _w(
        bad,
        "lockstep.yaml",
        "schema: lockstep.side.v1\n"
        "addons:\n"
        "  concept-page:\n"
        "    mode: block\n"
        "    require_grounded_authority: false\n"
        "    require_c4_zone_coverage: false\n",
    )
    assert concept_main(["render", "--repo", str(bad)]) == 0
    assert concept_main(["check", "--repo", str(bad)]) == 0


def test_spectrum_project_drops_permissive_fallback_and_ignores_sql_in_docstrings(tmp_path: Path) -> None:
    from aes_addons.semantic_spectrum.spectrum_project import extract_spectrum

    _w(tmp_path, "docs/architecture/model.c4", "// empty model with no elements\n")
    _w(
        tmp_path,
        "src/db.py",
        '"""Example docstring: CREATE TABLE fake_doc_table (id int)."""\n'
        'SCHEMA = "CREATE TABLE IF NOT EXISTS real_events (id int)"\n',
    )
    _w(
        tmp_path,
        "lockstep.yaml",
        "schema: lockstep.side.v1\naddons:\n  semantic-spectrum:\n    mode: block\n    rungs:\n"
        "      kinds:\n        mode: on\n        sources: [docs/architecture/model.c4]\n"
        "      domain_model:\n        mode: on\n        sources: [src/db.py]\n",
    )
    spec, findings = extract_spectrum(
        tmp_path,
        "block",
        "docs/model/glossary.yaml",
        {
            "kinds": (True, "", ("docs/architecture/model.c4",)),
            "domain_model": (True, "", ("src/db.py",)),
        },
    )
    by_rung = {r["id"]: r for r in spec["rungs"]}
    assert by_rung["kinds"]["items"] == []
    assert any(rule == "rung-empty-artifact" and tgt == "kinds" for rule, tgt, _ in findings)
    assert [i["name"] for i in by_rung["domain_model"]["items"]] == ["real_events"]


def test_unified_c4_parser_preserves_urls_strips_block_comments_and_parses_inline_blocks() -> None:
    from aes_addons.semantic_spectrum.plan_review import _parse_c4
    from aes_addons.semantic_spectrum.spectrum_project import parse_c4

    c4 = (
        "specification { element container element system }\n"
        "/* fake = container 'Ignored Block Comment' */\n"
        "model {\n"
        "  web = container 'Inbox UI' { description 'Serves https://hive.example.com/inbox cleanly' } // trailing comment\n"
        "  api = container 'API' {\n"
        "    description \"Calls https://api.example.com/v1\"\n"
        "  }\n"
        "  web -> api 'POST https://api.example.com/v1/approve'\n"
        "}\n"
        "views {\n"
        "  view main { title 'Overview https://docs.example.com' include web, api autoLayout TopBottom }\n"
        "}\n"
    )
    nodes, edges, kinds, views = parse_c4(c4)
    assert kinds == ["container", "system"]
    assert "fake" not in nodes
    assert nodes["web"]["explain"] == "Serves https://hive.example.com/inbox cleanly"
    assert nodes["api"]["explain"] == "Calls https://api.example.com/v1"
    assert edges == [("web", "api", "POST https://api.example.com/v1/approve")]
    assert views == [{"id": "main", "title": "Overview https://docs.example.com", "includes": ["web", "api"], "direction": "DOWN"}]
    pr_nodes, pr_edges = _parse_c4(c4)
    assert pr_nodes == {"web": "Inbox UI", "api": "API"} and pr_edges == {("web", "api", "POST https://api.example.com/v1/approve")}
