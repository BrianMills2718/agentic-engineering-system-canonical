# Change: Reconcile AES Core Design (generated/INDEX.md, 1-to-1 upward Status:, deduplicated docstrings, DECISIONS.md parsing, greenfield 1-behavior-per-file template)

## Verbatim request

> investigate the AES core design draft (`aes_core_design_2026_12_21.md`), assess, question, give constructive criticism, and advise
>
> i am fine purusing the ismpler version if it doesnt mean we have to redo a bunch of stuff to then imlemnt the parkted version. ok this "In this repo, the ship feature is spread across 10 Python files (ship.py, ship_fast.py, ship_budget.py, ship_sprawl.py, ship_regen.py, and 5 more). Today's note says:" seems to be the antithesis of the way this is suppsed to work where every behavior gets "gets one spec file, one Python file, and one test file with matching names, plus a shared typed contracts.py." this sese like exactlyt he thign aeas is suppoed to prevent.
>
> i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding

## Why

Adversarial review of the 2026-12-21 core design against `agentic-engineering-system-canonical` and `aes-config/docs/plans/aes-direction.md` identified four concrete defects that had to be resolved together for a zero-rework core:

1. Putting live test pass/fail into committed `generated/INDEX.md` or `.py` docstrings creates a git commit loop (changing the tree hash invalidates `.code2check/run.json`); live pass/fail must stay in `lockstep status` (and git-ignored build output), while committed `generated/INDEX.md` carries structural coverage state and links only.
2. Upward plain-English docstring `Status:` only maps cleanly 1-to-1 when a greenfield repository follows the 1-behavior = 1-spec = 1-code-file = 1-test-file (+ `contracts.py`) layout; multi-file brownfield capabilities must degrade gracefully instead of concatenating 10+ files into one table row.
3. Downward `Requirement text (generated):` projection currently duplicates the same requirement block on both module and inner function docstrings in the same `.py` file.
4. Standardizing new repositories on `docs/decisions/DECISIONS.md` (without numbered ADR files) would silently blind `lockstep.decisions.read` and `lockstep check sources` (which only globbed `docs/decisions/[0-9]*.md`), and shipping default `wiki/index.md` conflicted with keeping `wiki/` strictly optional for research/knowledge-synthesis repositories.

## What Changes

- **ADDED** `lockstep-checks/generated-routing-index-surfaces-goal-open-questions-and-1-to-1-upward-docstring-status`: `lockstep check project` (and `PostToolUse` `lockstep refresh`) writes committed, deterministic `generated/INDEX.md` (goal summary, active open questions, capabilities/behaviors table with coverage state, 1-to-1 docstring `Status:` + spec-change staleness flag, graceful brownfield multi-file pointer, links to decisions/contracts/`generated/files.md`, and zero live pass/fail or commit hash). `generated/INDEX.md` and `generated/files.md` need no `layout:` row.
- **MODIFIED** `lockstep-checks/requirement-text-is-written-into-the-implementing-docstring`: deduplicate generated `Requirement text (generated):` entries within a `.py` file so a requirement declared on both the module docstring and an inner class/function docstring projects once (at the more specific inner symbol docstring).
- **MODIFIED** `lockstep-checks/sources-every-normative-item-names-its-source`: parse both `docs/decisions/DECISIONS.md` entries (`### <Title>` sections and `## Accepted Decisions` table rows, including `Source:`/`Decider:` and `Governs:`) and legacy numbered `docs/decisions/[0-9]*.md` ADRs in `sources.check` and `decisions.read`.
- **MODIFIED** `lockstep-guard` template, `lockstep init`, and `SessionStart` requirements: use `generated/INDEX.md` as the single auto-generated routing front door for software repositories (making `wiki/` strictly optional for research/knowledge repositories; `SessionStart` prefers `generated/INDEX.md`, then `wiki/index.md`, then `generated/wiki/index.md`), standardize fresh copies on `docs/decisions/DECISIONS.md` (with `Governs: docs/architecture/model.c4`, removing duplicate starter `0001` ADR), and ship the greenfield 1-behavior-per-file + shared typed `contracts.py` starter (`core.py` with `Status:` + `contracts.py`).
- **AES canonical dogfooding & compendious documentation:** reconcile `GOAL.md`, `LOCKSTEP.md`, `DOCUMENTATION.md`, `SYSTEM_BOUNDARY.md`, `README.md`, `AGENTS.md`, `wiki/index.md`, `wiki/audit.md`, `wiki/open-questions.md`, `.project-brain/now.md`, prune `docs/planning/open-questions.json` to active-only (`Q25`, `Q57`, `Q59`, `Q71`), add `docs/decisions/DECISIONS.md`, and generate `generated/INDEX.md`.

## Prior art

- **Existing Lockstep projector (`src/lockstep/layout_wiki.py`, `src/lockstep/checks/project.py`), decision/source parsers (`src/lockstep/decisions.py`, `src/lockstep/checks/sources.py`), and Copier template (`template/`)**: already own AST docstring rewriting, OpenSpec coverage reporting, `generated/wiki/` + `generated/files.md`, `SessionStart`, and `lockstep init`.
- **External static doc generators (MkDocs / Zensical / Sphinx / `griffe`)**: Zensical remains the optional docs-site builder (`Decision 0015`); `griffe` contracts pages remain parked for later (`aes-direction.md`). None of them parse OpenSpec specs, `Implements:`/`Status:` docstrings, `open-questions.json`, and `DECISIONS.md` attribution natively.
- Decision: modify existing `src/lockstep/` modules and `template/` directly in place without adding new dependencies or parallel tools.

## Shortcuts / Left Out

- **Parked for later (zero rework when unparked):** standardizing `lockstep run-plan` hidden acceptance tests, moving `code2-workspace` / `agent-skills` harness code into `src/aes_addons/`, generated `griffe` contracts pages, and retrofitting existing brownfield multi-file repositories (including AES canonical's 4 multi-file capabilities) to 1-behavior-per-file.
- **Preserved for backward compatibility:** `generated/wiki/*.md` per-capability drill-down pages and numbered `docs/decisions/[0-9]*.md` ADR parsing remain active so existing consumer repositories do not break.
- **No `Wording-only:` needed:** Every added and modified requirement carries added or updated scenarios verified by pytest under `lockstep check test-first`.
