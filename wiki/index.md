---
type: Index
title: AES canonical wiki
description: Navigate AES purpose, Lockstep planning and two-way projection, documentation roles, feedback, policy and evidence
status: current
last_checked: 2026-12-02
---

# Agentic Engineering System (AES)

This is the build wiki for people and agents changing AES.

## What AES is now

AES helps autonomous coding agents deliver software that stays true to its intent.
As of 2026-12-02 (lean AES v2, [docs/planning/next.goal.md](../docs/planning/next.goal.md)),
this repository focuses on one tool: **Lockstep + OpenSpec + LikeC4 + `ship`**.
Machine-wide rules live in `code2-workspace`, Company Planning gates are opt-in (`off` by default),
and the feedback loop timers are disabled.
Read the [owning goal and thesis](../docs/architecture/GOAL.md) for the historical context.

Lockstep links OpenSpec specifications, pointer-only `Implements:` docstrings,
`@pytest.mark.req` tests, and LikeC4 → `import-linter` layer contracts, keeping
`generated/wiki/` and `generated/files.md` synced via `PostToolUse` `lockstep refresh`.
This wiki provides concise navigation to those sources. [Implementation limits](../docs/architecture/LOCKSTEP.md#current-mechanisms-and-their-limits)
and [open concerns](open-questions.md) remain visible.

## Start from your question

| Question | Read next | Owning source |
| --- | --- | --- |
| What is AES for, and what is its architectural bet? | [Goal and thesis](../docs/architecture/GOAL.md) | [Goal and thesis](../docs/architecture/GOAL.md) |
| How does Lockstep plan behavior, structure and tests, then project both ways? | [Lockstep](lockstep.md) | [Component contract and example](../docs/architecture/LOCKSTEP.md) |
| Which documents are normative, research, plans, evidence, generated output or PRDs? | [Document roles](../docs/architecture/DOCUMENTATION.md) | [Authority and lifecycle](../docs/architecture/DOCUMENTATION.md#which-source-owns-what) |
| Where do wiki summaries come from, and what refreshes them? | [Wiki and source ownership](../docs/architecture/DOCUMENTATION.md#what-belongs-in-a-wiki-summary) | [Declared facts contract](../openspec/specs/lockstep-checks/spec.md) |
| How should corrections become verified improvements? | [Feedback and policy](../docs/architecture/FEEDBACK_AND_POLICY.md) | [Feedback and policy contract](../docs/architecture/FEEDBACK_AND_POLICY.md) |
| Where are rules, their sources and their enforcement? | [Agent rules in code2-workspace](https://github.com/BrianMills2718/code2-workspace/blob/main/agents/core.md) | [Feedback and policy contract](../docs/architecture/FEEDBACK_AND_POLICY.md#policy-is-distinct-from-its-machinery) |
| What is implemented, observed, unresolved or historical? | [Current state](../.project-brain/now.md) | [Discussion ledger](open-questions.md) |
| Which code and tests implement each OpenSpec capability's requirements? | [Generated wiki index](../generated/wiki/index.md) | [OpenSpec specs](../openspec/specs/lockstep-checks/spec.md) (pages written by `lockstep check project`, never edited) |
| What are the detailed architecture clauses? | [System clauses](../docs/architecture/SYSTEM_BOUNDARY.md) | [System boundary](../docs/architecture/SYSTEM_BOUNDARY.md), [arc42 map](../docs/architecture/arc42.md), and [v0.2 system model](../docs/model/ODD.md) |
| What evidence measures whether AES helps coding agents? | [Lean AES v2 plan and benchmark](../docs/planning/next.goal.md) | [Current evidence and open work](../.project-brain/now.md) |
| How do I install, check and operate it? | [README](../README.md) | [README](../README.md) (feedback operator guide moved to `code2-workspace/scripts/learning_loop/systemd/README.md`) |
| How do projects discover and compose existing capabilities, and what survives from older systems? | [Ecosystem and legacy review](../docs/architecture/ECOSYSTEM.md) | [Decision 0014](../docs/decisions/0014-ecosystem-consolidation-and-legacy-review.md), Q36–Q42 |

## How to read this wiki

This is navigation and source-linked synthesis, not another normative authority.
The pages combine related intent, implementation and evidence so a reader can
follow one concern. Individual document descriptions belong in those documents;
module descriptions belong in docstrings. Declared fact copies can be refreshed
by Lockstep. Curated page explanations and website builds are separate; this wiki
does not claim every paragraph is already generated or continuously updated.
See [documentation ownership and current mechanisms](../docs/architecture/DOCUMENTATION.md).

The [discussion ledger](open-questions.md) records questions, recommendations and
concerns found during the documentation repair. A historical PASS, a shipped
component or an active timer does not settle those questions.

## Complete file catalog

[Every tracked file and its purpose](../generated/files.md) covers code, tests,
configuration, instructions, fixtures and documentation. When `file_index: true`
is set in `lockstep.yaml`, `lockstep refresh` and `lockstep check project` generate
it directly from each file's own docstring, front matter, or heading (using `layout:`
rows where declared). Role and review disposition as of 2026-11-13 stay in git history
(`docs/planning/file-inventory.json`, git `b9c9c714c`).

[Documentation assessment](../docs/architecture/DOCUMENTATION.md#coverage-and-consolidation-assessment)
explains overlap, unique information and consolidation recommendations. File
reachability, summary adequacy and source freshness are separate checks.

## Owning external sources

Pinned copies of the sources outside this repository that AES planning, policy and
instructions come from (moved here from the retired hand catalog, 2026-11-24).

- [BrianMills2718/project-meta/policy/registry.yaml](https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/policy/registry.yaml) — Original policy source with 263 entries; not replaced by the small AES register. Current disposition and live enforcement require per-policy reconciliation.
- [BrianMills2718/project-meta/docs/ops/POLICY_SYSTEM.md](https://github.com/BrianMills2718/project-meta/blob/f1e27c906f6c78a6d544bf62a878367640f7d186/docs/ops/POLICY_SYSTEM.md) — Policy-system information map covering authority, context delivery, hooks, observation, feedback and lifecycle; dated runtime mechanisms need fresh verification.
- [BrianMills2718/code2-workspace/agents/core.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/core.md) — Shared agent rules covering authority, workflow, evidence, safety, documentation and session reporting; topic files provide detail.
- [BrianMills2718/code2-workspace/agents/rule-sources.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/agents/rule-sources.md) — Dated stakeholder statements and incidents supporting shared rules, keyed by policy identifier.
- [BrianMills2718/code2-workspace/docs/architecture/model.c4](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/architecture/model.c4) — Harness implementation map connecting session startup, planning/checks, timers, services and owning repositories.
- [BrianMills2718/code2-workspace/docs/decisions/0006-planning-and-linkage.md](https://github.com/BrianMills2718/code2-workspace/blob/e430021149b5f24dac1fd082f48dd93071899f8a/docs/decisions/0006-planning-and-linkage.md) — Accepted planning/linkage decision and dated amendments describing Company Planning, repository checks and normative/docstring alignment.
- [BrianMills2718/company-planning/plugins/company-planning/skills/bounded-design/SKILL.md](https://github.com/BrianMills2718/company-planning/blob/497405299c68de0da8c3ac92e4c265d4d6c3403e/plugins/company-planning/skills/bounded-design/SKILL.md) — Planning method for deriving a bounded outcome through requirements, failure modes, capabilities, contracts, fixtures and thin implementation slices.

## Decision record

Active decision records in this repository (superseded historical v0.1–v0.2 records 0001–0007, plus retired redundant `wiki/` wrappers and legacy `greenfield-v0.2` docs, live in git history at `git show 225c56f82:<path>`). Code2-workspace decision 0009 (AES and Lockstep fate) is a separate decision ([docs/decisions/0009-aes-and-lockstep-fate.md:27-28](https://github.com/BrianMills2718/code2-workspace/blob/b8b523d7ec59f54248dac2d7a780441b787d6921/docs/decisions/0009-aes-and-lockstep-fate.md#L27-L28)), summarised on [lockstep.md](lockstep.md).

- [0008](../docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md): provider-independent verification with transitive subjects (2026-09-18; referenced by `docs/model/trace.yaml`).
- [0009](../docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md): modular product design without a parallel ACA platform (2026-09-22; AES-CAP-003 to 005 stand).
- [0010](../docs/decisions/0010-greenfield-v0.2-accepted.md): AES v0.2 greenfield MVP accepted as realized (2026-09-25; referenced by `docs/model/trace.yaml`).
- [0011](../docs/decisions/0011-inside-success-aes-archived-canonical-is-aes.md): this repository is AES; the Inside Success repository is archived (2026-09-26).
- [0012](../docs/decisions/0012-capability-reuse-enforced-at-plan-adoption.md): capability reuse checked against one catalogue (2026-10-08).
- [0013](../docs/decisions/0013-truth-lives-where-it-is-edited.md): truth lives where it is edited (2026-10-10).
- [0014](../docs/decisions/0014-ecosystem-consolidation-and-legacy-review.md): AES-owned ecosystem consolidation and source-backed predecessor review (2026-11-13).
- [0015](../docs/decisions/0015-off-the-shelf-documentation-stack.md): off-the-shelf documentation stack for the portable template (2026-11-20).
