"""Tests for uniform check modes (`prior-art`, `layout`, `seams`), Python-native seams, `__all__` symbol gate, and `lockstep layout sync`."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from lockstep.check import cli as lockstep_cli
from lockstep.check import main as whole_tree_main
from lockstep.checks.cli import run as check_run
from lockstep.checks.parts import parts as report_parts
from lockstep.checks.seams import check as check_seams
from lockstep.checks.seams import scaffold_cli
from lockstep.scaffold import layout as layout_cmd
from lockstep.symbol_gate import added_symbol_problems
from lockstep.unplanned_symbols import symbol_problems


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_git(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "T")


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_change_without_prior_art(repo: Path) -> None:
    _write(repo / "openspec/changes/add-x/.openspec.yaml", "schema: spec-driven\ncreated: 2026-12-04\n")
    _write(repo / "openspec/changes/add-x/proposal.md", "# Add X\n\nPlan size: small\n")
    _write(
        repo / "openspec/changes/add-x/specs/demo/spec.md",
        "## ADDED Requirements\n\n### Requirement: Demo\nMust work.\n",
    )


def _make_layout_repo_with_unplanned(repo: Path, checks_yaml: str = "") -> None:
    _init_git(repo)
    _write(
        repo / "lockstep.yaml",
        f"schema: lockstep.side.v1\n{checks_yaml}governed: [src/]\nlayout:\n"
        "  - path: src/a.py\n    purpose: planned module\n    implements: []\n    tests: []\n",
    )
    _write(repo / "src/a.py", '"""Planned."""\n')
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    _write(repo / "src/unplanned.py", '"""Unplanned."""\n')


@pytest.mark.req("lockstep-checks/prior-art-check-honors-warn-and-off-in-lockstep-yaml")
def test_prior_art_check_honors_warn_and_off_in_lockstep_yaml(tmp_path, monkeypatch, capsys):
    _make_change_without_prior_art(tmp_path)
    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  prior-art: block\n")
    monkeypatch.setattr(sys, "argv", ["lockstep", "check", "prior-art", "--repo", str(tmp_path)])
    assert lockstep_cli() == 1
    assert "no prior-art record" in capsys.readouterr().out

    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  prior-art: warn\n")
    monkeypatch.setattr(sys, "argv", ["lockstep", "check", "prior-art", "--repo", str(tmp_path)])
    assert lockstep_cli() == 0
    out = capsys.readouterr().out
    assert "warning: prior-art failed (mode warn in lockstep.yaml); not blocking" in out

    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  prior-art: off\n")
    monkeypatch.setattr(sys, "argv", ["lockstep", "check", "prior-art", "--repo", str(tmp_path)])
    assert lockstep_cli() == 0
    assert "prior-art: skipped (off)" in capsys.readouterr().out


@pytest.mark.req("lockstep-checks/layout-check-defaults-to-off-and-honors-block-warn-and-off")
def test_layout_check_defaults_and_modes(tmp_path, capsys):
    plain = tmp_path / "plain"
    _init_git(plain)
    _write(plain / "lockstep.yaml", "schema: lockstep.side.v1\n")
    assert check_run(["layout", "--repo", str(plain)]) == 0
    assert "layout: skipped (off)" in capsys.readouterr().out
    assert {p.part: p.mode for p in report_parts(plain)}["layout"] == "off"

    repo = tmp_path / "repo"
    _make_layout_repo_with_unplanned(repo)
    assert {p.part: p.mode for p in report_parts(repo)}["layout"] == "block"
    assert check_run(["layout", "--repo", str(repo)]) == 1
    assert "RESULT layout decision=block" in capsys.readouterr().out

    _write(
        repo / "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  layout: off\ngoverned: [src/]\nlayout:\n"
        "  - path: src/a.py\n    purpose: planned module\n    implements: []\n    tests: []\n",
    )
    assert check_run(["layout", "--repo", str(repo)]) == 0
    assert "layout: skipped (off)" in capsys.readouterr().out

    _write(
        repo / "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  layout: warn\ngoverned: [src/]\nlayout:\n"
        "  - path: src/a.py\n    purpose: planned module\n    implements: []\n    tests: []\n",
    )
    assert check_run(["layout", "--repo", str(repo)]) == 0
    assert "warning: layout failed (mode warn in lockstep.yaml); not blocking" in capsys.readouterr().out


@pytest.mark.req("lockstep-checks/whole-tree-check-honors-explicit-checks-layout-mode")
def test_whole_tree_check_honors_explicit_checks_layout_mode(tmp_path, capsys):
    repo = tmp_path / "repo"
    _make_layout_repo_with_unplanned(repo, checks_yaml="checks:\n  layout: off\n")
    assert whole_tree_main(["--repo", str(repo)]) == 0
    assert "OUTCOME decision=allow skipped=off" in capsys.readouterr().out

    repo2 = tmp_path / "repo2"
    _make_layout_repo_with_unplanned(repo2, checks_yaml="checks:\n  layout: warn\n")
    assert whole_tree_main(["--repo", str(repo2)]) == 0
    out = capsys.readouterr().out
    assert "OUTCOME decision=warn" in out
    assert "warning: layout failed (mode warn in lockstep.yaml); not blocking" in out

    bad = tmp_path / "bad_yaml"
    _write(bad / "lockstep.yaml", "checks: [\n")
    assert check_run(["seams", "--repo", str(bad)]) == 2
    assert "not valid YAML" in capsys.readouterr().err
    assert whole_tree_main(["--repo", str(bad)]) == 2
    assert "OUTCOME error ConfigError:" in capsys.readouterr().out


def _make_seam_repo(repo: Path, *, checks_mode: str = "block", seams_yaml: str = "seams:\n  - pkg.billing\n") -> None:
    _write(repo / "lockstep.yaml", f"schema: lockstep.side.v1\nchecks:\n  seams: {checks_mode}\n{seams_yaml}")
    _write(repo / "src/pkg/__init__.py", "")
    _write(
        repo / "src/pkg/billing/__init__.py",
        "from .calc import Invoice, charge, refund\n\n__all__ = ['charge']\n__all__ += ['refund', 'Invoice']\n",
    )
    _write(repo / "src/pkg/billing/_helpers.py", "def add_tax(amount: int) -> int:\n    return amount + 1\n")
    _write(
        repo / "src/pkg/billing/calc.py",
        "from dataclasses import dataclass\nfrom ._helpers import add_tax\n\n"
        "@dataclass(frozen=True)\nclass Invoice:\n    cents: int\n    def total(self, fee: int) -> int:\n        return self.cents + fee\n\n"
        "def charge(amount: int) -> int:\n    return add_tax(amount)\n\n"
        "def refund(amount: int) -> int:\n    return -amount\n",
    )
    _write(repo / "src/pkg/app.py", "from pkg.billing import Invoice, charge, refund\n\ndef run() -> int:\n    return Invoice(charge(10)).total(refund(1))\n")


@pytest.mark.req("lockstep-checks/valid-typed-package-seam-allows-internal-sibling-imports-and-public-external-imports")
def test_valid_typed_package_seam_passes(tmp_path, capsys):
    _make_seam_repo(tmp_path)
    assert check_run(["seams", "--repo", str(tmp_path)]) == 0
    assert "RESULT seams seams=1 findings=0 exit=0" in capsys.readouterr().out


@pytest.mark.req("lockstep-checks/missing-seam-or-missing-all-or-untyped-export-fails-the-seams-check")
def test_missing_seam_missing_all_and_untyped_export_fail(tmp_path, capsys):
    _write(
        tmp_path / "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  seams: block\nseams:\n"
        "  - pkg.missing\n  - pkg.noall\n  - pkg.untyped\n  - pkg.relay\n",
    )
    _write(tmp_path / "src/pkg/__init__.py", "")
    _write(tmp_path / "src/pkg/noall.py", "def f(x: int) -> int:\n    return x\n")
    _write(
        tmp_path / "src/pkg/untyped.py",
        "from dataclasses import dataclass\n\n"
        "__all__ = ['bad', 'ghost', 'BadShape']\n\n"
        "def bad(x):\n    return x\n\n"
        "@dataclass\nclass BadShape:\n    untyped_col = 1\n    def total(self, x):\n        return x\n",
    )
    _write(tmp_path / "src/pkg/relay/__init__.py", "from .mid import relayed\n\n__all__ = ['relayed']\n")
    _write(tmp_path / "src/pkg/relay/mid.py", "from .deep import relayed\n")
    _write(tmp_path / "src/pkg/relay/deep.py", "def relayed(x):\n    return x\n")
    assert check_run(["seams", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "missing-seam" in out and "pkg.missing" in out
    assert "missing-all" in out and "pkg.noall" in out
    assert "untyped-export" in out and "pkg.untyped.bad" in out
    assert "untyped-export" in out and "pkg.relay.relayed" in out
    assert "untyped-method" in out and "pkg.untyped.BadShape.total" in out
    assert "untyped-field" in out and "pkg.untyped.BadShape.untyped_col" in out
    assert "missing-export" in out and "pkg.untyped.ghost" in out


@pytest.mark.req("lockstep-checks/external-import-of-internal-submodule-or-non-all-name-fails-the-seams-check")
def test_external_internal_and_private_and_star_imports_fail(tmp_path, capsys):
    _make_seam_repo(tmp_path)
    _write(
        tmp_path / "src/pkg/billing/__init__.py",
        "from .calc import charge\n\n_secret = 1\n\n__all__ = ['charge']\n",
    )
    _write(
        tmp_path / "src/pkg/app.py",
        "import pkg.billing as b\n"
        "from pkg.billing._helpers import add_tax\n"
        "from pkg.billing import _secret\n"
        "from pkg.billing import *\n"
        "val = b._secret\n",
    )
    _write(tmp_path / "src/pkg/broken.py", "def (:\n")
    assert check_run(["seams", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "internal-import" in out and "pkg.billing._helpers" in out
    assert "private-seam-import" in out and "pkg.billing._secret" in out
    assert "private-seam-attr" in out and "pkg.billing._secret" in out
    assert "star-import" in out and "pkg.billing" in out
    assert "syntax-error" in out and "pkg.broken" in out


@pytest.mark.req("lockstep-checks/seams-from-arch-reads-mapped-components-from-importlinter")
def test_seams_from_arch_reads_mapped_components_from_importlinter(tmp_path, capsys):
    _make_seam_repo(tmp_path, seams_yaml="seams: arch\n")
    _write(
        tmp_path / ".importlinter",
        "[importlinter]\nroot_packages =\n    pkg\n\n"
        "[importlinter:contract:pkg.billing]\nname = billing\ntype = forbidden\n"
        "source_modules = pkg.billing\nforbidden_modules =\n    pkg.app\n",
    )
    assert check_run(["seams", "--repo", str(tmp_path)]) == 0
    assert "RESULT seams seams=1 findings=0 exit=0" in capsys.readouterr().out


@pytest.mark.req("lockstep-checks/seams-check-obeys-block-warn-and-off-modes")
def test_seams_check_obeys_block_warn_and_off_modes(tmp_path, capsys):
    _make_seam_repo(tmp_path, checks_mode="off")
    _write(tmp_path / "src/pkg/app.py", "from pkg.billing._helpers import add_tax\n")
    assert check_run(["seams", "--repo", str(tmp_path)]) == 0
    assert "seams: skipped (off)" in capsys.readouterr().out

    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  seams: warn\nseams:\n  - pkg.billing\n")
    assert check_run(["seams", "--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "internal-import" in out
    assert "warning: seams failed (mode warn in lockstep.yaml); not blocking" in out

    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  seams: block\nseams:\n  - pkg.billing\n")
    assert check_run(["seams", "--repo", str(tmp_path)]) == 1


@pytest.mark.req("lockstep-checks/seams-scaffold-creates-missing-seam-stubs-without-overwriting-existing-files")
def test_seams_scaffold_creates_missing_stubs_without_overwriting(tmp_path, capsys):
    _write(tmp_path / "lockstep.yaml", "schema: lockstep.side.v1\nseams:\n  - pkg.existing\n  - pkg.fresh\n")
    existing = _write(tmp_path / "src/pkg/existing/__init__.py", "# keep me\n__all__ = []\n")
    assert scaffold_cli(["--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "created       src/pkg/fresh/__init__.py" in out and "RESULT seams-scaffold created=1 exit=0" in out
    assert existing.read_text(encoding="utf-8") == "# keep me\n__all__ = []\n"
    fresh = (tmp_path / "src/pkg/fresh/__init__.py").read_text(encoding="utf-8")
    assert "__all__: list[str] = []" in fresh


@pytest.mark.req("lockstep-checks/layout-sync-updates-exports-in-lockstep-yaml-from-typed-python-signatures")
def test_layout_sync_updates_exports_preserving_comments(tmp_path, capsys):
    long_purpose = "A long description line well beyond eighty characters so ruamel wide width keeps it unwrapped without trailing spaces"
    _write(
        tmp_path / "lockstep.yaml",
        f"# Keep this comment\nschema: lockstep.side.v1\nlayout:\n"
        f"  - path: src/mod.py\n    purpose: {long_purpose}\n    implements: []\n    exports:\n"
        f"      - 'old(x: int) -> int'\n",
    )
    _write(tmp_path / "src/mod.py", "def greet(name: str, loud: bool = False) -> str:\n    return name\n\nclass Box:\n    pass\n")
    assert layout_cmd(["sync", "--write", "--file", "./src/mod.py", "--repo", str(tmp_path)]) == 0
    assert "RESULT layout-sync changed=1 exit=0" in capsys.readouterr().out
    raw = (tmp_path / "lockstep.yaml").read_text(encoding="utf-8")
    assert "# Keep this comment" in raw
    assert long_purpose in raw
    assert not any(line.endswith(" ") for line in raw.splitlines())
    parsed = yaml.safe_load(raw)
    assert parsed["layout"][0]["exports"] == ["greet(name: str, loud: bool=False) -> str", "Box"]

    # Untyped functions are refused instead of mirrored.
    _write(tmp_path / "src/mod.py", "def untyped(x):\n    return x\n")
    assert layout_cmd(["sync", "--write", "--repo", str(tmp_path)]) == 1
    assert "untyped-export" in capsys.readouterr().out

    # Syntax errors exit 2 cleanly.
    _write(tmp_path / "src/mod.py", "def (:\n")
    assert layout_cmd(["sync", "--repo", str(tmp_path)]) == 2
    assert "syntax error" in capsys.readouterr().err


@pytest.mark.req("lockstep-checks/layout-sync-check-reports-drift-without-modifying-lockstep-yaml")
def test_layout_sync_check_reports_drift_without_modifying(tmp_path, capsys):
    original = (
        "schema: lockstep.side.v1\nlayout:\n"
        "  - path: src/mod.py\n    purpose: demo\n    implements: []\n    exports:\n"
        "      - 'old(x: int) -> int'\n"
    )
    _write(tmp_path / "lockstep.yaml", original)
    _write(tmp_path / "src/mod.py", "def fresh(n: int) -> int:\n    return n\n")
    # Default mode (no --write) proposes without modifying.
    assert layout_cmd(["sync", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "stale-exports src/mod.py" in out and "RESULT layout-sync stale=1 exit=1" in out
    assert (tmp_path / "lockstep.yaml").read_text(encoding="utf-8") == original

    assert layout_cmd(["sync", "--check", "--repo", str(tmp_path)]) == 1
    assert (tmp_path / "lockstep.yaml").read_text(encoding="utf-8") == original


@pytest.mark.req("lockstep-checks/helper-omitted-from-all-is-not-refused-by-symbol-gate")
def test_helper_omitted_from_all_is_not_refused_by_symbol_gate(tmp_path):
    _write(
        tmp_path / "lockstep.yaml",
        "schema: lockstep.side.v1\ngoverned: [src/]\nlayout:\n"
        "  - path: src/mod.py\n    purpose: seam module\n    implements: []\n"
        "    exports: ['public_fn(x: int) -> int']\n",
    )
    before = "__all__ = ['public_fn']\n\ndef public_fn(x: int) -> int:\n    return x\n"
    after = before + "\ndef internal_helper(y: int) -> int:\n    return y + 1\n"
    _write(tmp_path / "src/mod.py", after)
    assert added_symbol_problems(tmp_path, "src/mod.py", after, before) == []
    plan = {"planned_artifacts": [{"id": "src:mod.py", "kind": "source", "locator": {"exact_path": "src/mod.py"},
                                   "exports": ["public_fn(x: int) -> int"]}]}
    assert symbol_problems(tmp_path, plan) == []
    # __all__.extend(...) is honored identically to = and +=.
    ext_after = "__all__ = ['public_fn']\n__all__.extend(['other_pub'])\n\ndef public_fn(x: int) -> int:\n    return x\ndef internal_helper(y: int) -> int:\n    return y\n"
    assert added_symbol_problems(tmp_path, "src/mod.py", ext_after, before) == []


@pytest.mark.req("lockstep-checks/missing-seam-or-missing-all-or-untyped-export-fails-the-seams-check")
def test_seams_catches_module_sibling_reexport_dataclass_subclass_and_parent_alias(tmp_path):
    _write(
        tmp_path / "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  seams: block\nseams:\n  - pkg.api\n  - pkg.models\n",
    )
    _write(tmp_path / "src/pkg/__init__.py", "")
    _write(tmp_path / "src/pkg/_impl.py", "def hidden_fn(x):\n    return x\n")
    _write(tmp_path / "src/pkg/api.py", "from ._impl import hidden_fn\n__all__ = ['hidden_fn']\n")
    _write(
        tmp_path / "src/pkg/models.py",
        "from dataclasses import dataclass\n"
        "@dataclass\nclass Base:\n    a: int\n"
        "class Child(Base):\n    b = 1\n"
        "def _secret() -> int:\n    return 1\n"
        "__all__ = ['Base', 'Child']\n",
    )
    _write(tmp_path / "src/caller.py", "import pkg\nx = pkg.models._secret()\n")
    res = check_seams(tmp_path)
    assert res.seams == ("pkg.api", "pkg.models")
    kinds_targets = {(f.kind, f.target) for f in res.findings}
    assert ("untyped-export", "pkg.api.hidden_fn") in kinds_targets, res.findings
    assert ("untyped-field", "pkg.models.Child.b") in kinds_targets, res.findings
    assert ("private-seam-attr", "pkg.models._secret") in kinds_targets, res.findings
