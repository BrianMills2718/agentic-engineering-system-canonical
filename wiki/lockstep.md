---
type: Topic
title: Lockstep
description: Navigate Lockstep purpose, planned behavioral structure, source-local context, implementation and evidence
status: current
last_checked: 2026-12-18
---

# Lockstep

Start with the [component architecture](../docs/architecture/LOCKSTEP.md): why
Lockstep exists, planned behavioral units and typed seams, what moves down into
code and up into evidence, source ownership, and current implementation limits.
This wiki page is navigation; the architecture, specifications and recorded
observations retain their own roles.

Lockstep helps autonomous coding agents keep specifications, code, tests,
architecture contracts, and derived documentation aligned. Code lives in
[src/lockstep/](../src/lockstep/__init__.py) (the legacy `pcw` / `.aes` / `cog`
engine retired from `main` in Trim Slice 3 behind tag `v0.1.0`); required
behavior lives in
[check-layout](../openspec/specs/check-layout/spec.md) (and sibling 1-behavior check specs),
[edit-guard](../openspec/specs/edit-guard/spec.md), and
[ship-merge](../openspec/specs/ship-merge/spec.md).

## What it is

- One config file (`lockstep.yaml`) and one package (`src/lockstep/`) covering:
  - **OpenSpec traceability & wiki:** `lockstep check trace`, `sources`, `test-first`, `changed`, `docmeta`, `suppressions`, `maintainability`, `project`, `status`, `show`, `generated/wiki/` (one navigational page per capability), and `generated/files.md` (`file_index: true`).
  - **Architecture contracts:** `lockstep check arch gen|check` turns LikeC4 (`model.c4`) arrows into `.importlinter` contracts.
  - **Reactive hooks & guard (`lockstep-hook`, `lockstep refresh`):** wired for Claude Code (`.claude/settings.json`), Codex (`.codex/hooks.json`), and Antigravity CLI (`.agents/hooks.json`). In lean layout-free repos, `PreToolUse` refuses direct edits to `generated/` and `<!-- lockstep facts: -->` blocks without blocking normal `.py` edits mid-turn, while `PostToolUse` keeps `generated/wiki/`, `generated/files.md`, and declared `projections:` current automatically. Repos opting into `layout:` rows also guard unplanned files under `governed:` folders and scaffold pointer-only stubs via `lockstep layout`.
  - **Merge & plan execution:** `ship` runs local checks, inline `## Prior art` (`lockstep check prior-art`), optional hidden acceptance (`lockstep accept`, `lockstep run-plan`), and public `publish-checker` privacy verification before merging. `planning.gate` and `one_page_plans` default to `off` (opt-in).
  - **Marked requirement quotes:** documents can quote a requirement with `<!-- lockstep quote: <id> -->...<!-- /lockstep quote -->`; `lockstep check trace` verifies passages and flags `unclosed-quote` <!-- lockstep quote: check-trace/trace-a-marked-quote-matches-its-requirement -->when a start marker has no end marker after it in the same file<!-- /lockstep quote --> ([check_trace.py](../src/lockstep/checks_domain/check_trace.py)).

## Who uses it

- **Lean AES v2 dogfood consumers:** `dodaf` (PRs `#597`, `#605`, `#612`, `#639`) and `osint-workbench` (PRs `#8`, `#9`, `#16`), both running layout-free `lockstep.yaml`, `generated_wiki`, `file_index`, and `.agents/hooks.json` Antigravity hooks.
- **New repositories:** the Copier starter template in this repository (`uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>`).
- **Pinned legacy consumers (pinned to pre-Trim-Slice-3 SHAs):** `lifelike`, `whygame5`, and `Team-Brains` Project Brain PR runner. Separately, `digimon` (also symlinked locally as `Digimon_for_KG_application`) still carries `.aes/target.yaml` while invoking unpinned `lockstep` / `lockstep-hook` against `main`.

## Boundaries and open integration questions

- Legacy `.aes` / `pcw` / `cog` modules were retired from `main` in Trim Slice 3 (2026-12-05, tag `v0.1.0`); see [audit.md](audit.md) and the [implementation table](../docs/architecture/LOCKSTEP.md#current-mechanisms-and-their-limits) for current gaps and open inconsistencies.
- Implementing `.py` docstrings carry `Implements:` pointers plus synced `Requirement text (generated):` blocks maintained by `lockstep check project` and `PostToolUse` `lockstep refresh` (excluded from line budgets; opt-out via `project: {docstring_text: false}`; `PreToolUse` `context_handover` prose injection retired via `2B` / `Q65`).
- Upward normative editing from docstrings (`docstring_up.py`, retired to tag `v0.1.0`) has no OpenSpec replacement (`Q31`, intentionally deferred under `2B`).
- Company Planning's validator (`lockstep plan check` and the `ship` planning gate) was retired on 2026-12-11 (PR `#1277`; work-units at git `786ab0cd6`). `planning.gate` remains only as a default-`off` compatibility knob for `lockstep check changed` plan-size checks.

## Source-local document projections

Descriptions, lifecycle fields, Python interfaces and native evidence values
can be declared once and projected into marked wiki/document sections. See the
[declaration and installed hook/check path](../README.md#project-source-owned-facts)
and the [source-local facts specification](../openspec/specs/project-facts/spec.md).

## Read the mechanisms and their evidence

| Question | Source |
| --- | --- |
| How are files and behavior planned and indexed? | [Layout spec](../openspec/specs/check-layout/spec.md), [layout adapter](../src/lockstep/plumbing/layout_io.py), [wiki/file index](../src/lockstep/checks_domain/project_wiki.py), [scaffold](../src/lockstep/checks_domain/layout_scaffold.py) |
| How do guards and post-edit refreshes run across clients? | [Guard spec](../openspec/specs/edit-guard/spec.md), [edit guard](../src/lockstep/guard_domain/edit_guard.py), [fact projector](../src/lockstep/checks_domain/project_facts.py), [init](../src/lockstep/guard_domain/init_repo.py) |
| What is checked before committing and merging? | [Whole-tree check](../src/lockstep/checks_domain/check_layout.py), [ship](../src/lockstep/ship_domain/ship_merge.py), [ship spec](../openspec/specs/ship-merge/spec.md) |
| What does current status mean? | [Status implementation](../src/lockstep/checks_domain/status_report.py), [show & parts report](../src/lockstep/checks_domain/check_show.py) |
| Which examples exercise these mechanisms? | [Layout tests](../tests/lockstep/test_lockstep_layout_plan.py), [hook tests](../tests/guard/test_edit_guard.py), [whole-tree tests](../tests/checks/test_check_layout.py), [status tests](../tests/checks/test_status_report.py) |

See [worked assessment](../docs/architecture/LOCKSTEP.md#worked-assessment-the-projection-component) and [AES self-adoption observation](../docs/architecture/LOCKSTEP.md#aes-self-adoption-observation) for the projection component boundary.

## Source-owned component assessment

The following block is generated from the implementing module. Edit its authored
assessment there; measured evidence retains its own observation boundaries.

<!-- lockstep facts: projection-component-wiki -->

Generated from [src/lockstep/checks_domain/project_facts.py](../src/lockstep/checks_domain/project_facts.py); edit the source, not this block.

| Field | Value |
| --- | --- |
| description | Project declared source-local facts into Markdown; never execute source or repository code. |

<!-- /lockstep facts: projection-component-wiki -->
