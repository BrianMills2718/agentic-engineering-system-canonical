---
description: Reading order for AES intent, component contracts, implementation evidence and historical material
doc_role: supporting_context
status: current
---

# AES documentation

Start at the [navigational wiki](../wiki/index.md). This index gives the authority
reading order:

1. [Repository audit (inconsistencies, concerns, recommendations)](../wiki/audit.md) and [discussion ledger](../wiki/open-questions.md).
2. [AES purpose and thesis](architecture/GOAL.md) and [Lean AES v2 plan](planning/next.goal.md).
3. [Lockstep contract and behavioral example](architecture/LOCKSTEP.md).
4. [Documentation roles and source ownership](architecture/DOCUMENTATION.md).
5. [Feedback and policy contracts](architecture/FEEDBACK_AND_POLICY.md) (runtime scripts moved to `code2-workspace`).
6. [Current state](../.project-brain/now.md) and [Lean AES v2 system model](model/ODD.md).
7. [Detailed architecture clauses](architecture/SYSTEM_BOUNDARY.md) and [arc42 map](architecture/arc42.md).
8. Legacy history (retired from `main` runtime): [Greenfield v0.2 getting started](greenfield/GETTING_STARTED.md) (`aes` CLI retired to tag `v0.1.0`) and [failure modes](failure-modes.md).

This is curated navigation with source links, not a claim that every entry is
automatically regenerated. The [documentation contract](architecture/DOCUMENTATION.md)
distinguishes declared fact projection from authored explanation and site builds.

AES's own declared fact blocks (`projections:` in `lockstep.yaml`) follow the general
[declared document facts specification](../openspec/specs/lockstep-checks/spec.md).
