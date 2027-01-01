"""AES's `lockstep.yaml` governs its 1-behavior domain packages, enforces `checks.docs: block`, and projects a file-local catalog to `docs/generated/files.md`."""

from pathlib import Path
import subprocess

import pytest
import yaml

from lockstep.checks_cli import run as run_check
from lockstep.checks_domain import project_docstrings as project
from lockstep.plumbing.layout_io import is_governed, under_governed

ROOT = Path(__file__).resolve().parents[2]
DOMAINS = [
    "src/aes_addons/system_map/",
    "src/lockstep/ship_domain/",
    "src/lockstep/guard_domain/",
    "src/lockstep/checks_domain/",
    "src/aes_addons/worktree_cleanup/",
    "src/aes_addons/plan_fidelity/",
    "src/aes_addons/full_checks/",
    "src/aes_addons/seams/",
    "src/aes_addons/feedback_triage/",
    "src/aes_addons/semantic_spectrum/",
]


def _git(*args: str) -> list[str]:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout.splitlines()


@pytest.mark.req("check-layout/every-tracked-file-has-a-planned-row-and-the-catalog-page-is-current")
def test_every_tracked_file_has_a_planned_row_and_the_catalog_page_is_current():
    side = yaml.safe_load((ROOT / "lockstep.yaml").read_text(encoding="utf-8"))
    tracked = set(_git("ls-files"))
    assert side.get("governed") == DOMAINS, "AES governs its four 1-behavior packages without a hand-maintained layout table"
    assert "layout" not in side, "AES retired its hand-maintained layout: table in favor of 1-behavior convention governance"
    assert side.get("file_index") is True, "AES projects docs/generated/files.md from file-local metadata"
    assert (side.get("checks") or {}).get("docs") == "block", "AES enforces its own documentation standards at block"
    assert is_governed(ROOT, "src/lockstep/checks_domain/new_module.py")
    assert not [r for r in side.get("projections") or [] if r.get("target") == "docs/generated/files.md"]
    assert "docs/generated/files.md" not in project.project(ROOT, check=True), "docs/generated/files.md is stale; run lockstep check project"
    catalog = (ROOT / "docs/generated/files.md").read_text(encoding="utf-8")
    expected = {
        p for p in tracked
        if p not in ("docs/generated/files.md", "docs/INDEX.md")
        and not (p.startswith("docs/generated/wiki/") and p.endswith(".md"))
    }
    missing_from_catalog = [p for p in sorted(expected) if f"[{p}](" not in catalog]
    assert not missing_from_catalog, f"tracked files missing from docs/generated/files.md: {missing_from_catalog[:15]}"
    assert "docs/generated/files.md" in (ROOT / "docs/INDEX.md").read_text(encoding="utf-8")
    assert run_check(["docs", "--repo", str(ROOT)]) == 0


@pytest.mark.req("check-layout/a-governed-entry-covers-what-it-names", existing=True)
def test_a_governed_entry_covers_what_it_names():
    assert under_governed("src/a/b.py", "src/") and not under_governed("srcx/b.py", "src/")
    assert under_governed("anything/at/all.txt", ".") and under_governed("top.json", "./")
    assert under_governed("Makefile", "Makefile") and not under_governed("Makefile.bak", "Makefile")
    assert under_governed("src/lockstep/x.py", "src/lockstep") and not under_governed("src/lockstep_old.py", "src/lockstep")
