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
with pointer-only `Implements:` stubs. Existing files are preserved. The
[edit hook](../../src/lockstep/hook.py) supplies requirement context and checks
planned boundaries; the [whole-tree check](../../src/lockstep/check.py) judges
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
status sync currently exists; whether to build one is tracked in `Q31` and `Q65`
([wiki/audit.md](../../wiki/audit.md)).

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
| Full normative context at edits | Carry the relevant requirement, scenarios, criteria and signature down | [Docstring projector](../../src/lockstep/checks/project.py), [OpenSpec packets](../../src/lockstep/openspec_text.py), [hook](../../src/lockstep/hook.py) | Layout/wiki/index repos currently strip docstring requirement text (`write_text=False`) while `PreToolUse` `context_handover` injects requirement prose at edit time; inverting this back to docstring sync is open (`Q65`). Legacy `cogtext.py` retired at tag `v0.1.0`. |
| Linked behavioral checks | Relate requirements, criteria, symbols and tests | [Trace check](../../src/lockstep/checks/trace.py), [seams check](../../src/lockstep/checks/seams.py), [symbol gate](../../src/lockstep/symbol_gate.py), [checks specification](../../openspec/specs/lockstep-checks/spec.md) | A link establishes traceability, not semantic or intent adequacy (`Q68`). Legacy `criterion_checks.py` retired at tag `v0.1.0`. |
| Upward normative edits | Draft an intent change where its implementation is understood, then preserve acceptance history | None on `main` (legacy `docstring_up.py` / `change_log.py` retired at tag `v0.1.0`) | No OpenSpec/layout upward-edit path or upward docstring status sync exists (`Q31`, `Q65`). |
| Status and evidence up | Show current coverage and revision-bound observations | [Requirement status](../../src/lockstep/checks/status.py), [projection specification](../../openspec/specs/lockstep-checks/spec.md) | No synchronized evidence/status block in docstrings (`Q65`). Structural coverage and observed behavior remain distinguishable. Legacy `requirement_status.py` retired at tag `v0.1.0`. |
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
| Required behavior | OpenSpec specs (`openspec/specs/`) | Linked by pointer-only `Implements:` docstrings and summarized in `generated/wiki/`. |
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
| docstring | Project declared source-local facts into Markdown; never execute source or repository code.<br><br>Implements: lockstep-checks/declared-source-facts-have-one-authority,<br>    lockstep-checks/invalid-input-is-not-a-pass,<br>    lockstep-checks/installed-edit-and-merge-paths-maintain-facts,<br>    lockstep-checks/declared-record-arrays-project-as-rows,<br>    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories,<br>    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start<br><br>Current assessment (agent-authored):<br>    Static source extraction, declared target fan-out, reactive `PostToolUse`<br>    refresh (`generated/wiki/`, `generated/files.md`, and declared `projections:`)<br>    for Claude Code, Codex, and Antigravity CLI, refresh traces, and read-only<br>    staleness comparison are implemented. AES declares this module as the source<br>    for its architecture and wiki assessment blocks. This narrative is an<br>    assessment, not a substitute for measured test or native-host evidence. |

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
