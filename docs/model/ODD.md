---
description: Lean AES v2 / Lockstep system model in prose -- OpenSpec traceability, edit-time guard, fact projection and ship merge gate -- with its checked trace file
---

# AES canonical: system model

This page explains the Lean AES v2 governance loop implemented by Lockstep (`src/lockstep/`). The checked
version, with one owner file, tests and decision records per rule, is
[trace.yaml](trace.yaml). Each requirement's normative text lives in `openspec/specs/`; this page and the
trace only point at it.

## One example, start to finish

An agent changes a source module in a Lockstep-governed repository.

1. **Edit guard (`lockstep-hook`).** Before each edit or shell write, `PreToolUse` runs `lockstep-hook`, which
   refuses direct edits to derived `generated/` files or projected `<!-- lockstep facts: -->` blocks, hands over
   the OpenSpec requirements named by `Implements:`, and blocks unplanned files in governed folders
   (`RULE-DERIVED-TARGETS-READONLY`).
2. **Projection (`lockstep refresh` / `lockstep check project`).** After edits, `PostToolUse` runs
   `lockstep refresh` to update declared source-local facts (`projections:` in `lockstep.yaml`) without executing
   repository code (`RULE-FACTS-ONE-AUTHORITY`).
3. **Commit checks (`lockstep check`).** `make check` verifies every OpenSpec requirement has an `Implements:`
   implementer and every scenario has a `@pytest.mark.req` test (`RULE-TRACE-COMPLETE`), checks LikeC4 architecture
   contracts, maintainability budgets, and freshness.
4. **Merge (`ship`).** `ship` checks sprawl budgets, runs the repository's own local check, and merges only the
   exact commit whose check passed (`RULE-SHIP-CHECKED-COMMIT`, Decision 0008).

## Things (entities)

| ID | What it is | Where it lives |
|---|---|---|
| ENT-SPEC | behavioral requirements and scenarios | `openspec/specs/<capability>/spec.md` |
| ENT-CONFIG | check modes, guard modes, projections, layout rows, budgets | `lockstep.yaml` |
| ENT-DERIVED | generated navigational wiki, file index, and projected fact blocks | `generated/wiki/`, `generated/files.md`, marked blocks |
| ENT-CHECK | local check verdict bound to a git tree SHA | `.code2check/run.json` and `passed_checks` cache |

## Processes

| ID | Trigger | Rules it enforces |
|---|---|---|
| PROC-GUARD | `PreToolUse` (`lockstep-hook`) | RULE-DERIVED-TARGETS-READONLY |
| PROC-PROJECT | `PostToolUse` (`lockstep refresh`) and `lockstep check project` | RULE-FACTS-ONE-AUTHORITY |
| PROC-CHECK | `make check` (`lockstep check trace`, `arch`, `maintainability`, ...) | RULE-TRACE-COMPLETE |
| PROC-SHIP | `ship` merge command | RULE-SHIP-CHECKED-COMMIT |

## Gaps in this model

- **G1.** Not modelled: legacy v0.2 `.aes/`/`cog`/`agentic_engineering_system` engine (retired from `main` on
  2026-12-05 behind PEP-440 tag `v0.1.0` at `df14b9e04`), optional Company Planning validators, and workstation ops
  scripts being extracted to `code2-workspace`.
- **G2.** Decision records for `RULE-DERIVED-TARGETS-READONLY` and `RULE-TRACE-COMPLETE` live in OpenSpec `Source:`
  lines (`openspec/specs/lockstep-guard/spec.md` and `openspec/specs/lockstep-checks/spec.md`) rather than separate
  ADRs under `docs/decisions/`.
