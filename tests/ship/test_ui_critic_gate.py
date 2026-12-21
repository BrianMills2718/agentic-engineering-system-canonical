"""Tests for SHA-bound Cold-Start UX Critic gate in `ship` (`src/lockstep/ui_critic_gate.py`)."""

from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from lockstep import ship
from lockstep.ship_domain import ui_critic_gate


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        check=True,
        capture_output=True,
        text=True,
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


@pytest.fixture
def ship_env(tmp_path: Path, monkeypatch):
    """Create a local repo + bare origin + fake gh configured for fast end-to-end `ship.main` tests."""
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(bare)], check=True)
    repo = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", str(bare), str(repo)], check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    _git(repo, "push", "-q", "-u", "origin", "main")
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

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


def _commit_file(repo: Path, rel: str, content: str, msg: str) -> str:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("src/components/App.tsx", True),
        ("ui/src/Button.jsx", True),
        ("web/Widget.vue", True),
        ("frontend/Card.svelte", True),
        ("ui/src/main.ts", True),
        ("ui/src/utils/format.js", True),
        ("workbench/frontend/src/App.ts", True),
        ("workbench/frontend/src/hooks/useGraph.js", True),
        ("packages/app/ui/src/index.ts", True),
        ("src/components/App.test.tsx", False),
        ("src/components/App.spec.tsx", False),
        ("src/components/App.stories.tsx", False),
        ("ui/src/__tests__/App.tsx", False),
        ("ui/src/__tests__/helper.ts", False),
        ("ui/src/styles.css", False),
        ("ui/src/theme.scss", False),
        ("ui/src/types/api.ts", False),
        ("workbench/frontend/src/types/api.ts", False),
        ("types/api.ts", False),
        ("ui/src/openapi.json", False),
        ("ui/src/env.d.ts", False),
        ("scripts/build.js", False),
        ("backend/server.ts", False),
        ("src/lockstep/ship.py", False),
        ("README.md", False),
    ],
)
def test_is_structural_ui_file_classification(path: str, expected: bool) -> None:
    assert ui_critic_gate.is_structural_ui_file(path) is expected


@pytest.mark.req("ui-critic-gate/non-ui-test-only-css-only-and-generated-type-diffs-skip-the-ui-critic-gate", existing=True)
def test_non_ui_test_css_and_generated_type_diffs_skip_gate(ship_env, capsys) -> None:
    repo, _bare, _state, _logs = ship_env
    cases = [
        ("feat/py-only", "src/helper.py", "def ok(): return 1\n"),
        ("feat/test-only", "ui/src/App.test.tsx", "export const t = 1;\n"),
        ("feat/spec-only", "ui/src/App.spec.tsx", "export const s = 1;\n"),
        ("feat/stories-only", "ui/src/App.stories.tsx", "export const st = 1;\n"),
        ("feat/dunder-tests", "ui/src/__tests__/App.tsx", "export const d = 1;\n"),
        ("feat/css-only", "ui/src/app.css", "body { color: #222; }\n"),
        ("feat/scss-only", "ui/src/theme.scss", "$bg: #fff;\n"),
        ("feat/types-api", "workbench/frontend/src/types/api.ts", "export type Id = string;\n"),
        ("feat/openapi", "ui/src/openapi.json", "{}\n"),
        ("feat/dts", "ui/src/env.d.ts", "declare module '*';\n"),
    ]
    for branch, rel, body in cases:
        _git(repo, "checkout", "-q", "main")
        _git(repo, "pull", "-q", "--ff-only", "origin", "main")
        _git(repo, "checkout", "-q", "-b", branch)
        _commit_file(repo, rel, body, f"change {rel}")
        assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
        out = capsys.readouterr().out
        assert "ship: ui-critic check: skipped (no structural UI files changed)" in out


@pytest.mark.req("ui-critic-gate/structural-ui-diff-without-a-receipt-blocks-ship-with-an-actionable-message", existing=True)
def test_structural_ui_diff_without_receipt_blocks_ship(ship_env, capsys) -> None:
    repo, bare, _state, _logs = ship_env
    _git(repo, "checkout", "-q", "-b", "feat/ui-panel")
    head = _commit_file(repo, "ui/src/components/Panel.tsx", "export function Panel() { return <div />; }\n", "add panel")

    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    out = capsys.readouterr().out
    assert "ship: blocked: structural UI files changed (1 file, e.g. ui/src/components/Panel.tsx)" in out
    assert f"ship --record-ui-critic {head} --by cold-start-ux-critic" in out
    assert "--ui-critic-override" in out
    # Nothing was pushed to origin.
    assert _git(bare, "branch", "--list", "feat/ui-panel") == ""


@pytest.mark.req("ui-critic-gate/recording-a-ui-critic-receipt-passes-ship-for-that-exact-commit-sha", existing=True)
def test_recording_ui_critic_receipt_passes_for_exact_sha_and_rejects_self(ship_env, capsys) -> None:
    repo, _bare, state, _logs = ship_env
    _git(repo, "checkout", "-q", "-b", "feat/ui-pass")
    head = _commit_file(repo, "workbench/frontend/src/graph.ts", "export const render = () => 1;\n", "add graph view")

    # Missing --by or self-reviewer must fail without writing receipt.
    assert ship.main(["--repo", str(repo), "--record-ui-critic", head]) == 1
    assert "independent reviewer" in capsys.readouterr().out.lower()
    assert ship.main(["--repo", str(repo), "--record-ui-critic", head, "--by", "self"]) == 1
    assert "independent reviewer" in capsys.readouterr().out.lower()
    assert not (state / "ui_critic.jsonl").exists()

    # Valid independent reviewer receipt records PASS and lets ship succeed.
    assert ship.main(["--repo", str(repo), "--record-ui-critic", head, "--by", "cold-start-ux-critic"]) == 0
    rec_out = capsys.readouterr().out
    assert f"recorded ui-critic PASS for {head[:12]} by cold-start-ux-critic" in rec_out

    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    ship_out = capsys.readouterr().out
    assert f"ship: ui-critic check: recorded for {head[:12]} (by cold-start-ux-critic)" in ship_out


@pytest.mark.req("ui-critic-gate/a-new-commit-after-recording-invalidates-the-earlier-ui-critic-receipt", existing=True)
def test_new_commit_after_recording_invalidates_receipt(ship_env, capsys) -> None:
    repo, _bare, _state, _logs = ship_env
    _git(repo, "checkout", "-q", "-b", "feat/ui-followup")
    first_sha = _commit_file(repo, "ui/src/Header.tsx", "export const Header = () => <header />;\n", "add header")

    assert ship.main(["--repo", str(repo), "--record-ui-critic", first_sha, "--by", "cold-start-ux-critic"]) == 0
    capsys.readouterr()

    # Follow-up commit advances HEAD; old SHA receipt MUST NOT satisfy the gate.
    second_sha = _commit_file(repo, "ui/src/Header.tsx", "export const Header = () => <header>v2</header>;\n", "tweak header")
    assert second_sha != first_sha

    assert ship.main(["--repo", str(repo), "--check", "true"]) == 1
    blocked_out = capsys.readouterr().out
    assert "ship: blocked: structural UI files changed" in blocked_out
    assert f"ship --record-ui-critic {second_sha} --by cold-start-ux-critic" in blocked_out

    # Re-recording for the new HEAD SHA allows ship to merge.
    assert ship.main(["--repo", str(repo), "--record-ui-critic", second_sha, "--by", "cold-start-ux-critic"]) == 0
    capsys.readouterr()
    assert ship.main(["--repo", str(repo), "--check", "true"]) == 0
    assert f"ship: ui-critic check: recorded for {second_sha[:12]} (by cold-start-ux-critic)" in capsys.readouterr().out


@pytest.mark.req("ui-critic-gate/explicit-ui-critic-override-logs-the-reason-and-allows-ship-to-proceed", existing=True)
def test_ui_critic_override_logs_reason_and_allows_ship(ship_env, capsys) -> None:
    repo, _bare, state, _logs = ship_env
    _git(repo, "checkout", "-q", "-b", "feat/ui-override")
    head = _commit_file(repo, "ui/src/Banner.tsx", "export const Banner = () => <aside />;\n", "add banner")

    assert ship.main(["--repo", str(repo), "--check", "true", "--ui-critic-override", "urgent hotfix"]) == 0
    out = capsys.readouterr().out
    assert "ship: ui-critic check: OVERRIDDEN (urgent hotfix)" in out

    records = [json.loads(line) for line in (state / "ui_critic.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any(r["kind"] == "override" and r["commit"] == head and r["reason"] == "urgent hotfix" for r in records)
