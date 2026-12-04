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
request; `python3 scripts/hive/brain_fresh.py .` exits 1 when the brain is stale.

This repository is a protocol-pilot consumer of the standalone architecture in `BrianMills2718/wiki_methodology` at revision `0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe`.

### Current state (2026-12-04)

Lean AES v2 narrows this repository to one focused tool (`Lockstep + OpenSpec + LikeC4 + ship`; Brian, 2026-12-02,
`docs/planning/next.goal.md`). Machine-wide agent rules live in `code2-workspace` (`agents/core.md`), Company Planning
gates (`planning.gate`, `one_page_plans`) default to `off` (opt-in), and the feedback loop timers are disabled. Its
current state is in `.project-brain/now.md`; the map is code2-workspace `docs/architecture/model.c4`; what retires and
what stays is code2-workspace decision 0009 (the `aes` command line and `.aes/target.yaml` retire one repository at a
time).

- Lockstep ships from this repository as package `src/lockstep/`: OpenSpec traceability, LikeC4 `arch` contracts, navigational `generated/wiki/` + file-local `generated/files.md`, reactive `PostToolUse` `lockstep refresh`, narrow `PreToolUse` derived-target guard, and `ship` (status in `wiki/lockstep.md` and `docs/planning/next.goal.md`).
- The feedback machinery lives in `scripts/learning_loop`. All `feedback-*.timer` units are disabled as of 2026-12-02; see `docs/architecture/FEEDBACK_AND_POLICY.md`.
- The policy layer's rules have one home: code2-workspace `agents/` (core.md, topic files, rule-sources.md). AES keeps only the checker `scripts/learning_loop/policies.py` and the dated legacy record `docs/rules/legacy-dispositions.yaml`; the AES rules register was retired on 2026-11-25 (`docs/retired/2026-11-25.md`, git `b9c9c714c`). Questions and recommendations belong in `docs/planning/open-questions.json`, navigated by `wiki/open-questions.md`.
- The `aes` command line (`src/agentic_engineering_system/`) is still used by `lifelike` (and historical `lockstep`/`plan-code-wiki`/`whygame5` checkouts), and retires with the last consumer.
- Self-adoption declares `doc_projection.py` in `lockstep.yaml`, installs `PostToolUse` refresh and `PreToolUse` guards for Claude Code, Codex, and Antigravity CLI (`.agents/hooks.json`, PR `#1168`), and runs `make check-doc-facts` from local/pre-commit checks.
- The retired universal AES regime stays retired: its pre-commit refusal was removed on 2026-10-14 (#789), and its own `.aes/` target, the claims and worktree machinery, the old plans and 24 old proposals were retired on 2026-11-12 (record, reasons and restore command: `docs/retired/2026-11-12.md`, git `b9c9c714c`). Merges go through `ship`; work happens in git worktrees (`~/code2/AGENTS.md`).
- On 2026-10-13 Brian moved `~/code2` to off-the-shelf tools (OpenSpec for required behavior, lefthook, GitHub Issues). Behavior changes here go through OpenSpec (`openspec/specs/`).

## Commands

```bash
uv venv .venv && uv pip install -e '.[dev]'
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

## Repository shape

The roots declared in `.agentic/repo.yaml` are a pilot contract. If the contract proves wrong, record the friction/proposal; do not create ad hoc top-level homes.

## References

- `wiki/index.md` — progressive-disclosure navigation only; follow links to native authority.
- `docs/planning/next.goal.md` — current lean AES v2 boundary and roadmap.
- `docs/decisions/0010-greenfield-v0.2-accepted.md` — AES v0.2 greenfield MVP accepted as realized (history for this repository, which no longer governs itself with it).
- `docs/architecture/greenfield-v0.2/` — the v0.2 architecture that the retained `aes` library implements.
- `.agentic/repo.yaml` — repository protocol and concern roots.
- `docs/decisions/0009-modular-product-design-without-parallel-aca-platform.md` — AES-local modular-design integration and the stop rule for standalone ACA work.
- `docs/architecture/SYSTEM_BOUNDARY.md` — AES-specific normative target.
- `docs/decisions/0008-provider-independent-verification-with-transitive-subjects.md` — provider-independent verification and transitive executed-subject evidence boundaries.
- `BrianMills2718/wiki_methodology@0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe` — adopted project-agnostic methodology authority.
