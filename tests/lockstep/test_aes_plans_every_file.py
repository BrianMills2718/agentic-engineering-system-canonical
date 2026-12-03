"""AES's `lockstep.yaml` governs `src/lockstep/` and projects a file-local catalog to `generated/files.md`."""

from pathlib import Path
import subprocess

import pytest
import yaml

from lockstep.aes_bridge import is_governed, under_governed
from lockstep.checks import project

ROOT = Path(__file__).resolve().parents[2]


def _git(*args: str) -> list[str]:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout.splitlines()


@pytest.mark.req("lockstep-checks/every-tracked-file-has-a-planned-row-and-the-catalog-page-is-current", existing=True)
def test_every_tracked_file_has_a_planned_row_and_the_catalog_page_is_current():
    side = yaml.safe_load((ROOT / "lockstep.yaml").read_text())
    tracked = set(_git("ls-files"))
    pkg_files = {p for p in tracked if p.startswith("src/lockstep/")}
    rows = {row["path"]: row for row in side.get("layout") or []}
    assert side.get("governed") == ["src/lockstep/"], "AES governs src/lockstep/ without duplicating non-package files"
    assert side.get("file_index") is True, "AES projects generated/files.md from file-local metadata"
    assert set(rows) == pkg_files, f"layout rows must match src/lockstep/ only: extra={sorted(set(rows) - pkg_files)[:10]} missing={sorted(pkg_files - set(rows))[:10]}"
    assert not [p for p in pkg_files if not str(rows[p].get("purpose") or "").strip()], "layout rows without a purpose"
    assert is_governed(ROOT, "src/lockstep/new_module.py")
    assert not [r for r in side.get("projections") or [] if r.get("target") == "generated/files.md"]
    assert "generated/files.md" not in project.project(ROOT, check=True), "generated/files.md is stale; run lockstep check project"
    catalog = (ROOT / "generated/files.md").read_text(encoding="utf-8")
    expected = {p for p in tracked if p != "generated/files.md" and not (p.startswith("generated/wiki/") and p.endswith(".md"))}
    missing_from_catalog = [p for p in sorted(expected) if f"[{p}](" not in catalog]
    assert not missing_from_catalog, f"tracked files missing from generated/files.md: {missing_from_catalog[:15]}"
    assert "generated/files.md" in (ROOT / "wiki/index.md").read_text()


@pytest.mark.req("lockstep-checks/a-governed-entry-covers-what-it-names", existing=True)
def test_a_governed_entry_covers_what_it_names():
    assert under_governed("src/a/b.py", "src/") and not under_governed("srcx/b.py", "src/")
    assert under_governed("anything/at/all.txt", ".") and under_governed("top.json", "./")
    assert under_governed("Makefile", "Makefile") and not under_governed("Makefile.bak", "Makefile")
    assert under_governed("src/lockstep/x.py", "src/lockstep") and not under_governed("src/lockstep_old.py", "src/lockstep")
