---
description: The arc42 section map for AES, each section pointing to the document that owns it
status: current
---

# AES architecture (arc42 map)

Sections follow [arc42](https://arc42.org). AES already keeps each of these facts in one owning document, so this
page only points there; it adds no second account. The reading order is in the [documentation index](../index.md).

## 1. Introduction and goals

Autonomous, effective coding agents, with plans, code and tests kept aligned: [GOAL.md](GOAL.md).

## 2. Constraints

Off-the-shelf tools first and checks that finish in seconds (code2-workspace `AGENTS.md`); adopt an existing product
before building ([SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md), AES-CAP-001 to AES-CAP-005; decision
[0009](../decisions/0009-modular-product-design-without-parallel-aca-platform.md)).

## 3. Context and scope

The Lean AES v2 scope (`Lockstep + OpenSpec + LikeC4 + ship`; the direction is the [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md)): [SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md#owned-outside-this-repository), and [lockstep.c4](lockstep.c4) (pre-split 6-part umbrella diagram `aes.c4` and historical `ECOSYSTEM.md` preserved in git history / tag `v0.1.0`).

## 4. Solution strategy

Planned structure before code, requirement text carried into the code, and status written back:
[LOCKSTEP.md](LOCKSTEP.md) and the adopted one-tool design (`proposals/one-planning-tool/DESIGN.md`, git `b9c9c714c`).

## 5. Building block view

Which Lockstep packages may import which: [lockstep.c4](lockstep.c4); `lockstep check arch gen` turns it into
import contracts in `.importlinter`, and `make check` fails a commit that breaks them. File summaries across the
repository are projected to `generated/files.md` (`file_index: true`), while `src/lockstep/` keeps explicit `layout:`
rows in [`lockstep.yaml`](../../lockstep.yaml).

## 6. Runtime view

How the Lean AES v2 loop works: [LOCKSTEP.md](LOCKSTEP.md) and the [ship spec](../../openspec/specs/ship-merge/spec.md); machine-wide rules and feedback scripts live in `code2-workspace` (see [SYSTEM_BOUNDARY.md](SYSTEM_BOUNDARY.md#owned-outside-this-repository)).

## 7. Deployment view

Lockstep installs as a Python package from this repository (`pyproject.toml`); scheduled jobs and where they run:
implementation map (`docs/planning/SYSTEM_MODEL.md`, git `b9c9c714c`).

## 8. Crosscutting concepts

Which document owns which fact, and how generated copies stay current: [DOCUMENTATION.md](DOCUMENTATION.md).

## 9. Architecture decisions

[docs/decisions](../decisions/0013-truth-lives-where-it-is-edited.md) (MADR records, one per accepted choice).

## 10. Quality requirements

Owned by OpenSpec: [openspec/specs](../../generated/INDEX.md) (one spec per behavior across `checks_domain/`, `guard_domain/`, `ship_domain/`, and `worktree-cleanup`).

## 11. Risks and technical debt

The open questions: [wiki/open-questions.md](../../wiki/open-questions.md); the record of what was retired and how to
restore it: docs/retired (`docs/retired/2026-11-12.md`, git `b9c9c714c`).

## 12. Glossary

Not kept here; code2-workspace `agents/topics/glossary.md` names the shared terms.
