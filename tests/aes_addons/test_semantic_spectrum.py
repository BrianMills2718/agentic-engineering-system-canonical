"""Tests for `src/aes_addons/semantic_spectrum/semantic_spectrum.py` (`lockstep spectrum`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_addons.semantic_spectrum.semantic_spectrum import main as spectrum_main


def _make_repo(tmp_path: Path, name: str, side_yaml: str, glossary_yaml: str | None = None, *, with_arch: bool = True, with_specs: bool = True) -> Path:
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    (root / "lockstep.yaml").write_text(side_yaml, encoding="utf-8")
    if glossary_yaml is not None:
        (root / "docs" / "model").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "model" / "glossary.yaml").write_text(glossary_yaml, encoding="utf-8")
    if with_arch:
        (root / "docs" / "architecture").mkdir(parents=True, exist_ok=True)
        (root / "docs" / "architecture" / "model.c4").write_text("specification { element container }\nmodel {\n  app = container 'App'\n}\n", encoding="utf-8")
    if with_specs:
        spec_dir = root / "openspec" / "specs" / "core"
        spec_dir.mkdir(parents=True, exist_ok=True)
        (spec_dir / "spec.md").write_text("# core\n\n## Requirements\n\n### Requirement: Core works\n\n#### Scenario: Works\n", encoding="utf-8")
    return root


_VALID_SIDE = """\
schema: lockstep.side.v1
addons:
  semantic-spectrum:
    mode: block
    glossary: docs/model/glossary.yaml
    rungs:
      glossary: on
      architecture: on
      executable_specs: on
      simulation: "off: Software tool without external simulation"
"""

_VALID_GLOSSARY = """\
# Project glossary
schema: lockstep.glossary.v1
terms:
  widget:
    kind: artifact
    definition: A single UI widget component.
    aliases: [ui-widget]
    links: [spec, contract]
    source: "Brian, 2026-12-28: approved widget term"
  gadget:
    kind: mechanism
    definition: Helper pairing with a widget.
    aliases: [widget-helper]
    links: [widget]
    source: "Brian, 2026-12-28: approved gadget term"
ambiguous_words:
  component:
    terms: [widget, gadget]
    note: Name widget or gadget explicitly.
"""


@pytest.mark.req("semantic-spectrum/valid-shared-plus-project-glossary-and-declared-spectrum-rungs-pass-and-list-combined-terms")
def test_valid_shared_plus_project_glossary_passes_and_lists_terms(tmp_path, capsys):
    root = _make_repo(tmp_path, "ok", _VALID_SIDE, _VALID_GLOSSARY)
    assert spectrum_main(["check", "--repo", str(root)]) == 0
    out = capsys.readouterr().out
    assert "RESULT spectrum findings=0" in out

    assert spectrum_main(["terms", "--repo", str(root), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    names = {t["term"]: t["layer"] for t in data["terms"]}
    assert names["spec"] == "shared" and names["semantic spectrum"] == "shared"
    assert names["widget"] == "project" and names["gadget"] == "project"

    # Off mode skips cleanly.
    off_root = _make_repo(tmp_path, "off", "schema: lockstep.side.v1\n")
    assert spectrum_main(["check", "--repo", str(off_root)]) == 0
    assert "spectrum: skipped (off)" in capsys.readouterr().out


@pytest.mark.req("semantic-spectrum/negative-controls-refuse-glossary-violations-shared-term-redefinition-unreasoned-skipped-rungs-and-bad-config")
def test_negative_controls_refuse_every_spectrum_and_glossary_violation(tmp_path, capsys):
    bad_glossary = """\
schema: lockstep.glossary.v1
terms:
  spec:
    kind: artifact
    definition: Trying to redefine shared AES term.
    source: "Brian, 2026-12-28"
  Project Brains:
    kind: bogus_kind
    definition: ""
    aliases: [dup-alias]
    links: [nonexistent-term]
    source: ""
  project-brains:
    kind: concept
    definition: Near-duplicate colliding with Project Brains.
    aliases: [dup-alias]
    source: "Brian, 2026-12-28"
ambiguous_words:
  bad_one:
    terms: [project-brains]
  bad_unknown:
    terms: [project-brains, ghost-term]
"""
    bad_side = """\
schema: lockstep.side.v1
addons:
  semantic-spectrum:
    mode: block
    glossary: docs/model/glossary.yaml
    rungs:
      glossary: on
      architecture: on
      simulation: off
"""
    root = _make_repo(tmp_path, "bad", bad_side, bad_glossary, with_arch=False)
    assert spectrum_main(["check", "--repo", str(root), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    rules = {f["rule"] for f in payload["findings"]}
    assert {
        "redefines-shared", "missing-definition", "invalid-kind", "missing-source",
        "near-duplicate", "alias-collision", "broken-link",
        "ambiguous-underdefined", "ambiguous-unknown-term",
        "rung-no-reason", "rung-empty-artifact",
    }.issubset(rules)

    # Warn mode reports findings but exits 0.
    (root / "lockstep.yaml").write_text(bad_side.replace("mode: block", "mode: warn"), encoding="utf-8")
    assert spectrum_main(["check", "--repo", str(root)]) == 0
    assert "warning: semantic-spectrum" in capsys.readouterr().out

    # Underscore typo config exits 2.
    typo_root = _make_repo(tmp_path, "typo", "schema: lockstep.side.v1\naddons:\n  semantic_spectrum:\n    mode: block\n")
    assert spectrum_main(["check", "--repo", str(typo_root)]) == 2
    assert "semantic-spectrum" in capsys.readouterr().err

    # Cross-layer alias-vs-canonical collisions (project alias hijacking shared `spec` or project term colliding with shared alias `capability`).
    alias_hijack = """\
schema: lockstep.glossary.v1
terms:
  custom_doc:
    kind: artifact
    definition: Custom document.
    aliases: [spec]
    source: "Brian, 2026-12-28"
  capability:
    kind: concept
    definition: Collides with shared alias of behavior.
    source: "Brian, 2026-12-28"
"""
    hijack_root = _make_repo(tmp_path, "hijack", _VALID_SIDE, alias_hijack)
    assert spectrum_main(["check", "--repo", str(hijack_root), "--json"]) == 1
    h_rules = {f["rule"] for f in json.loads(capsys.readouterr().out)["findings"]}
    assert {"alias-collision", "redefines-shared"}.issubset(h_rules)
