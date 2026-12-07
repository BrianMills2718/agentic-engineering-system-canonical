---
type: Topic
title: Lockstep
description: Navigate Lockstep purpose, planned behavioral structure, source-local context, implementation and evidence
status: current
last_checked: 2026-12-06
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
[lockstep-checks](../openspec/specs/lockstep-checks/spec.md),
[lockstep-guard](../openspec/specs/lockstep-guard/spec.md), and
[ship](../openspec/specs/ship/spec.md).

## What it is

- One config file (`lockstep.yaml`) and one package (`src/lockstep/`) covering:
  - **OpenSpec traceability & wiki:** `lockstep check trace`, `sources`, `test-first`, `changed`, `docmeta`, `suppressions`, `maintainability`, `project`, `status`, `show`, `generated/wiki/` (one navigational page per capability), and `generated/files.md` (`file_index: true`).
  - **Architecture contracts:** `lockstep check arch gen|check` turns LikeC4 (`model.c4`) arrows into `.importlinter` contracts.
  - **Reactive hooks & guard (`lockstep-hook`, `lockstep refresh`):** wired for Claude Code (`.claude/settings.json`), Codex (`.codex/hooks.json`), and Antigravity CLI (`.agents/hooks.json`). In lean layout-free repos, `PreToolUse` refuses direct edits to `generated/` and `<!-- lockstep facts: -->` blocks without blocking normal `.py` edits mid-turn, while `PostToolUse` keeps `generated/wiki/`, `generated/files.md`, and declared `projections:` current automatically. Repos opting into `layout:` rows also guard unplanned files under `governed:` folders and scaffold pointer-only stubs via `lockstep layout`.
  - **Merge & plan execution:** `ship` runs local checks, inline `## Prior art` (`lockstep check prior-art`), optional hidden acceptance (`lockstep accept`, `lockstep run-plan`), and public `publish-checker` privacy verification before merging. `planning.gate` and `one_page_plans` default to `off` (opt-in).
  - **Marked requirement quotes:** documents can quote a requirement with `<!-- lockstep quote: <id> -->...<!-- /lockstep quote -->`; `lockstep check trace` verifies passages and flags `unclosed-quote` <!-- lockstep quote: lockstep-checks/trace-a-marked-quote-matches-its-requirement -->when a start marker has no end marker after it in the same file<!-- /lockstep quote --> ([quotes.py](../src/lockstep/checks/quotes.py)).

## Who uses it

- **Lean AES v2 dogfood consumers:** `dodaf` (PRs `#597`, `#605`, `#612`, `#639`) and `osint-workbench` (PRs `#8`, `#9`, `#16`), both running layout-free `lockstep.yaml`, `generated_wiki`, `file_index`, and `.agents/hooks.json` Antigravity hooks.
- **New repositories:** the Copier starter template in this repository (`uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>`).
- **Pinned legacy consumers (pinned to pre-Trim-Slice-3 SHAs):** `lifelike`, `whygame5`, and `Team-Brains` Project Brain PR runner (`brain-pr-runner/install.sh`). Separately, `digimon` and `Digimon_for_KG_application` still carry `.aes/target.yaml` while invoking unpinned `lockstep` / `lockstep-hook` against `main`.

## Boundaries and open integration questions

- Legacy `.aes` / `pcw` / `cog` modules were retired from `main` in Trim Slice 3 (2026-12-05, tag `v0.1.0`); see [audit.md](audit.md) and the [implementation table](../docs/architecture/LOCKSTEP.md#current-mechanisms-and-their-limits) for current gaps and open inconsistencies.
- Layout/wiki/index repositories currently keep pointer-only `Implements:` docstrings (`write_text=False` in `checks/project.py`), while `PreToolUse` `context_handover` injects requirement prose at edit time; whether to invert this back to docstring sync is open (`Q65`).
- Upward normative editing from docstrings (`docstring_up.py`, retired to tag `v0.1.0`) has no OpenSpec replacement (`Q31`, `Q65`).
- Company Planning's validator is the single plan checker; `lockstep plan check` and `ship` both call it when enabled (`planning.gate` defaults to `off`).

## Source-local document projections

Descriptions, lifecycle fields, Python interfaces and native evidence values
can be declared once and projected into marked wiki/document sections. See the
[declaration and installed hook/check path](../README.md#project-source-owned-facts)
and the [source-local facts specification](../openspec/specs/lockstep-checks/spec.md).

## Read the mechanisms and their evidence

| Question | Source |
| --- | --- |
| How are files and behavior planned and indexed? | [Checks spec](../openspec/specs/lockstep-checks/spec.md), [layout adapter](../src/lockstep/layout_plan.py), [wiki/file index](../src/lockstep/layout_wiki.py), [scaffold](../src/lockstep/scaffold.py) |
| How do guards and post-edit refreshes run across clients? | [Guard spec](../openspec/specs/lockstep-guard/spec.md), [hook](../src/lockstep/hook.py), [fact projector](../src/lockstep/doc_projection.py), [init](../src/lockstep/init_repo.py) |
| What is checked before committing and merging? | [Whole-tree check](../src/lockstep/check.py), [ship](../src/lockstep/ship.py), [ship spec](../openspec/specs/ship/spec.md) |
| What does current status mean? | [Status implementation](../src/lockstep/checks/status.py), [replay](../src/lockstep/replay.py) |
| Which examples exercise these mechanisms? | [Layout tests](../tests/lockstep/test_lockstep_layout_plan.py), [hook tests](../tests/lockstep/test_lockstep_hook.py), [whole-tree tests](../tests/lockstep/test_lockstep_check.py), [status tests](../tests/lockstep/checks/test_lockstep_check_status.py) |

See [worked assessment](../docs/architecture/LOCKSTEP.md#worked-assessment-the-projection-component) and [AES self-adoption observation](../docs/architecture/LOCKSTEP.md#aes-self-adoption-observation) for the projection component boundary.

## Source-owned component assessment

The following block is generated from the implementing module. Edit its authored
assessment there; measured evidence retains its own observation boundaries.

<!-- lockstep facts: projection-component-wiki -->

Generated from [src/lockstep/doc_projection.py](../src/lockstep/doc_projection.py); edit the source, not this block.

| Field | Value |
| --- | --- |
| docstring | Project declared source-local facts into Markdown; never execute source or repository code.<br><br>Implements: lockstep-checks/declared-source-facts-have-one-authority,<br>    lockstep-checks/invalid-input-is-not-a-pass,<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts,<br>    lockstep-checks/declared-record-arrays-project-as-rows,<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories,<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start<br><br>Current assessment (agent-authored):<br>    Static source extraction, declared target fan-out, reactive `PostToolUse`<br>    refresh (`generated/wiki/`, `generated/files.md`, and declared `projections:`)<br>    for Claude Code, Codex, and Antigravity CLI, refresh traces, and read-only<br>    staleness comparison are implemented. AES declares this module as the source<br>    for its architecture and wiki assessment blocks. This narrative is an<br>    assessment, not a substitute for measured test or native-host evidence. |

<!-- /lockstep facts: projection-component-wiki -->

## Install the planning validator on a clean Linux account

Install Lockstep in a Python environment and set `SHIP_VALIDATOR_PYTHON` to that environment's Python. It must import `jsonschema` and `pydantic`. Set `planning.validator.repo` and its branch `ref` in the consumer's default branch at origin. Git needs read access to the selected Company Planning source and to the Representation Router source that publishes `schemas/typed-graph.schema.json`.

For a new account, set `ROUTER_REPO` to the authorized Representation Router Git clone URL and `ROUTER_REVISION` to a trusted commit of that source. Install its schema directory under the account's data directory:

```bash
router="${XDG_DATA_HOME:-$HOME/.local/share}/lockstep/representation-router"
mkdir -p "$(dirname "$router")"
git clone --filter=blob:none --sparse "$ROUTER_REPO" "$router"
git -C "$router" sparse-checkout set schemas
git -C "$router" checkout --detach "$ROUTER_REVISION"
export SHIP_TYPED_GRAPH_SCHEMA="$router/schemas/typed-graph.schema.json"
lockstep plan check --repo "$CONSUMER"
```

Here `CONSUMER` is the repository containing the planning package. Keep the export in the environment used by `ship` as well. Both commands pass the same schema to the validator, including on a freshness retry. Existing installations that omit the variable continue to use their validator's default location.
