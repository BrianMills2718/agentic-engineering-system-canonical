# Agentic Engineering System — Canonical governance

Start with `generated/INDEX.md` (or `wiki/index.md`), then `docs/architecture/GOAL.md`. The goal is
**autonomous, effective coding agents**; code/documentation alignment supports it.
Lockstep links OpenSpec specifications, code (`Implements:` pointers with deduplicated downward
`Requirement text (generated):` blocks and optional 1-to-1 upward `Status:` lines), tests
(`@pytest.mark.req`), LikeC4 → `import-linter` layer contracts, auto-generated `generated/INDEX.md`
+ `generated/wiki/` + `generated/files.md` (`PostToolUse` `lockstep refresh`), and narrow
`PreToolUse` derived-target guards. Read the component contract `docs/architecture/LOCKSTEP.md`,
living decisions `docs/decisions/DECISIONS.md`, and document roles `docs/architecture/DOCUMENTATION.md`
before assessing a narrow mechanism.
These pages reconcile existing intent, not a new runtime policy.

**Project brain:** read `.project-brain/now.md` first (layout: agent-skills
`contracts/client-config/agents/project-brain.md`). When a change moves where
the project stands, update `now.md` in the same pull
request; `python3 ~/code2/workspace/scripts/hive/brain_fresh.py .` exits 1 when the brain is stale.

### Current state

See [.project-brain/now.md](.project-brain/now.md) for the current snapshot, active add-ons (`src/aes_addons/worktree_cleanup/`), retired subsystems (`v0.1.0` legacy engine, `code2-workspace` ops scripts, retired Company Planning), and open evaluation work. Direction: [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md). Behavior changes here go through OpenSpec (`openspec/specs/`); merges go through `ship` from git worktrees (`~/code2/AGENTS.md`).

## Commands

```bash
uv venv .venv && uv pip install -e '.[dev,mutation]'   # every extra: a skipped test fails (Lockstep's pytest plugin)
make check        # doc facts, pytest (not slow), instructions, trace/copies/format checks, mypy
make check-full   # check plus the slow end-to-end tests
```

## Principles

- Project-agnostic architecture stays in `wiki_methodology`; link to it, do not restate it as a second authority.
- AES-specific normative target lives in `docs/architecture/` with stable clause IDs.
- Accepted durable choices live in `docs/decisions/`.
- Current implementation truth comes from revision-bound characterization/evidence, not timeless status prose.
- The wiki is derived progressive-disclosure navigation, not a native authority.
- Every Git-tracked file is summarized in `generated/files.md` (`file_index: true`)
  directly from its own docstring, YAML front matter, or first heading (with optional
  `layout:` rows for `src/lockstep/` in this repo). Reachability alone is not summary
  adequacy, and a dated reviewed inventory is not continuous automatic freshness.
- Existing systems remain capability authorities until an accepted disposition selects reuse, extend, adapt, supersede, salvage, historical, not-applicable, or unresolved.

## Workflow

- Apply `docs/architecture/SYSTEM_BOUNDARY.md` AES-CAP-001 through AES-CAP-005 and Decision 0009 during normal product design: adopt a sufficient existing product/framework first, use its native modules and extension points, and record the reuse/configure/adapt/local-residual disposition in the design.
- Keep cohesive reusable behavior behind a consumer-independent boundary; keep consequential product policy in configuration/strategies and thin adapters. Do not require framework neutrality, speculative extraction, or a new interface for every function.
- A block must provide a runnable recovery path or an explicit human escalation boundary.
- Plan completion never closes a gap by itself; fresh observation and re-characterization determine closure.
- Verification is provider-independent under Decision 0008: local/external execution is first-class, hosted CI is optional infrastructure, and evidence reuse is claim-specific over the transitive executed subject.
- Native local sessions (Claude Code, Codex, Antigravity CLI) and their subagents use local filesystem/process tools directly under task permissions; Remote MCP checks apply only to remote ChatGPT sessions.
- Proposed changes to the adopted methodology go through the owning methodology repository (`wiki_methodology`); this consumer does not silently redefine the standard.

## Core Model

Core primitives: OpenSpec capability (requirement + scenario), `Implements:` pointer, `@pytest.mark.req` test,
LikeC4 layer contract, and the generated wiki. Boundaries: this repository owns Lockstep and the template;
consumers pin it and never fork it. Out of scope: consumer repo behavior. Capabilities (synced by
`uv run lockstep check project`):

<!-- lockstep:specs:start -->
- [contract-lock](openspec/specs/contract-lock/spec.md) — User-contract test deletion/weakening guard (`contract-lock`) and merge-base deletion-guard runner inside `ship`.
- [criteria-coverage](openspec/specs/criteria-coverage/spec.md) — Criteria-list coverage check ensuring every active listed ask maps to a requirement or dated cut (`criteria-coverage`).
- [delivery-gate](openspec/specs/delivery-gate/spec.md) — Criteria delivery-evidence verification (`surface_link`, independent `judged_by`) and SHA-bound cold-delivery receipts.
- [edit-guard](openspec/specs/edit-guard/spec.md) — Narrow PreToolUse edit guard (`lockstep-hook`): read-only derived targets, `document_homes:`, unplanned governed files, and multi-client payloads.
- [hook-telemetry](openspec/specs/hook-telemetry/spec.md) — Cross-client hook lifecycle telemetry logging (`PreToolUse`, `PostToolUse`, `SessionStart`) and `lockstep telemetry` aggregation.
- [init-repo](openspec/specs/init-repo/spec.md) — Repository bootstrap (`lockstep init`): installs Claude/Codex/Antigravity hooks, `lockstep.yaml`, and default budgets without overwriting user files.
- [intent-gate](openspec/specs/intent-gate/spec.md) — Opt-in pre-implementation intent-alignment gate on OpenSpec proposals in `ship`.
- [lockstep-checks](openspec/specs/lockstep-checks/spec.md) — Lockstep validation, traceability, plan format, doc-fact projection, and packaging checks.
- [plan-run](openspec/specs/plan-run/spec.md) — Headless plan execution (`lockstep run-plan`, `accept write`, `accept check`) with hidden acceptance tests and departure reports.
- [prior-art](openspec/specs/prior-art/spec.md) — Prior-art record validation (`proposal.md` inline `## Prior art` or `prior-art.json`) for OpenSpec changes adding requirements.
- [privacy-gate](openspec/specs/privacy-gate/spec.md) — Public-repository commit privacy-read gate and owner-based `gh` CLI routing.
- [project-graph](openspec/specs/project-graph/spec.md) — Resolving the cross-repository project graph path from `PROJECT_GRAPH` or default-branch `lockstep.yaml`.
- [session-start](openspec/specs/session-start/spec.md) — Configurable `SessionStart` orientation hook injecting `generated/INDEX.md`, baseline docs, stale checkout warnings, and red criteria rows.
- [shell-targets](openspec/specs/shell-targets/spec.md) — Shell command parser identifying write/redirect/inline-script target paths for `edit-guard` and read-only checks for `lockstep refresh`.
- [ship-budget](openspec/specs/ship-budget/spec.md) — Merge-check time budget streaming, slow-step reporting, and `ship.check_budget` validation and repair.
- [ship-check-choice](openspec/specs/ship-check-choice/spec.md) — Default-branch `ship.check` and `ship.check_override` resolution, verdict logging, and replay.
- [ship-fast-lane](openspec/specs/ship-fast-lane/spec.md) — Doc-only fast lane, transient merge-race retry, push hook dedup, memory admission wait, and post-check default-branch freshness retry.
- [ship-merge](openspec/specs/ship-merge/spec.md) — Local-check merge gate (`ship`): catch-up rebase, check-slot locking, pre-check gates, PR push/merge, and post-merge lane sweep.
- [ship-regen](openspec/specs/ship-regen/spec.md) — Automatic regeneration and generated-text-only commit of stale Lockstep output before `ship` checks.
- [ship-sprawl](openspec/specs/ship-sprawl/spec.md) — Anti-sprawl merge gates: `max_prod_lines` budgets, single-file byte caps, unused definitions, size-estimate reports, and eval-harness guards.
- [ship-status](openspec/specs/ship-status/spec.md) — Posting the `ship` GitHub commit status and managing the repository `ship` ruleset (`ship-ruleset`).
- [starter-template](openspec/specs/starter-template/spec.md) — Portable Copier starter template (`copier.yml` + `template/`): greenfield 1-behavior layout, `contracts.py`, `DECISIONS.md`, and verification hooks.
- [ui-critic-gate](openspec/specs/ui-critic-gate/spec.md) — SHA-bound Cold-Start UX Critic receipt gate for structural frontend UI changes.
- [worktree-cleanup](openspec/specs/worktree-cleanup/spec.md) — The worktree-cleanup add-on (`aes-worktree-cleanup`, `src/aes_addons/worktree_cleanup/`) removes finished git worktrees, saves abandoned uncommitted work to...
<!-- lockstep:specs:end -->

## Repository shape

The roots declared in `.agentic/repo.yaml` are a pilot contract. If the contract proves wrong, record the friction/proposal; do not create ad hoc top-level homes.

## References

- `wiki/index.md` — progressive-disclosure navigation only; follow links to native authority.
- `wiki/audit.md` — explicit register of repository inconsistencies, concerns, recommendations, and grouped open questions.
- [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md) — current direction and remaining work (aes-config).
- `.agentic/repo.yaml` — repository protocol and concern roots.
- `docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md` — AES-local modular-design integration and the stop rule for standalone ACA work.
- `docs/architecture/SYSTEM_BOUNDARY.md` — AES-specific normative target.
- `docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md` — provider-independent verification and transitive executed-subject evidence boundaries.
- `BrianMills2718/wiki_methodology@0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe` — adopted project-agnostic methodology authority.
