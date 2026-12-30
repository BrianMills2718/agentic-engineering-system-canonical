"""Tests for opt-in pre-implementation intent-alignment check in `ship` (`src/lockstep/intent_gate.py`)."""
from __future__ import annotations

import atexit
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

import pytest

from lockstep import ship


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def _make_fake_gh(bin_dir: Path, bare: Path) -> Path:
    gh = bin_dir / "gh"
    script = f"""#!/usr/bin/env python3
import json, subprocess, sys
args = sys.argv[1:]
if args[:2] == ["repo", "view"] and "visibility" in args:
    print(json.dumps({{"visibility": "PRIVATE"}}))
elif args[:2] == ["repo", "view"]:
    print(json.dumps({{"mergeCommitAllowed": True, "rebaseMergeAllowed": False, "squashMergeAllowed": False}}))
elif args[:2] == ["api", "repos/Acme/demo/branches/main/protection"]:
    sys.exit(1)
elif args[:1] == ["api"] and "rulesets" in " ".join(args):
    print("[]")
elif args[:2] == ["pr", "list"]:
    print("")
elif args[:2] == ["pr", "create"]:
    print("https://github.com/Acme/demo/pull/42")
elif args[:2] == ["pr", "merge"]:
    head = args[args.index("--match-head-commit") + 1]
    subprocess.run(["git", "-C", {str(bare)!r}, "update-ref", "refs/heads/main", head], check=True)
elif args[:2] == ["pr", "view"]:
    oid = subprocess.run(["git", "-C", {str(bare)!r}, "rev-parse", "refs/heads/main"],
                         check=True, capture_output=True, text=True).stdout.strip()
    print(json.dumps({{"state": "MERGED", "mergeCommit": {{"oid": oid}}}}))
"""
    gh.write_text(script, encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    if sys.platform == "win32":
        cmd = bin_dir / "gh.cmd"
        cmd.write_text(f'@"{sys.executable}" "%~dp0gh" %*\r\n', encoding="utf-8")
        return cmd
    return gh


_INTENT_TEMPLATE: tuple[Path, Path] | None = None


def _intent_template() -> tuple[Path, Path]:
    """Create `(origin.git, repo)` once per worker so intent-gate tests copy instead of re-cloning."""
    global _INTENT_TEMPLATE
    if _INTENT_TEMPLATE is not None:
        return _INTENT_TEMPLATE
    base = Path(tempfile.mkdtemp(prefix="intent-test-tpl-"))
    atexit.register(shutil.rmtree, base, True)
    bare = base / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(bare)], check=True)
    repo = base / "repo"
    subprocess.run(["git", "clone", "-q", str(bare), str(repo)], check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    _git(repo, "push", "-q", "-u", "origin", "main")
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    _INTENT_TEMPLATE = (bare, repo)
    return _INTENT_TEMPLATE


@pytest.fixture
def ship_env(tmp_path: Path, monkeypatch):
    """Create a local repo + bare origin + fake gh configured for fast end-to-end `ship.main` tests."""
    tpl_bare, tpl_repo = _intent_template()
    bare = tmp_path / "origin.git"
    repo = tmp_path / "repo"
    shutil.copytree(tpl_bare, bare)
    shutil.copytree(tpl_repo, repo)
    cfg = repo / ".git" / "config"
    escaped = str(bare).replace("\\", "\\\\")
    cfg.write_text(re.sub(r"(?m)^([ \t]*url[ \t]*=[ \t]*).*$", lambda m: m.group(1) + escaped,
                          cfg.read_text(encoding="utf-8")), encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = _make_fake_gh(bin_dir, bare)
    state = tmp_path / "state"
    logs = tmp_path / "logs"
    monkeypatch.setenv("SHIP_GH", str(gh))
    monkeypatch.setenv("SHIP_STATE_DIR", str(state))
    monkeypatch.setenv("SHIP_LOG_DIR", str(logs))
    monkeypatch.setenv("SHIP_LANE_SWEEP", str(tmp_path / "no-sweep"))
    monkeypatch.setenv("SHIP_KEEP_LANE", "1")
    return repo, bare, state, logs


def _set_default_config(repo: Path, yaml_text: str) -> None:
    _git(repo, "checkout", "-q", "main")
    _git(repo, "pull", "-q", "--ff-only", "origin", "main")
    (repo / "lockstep.yaml").write_text(yaml_text, encoding="utf-8")
    _git(repo, "add", "lockstep.yaml")
    _git(repo, "commit", "-qm", "config")
    _git(repo, "push", "-q", "origin", "main")


def _verdicts(logs: Path) -> list[dict]:
    folder = logs / "planning-verdicts"
    if not folder.is_dir():
        return []
    return [json.loads(line) for p in sorted(folder.glob("*.jsonl")) for line in p.read_text().splitlines() if line.strip()]


GOOD_PROPOSAL = """## Why

Add feature cleanly.

## Verbatim request

> "Add the widget command with zero extra flags."

## Prior art

Decision: build directly in local package.

## Shortcuts / Left Out

- Streaming output deferred to slice 2.
"""


@pytest.mark.req("intent-gate/missing-proposal-sections-or-cold-read-receipt-warns-under-warn-mode-and-refuses-under-block-mode", existing=True)
def test_missing_proposal_sections_or_receipt_warn_vs_block(ship_env, capsys):
    repo, _bare, _state, logs = ship_env
    # Unset planning.intent_check now defaults to warn (never blocks; prints warning and records warn).
    _git(repo, "checkout", "-q", "-b", "feat/missing-sections")
    prop = repo / "openspec/changes/demo/proposal.md"
    prop.parent.mkdir(parents=True, exist_ok=True)
    prop.write_text("## Why\n\nDo a thing.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add incomplete proposal")

    # Under default (unset -> warn): prints warning, records warn, and merges.
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    out = capsys.readouterr().out
    assert "ship: warning: intent check:" in out
    assert any(v["gate"] == "intent check" and v["outcome"] == "warn" for v in _verdicts(logs))

    # Explicit warn also warns and merges.
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: warn\n")
    _git(repo, "checkout", "-q", "-b", "feat/explicit-warn")
    prop_w = repo / "openspec/changes/demo-warn/proposal.md"
    prop_w.parent.mkdir(parents=True, exist_ok=True)
    prop_w.write_text("## Why\n\nDo another thing.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add incomplete proposal under explicit warn")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    assert "ship: warning: intent check:" in capsys.readouterr().out

    # Under block: refuses missing sections (and spoofed fenced headings) with nothing pushed, records refuse.
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: block\n")
    _git(repo, "checkout", "-q", "-b", "feat/block-missing")
    prop2 = repo / "openspec/changes/demo2/proposal.md"
    prop2.parent.mkdir(parents=True, exist_ok=True)
    prop2.write_text("## Why\n\n```md\n## Verbatim request\nfake\n\n## Shortcuts / Left Out\nfake\n```\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "spoofed fenced proposal")

    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "Verbatim request" in out and "Shortcuts / Left Out" in out
    assert any(v["gate"] == "intent check" and v["outcome"] == "refuse" for v in _verdicts(logs))

    # Even with valid sections, missing receipt still refuses under block and names --record-intent-check.
    prop2.write_text(GOOD_PROPOSAL, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add valid sections without receipt")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "--record-intent-check" in out

    # Renaming an existing proposal on main (without re-recording) must not bypass via git rename detection.
    _git(repo, "checkout", "-q", "main")
    _git(repo, "checkout", "-q", "-b", "feat/rename-bypass")
    (repo / "openspec/changes/demo-renamed").mkdir(parents=True, exist_ok=True)
    _git(repo, "mv", "openspec/changes/demo/proposal.md", "openspec/changes/demo-renamed/proposal.md")
    _git(repo, "commit", "-qm", "rename proposal")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    assert "Verbatim request" in capsys.readouterr().out


@pytest.mark.req("intent-gate/recorded-cold-read-intent-check-passes-merge-and-survives-rebase-until-proposal-changes", existing=True)
def test_recorded_intent_check_passes_survives_rebase_and_invalidates_on_edit(ship_env, capsys):
    repo, _bare, _state, logs = ship_env
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: block\n")
    _git(repo, "checkout", "-q", "-b", "feat/valid-intent")
    prop = repo / "openspec/changes/widget/proposal.md"
    prop.parent.mkdir(parents=True, exist_ok=True)
    # Leading UTF-8 BOM + Verbatim request on line 1 must still parse cleanly.
    bom_proposal = "\ufeff## Verbatim request\n\n> \"Add widget.\"\n\n## Shortcuts / Left Out\n\n- Streaming deferred.\n"
    prop.write_bytes(bom_proposal.encode("utf-8"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add valid proposal")

    assert ship.main(["--repo", str(repo), "--record-intent-check", "HEAD", "--by", "intent-reviewer"]) == 0
    assert "recorded intent check" in capsys.readouterr().out

    # Archiving the OpenSpec change moves proposal.md into archive/YYYY-MM-DD-widget/ without invalidating receipt!
    archived = repo / "openspec/changes/archive/2026-12-07-widget/proposal.md"
    archived.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "mv", str(prop.relative_to(repo)), str(archived.relative_to(repo)))
    _git(repo, "commit", "-qm", "archive widget change")

    # Move origin/main ahead on an unrelated file; ship rebases feat/valid-intent and receipt still holds!
    _git(repo, "checkout", "-q", "main")
    (repo / "OTHER.txt").write_text("main moved\n", encoding="utf-8")
    _git(repo, "add", "OTHER.txt")
    _git(repo, "commit", "-qm", "advance main")
    _git(repo, "push", "-q", "origin", "main")
    _git(repo, "checkout", "-q", "feat/valid-intent")

    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    assert any(v["gate"] == "intent check" and v["outcome"] == "pass" for v in _verdicts(logs))

    # Editing proposal.md on a new branch invalidates the earlier receipt until re-recorded.
    _git(repo, "checkout", "-q", "main")
    _git(repo, "pull", "-q", "--ff-only", "origin", "main")
    _git(repo, "checkout", "-q", "-b", "feat/edited-intent")
    archived.write_text(GOOD_PROPOSAL + "- Added silent shortcut.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "edit proposal")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    assert "--record-intent-check" in capsys.readouterr().out


@pytest.mark.req("intent-gate/self-reviewer-is-refused-and-override-records-the-bypass-reason", existing=True)
def test_self_reviewer_refused_and_override_records_reason(ship_env, capsys):
    repo, _bare, state, logs = ship_env
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: block\n")
    _git(repo, "checkout", "-q", "-b", "feat/override-test")
    prop = repo / "openspec/changes/fix/proposal.md"
    prop.parent.mkdir(parents=True, exist_ok=True)
    prop.write_text(GOOD_PROPOSAL, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add proposal")

    assert ship.main(["--repo", str(repo), "--record-intent-check", "HEAD", "--by", "self"]) != 0
    assert "independent" in capsys.readouterr().out.lower()
    assert not (state / "intent.jsonl").exists()

    assert ship.main(["--repo", str(repo), "--check", "true", "--intent-override", "urgent hotfix"]) == 0
    records = [json.loads(line) for line in (state / "intent.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(r["kind"] == "override" and r["reason"] == "urgent hotfix" for r in records)
    assert any(v["gate"] == "intent check" and v["outcome"] == "warn" and "override:" in (v["reason"] or "") for v in _verdicts(logs))


@pytest.mark.req("intent-gate/off-mode-and-pure-archive-deletion-commits-skip-the-intent-check", existing=True)
def test_off_mode_and_pure_archive_deletion_skip_intent_check(ship_env, capsys):
    repo, _bare, _state, logs = ship_env
    # Explicit planning.intent_check: off -> skips and records off.
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: off\n")
    _git(repo, "checkout", "-q", "-b", "feat/off-branch")
    prop = repo / "openspec/changes/archive/2026-12-06-old/proposal.md"
    prop.parent.mkdir(parents=True, exist_ok=True)
    prop.write_text("## Why\n\nLegacy archive.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add archive while off")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    assert any(v["gate"] == "intent check" and v["outcome"] == "off" for v in _verdicts(logs))

    # Now turn planning.intent_check: block on main and delete the archived proposal -> skipped!
    _git(repo, "checkout", "-q", "main")
    _git(repo, "pull", "-q", "--ff-only", "origin", "main")
    _set_default_config(repo, "schema: lockstep.side.v1\nplanning:\n  intent_check: block\n")
    _git(repo, "checkout", "-q", "-b", "chore/drop-archive")
    _git(repo, "rm", "-r", "openspec/changes/archive/2026-12-06-old")
    _git(repo, "commit", "-qm", "remove merged archive")
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    assert any(v["gate"] == "intent check" and v["outcome"] == "skipped" for v in _verdicts(logs))


def test_fenced_verbatim_request_body_passes_and_empty_fence_fails():
    from lockstep.ship_domain.intent_gate import _sections

    quoted = "## Verbatim request\n\n```text\nbuild the widget cleanly\n```\n\n## Shortcuts / Left Out\n\n- None.\n"
    secs = _sections(quoted)
    assert secs["verbatim request"] == "build the widget cleanly"
    assert secs["shortcuts / left out"] == "- None."

    empty_fence = "## Verbatim request\n\n```text\n```\n\n## Shortcuts / Left Out\n\n- None.\n"
    assert _sections(empty_fence)["verbatim request"] == ""
