---
description: Lockstep plans linked behavioral structure and projects normative intent and observed status between code and documentation
status: current
---

# Lockstep: planned behavior at the point of implementation

Status: component architecture and implementation account, checked against source on
2026-12-06. This document explains the component; it does not certify every consumer
or make a new behavior requirement. The normative boundary is
[SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md), especially AES-SYS-006, AES-CTX-002,
AES-CTX-004 and AES-POL-002. The current direction is the
[AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md); open inconsistencies are tracked in
[wiki/audit.md](../../wiki/audit.md).

## Why it exists

Lockstep helps autonomous coding agents implement intended behavior effectively.
An agent should encounter the behavior, its boundaries and how it will be judged
where it writes the code, rather than reconstructing intent from distant documents.
Lockstep is the planning-and-checking component of AES; coding agents and Project
Brains consume it. AES also includes the feedback loop and policy layer.

<!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->Its opinionated approach starts with planned structure: name the behavioral units,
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
is [OpenSpec plus layout](../../openspec/specs/check-layout/spec.md).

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
source-local context. <!-- lockstep quote: check-layout/lockstep-governs-its-own-package -->In the layout route, OpenSpec owns behavior and
`lockstep.yaml` owns file purpose, requirement links, test paths and optional
exports.<!-- /lockstep quote --> [layout_io.py](../../src/lockstep/plumbing/layout_io.py) adapts those records;
[layout_scaffold.py](../../src/lockstep/checks_domain/layout_scaffold.py) creates missing planned Python files
with `Implements:` stubs, and [project_docstrings.py](../../src/lockstep/checks_domain/project_docstrings.py)
plus `PostToolUse` `lockstep refresh` sync concise `Requirement text (generated):`
blocks directly into implementing `.py` docstrings (opt-out via
`project: {docstring_text: false}`). Existing files are preserved. The
[edit hook](../../src/lockstep/guard_domain/edit_guard.py) guards derived targets, `document_homes:`,
and optional planned boundaries; the [whole-tree check](../../src/lockstep/checks_domain/check_layout.py) judges
changes before a consumer commits them. These are separate control boundaries.

Implementation links, 1-to-1 authored code `Status:` notes, and observed test outcomes move **up** into distinct views:
- **Committed routing index (`generated/INDEX.md`, [routing_index.py](../../src/lockstep/checks_domain/routing_index.py)):** projects the current goal (`docs/GOAL.md`), active open questions (`docs/planning/open-questions.json`), structural coverage state, links, and — when a capability/behavior is implemented by **one** `.py` file (the greenfield 1-behavior-per-file model) — that module docstring's plain-English `Status:` line (flagging `(spec changed — review Status:)` when an unarchived spec delta modifies the capability). Multi-file brownfield capabilities degrade gracefully to per-capability page pointers. Committed generated views hold **no commit hash and no live pass/fail result**.
- **Revision-bound test proof (`lockstep status`, [status_report.py](../../src/lockstep/checks_domain/status_report.py)):** recomputes requirement-to-symbol and scenario-to-test links and reads test outcomes only when `.code2check/run.json` matches the current commit/tree cleanly. Agent-written `Status:` is orientation only, never proof.

Upward normative editing from docstrings (`docstring_up.py` and `change_log.py`
for legacy `.aes/target.yaml` cog copies) retired from `main` in Trim Slice 3
(2026-12-05, tag `v0.1.0`). No OpenSpec upward-normative-edit sync exists (`Q31`, deferred).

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
| Structure before code | Behavioral units with typed seams and proving checks | [Layout specification](../../openspec/specs/check-layout/spec.md), [layout adapter](../../src/lockstep/plumbing/layout_io.py), [scaffold](../../src/lockstep/checks_domain/layout_scaffold.py) | Decomposition is authored by a planner; layout exports are optional. Scaffolding creates missing Python files, not finished behavioral implementations. |
| Full normative context at edits | Carry the relevant requirement down where code is edited | [Docstring projector](../../src/lockstep/checks_domain/project_docstrings.py), [OpenSpec IO](../../src/lockstep/plumbing/openspec_io.py), [hook](../../src/lockstep/guard_domain/edit_guard.py) | `project_docstrings.py` and `PostToolUse` `lockstep refresh` sync concise `Requirement text (generated):` blocks into implementing `.py` docstrings (deduplicated once per requirement per file, excluded from line budgets, opt-out via `project.docstring_text: false`). Legacy `cogtext.py` retired at tag `v0.1.0`. |
| Linked behavioral checks | Relate requirements, criteria, symbols and tests | [Trace check](../../src/lockstep/checks_domain/check_trace.py), [seams check](../../src/lockstep/checks_domain/check_seams.py), [symbol gate](../../src/lockstep/guard_domain/symbol_gate.py), [intent gate](../../src/lockstep/ship_domain/intent_gate.py), [trace specification](../../openspec/specs/check-trace/spec.md) | Structural links establish traceability; default-`warn` `planning.intent_check` (opt-out `off`) in `ship` (`5A`, `Q68`) verifies proposal verbatim requests, `Shortcuts / Left Out`, and independent cold-read receipts. Legacy `criterion_checks.py` retired at tag `v0.1.0`. |
| Upward normative edits | Draft an intent change where its implementation is understood, then preserve acceptance history | None on `main` (legacy `docstring_up.py` / `change_log.py` retired at tag `v0.1.0`) | No OpenSpec upward-normative-edit path exists (`Q31`, deferred). |
| Status and evidence up | Show current coverage, 1-to-1 docstring orientation status, and revision-bound test outcomes | [Routing index](../../src/lockstep/checks_domain/routing_index.py), [Requirement status](../../src/lockstep/checks_domain/status_report.py), [projection specification](../../openspec/specs/project-docstrings/spec.md) | `generated/INDEX.md` projects 1-to-1 docstring `Status:` (with spec-change staleness flag) and degrades gracefully for multi-file brownfield capabilities; live commit-bound pass/fail stays strictly in `lockstep status` (never committed in `generated/` or `.py` files). |
| Document upkeep | Declare a fact once beside its source and refresh derived views automatically | [Fact projector](../../src/lockstep/checks_domain/project_facts.py), [routing index](../../src/lockstep/checks_domain/routing_index.py), [wiki/file index](../../src/lockstep/checks_domain/project_wiki.py), [hook installer](../../src/lockstep/guard_domain/init_repo.py) | Native `PostToolUse` runs `lockstep refresh` for Claude Code, Codex, and Antigravity CLI, refreshing declared `projections:`, `generated/INDEX.md`, `generated/wiki/`, and `generated/files.md`. It does not accept normative changes or certify arbitrary prose. |
| One tool | Offer one planning/checking package and configuration | [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md), [layout specification](../../openspec/specs/check-layout/spec.md) | Legacy `aes`/`pcw`/`cog` modules retired from `main` in Trim Slice 3 (tag `v0.1.0`); Company Planning gates retired 2026-12-11 (PR `#1277`). |

## Evidence and change discipline

The [layout tests](../../tests/lockstep/test_lockstep_layout_plan.py),
[hook tests](../../tests/guard/test_edit_guard.py),
[whole-tree check tests](../../tests/checks/test_check_layout.py) and
[status tests](../../tests/checks/test_status_report.py) are the
executable examples for those bounded mechanisms. The retained
acceptance page (`proposals/planning-package/review-page/lockstep-acceptance.html`, git `b9c9c714c`)
is an earlier acceptance record, not a blanket certification of current hooks or
all consumer deployment. Changes to required behavior belong in OpenSpec;
implementation limitations and fresh observations must remain visible rather
than being repaired by stronger status prose.

## Worked assessment: the projection component

`src/lockstep/checks_domain/project_facts.py` extracts declared fields (Markdown front matter,
JSON/YAML keys, and Python AST `description`/`docstring`/`signature` without
importing or executing code) into marked `<!-- lockstep facts: <id> -->` blocks,
and `lockstep refresh` keeps declared projections alongside `generated/wiki/` and
`generated/files.md` current on `PostToolUse` edits.

| Information | Owning source | How derived views receive it |
| --- | --- | --- |
| Required behavior | OpenSpec specs (`openspec/specs/`) | Linked by `Implements:` docstrings with synced `Requirement text (generated):` blocks (opt-out `project.docstring_text: false`) and summarized alongside pre-code contracts in `generated/wiki/`. |
| File catalog | File-local docstrings/headings (or `layout:` rows) | Projected to `generated/files.md` (`file_index: true`). |
| Declared source facts | Authored front matter, JSON/YAML, or Python docstrings | Extracted statically by `project_facts.py` into marked `lockstep facts` blocks. |
| Measured evidence | Test/check runs and traces | Kept separate from agent-authored narrative assessments. |

The earlier disposable 2026-11-13 walkthrough (`evidence/runs/projection-worked-20261113.json`, git `b9c9c714c`)
verified extraction, staleness detection, and recovery across 6 CLI steps before self-adoption.

## Source-owned component assessment

The following block is generated from the implementing module. Edit its authored
assessment there; measured evidence retains its own observation boundaries.

<!-- lockstep facts: projection-component-assessment -->

Generated from [src/lockstep/checks_domain/project_facts.py](../../src/lockstep/checks_domain/project_facts.py); edit the source, not this block.

| Field | Value |
| --- | --- |
| description | Project declared source-local facts into Markdown; never execute source or repository code. |

<!-- /lockstep facts: projection-component-assessment -->

## AES self-adoption observation

AES declares `src/lockstep/checks_domain/project_facts.py` in `lockstep.yaml`, runs
`make check-doc-facts` in `make check` and lefthook pre-commit, and installs
`PreToolUse`/`PostToolUse` hooks for Claude Code (`.claude/settings.json`),
Codex (`.codex/hooks.json`), and Antigravity CLI (`.agents/hooks.json`).
Bounded native host observations cover Claude Code (`evidence/runs/projection-self-adoption-20261113.json`,
git `b9c9c714c`) and headless Antigravity CLI in `osint-workbench` (2026-12-04,
PR `#1168`/`#16`). Pre-commit and `ship` checks remain mandatory so bypassed or
unavailable hooks cannot land stale generated copies.
