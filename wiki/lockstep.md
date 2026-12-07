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
  - **Cross-client rule syncing:** `lockstep sync-rules [--config PATH] [--check]` ([sync_rules.py](../src/lockstep/sync_rules.py)) renders one size-capped Markdown instruction file from `~/.config/aes/config.yaml` (falling back to the bundled generic starter [src/lockstep/defaults/core.md](../src/lockstep/defaults/core.md)), expands relative `@file` profile includes, and writes atomically with `.prev` backups across Claude Code, Codex, and Antigravity CLI.
  - **Marked requirement quotes:** documents can quote a requirement with `<!-- lockstep quote: <id> -->...<!-- /lockstep quote -->`; `lockstep check trace` verifies passages and flags `unclosed-quote` <!-- lockstep quote: lockstep-checks/trace-a-marked-quote-matches-its-requirement -->when a start marker has no end marker after it in the same file<!-- /lockstep quote --> ([quotes.py](../src/lockstep/checks/quotes.py)).

## Who uses it

- **Lean AES v2 dogfood consumers:** `dodaf` (PRs `#597`, `#605`, `#612`, `#639`) and `osint-workbench` (PRs `#8`, `#9`, `#16`), both running layout-free `lockstep.yaml`, `generated_wiki`, `file_index`, and `.agents/hooks.json` Antigravity hooks.
- **New repositories:** the Copier starter template in this repository (`uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>`).
- **Pinned legacy consumers (pinned to pre-Trim-Slice-3 SHAs):** `lifelike`, `whygame5`, and `Team-Brains` Project Brain PR runner. Separately, `digimon` (also symlinked locally as `Digimon_for_KG_application`) still carries `.aes/target.yaml` while invoking unpinned `lockstep` / `lockstep-hook` against `main`.

## Boundaries and open integration questions

- Legacy `.aes` / `pcw` / `cog` modules were retired from `main` in Trim Slice 3 (2026-12-05, tag `v0.1.0`); see [audit.md](audit.md) and the [implementation table](../docs/architecture/LOCKSTEP.md#current-mechanisms-and-their-limits) for current gaps and open inconsistencies.
- Implementing `.py` docstrings carry `Implements:` pointers plus synced `Requirement text (generated):` blocks maintained by `lockstep check project` and `PostToolUse` `lockstep refresh` (excluded from line budgets; opt-out via `project: {docstring_text: false}`; `PreToolUse` `context_handover` prose injection retired via `2B` / `Q65`).
- Upward normative editing from docstrings (`docstring_up.py`, retired to tag `v0.1.0`) has no OpenSpec replacement (`Q31`, intentionally deferred under `2B`).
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
| What is checked before committing and merging? | [Whole-tree check](../src/lockstep/check.py), [ship](../src/lockstep/ship.py), [ship spec](../openspec/specs/ship/spec.md), [sync-rules](../src/lockstep/sync_rules.py) |
| What does current status mean? | [Status implementation](../src/lockstep/checks/status.py), [parts report](../src/lockstep/checks/parts.py) |
| Which examples exercise these mechanisms? | [Layout tests](../tests/lockstep/test_lockstep_layout_plan.py), [hook tests](../tests/lockstep/test_lockstep_hook.py), [whole-tree tests](../tests/lockstep/test_lockstep_check.py), [status tests](../tests/lockstep/checks/test_lockstep_check_status.py) |

See [worked assessment](../docs/architecture/LOCKSTEP.md#worked-assessment-the-projection-component) and [AES self-adoption observation](../docs/architecture/LOCKSTEP.md#aes-self-adoption-observation) for the projection component boundary.

## Source-owned component assessment

The following block is generated from the implementing module. Edit its authored
assessment there; measured evidence retains its own observation boundaries.

<!-- lockstep facts: projection-component-wiki -->

Generated from [src/lockstep/doc_projection.py](../src/lockstep/doc_projection.py); edit the source, not this block.

| Field | Value |
| --- | --- |
| docstring | Project declared source-local facts into Markdown; never execute source or repository code.<br><br>Implements: lockstep-checks/declared-source-facts-have-one-authority,<br>    lockstep-checks/invalid-input-is-not-a-pass,<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts,<br>    lockstep-checks/declared-record-arrays-project-as-rows,<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories,<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start<br><br>Requirement text (generated):<br>    lockstep-checks/declared-source-facts-have-one-authority: `lockstep check project` SHALL<br>        generate Markdown fact blocks declared by `projections` in `lockstep.yaml`, each with id,<br>        source, target and fields, with an optional Python symbol. It SHALL read Markdown YAML front<br>        matter, JSON/YAML mapping fields and Python AST descriptions and signatures without<br>        importing or executing source. `--check` SHALL report stale target paths and exit 1 without<br>        writing. Generation SHALL preserve unrelated target content, include a relative source link<br>        (or an HTTP(S) source_base_url link when configured), escape HTML and table delimiters in<br>        projected scalar values, and remain idempotent. Consumers with no recognized OpenSpec<br>        requirement text SHALL project only declared facts, without creating an empty coverage page<br>        or rewriting historical plans.<br>    lockstep-checks/invalid-input-is-not-a-pass: Projection SHALL reject missing sources or fields,<br>        invalid or duplicate marker pairs and paths escaping the repository, including symlinks. It<br>        SHALL validate all declared fact projections before any projection write and report invalid<br>        input with exit 2. Targets SHALL NOT also be sources.<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts: `lockstep refresh` SHALL refresh<br>        declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets<br>        `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and<br>        `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated<br>        Markdown files are edited, as well as keeping implementing `.py` `Requirement text<br>        (generated):` docstring blocks current unless `project.docstring_text` is `false`. `lockstep<br>        init` and the starter template SHALL install it as a PostToolUse hook for Claude Code,<br>        Codex, and Antigravity CLI while preserving existing hooks. It SHALL include `lockstep check<br>        project --check` in the `pre-push` command (migrating any exact earlier generated<br>        `pre-commit` `lockstep` command to `pre-push` so commit hooks stay fast) so edits bypassing<br>        hooks are still checked. Refresh SHALL append one trace per run to a daily projection log<br>        with source/target hashes and rewritten paths. When neither `projections:` nor<br>        `generated_wiki` nor `file_index` nor OpenSpec specs apply, refresh SHALL be a fast no-op.<br>    lockstep-checks/declared-record-arrays-project-as-rows: A projection MAY declare `items` as the<br>        name of a top-level JSON or YAML array. It MAY declare `key`, the name of the field that<br>        identifies each record (default `id`). It MAY declare `link`, one of its fields whose values<br>        are repository-relative paths; that column SHALL render as a relative Markdown link from the<br>        target to the path, and a path that is absolute or climbs out with `..` SHALL fail. Its<br>        `fields` SHALL include that key and identify scalar fields in each record. The projector<br>        SHALL render one escaped Markdown table row per source record in source order and preserve<br>        the source link and markers. Each record SHALL have a distinct nonempty string key and each<br>        selected field SHALL be a non-null scalar. Missing arrays, invalid records, missing fields<br>        and duplicate keys SHALL fail before any target write. The check and installed refresh paths<br>        SHALL apply the same validation and freshness rules as ordinary projections; refresh traces<br>        SHALL record selected array facts and source identity.<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories: A `projections:`<br>        entry in `lockstep.yaml` MAY declare an optional `repo` slug (matching<br>        `^[A-Za-z0-9][A-Za-z0-9._-]*$`, never `..` or path separators) and an optional `ref`<br>        (defaulting to the sibling repository's default remote branch `origin/HEAD`, then<br>        `origin/main`, then `HEAD`). Lockstep SHALL resolve `repo` generically without hardcoded<br>        machine paths—checking `LOCKSTEP_REPO_MAP` (a JSON/YAML slug-to-path mapping or list of<br>        `{id, path}` records), then `LOCKSTEP_REPO_ROOT/&lt;repo&gt;`, then `&lt;repo_parent&gt;/&lt;repo&gt;`—and<br>        read the source file read-only from the committed git ref (or safe relative file when the<br>        sibling is not a git repo). Invalid `repo` slugs, invalid `source` paths, or missing source<br>        files/fields in a present sibling repository SHALL fail closed with exit 2 without writing.<br>        If the sibling repository is absent locally (for example offloaded or in a single-repo<br>        clone), projection and `--check` SHALL skip that entry with an explicit warning rather than<br>        failing or silently claiming it was verified.<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start:<br>        `lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL<br>        translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`,<br>        `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into<br>        Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout<br>        contract (`{"decision": "allow"&#124;"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`).<br>        Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec<br>        prose at edit time (requirement statements live in synced docstrings). `lockstep init` and<br>        the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook<br>        entry (running from the repository root via `cd ..` because Antigravity runs commands in<br>        `.agents/`) while preserving other named hooks, and the template SHALL include a flat<br>        `SessionStart` handler returning `injectSteps` via `lockstep session-start --client<br>        antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).<br><br>Current assessment (agent-authored):<br>    Static source extraction, declared target fan-out, reactive `PostToolUse`<br>    refresh (`generated/wiki/`, `generated/files.md`, and declared `projections:`)<br>    for Claude Code, Codex, and Antigravity CLI, refresh traces, and read-only<br>    staleness comparison are implemented. AES declares this module as the source<br>    for its architecture and wiki assessment blocks. This narrative is an<br>    assessment, not a substitute for measured test or native-host evidence. |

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
