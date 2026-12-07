---
description: Lockstep plans linked behavioral structure and projects normative intent and observed status between code and documentation
status: current
---

# Lockstep: planned behavior at the point of implementation

Status: component architecture and implementation account, checked against source on
2026-12-06. This document explains the component; it does not certify every consumer
or make a new behavior requirement. The normative boundary is
[SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md), especially AES-SYS-006, AES-CTX-002,
AES-CTX-004 and AES-POL-002. The current lean AES v2 boundary is in
[next.goal.md](../planning/next.goal.md); open inconsistencies are tracked in
[wiki/audit.md](../../wiki/audit.md).

## Why it exists

Lockstep helps autonomous coding agents implement intended behavior effectively.
An agent should encounter the behavior, its boundaries and how it will be judged
where it writes the code, rather than reconstructing intent from distant documents.
Lockstep is the planning-and-checking component of AES; coding agents and Project
Brains consume it. AES also includes the feedback loop and policy layer.

<!-- lockstep quote: lockstep-checks/lockstep-governs-its-own-package -->Its opinionated approach starts with planned structure: name the behavioral units,
the files that hold them, their public typed seams, the requirements they implement
and the tests or other checks that establish success. Then implement inside those
boundaries.<!-- /lockstep quote --> The linked chain is requirement → success criterion → proving test or
check → file → symbol. A file list alone does not express the intended approach;
a working test alone does not establish that the right behavior was chosen.

This is the architectural intent, not an automatic decomposition algorithm. A
planning agent or person supplies the decomposition. Current layout rows can name
multiple requirements per file and make typed exports optional; Lockstep does not
require one function or one file per behavioral unit. (The stronger legacy
one-behavior/one-file `behavior_check.py` retired from `main` in Trim Slice 3
behind tag `v0.1.0`.) The precise current layout contract
is [OpenSpec plus layout](../../openspec/specs/lockstep-checks/spec.md).

## A concrete example

**Illustrative password-reset example, not an implemented fixture or an additional
requirement:** a plan could separate requesting a reset token from consuming it.
It would name the two behavioral contracts, typed public entry points, source
files and tests. A criterion might say that an expired token cannot change a
password, with a test that demonstrates that refusal. Before implementing the
consumer, the agent sees that contract beside its code. Changing the expiry rule
is an intent change that must be reflected in the owning requirement and its
checks, not merely in an isolated implementation comment.

## What moves down and what moves up

Requirements, scenarios, criteria and declared signatures move **down** into
source-local context. <!-- lockstep quote: lockstep-checks/lockstep-governs-its-own-package -->In the layout route, OpenSpec owns behavior and
`lockstep.yaml` owns file purpose, requirement links, test paths and optional
exports.<!-- /lockstep quote --> [layout_plan.py](../../src/lockstep/layout_plan.py) adapts those records;
[scaffold.py](../../src/lockstep/scaffold.py) creates missing planned Python files
with `Implements:` stubs, and [checks/project.py](../../src/lockstep/checks/project.py)
plus `PostToolUse` `lockstep refresh` sync concise `Requirement text (generated):`
blocks directly into implementing `.py` docstrings (opt-out via
`project: {docstring_text: false}`). Existing files are preserved. The
[edit hook](../../src/lockstep/hook.py) guards derived targets, `document_homes:`,
and optional planned boundaries; the [whole-tree check](../../src/lockstep/check.py) judges
changes before a consumer commits them. These are separate control boundaries.

Implementation links and observed test outcomes move **up** into reports.
[status.py](../../src/lockstep/checks/status.py) recomputes requirement-to-symbol
and scenario-to-test links; it reads test outcomes only when the retained run says
it belongs to the current commit and a clean tree. The
[projection specification](../../openspec/specs/lockstep-checks/spec.md)
defines these reports. An evidence-bound report is different from a synchronized
status block in every docstring; the latter has not been demonstrated here.

Upward normative editing from docstrings (`docstring_up.py` and `change_log.py`
for legacy `.aes/target.yaml` cog copies) retired from `main` in Trim Slice 3
(2026-12-05, tag `v0.1.0`). No OpenSpec upward-edit or upward code-docstring
status sync currently exists (`Q31`, intentionally out of scope under settled `Q65` / `2B`;
see [wiki/audit.md](../../wiki/audit.md)).

## Source ownership and document roles

A requirement belongs in its normative source. A module or document description
belongs with that artifact; declared copies can be generated elsewhere. A test
outcome belongs in recorded evidence. A derived wiki page or report is a way to
read these sources, not another place to decide their truth.

The [wiki page](../../wiki/lockstep.md) is the navigation route to this architecture,
code, specifications and evidence. A review website or acceptance page lets a
person inspect a bounded implementation outcome. It does not replace the wiki's
navigation role or the underlying requirement and evidence authorities.

Keep lifecycle states distinct: accepted intent describes what should hold;
implementation describes the current mechanism; observations describe what was
actually exercised; an open gap records a difference; history preserves a
superseded decision or run. A completed implementation task does not by itself
turn a gap or an unobserved claim into a pass.

## Current mechanisms and their limits

| Concern | Intended role | Current implementation | Unverified or narrower boundary |
| --- | --- | --- | --- |
| Structure before code | Behavioral units with typed seams and proving checks | [Layout specification](../../openspec/specs/lockstep-checks/spec.md), [layout adapter](../../src/lockstep/layout_plan.py), [scaffold](../../src/lockstep/scaffold.py) | Decomposition is authored by a planner; layout exports are optional. Scaffolding creates missing Python files, not finished behavioral implementations. |
| Full normative context at edits | Carry the relevant requirement, scenarios, criteria and signature down | [Docstring projector](../../src/lockstep/checks/project.py), [OpenSpec packets](../../src/lockstep/openspec_text.py), [hook](../../src/lockstep/hook.py) | `checks/project.py` and `PostToolUse` `lockstep refresh` sync concise `Requirement text (generated):` blocks directly into implementing `.py` docstrings by default across all repos (excluded from line budgets; opt-out via `project.docstring_text: false`), replacing retired `PreToolUse` `context_handover` prose injection (`Q65`, settled via `2B`). Legacy `cogtext.py` retired at tag `v0.1.0`. |
| Linked behavioral checks | Relate requirements, criteria, symbols and tests | [Trace check](../../src/lockstep/checks/trace.py), [seams check](../../src/lockstep/checks/seams.py), [symbol gate](../../src/lockstep/symbol_gate.py), [intent gate](../../src/lockstep/intent_gate.py), [checks specification](../../openspec/specs/lockstep-checks/spec.md) | Structural links establish traceability; opt-in `planning.intent_check` in `ship` (`5A`, `Q68`) verifies proposal verbatim requests, `Shortcuts / Left Out`, and independent cold-read receipts. Legacy `criterion_checks.py` retired at tag `v0.1.0`. |
| Upward normative edits | Draft an intent change where its implementation is understood, then preserve acceptance history | None on `main` (legacy `docstring_up.py` / `change_log.py` retired at tag `v0.1.0`) | No OpenSpec/layout upward-edit path or upward docstring status sync exists (`Q31`, intentionally deferred under `2B`). |
| Status and evidence up | Show current coverage and revision-bound observations | [Requirement status](../../src/lockstep/checks/status.py), [projection specification](../../openspec/specs/lockstep-checks/spec.md) | No synchronized evidence/status block in docstrings (by design under `2B`). Structural coverage and observed behavior remain distinguishable. Legacy `requirement_status.py` retired at tag `v0.1.0`. |
| Document upkeep | Declare a fact once beside its source and refresh derived views automatically | [Fact projector](../../src/lockstep/doc_projection.py), [wiki/file index](../../src/lockstep/layout_wiki.py), [hook installer](../../src/lockstep/init_repo.py) | Native `PostToolUse` runs `lockstep refresh` for Claude Code, Codex, and Antigravity CLI, refreshing declared `projections:`, `generated/wiki/`, and `generated/files.md`. It does not accept normative changes or certify arbitrary prose. |
| One tool | Offer one planning/checking package and configuration | [Lean AES v2 plan](../planning/next.goal.md), [package specification](../../openspec/specs/lockstep-checks/spec.md) | Legacy `aes`/`pcw`/`cog` modules retired from `main` in Trim Slice 3 (tag `v0.1.0`). Company Planning's validator is optional (`planning.gate: off` by default). |

## Evidence and change discipline

The [layout tests](../../tests/lockstep/test_lockstep_layout_plan.py),
[hook tests](../../tests/lockstep/test_lockstep_hook.py),
[whole-tree check tests](../../tests/lockstep/test_lockstep_check.py) and
[status tests](../../tests/lockstep/checks/test_lockstep_check_status.py) are the
executable examples for those bounded mechanisms. The retained
acceptance page (`proposals/planning-package/review-page/lockstep-acceptance.html`, git `b9c9c714c`)
is an earlier acceptance record, not a blanket certification of current hooks or
all consumer deployment. Changes to required behavior belong in OpenSpec;
implementation limitations and fresh observations must remain visible rather
than being repaired by stronger status prose.

## Worked assessment: the projection component

`src/lockstep/doc_projection.py` extracts declared fields (Markdown front matter,
JSON/YAML keys, and Python AST `description`/`docstring`/`signature` without
importing or executing code) into marked `<!-- lockstep facts: <id> -->` blocks,
and `lockstep refresh` keeps declared projections alongside `generated/wiki/` and
`generated/files.md` current on `PostToolUse` edits.

| Information | Owning source | How derived views receive it |
| --- | --- | --- |
| Required behavior | OpenSpec specs (`openspec/specs/`) | Linked by `Implements:` docstrings with synced `Requirement text (generated):` blocks (opt-out `project.docstring_text: false`) and summarized alongside pre-code contracts in `generated/wiki/`. |
| File catalog | File-local docstrings/headings (or `layout:` rows) | Projected to `generated/files.md` (`file_index: true`). |
| Declared source facts | Authored front matter, JSON/YAML, or Python docstrings | Extracted statically by `doc_projection.py` into marked `lockstep facts` blocks. |
| Measured evidence | Test/check runs and traces | Kept separate from agent-authored narrative assessments. |

The earlier disposable 2026-11-13 walkthrough (`evidence/runs/projection-worked-20261113.json`, git `b9c9c714c`)
verified extraction, staleness detection, and recovery across 6 CLI steps before self-adoption.

## Source-owned component assessment

The following block is generated from the implementing module. Edit its authored
assessment there; measured evidence retains its own observation boundaries.

<!-- lockstep facts: projection-component-assessment -->

Generated from [src/lockstep/doc_projection.py](../../src/lockstep/doc_projection.py); edit the source, not this block.

| Field | Value |
| --- | --- |
| docstring | Project declared source-local facts into Markdown; never execute source or repository code.<br><br>Implements: lockstep-checks/declared-source-facts-have-one-authority,<br>    lockstep-checks/invalid-input-is-not-a-pass,<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts,<br>    lockstep-checks/declared-record-arrays-project-as-rows,<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories,<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start<br><br>Requirement text (generated):<br>    lockstep-checks/declared-source-facts-have-one-authority: `lockstep check project` SHALL<br>        generate Markdown fact blocks declared by `projections` in `lockstep.yaml`, each with id,<br>        source, target and fields, with an optional Python symbol. It SHALL read Markdown YAML front<br>        matter, JSON/YAML mapping fields and Python AST descriptions and signatures without<br>        importing or executing source. `--check` SHALL report stale target paths and exit 1 without<br>        writing. Generation SHALL preserve unrelated target content, include a relative source link<br>        (or an HTTP(S) source_base_url link when configured), escape HTML and table delimiters in<br>        projected scalar values, and remain idempotent. Consumers with no recognized OpenSpec<br>        requirement text SHALL project only declared facts, without creating an empty coverage page<br>        or rewriting historical plans.<br>    lockstep-checks/invalid-input-is-not-a-pass: Projection SHALL reject missing sources or fields,<br>        invalid or duplicate marker pairs and paths escaping the repository, including symlinks. It<br>        SHALL validate all declared fact projections before any projection write and report invalid<br>        input with exit 2. Targets SHALL NOT also be sources.<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts: `lockstep refresh` SHALL refresh<br>        declared source-local fact blocks (`projections:`), and when `lockstep.yaml` sets<br>        `generated_wiki: true` or `file_index: true` SHALL also refresh `generated/wiki/` and<br>        `generated/files.md` whenever `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated<br>        Markdown files are edited, as well as keeping implementing `.py` `Requirement text<br>        (generated):` docstring blocks current unless `project.docstring_text` is `false`. `lockstep<br>        init` and the starter template SHALL install it as a PostToolUse hook for Claude Code,<br>        Codex, and Antigravity CLI while preserving existing hooks. It SHALL include `lockstep check<br>        project --check` in the `pre-push` command (migrating any exact earlier generated<br>        `pre-commit` `lockstep` command to `pre-push` so commit hooks stay fast) so edits bypassing<br>        hooks are still checked. Refresh SHALL append one trace per run to a daily projection log<br>        with source/target hashes and rewritten paths. When neither `projections:` nor<br>        `generated_wiki` nor `file_index` nor OpenSpec specs apply, refresh SHALL be a fast no-op.<br>    lockstep-checks/declared-record-arrays-project-as-rows: A projection MAY declare `items` as the<br>        name of a top-level JSON or YAML array. It MAY declare `key`, the name of the field that<br>        identifies each record (default `id`). It MAY declare `link`, one of its fields whose values<br>        are repository-relative paths; that column SHALL render as a relative Markdown link from the<br>        target to the path, and a path that is absolute or climbs out with `..` SHALL fail. Its<br>        `fields` SHALL include that key and identify scalar fields in each record. The projector<br>        SHALL render one escaped Markdown table row per source record in source order and preserve<br>        the source link and markers. Each record SHALL have a distinct nonempty string key and each<br>        selected field SHALL be a non-null scalar. Missing arrays, invalid records, missing fields<br>        and duplicate keys SHALL fail before any target write. The check and installed refresh paths<br>        SHALL apply the same validation and freshness rules as ordinary projections; refresh traces<br>        SHALL record selected array facts and source identity.<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories: A `projections:`<br>        entry in `lockstep.yaml` MAY declare an optional `repo` slug (matching<br>        `^[A-Za-z0-9][A-Za-z0-9._-]*$`, never `..` or path separators) and an optional `ref`<br>        (defaulting to the sibling repository's default remote branch `origin/HEAD`, then<br>        `origin/main`, then `HEAD`). Lockstep SHALL resolve `repo` generically without hardcoded<br>        machine paths—checking `LOCKSTEP_REPO_MAP` (a JSON/YAML slug-to-path mapping or list of<br>        `{id, path}` records), then `LOCKSTEP_REPO_ROOT/&lt;repo&gt;`, then `&lt;repo_parent&gt;/&lt;repo&gt;`—and<br>        read the source file read-only from the committed git ref (or safe relative file when the<br>        sibling is not a git repo). Invalid `repo` slugs, invalid `source` paths, or missing source<br>        files/fields in a present sibling repository SHALL fail closed with exit 2 without writing.<br>        If the sibling repository is absent locally (for example offloaded or in a single-repo<br>        clone), projection and `--check` SHALL skip that entry with an explicit warning rather than<br>        failing or silently claiming it was verified.<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start:<br>        `lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL<br>        translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`,<br>        `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into<br>        Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout<br>        contract (`{"decision": "allow"&#124;"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`).<br>        Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec<br>        prose at edit time (requirement statements live in synced docstrings). `lockstep init` and<br>        the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook<br>        entry (running from the repository root via `cd ..` because Antigravity runs commands in<br>        `.agents/`) while preserving other named hooks, and the template SHALL include a flat<br>        `SessionStart` handler returning `injectSteps` via `lockstep session-start --client<br>        antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).<br><br>Current assessment (agent-authored):<br>    Static source extraction, declared target fan-out, reactive `PostToolUse`<br>    refresh (`generated/wiki/`, `generated/files.md`, and declared `projections:`)<br>    for Claude Code, Codex, and Antigravity CLI, refresh traces, and read-only<br>    staleness comparison are implemented. AES declares this module as the source<br>    for its architecture and wiki assessment blocks. This narrative is an<br>    assessment, not a substitute for measured test or native-host evidence. |

<!-- /lockstep facts: projection-component-assessment -->

## AES self-adoption observation

AES declares `src/lockstep/doc_projection.py` in `lockstep.yaml`, runs
`make check-doc-facts` in `make check` and lefthook pre-commit, and installs
`PreToolUse`/`PostToolUse` hooks for Claude Code (`.claude/settings.json`),
Codex (`.codex/hooks.json`), and Antigravity CLI (`.agents/hooks.json`).
Bounded native host observations cover Claude Code (`evidence/runs/projection-self-adoption-20261113.json`,
git `b9c9c714c`) and headless Antigravity CLI in `osint-workbench` (2026-12-04,
PR `#1168`/`#16`). Pre-commit and `ship` checks remain mandatory so bypassed or
unavailable hooks cannot land stale generated copies.
