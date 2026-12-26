"""Tests for configurable cross-repo projections, docmeta folders, untraced modules, and SessionStart."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from lockstep.checks_cli import run as check_run
from lockstep.guard_domain.init_repo import init_repo
from lockstep.guard_domain.session_start import session_start_cli


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def _init_git(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    return repo


def _commit_all(repo: Path, msg: str = "init") -> None:
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", msg)


@pytest.mark.req("project-facts/cross-repo-projection-reads-committed-ref-and-rejects-invalid-slugs")
def test_cross_repo_projection_reads_committed_ref_and_rejects_invalid_slugs(tmp_path: Path, monkeypatch, capsys) -> None:
    sibling = _init_git(tmp_path / "sibling-lib")
    (sibling / "meta.yaml").write_text("status: stable\nowner: core-team\n", encoding="utf-8")
    _commit_all(sibling, "committed status")
    # Uncommitted dirty edit in sibling must NOT leak into the consumer projection.
    (sibling / "meta.yaml").write_text("status: dirty-wip\nowner: nobody\n", encoding="utf-8")

    consumer = tmp_path / "hub"
    consumer.mkdir()
    (consumer / "overview.md").write_text(
        "# Hub\n\n<!-- lockstep facts: sib -->\n<!-- /lockstep facts: sib -->\n",
        encoding="utf-8",
    )
    (consumer / "lockstep.yaml").write_text(
        "projections:\n"
        "  - id: sib\n"
        "    repo: sibling-lib\n"
        "    source: meta.yaml\n"
        "    target: overview.md\n"
        "    fields: [status, owner]\n",
        encoding="utf-8",
    )

    assert check_run(["project", "--repo", str(consumer)]) == 0
    rendered = (consumer / "overview.md").read_text(encoding="utf-8")
    assert "stable" in rendered and "core-team" in rendered
    assert "dirty-wip" not in rendered
    assert "`sibling-lib:meta.yaml`" in rendered
    assert check_run(["project", "--check", "--repo", str(consumer)]) == 0

    # Also resolves via LOCKSTEP_REPO_MAP (both dict and list-of-records forms).
    alt = _init_git(tmp_path / "elsewhere" / "actual-lib")
    (alt / "meta.yaml").write_text("status: mapped\nowner: map-team\n", encoding="utf-8")
    _commit_all(alt)
    repo_map = tmp_path / "repos.json"
    repo_map.write_text(json.dumps([{"id": "mapped-lib", "path": str(alt)}]), encoding="utf-8")
    monkeypatch.setenv("LOCKSTEP_REPO_MAP", str(repo_map))
    (consumer / "lockstep.yaml").write_text(
        "projections:\n"
        "  - id: sib\n"
        "    repo: mapped-lib\n"
        "    source: meta.yaml\n"
        "    target: overview.md\n"
        "    fields: [status, owner]\n",
        encoding="utf-8",
    )
    assert check_run(["project", "--repo", str(consumer)]) == 0
    assert "mapped" in (consumer / "overview.md").read_text(encoding="utf-8")

    # Rejects invalid traversal/path-separator repo slugs with exit 2 and no write.
    before = (consumer / "overview.md").read_text(encoding="utf-8")
    for bad in ("../sibling-lib", "a/b", ".."):
        (consumer / "lockstep.yaml").write_text(
            f"projections:\n  - id: sib\n    repo: '{bad}'\n    source: meta.yaml\n    target: overview.md\n    fields: [status]\n",
            encoding="utf-8",
        )
        assert check_run(["project", "--repo", str(consumer)]) == 2
        assert (consumer / "overview.md").read_text(encoding="utf-8") == before
    capsys.readouterr()


@pytest.mark.req("project-facts/missing-sibling-repo-skips-with-an-explicit-warning")
def test_missing_sibling_repo_skips_with_an_explicit_warning(tmp_path: Path, capsys) -> None:
    consumer = tmp_path / "hub"
    consumer.mkdir()
    original = "# Hub\n\n<!-- lockstep facts: abs -->\nold content\n<!-- /lockstep facts: abs -->\n"
    (consumer / "overview.md").write_text(original, encoding="utf-8")
    (consumer / "lockstep.yaml").write_text(
        "projections:\n"
        "  - id: abs\n"
        "    repo: absent-lib\n"
        "    source: meta.yaml\n"
        "    target: overview.md\n"
        "    fields: [status]\n",
        encoding="utf-8",
    )
    capsys.readouterr()
    assert check_run(["project", "--check", "--repo", str(consumer)]) == 0
    out = capsys.readouterr().out
    assert "absent-lib" in out and "skipped_external=1" in out
    assert (consumer / "overview.md").read_text(encoding="utf-8") == original


@pytest.mark.req("check-docmeta/configured-docmeta-folders-check-docs-front-matter-while-skipping-excluded-prefixes")
def test_configured_docmeta_folders_check_docs_front_matter_while_skipping_excluded_prefixes(tmp_path: Path, capsys) -> None:
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "index.md").write_text("# Docs\n\n- [Notes](notes.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "notes.md").write_text("# Unlabelled Draft\n", encoding="utf-8")
    (tmp_path / "docs" / "decisions" / "0001.md").write_text("# ADR without front matter\n", encoding="utf-8")
    (tmp_path / "lockstep.yaml").write_text(
        "docmeta:\n  folders: [wiki, docs]\n  exclude: [docs/decisions]\n",
        encoding="utf-8",
    )
    capsys.readouterr()
    assert check_run(["docmeta", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "missing_type" in out and "docs/notes.md" in out
    assert "0001.md" not in out


@pytest.mark.req("check-trace/untraced-public-modules-obey-off-warn-and-block-modes")
def test_untraced_public_modules_obey_off_warn_and_block_modes(tmp_path: Path, capsys) -> None:
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "src" / "demo" / "_internal.py").write_text("def hidden():\n    return 1\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "extra.py").write_text("def helper():\n    return 2\n", encoding="utf-8")

    # off (default) -> 0 findings, exit 0
    (tmp_path / "lockstep.yaml").write_text("trace:\n  untraced_modules: off\n", encoding="utf-8")
    capsys.readouterr()
    assert check_run(["trace", "--repo", str(tmp_path)]) == 0
    assert "untraced-module" not in capsys.readouterr().out

    # warn -> prints untraced-module, exits 0
    (tmp_path / "lockstep.yaml").write_text("trace:\n  untraced_modules: warn\n", encoding="utf-8")
    assert check_run(["trace", "--repo", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "untraced-module" in out and "src/demo/extra.py" in out
    assert "_internal.py" not in out

    # block -> prints untraced-module, exits 1
    (tmp_path / "lockstep.yaml").write_text("trace:\n  untraced_modules: block\n", encoding="utf-8")
    assert check_run(["trace", "--repo", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "untraced-module" in out and "src/demo/extra.py" in out

    # exclude_modules skips matching paths even under block
    (tmp_path / "lockstep.yaml").write_text(
        "trace:\n  untraced_modules: block\n  exclude_modules: ['src/demo/extra.py']\n",
        encoding="utf-8",
    )
    assert check_run(["trace", "--repo", str(tmp_path)]) == 0


@pytest.mark.req("session-start/sessionstart-emits-active-specs-baseline-docs-wiki-index-and-stale-checkout-warning-per-client", existing=True)
def test_sessionstart_emits_orientation_and_stale_checkout_warning_per_client(tmp_path: Path, capsys) -> None:
    remote = _init_git(tmp_path / "remote")
    (remote / "README.md").write_text("base\n", encoding="utf-8")
    _commit_all(remote, "c0")

    local = tmp_path / "local"
    subprocess.run(["git", "clone", "-q", str(remote), str(local)], check=True)
    _git(local, "config", "user.email", "test@example.com")
    _git(local, "config", "user.name", "Test")

    # Advance remote by 2 commits and fetch locally without pulling so local HEAD is 2 commits behind origin/main.
    (remote / "a.txt").write_text("1\n", encoding="utf-8")
    _commit_all(remote, "c1")
    (remote / "b.txt").write_text("2\n", encoding="utf-8")
    _commit_all(remote, "c2")
    _git(local, "fetch", "-q", "origin")

    (local / "openspec" / "specs" / "core").mkdir(parents=True)
    (local / "openspec" / "specs" / "core" / "spec.md").write_text(
        "# Core\n\n## Purpose\nCore domain contracts for the system.\n",
        encoding="utf-8",
    )
    (local / "generated" / "wiki").mkdir(parents=True)
    (local / "generated" / "wiki" / "index.md").write_text("# Wiki\n- [core](core.md)\n", encoding="utf-8")
    (local / "lockstep.yaml").write_text(
        "session_start:\n  mode: on\n  baseline_docs: [docs/index.md]\n",
        encoding="utf-8",
    )

    capsys.readouterr()
    assert session_start_cli(["--client", "claude", "--repo", str(local)]) == 0
    claude_out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert claude_out["hookEventName"] == "SessionStart"
    ctx = claude_out["additionalContext"]
    assert "2 commit(s) behind" in ctx
    assert "spec `core`: Core domain contracts for the system." in ctx
    assert "docs/index.md" in ctx
    assert "# Wiki" in ctx

    assert session_start_cli(["--client", "antigravity", "--repo", str(local)]) == 0
    agy_out = json.loads(capsys.readouterr().out)
    agy_ctx = agy_out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "2 commit(s) behind" in agy_ctx and "spec `core`" in agy_ctx

    # mode: off emits clean client no-op
    (local / "lockstep.yaml").write_text("session_start:\n  mode: off\n", encoding="utf-8")
    assert session_start_cli(["--client", "claude", "--repo", str(local)]) == 0
    assert capsys.readouterr().out == ""
    assert session_start_cli(["--client", "antigravity", "--repo", str(local)]) == 0
    assert json.loads(capsys.readouterr().out) == {}


@pytest.mark.req("session-start/lockstep-init-installs-sessionstart-hooks-across-claude-codex-and-antigravity", existing=True)
def test_lockstep_init_installs_sessionstart_hooks_across_clients(tmp_path: Path) -> None:
    repo = _init_git(tmp_path / "repo")
    (repo / ".claude").mkdir()
    (repo / ".codex").mkdir()
    (repo / ".agents").mkdir()
    other_cc = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo existing"}]}]}}
    (repo / ".claude" / "settings.json").write_text(json.dumps(other_cc), encoding="utf-8")
    (repo / ".codex" / "hooks.json").write_text(json.dumps(other_cc), encoding="utf-8")
    (repo / ".agents" / "hooks.json").write_text(
        json.dumps({"other": {"SessionStart": [{"type": "command", "command": "echo keep"}]}}),
        encoding="utf-8",
    )

    assert init_repo(repo, owner="Acme") == 0
    first_claude = (repo / ".claude" / "settings.json").read_bytes()
    first_codex = (repo / ".codex" / "hooks.json").read_bytes()
    first_agy = (repo / ".agents" / "hooks.json").read_bytes()

    # Second run is idempotent.
    assert init_repo(repo, owner="Acme") == 0
    assert (repo / ".claude" / "settings.json").read_bytes() == first_claude
    assert (repo / ".codex" / "hooks.json").read_bytes() == first_codex
    assert (repo / ".agents" / "hooks.json").read_bytes() == first_agy

    claude = json.loads(first_claude)["hooks"]["SessionStart"]
    assert claude[0]["hooks"][0]["command"] == "echo existing"
    assert "lockstep session-start --client claude" in claude[1]["hooks"][0]["command"]

    codex = json.loads(first_codex)["hooks"]["SessionStart"]
    assert codex[0]["hooks"][0]["command"] == "echo existing"
    assert "lockstep session-start --client codex" in codex[1]["hooks"][0]["command"]

    agy = json.loads(first_agy)
    assert agy["other"]["SessionStart"][0]["command"] == "echo keep"
    assert "lockstep session-start --client antigravity" in agy["lockstep"]["SessionStart"][0]["command"]


@pytest.mark.req("session-start/sessionstart-appends-red-criteria-rows-for-claude-codex-and-antigravity", existing=True)
def test_sessionstart_appends_red_criteria_rows_for_all_clients(tmp_path: Path, capsys) -> None:
    repo = _init_git(tmp_path / "criteria-repo")
    (repo / "asks.json").write_text(
        json.dumps({
            "entries": [
                {"id": "R1", "criterion": "Fix staccato prose", "status": "not built"},
                {"id": "R2", "criterion": "Vary mechanism steps", "status": "partly"},
                {"id": "R3", "criterion": "Uniform cards", "status": "built"},
                {"id": "R4", "criterion": "Dropped feature", "cut": {"quote": "cut", "date": "2026-12-06"}},
            ]
        }),
        encoding="utf-8",
    )
    (repo / "criteria-list.json").write_text(
        json.dumps({"lists": [{"source": "chat asks", "files": ["asks.json"]}]}),
        encoding="utf-8",
    )
    for client in ("claude", "codex", "antigravity"):
        assert session_start_cli(["--client", client, "--repo", str(repo)]) == 0
        payload = json.loads(capsys.readouterr().out)
        msg = (
            payload["injectSteps"][0]["systemMessage"]["systemMessage"]
            if client == "antigravity"
            else payload["hookSpecificOutput"]["additionalContext"]
        )
        assert "1 built, 1 partly, 1 not built, 1 cut" in msg
        assert "R1" in msg and "R2" in msg
        assert "R3" not in msg and "R4" not in msg


@pytest.mark.req("session-start/sessionstart-prefers-wiki-index-md-over-generated-wiki-index-md-when-both-exist")
def test_sessionstart_prefers_wiki_index_over_generated_wiki_index(tmp_path: Path, capsys) -> None:
    repo = _init_git(tmp_path / "frontdoor")
    (repo / "docs" / "generated" / "wiki").mkdir(parents=True)
    (repo / "docs" / "INDEX.md").write_text("# Docs Routing Front Door\n\nDocs first.\n", encoding="utf-8")
    (repo / "docs" / "generated" / "wiki" / "index.md").write_text("# Docs Generated Wiki\n\nDocs wiki.\n", encoding="utf-8")
    (repo / "wiki").mkdir()
    (repo / "wiki" / "index.md").write_text("# Curated Front Door\n\nStart here.\n", encoding="utf-8")
    (repo / "generated" / "wiki").mkdir(parents=True)
    (repo / "generated" / "INDEX.md").write_text("# Routing Front Door\n\nGenerated first.\n", encoding="utf-8")
    (repo / "generated" / "wiki" / "index.md").write_text("# Generated Only\n\nFallback.\n", encoding="utf-8")

    capsys.readouterr()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    docs_first = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "docs/INDEX.md" in docs_first and "# Docs Routing Front Door" in docs_first

    (repo / "docs" / "INDEX.md").unlink()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    first = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "generated/INDEX.md" in first and "# Routing Front Door" in first
    assert "# Curated Front Door" not in first

    (repo / "generated" / "INDEX.md").unlink()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    ctx = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "wiki/index.md" in ctx and "# Curated Front Door" in ctx
    assert "# Generated Only" not in ctx

    (repo / "wiki" / "index.md").unlink()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    docs_wiki = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "docs/generated/wiki/index.md" in docs_wiki and "# Docs Generated Wiki" in docs_wiki

    (repo / "docs" / "generated" / "wiki" / "index.md").unlink()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    fallback = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "generated/wiki/index.md" in fallback and "# Generated Only" in fallback


def test_sessionstart_caps_oversized_index_and_validates_max_index_bytes(tmp_path: Path, capsys) -> None:
    repo = _init_git(tmp_path / "capped")
    (repo / "docs").mkdir()
    big = "# Big Index\n\n" + "\n".join(f"- item {i}: " + ("x" * 60) for i in range(200)) + "\n"
    (repo / "docs" / "INDEX.md").write_text(big, encoding="utf-8")

    capsys.readouterr()
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    ctx = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "truncated at 8000 bytes; read `docs/INDEX.md`" in ctx
    assert len(ctx.encode("utf-8")) < 8400

    # max_index_bytes: 0 disables truncation
    (repo / "lockstep.yaml").write_text("session_start:\n  max_index_bytes: 0\n", encoding="utf-8")
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 0
    full = json.loads(capsys.readouterr().out)["hookSpecificOutput"]["additionalContext"]
    assert "truncated at" not in full and "item 199:" in full

    # negative / invalid value fails with exit 2
    (repo / "lockstep.yaml").write_text("session_start:\n  max_index_bytes: -5\n", encoding="utf-8")
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 2
    assert "max_index_bytes" in capsys.readouterr().err

    # unknown key in session_start fails closed in both session_start_cli and side_file_problems
    from lockstep.plumbing.side_file import side_file_problems
    (repo / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nsession_start:\n  max_index_byte: 2000\naddons:\n  plan_fidelity:\n    mode: block\n",
        encoding="utf-8",
    )
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 2
    assert "unknown key" in capsys.readouterr().err
    probs = side_file_problems(repo, {})
    assert any("max_index_byte" in p for p in probs)
    assert any("addons.plan-fidelity" in p for p in probs)

    # string boolean in session_start fails closed with exit 2 instead of bool("false") -> True
    (repo / "lockstep.yaml").write_text("schema: lockstep.side.v1\nsession_start:\n  specs: 'false'\n", encoding="utf-8")
    assert session_start_cli(["--client", "claude", "--repo", str(repo)]) == 2
    assert "session_start.specs" in capsys.readouterr().err
    assert any("session_start.specs" in p for p in side_file_problems(repo, {}))
