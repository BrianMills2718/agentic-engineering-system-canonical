# Agentic Engineering System — Canonical governance

Start with `wiki/index.md`, then `docs/architecture/GOAL.md`. The goal is
**autonomous, effective coding agents**; code/documentation alignment supports it.
Lockstep links OpenSpec specifications, code (`Implements:` pointers), tests (`@pytest.mark.req`),
LikeC4 → `import-linter` layer contracts, navigational `generated/wiki/` + `generated/files.md`
(`PostToolUse` `lockstep refresh`), and narrow `PreToolUse` derived-target guards. Read the component
contract `docs/architecture/LOCKSTEP.md` and document roles
`docs/architecture/DOCUMENTATION.md` before assessing a narrow mechanism.
These pages reconcile existing intent, not a new runtime policy.

**Project brain:** read `.project-brain/now.md` first (layout: agent-skills
`contracts/client-config/agents/project-brain.md`). When a change moves where
the project stands, update `now.md` in the same pull
request; `python3 ~/code2/workspace/scripts/hive/brain_fresh.py .` exits 1 when the brain is stale.

This repository is a protocol-pilot consumer of the standalone architecture in `BrianMills2718/wiki_methodology` at revision `0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe`.

### Current state (2026-12-06)

Lean AES v2 narrows this repository to one focused tool (`Lockstep + OpenSpec + LikeC4 + ship`; Brian, 2026-12-02,
`docs/planning/next.goal.md`). Machine-wide agent rules and workstation/ecosystem ops scripts (`hub_page`,
`project_graph_*`, `workspace_map*`, `operator_notify_*`, `learning_loop`, `md_file_cap`, `concern_issue`) live in
`code2-workspace` (extracted in Trim Slice 2, 2026-12-06); worktree cleanup came back on 2026-12-08 as the first switchable add-on (`src/aes_addons/worktree_cleanup/`, command `aes-worktree-cleanup`, own 2,500-line budget outside core). Company Planning gates (`planning.gate`, `one_page_plans`)
default to `off` (opt-in), the feedback loop timers are disabled, and the legacy `.aes/`/`cog`/`agentic_engineering_system`/`pcw`
engine was retired from `main` on 2026-12-05 behind PEP-440 tag `v0.1.0` (`df14b9e04`). Its current state is in `.project-brain/now.md`.

- Lockstep ships from this repository as package `src/lockstep/`: OpenSpec traceability, LikeC4 `arch` contracts, navigational `generated/wiki/` + file-local `generated/files.md`, reactive `PostToolUse` `lockstep refresh`, narrow `PreToolUse` derived-target guard, configurable cross-repo `projections:`, `session-start`, and `ship` (status in `wiki/lockstep.md` and `docs/planning/next.goal.md`).
- The legacy `aes` / `pcw` / `.aes/target.yaml` / `cog` engine and its 16 bridge modules were removed from `main` in Trim Slice 3 (2026-12-05); all 5 legacy consumers are pinned to older SHAs/wheels or tag `v0.1.0`.
- Self-adoption declares `doc_projection.py` in `lockstep.yaml`, installs `PostToolUse` refresh and `PreToolUse` guards for Claude Code, Codex, and Antigravity CLI (`.agents/hooks.json`, PR `#1168`), and runs `make check-doc-facts` from local/pre-commit checks.
- The retired universal AES regime stays retired: its pre-commit refusal was removed on 2026-10-14 (#789), and its own `.aes/` target, the claims and worktree machinery, the old plans and 24 old proposals were retired on 2026-11-12 (record, reasons and restore command: `docs/retired/2026-11-12.md`, git `b9c9c714c`). Merges go through `ship`; work happens in git worktrees (`~/code2/AGENTS.md`).
- On 2026-10-13 Brian moved `~/code2` to off-the-shelf tools (OpenSpec for required behavior, lefthook, GitHub Issues). Behavior changes here go through OpenSpec (`openspec/specs/`).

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
- [lockstep-checks](openspec/specs/lockstep-checks/spec.md) — Lockstep validation, traceability, plan format, doc-fact projection, and packaging checks.
- [lockstep-guard](openspec/specs/lockstep-guard/spec.md) — Edit-time PreToolUse guard, repository initialization, and Copier starter template.
- [ship](openspec/specs/ship/spec.md) — Local-check merge gate (`ship`), plan-run orchestration, and prior-art check.
- [worktree-cleanup](openspec/specs/worktree-cleanup/spec.md) — The worktree-cleanup add-on (`aes-worktree-cleanup`, `src/aes_addons/worktree_cleanup/`) removes finished git worktrees, saves abandoned uncommitted work to...
<!-- lockstep:specs:end -->

## Repository shape

The roots declared in `.agentic/repo.yaml` are a pilot contract. If the contract proves wrong, record the friction/proposal; do not create ad hoc top-level homes.

## References

- `wiki/index.md` — progressive-disclosure navigation only; follow links to native authority.
- `wiki/audit.md` — explicit register of repository inconsistencies, concerns, recommendations, and grouped open questions.
- `docs/planning/next.goal.md` — current lean AES v2 boundary and roadmap.
- `docs/decisions/0010-greenfield-v0.2-accepted.md` — AES v0.2 greenfield MVP accepted as realized (history for this repository, which no longer governs itself with it; v0.2 code and specs live at tag `v0.1.0`).
- `.agentic/repo.yaml` — repository protocol and concern roots.
- `docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md` — AES-local modular-design integration and the stop rule for standalone ACA work.
- `docs/architecture/SYSTEM_BOUNDARY.md` — AES-specific normative target.
- `docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md` — provider-independent verification and transitive executed-subject evidence boundaries.
- `BrianMills2718/wiki_methodology@0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe` — adopted project-agnostic methodology authority.
