"""Tests for `lockstep check docs`: standard docs layout, clean docs/architecture/, software wiki/ ban, relative links, and governed Status:."""

from pathlib import Path
import subprocess

import pytest

from lockstep.checks_cli import run


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_clean_repo(tmp_path: Path) -> Path:
    """Create a minimal git repo that satisfies every default `lockstep check docs` rule."""
    _write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\n")
    _write(tmp_path, "docs/GOAL.md", "# Goal\n\nSee [architecture](architecture/arc42.md#overview).\n")
    _write(tmp_path, "docs/architecture/arc42.md", "# Architecture\n\nSee [model](model.c4) and [decisions](../decisions/DECISIONS.md).\n")
    _write(tmp_path, "docs/architecture/model.c4", "model {}\n")
    _write(tmp_path, "docs/decisions/DECISIONS.md", "# Decisions\n")
    _write(tmp_path, "docs/REVIEW_BRIEF.md", "# Review Brief\n")
    _write(tmp_path, "README.md", "# Demo\n\nRead [Goal](docs/GOAL.md) or visit [example](https://example.invalid).\n")
    _write(tmp_path, "AGENTS.md", "# Agents\n\nSee [decisions](docs/decisions/).\n")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return tmp_path


@pytest.mark.req("check-docs/missing-required-doc-or-extra-architecture-file-blocks-under-checks-docs-block")
def test_missing_required_doc_and_extra_architecture_file_block(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    assert run(["docs", "--repo", str(repo)]) == 0
    assert "RESULT docs findings=0 exit=0" in capsys.readouterr().out

    (repo / "docs/REVIEW_BRIEF.md").unlink()
    _write(repo, "docs/architecture/EXTRA.md", "# Ad-hoc doc\n")
    _write(repo, "docs/decisions/0001-old.md", "# Legacy ADR\n")
    _write(repo, "docs/planning/open-questions.json", '{"questions": []}\n')
    _write(repo, "docs/planning/shadow-plan.md", "# Shadow plan\n")
    _write(repo, "docs/model/glossary.yaml", "schema: lockstep.glossary.v1\nterms: {}\n")
    _write(repo, "docs/model/essay.md", "# Duplicate prose essay\n")
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  clean_folders:\n"
        "    docs/planning: [open-questions.json]\n    docs/model: ['*.yaml', '*.json']\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "missing_required_doc" in out and "docs/REVIEW_BRIEF.md" in out
    assert "extra_architecture_doc" in out and "docs/architecture/EXTRA.md" in out
    assert "extra_decision_doc" in out and "docs/decisions/0001-old.md" in out
    assert "extra_folder_doc" in out and "docs/planning/shadow-plan.md" in out and "docs/model/essay.md" in out

    # Explicit opt-in via docs.architecture_allow_extra + docs.decisions_allow_extra + clean_folders + restoring REVIEW_BRIEF passes.
    _write(repo, "docs/REVIEW_BRIEF.md", "# Review Brief\n")
    (repo / "docs/planning/shadow-plan.md").unlink()
    (repo / "docs/model/essay.md").unlink()
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  architecture_allow_extra: [EXTRA.md]\n"
        "  decisions_allow_extra: [0001-old.md]\n  clean_folders:\n    docs/planning: [open-questions.json]\n    docs/model: ['*.yaml', '*.json']\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    assert "RESULT docs findings=0 exit=0" in capsys.readouterr().out

    # Invalid docs config exits 2.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  repo_kind: hybrid\n")
    assert run(["docs", "--repo", str(repo)]) == 2
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  clean_folders: [not-a-dict]\n")
    assert run(["docs", "--repo", str(repo)]) == 2


@pytest.mark.req("check-docs/hand-maintained-wiki-blocks-in-a-software-repo-and-is-allowed-in-a-research-repo")
def test_wiki_forbidden_in_software_repo_and_allowed_in_research_repo(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(repo, "wiki/index.md", "# Stale Wiki\n")
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "wiki_in_software_repo" in out and "wiki/index.md" in out and "repo_kind: research" in out

    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  repo_kind: research\n")
    assert run(["docs", "--repo", str(repo)]) == 0
    assert "RESULT docs findings=0 exit=0" in capsys.readouterr().out


@pytest.mark.req("check-docs/broken-relative-markdown-link-blocks-while-valid-links-and-fenced-examples-pass")
def test_broken_relative_markdown_link_blocks_while_valid_and_fenced_pass(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(
        repo,
        "docs/GOAL.md",
        "# Goal\n\n"
        "Valid: [arc42](architecture/arc42.md#section-1).\n"
        "Inline code ignored: `[fake](missing_inline.md)`.\n"
        "Broken: [missing](../openspec/specs/missing/spec.md).\n\n"
        "```md\n[fenced](missing_fenced.md)\n```\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "broken_link" in out and "docs/GOAL.md" in out and "../openspec/specs/missing/spec.md" in out
    assert "missing_inline.md" not in out and "missing_fenced.md" not in out

    # Disabling check_links via lockstep.yaml passes cleanly.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  check_links: false\n")
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Re-enabling check_links and fixing the link also passes cleanly.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\n")
    _write(repo, "docs/GOAL.md", "# Goal\n\nValid: [arc42](architecture/arc42.md#section-1).\n")
    assert run(["docs", "--repo", str(repo)]) == 0


@pytest.mark.req("check-docs/governed-behavior-module-without-status-line-blocks-until-status-is-added")
def test_governed_behavior_module_requires_status_docstring(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ngoverned:\n  - src/pkg/\n")
    _write(repo, "src/pkg/__init__.py", '"""Package marker."""\n')
    _write(repo, "src/pkg/feature.py", '"""Does a feature without status.\n\nImplements: feature/req\n"""\n')
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "missing_status" in out and "src/pkg/feature.py" in out and "__init__.py" not in out

    # warn mode warns and exits 0; off skips.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: warn\ngoverned:\n  - src/pkg/\n")
    assert run(["docs", "--repo", str(repo)]) == 0
    assert "warning: docs failed" in capsys.readouterr().out

    # Adding Status: passes under block.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ngoverned:\n  - src/pkg/\n")
    _write(repo, "src/pkg/feature.py", '"""Does a feature.\n\nStatus: Active; runs feature cleanly.\n\nImplements: feature/req\n"""\n')
    assert run(["docs", "--repo", str(repo)]) == 0


def test_docs_check_defaults_to_off_for_legacy_repos(tmp_path, capsys):
    _write(tmp_path, "lockstep.yaml", "schema: lockstep.side.v1\n")
    assert run(["docs", "--repo", str(tmp_path)]) == 0
    assert "docs: skipped (off)" in capsys.readouterr().out


@pytest.mark.req("check-docs/modified-governed-code-without-status-update-or-attestation-blocks-until-reviewed")
def test_modified_governed_code_requires_status_review_or_attestation(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  require_status_review: true\ngoverned:\n  - src/pkg/\n",
    )
    _write(repo, "src/pkg/__init__.py", '"""Package."""\n')
    _write(repo, "src/pkg/feature.py", '"""Feature.\n\nStatus: Active; initial behavior.\n"""\n\ndef run():\n    return 1\n')
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], check=True)
    subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "feat/change"], check=True)

    # Docstring-only change (e.g. Requirement text sync) does not trigger status_not_reviewed.
    _write(
        repo,
        "src/pkg/feature.py",
        '"""Feature.\n\nStatus: Active; initial behavior.\n\nRequirement text (generated):\n    synced\n"""\n\ndef run():\n    return 1\n',
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Real code change without updating Status: blocks with status_not_reviewed.
    _write(repo, "src/pkg/feature.py", '"""Feature.\n\nStatus: Active; initial behavior.\n"""\n\ndef run():\n    return 2\n')
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "status_not_reviewed" in out and "src/pkg/feature.py" in out

    # Attesting a DIFFERENT file does NOT bypass src/pkg/feature.py.
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm",
         "refactor: adjust return value\n\nStatus-unchanged: other.py — unrelated refactor without behavior change"],
        check=True,
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    assert "status_not_reviewed" in capsys.readouterr().out

    # Matching per-file Status-unchanged: attestation (3+ words) in commit message passes cleanly.
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-qm",
         "chore: attest status\n\nStatus-unchanged: feature.py — internal return tweak without user-facing behavior change"],
        check=True,
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Hyphenated filename attestation works and blanket `all` is NOT accepted as a bypass.
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True)
    _write(repo, "src/pkg/my-mod.py", '"""Hyphen mod.\n\nStatus: Active; initial.\n"""\n\ndef run():\n    return 1\n')
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "add hyphen mod"], check=True)
    subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "feat/hyphen-edit", "main"], check=True)
    _write(repo, "src/pkg/my-mod.py", '"""Hyphen mod.\n\nStatus: Active; initial.\n"""\n\ndef run():\n    return 2\n')
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm",
         "refactor: hyphen tweak\n\nStatus-unchanged: all — trying blanket bypass should fail"],
        check=True,
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-qm",
         "chore: attest hyphen\n\nStatus-unchanged: my-mod.py — internal tweak without user-facing behavior change"],
        check=True,
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Updating Status: directly also passes without needing Status-unchanged:.
    subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "feat/updated", "main"], check=True)
    _write(repo, "src/pkg/feature.py", '"""Feature.\n\nStatus: Active; returns 2 now.\n"""\n\ndef run():\n    return 2\n')
    assert run(["docs", "--repo", str(repo)]) == 0


@pytest.mark.req("check-docs/ungrounded-human-follow-up-blocks-while-linked-or-runtime-action-passes")
def test_human_followups_require_grounded_link_or_runtime_action(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(
        repo,
        "docs/GOAL.md",
        "# Goal\n\n## Human Follow-Ups (Tracked, Non-Blocking)\n\n"
        "- Pick one project from the Track 3 shortlist.\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "ungrounded_human_followup" in out and "docs/GOAL.md:5" in out

    # Linking a nonexistent file fails closed via broken_link.
    _write(
        repo,
        "docs/GOAL.md",
        "# Goal\n\n## Human Follow-Ups\n\n"
        "- Pick one project from the [shortlist](planning/missing.md).\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    assert "broken_link" in capsys.readouterr().out

    # Grounding with an existing relative file, external URL, [runtime-action], or None passes cleanly.
    _write(repo, "docs/planning/shortlist.md", "# Shortlist\n")
    _write(
        repo,
        "docs/GOAL.md",
        "# Goal\n\n## Human Follow-Ups\n\n"
        "- Pick one project from the\n  [shortlist](planning/shortlist.md).\n"
        "- Track rollout in [Example PLAN](https://github.com/example/repo/blob/main/docs/PLAN.md).\n"
        "- [runtime-action] Inspect the live 7-day digest before raising concurrency.\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    assert "RESULT docs findings=0 exit=0" in capsys.readouterr().out

    # Opt-out via committed lockstep.yaml setting passes; non-boolean exits 2.
    _write(repo, "docs/GOAL.md", "# Goal\n\n## Human Follow-Ups\n\n- Unlinked item.\n")
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  check_human_followups: false\n")
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  check_human_followups: maybe\n")
    assert run(["docs", "--repo", str(repo)]) == 2


@pytest.mark.req("check-docs/silent-trace-off-with-specs-blocks-until-trace-blocks-or-off-reason-is-recorded")
def test_silent_trace_off_blocks_when_specs_exist(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(repo, "openspec/specs/demo/spec.md", "# Demo\n\n### Requirement: Demo\nDo demo.\n")
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\n")
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "silent_trace_off" in out and "lockstep.yaml" in out

    # Enabling checks.trace: block passes.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\n  trace: block\n")
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Recording an explicit committed trace.off_reason passes.
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\n  trace: off\ntrace:\n  off_reason: shell-only repo\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Opting out via committed docs.check_spec_trace_active: false passes; non-boolean exits 2.
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\ndocs:\n  check_spec_trace_active: false\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nprofile: lean\nchecks:\n  docs: block\ndocs:\n  check_spec_trace_active: maybe\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 2


@pytest.mark.req("check-docs/uncovered-architecture-module-blocks-until-documented-excluded-or-disabled")
def test_glossary_coverage_blocks_uncovered_architecture_module(tmp_path, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(
        repo,
        "docs/architecture/model.c4",
        "model {\n"
        "  a = component 'Existing' { metadata { python 'pkg.existing_mod' } }\n"
        "  b = component 'New pipeline' { metadata { python 'pkg.new_pipeline' } }\n"
        "}\n",
    )
    _write(repo, "docs/reference/glossary.md", "# Glossary\n\n| Existing | Owning: `src/pkg/existing_mod.py` |\n")

    # Negative control: uncovered architecture module blocks with undocumented_glossary_module.
    assert run(["docs", "--repo", str(repo)]) == 1
    out = capsys.readouterr().out
    assert "undocumented_glossary_module" in out and "pkg.new_pipeline" in out and "existing_mod" not in out

    # Excluding via committed docs.glossary_exclude passes cleanly.
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  glossary_exclude: [pkg.new_pipeline]\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Documenting the module in docs/reference/glossary.md passes without exclude.
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks:\n  docs: block\n")
    _write(
        repo,
        "docs/reference/glossary.md",
        "# Glossary\n\n| Existing | `src/pkg/existing_mod.py` |\n| New | `src/pkg/new_pipeline.py` |\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()

    # Missing explicit docs.glossary_path fails closed with missing_glossary.
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  glossary_path: docs/model/missing.yaml\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 1
    assert "missing_glossary" in capsys.readouterr().out

    # Disabling via docs.check_glossary_coverage: false passes; invalid config exits 2.
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  check_glossary_coverage: false\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 0
    capsys.readouterr()
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  check_glossary_coverage: maybe\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 2
    capsys.readouterr()
    _write(
        repo,
        "lockstep.yaml",
        "schema: lockstep.side.v1\nchecks:\n  docs: block\ndocs:\n  glossary_path: ../outside.md\n",
    )
    assert run(["docs", "--repo", str(repo)]) == 2


@pytest.mark.req("check-docs/review-covers-one-module-at-its-reviewed-version")
@pytest.mark.parametrize("method", ["status", "commit", "proposal"])
def test_status_review_expires_after_another_code_edit(tmp_path, method, capsys):
    repo = _make_clean_repo(tmp_path)
    _write(repo, "lockstep.yaml", "schema: lockstep.side.v1\nchecks: {docs: block}\ndocs: {require_status_review: true}\ngoverned: [src/pkg/]\n")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True)

    module = "src/pkg/export.py"
    proposal = "openspec/changes/export/proposal.md"
    reason = "Status-unchanged: export.py — copy preserves all rows"
    original = '"""Export.\n\nStatus: All rows.\n"""\n\ndef export(rows):\n    return list(rows)\n'
    _write(repo, module, original)
    git("add", ".")
    git("commit", "-qm", "base")
    git("switch", "-qc", "feature")
    revised = original.replace("list(rows)", "rows.copy()")
    if method == "status":
        revised = revised.replace("All rows.", "All rows across pages.")
    elif method == "proposal":
        _write(repo, proposal, reason + "\n")
    _write(repo, module, revised)
    git("add", ".")
    git("commit", "-qm", reason if method == "commit" else "review")
    assert run(["docs", "--repo", str(repo)]) == 0
    _write(repo, module, revised.replace("Export.", "Export records."))
    assert run(["docs", "--repo", str(repo)]) == 0
    _write(repo, module, revised.replace("rows.copy()", "rows[:2]"))
    if method == "proposal":
        _write(repo, proposal, reason + "\nUnrelated note.\n")
    assert run(["docs", "--repo", str(repo)]) == 1
    git("commit", "-qam", "truncate on page boundary")
    assert run(["docs", "--repo", str(repo)]) == 1
    assert "status_not_reviewed" in capsys.readouterr().out
    _write(repo, module, revised.replace("rows.copy()", "rows[:2]").replace("All rows", "Only visible rows"))
    assert run(["docs", "--repo", str(repo)]) == 0


@pytest.mark.req("check-docs/review-covers-one-module-at-its-reviewed-version")
def test_short_review_name_must_identify_one_governed_module(tmp_path):
    from lockstep.checks_domain.check_docs import _review_targets

    repo = _make_clean_repo(tmp_path)
    modules = {"src/a/export.py", "src/b/export.py"}
    _write(repo, "openspec/changes/report/proposal.md",
           "Status-unchanged: export.py — ambiguous filename here\n"
           "Status-unchanged: export — ambiguous stem here\n"
           "Status-unchanged: src/a/export.py — review the specific file\n")
    assert set(_review_targets(repo, "HEAD", modules)) == {"src/a/export.py"}


@pytest.mark.req("check-docs/review-covers-one-module-at-its-reviewed-version")
def test_fenced_examples_do_not_attest_to_status(tmp_path):
    from lockstep.checks_domain.check_docs import _review_targets

    repo = _make_clean_repo(tmp_path)

    def git(*args):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True)

    git("commit", "-qm", "base")
    git("switch", "-qc", "feature")
    modules = {"src/pkg/export.py", "src/pkg/summary.py"}
    _write(repo, "openspec/changes/export/proposal.md",
           "```text\nStatus-unchanged: export.py — example of the format\n```\n"
           "Status-unchanged: summary.py — counts still include every match\n")
    assert set(_review_targets(repo, "main", modules)) == {"src/pkg/summary.py"}
    git("add", ".")
    git("commit", "-qm", "proposal")
    assert set(_review_targets(repo, "main", modules)) == {"src/pkg/summary.py"}
