# Agentic Engineering System — Canonical governance

Start with [.project-brain/now.md](.project-brain/now.md) when resuming work, or [docs/INDEX.md](docs/INDEX.md) when answering a question; open only the governing spec, architecture, or decision document the current task actually needs (do not load all six reference docs for a narrow change).
The goal is **autonomous, effective coding agents**; code/documentation alignment supports it.
Lockstep links OpenSpec specifications, code (`Implements:` pointers with optional downward
`Requirement text (generated):` blocks and 1-to-1 upward `Status:` lines), tests (`@pytest.mark.req`),
LikeC4 → `import-linter` layer contracts, docs-standard enforcement (`lockstep check docs`), auto-generated
`docs/INDEX.md` + `docs/generated/files.md`, and narrow `PreToolUse` derived-target guards. When a change moves where the project stands, update `.project-brain/now.md` in the same pull request.

### Current state

See [.project-brain/now.md](.project-brain/now.md) for the current snapshot, active add-ons (`full_checks/`, `seams/`, `worktree_cleanup/`, `plan_fidelity/`, `feedback_triage/`, `semantic_spectrum/`), retired subsystems (`v0.1.0` legacy engine, `code2-workspace` ops scripts, retired Company Planning), and open evaluation work. Direction: [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md). Behavior changes here go through OpenSpec (`openspec/specs/`); merges go through `ship` from git worktrees.

## Commands

```bash
uv venv .venv && uv pip install -e '.[dev]'   # every extra: a skipped test fails (Lockstep's pytest plugin)
uv run --all-extras python -m lockstep.plumbing.verify             # cross-platform verify (doc facts, configured checks, mypy, pytest)
uv run --all-extras python -m lockstep.plumbing.verify --step full # verify plus the slow end-to-end tests (or `make check-full`)
```

## Principles

- Project-agnostic architecture stays in `wiki_methodology`; link to it, do not restate it as a second authority.
- AES-specific normative architecture lives in [docs/architecture/arc42.md](docs/architecture/arc42.md) and [docs/architecture/model.c4](docs/architecture/model.c4) (`docs/architecture/` holds only `arc42.md` and diagrams).
- Accepted durable choices and ruled-out options live in one uniform file: [docs/decisions/DECISIONS.md](docs/decisions/DECISIONS.md) (`docs/decisions/` holds only `DECISIONS.md` unless explicitly listed in `docs.decisions_allow_extra`).
- Current implementation truth comes from revision-bound characterization/evidence (`lockstep status`, [docs/REVIEW_BRIEF.md](docs/REVIEW_BRIEF.md)), not timeless status prose.
- Software repositories use auto-generated [docs/INDEX.md](docs/INDEX.md) and [docs/generated/files.md](docs/generated/files.md), never a hand-maintained `wiki/` (enforced by `checks.docs: block`).
- Every Git-tracked file is summarized in [docs/generated/files.md](docs/generated/files.md) (`file_index: true`) directly from its own docstring, YAML front matter, or first heading.
- Existing systems remain capability authorities until an accepted disposition selects reuse, extend, adapt, supersede, salvage, historical, not-applicable, or unresolved.

## Workflow

- For new user-facing behavior or a major strategy, explain the trade-off and confirm one worked example in the person's terms. Reuse an explicit answer while it still applies. Explore safely and fix routine defects autonomously. At handoff show expected versus actual output from the real entry point and revisit affected tests and docs.

- Ask what could change the choice. Reuse existing solutions where they fit. Reason from constraints, specify costly commitments early and try the smallest realistic case for an unresolved fact. Test as you build. Judge a design once the relevant path works as intended. Compare alternatives only when the result would change a decision.
- **Upfront AES planning (`lockstep planning`):** Before starting substantive or structural work (new behavior/spec, `model.c4` boundary change, `GOAL.md` change, glossary edit, or large diff), run `uv run lockstep planning status` to inspect configured checks, align open design calls with Brian, update the affected source files (`docs/GOAL.md`, `docs/model/glossary.yaml`, `docs/architecture/model.c4`, `openspec/specs/`, `docs/decisions/DECISIONS.md`), and run `uv run lockstep planning check --render` to refresh `docs/generated/plan-review.md` when review applies (`guard.spec_first: block` refuses creating a new governed behavior module without an approved spec).
- Apply AES-CAP-001 through AES-CAP-005 ([arc42.md](docs/architecture/arc42.md#2-constraints)) and [Modular product design through AES](docs/decisions/DECISIONS.md#2026-09-22--modular-product-design-through-aes-instead-of-a-parallel-platform) during normal product design: adopt a sufficient existing product/framework first, use its native modules and extension points, and record the disposition in the proposal.
- Keep cohesive reusable behavior behind clean module seams (`lockstep.contracts`); keep consequential product policy in committed `lockstep.yaml` settings, never environment-variable overrides.
- Every blocking check must provide a runnable recovery path or an explicit human escalation boundary, plus a negative-control test proving it refuses known-bad inputs.
- Plan completion never closes a gap by itself; fresh observation and re-characterization determine closure.
- Verification is provider-independent under [Provider-independent verification](docs/decisions/DECISIONS.md#2026-09-18--provider-independent-verification-and-transitive-evidence-reuse): local/external execution is first-class, hosted CI is optional infrastructure.
- Proposed changes to the adopted methodology go through the owning methodology repository (`wiki_methodology`); this consumer does not silently redefine the standard.

## Find the editable source

Use `lockstep map <path>` to follow an affected rule, example, reader or test. Edit the owner and run `lockstep check project` to regenerate derived views. Before adding a permanent file, identify its distinct purpose and consumer. Review `lockstep map --changes` against the branch base before handoff. Evidence gaps deserve inspection, never automatic deletion.

## Core Model

Core primitives: OpenSpec capability (requirement + scenario), `Implements:` pointer, `@pytest.mark.req` test,
LikeC4 layer contract (`docs/architecture/model.c4`), and the generated routing index (`docs/INDEX.md`).
Boundaries: this repository owns Lockstep, its add-ons, and the starter template; consumers pin it and never fork it. Out of scope: consumer repo behavior.
Architecture layers ([docs/architecture/model.c4](docs/architecture/model.c4) → `.importlinter`):

- `src/lockstep/contracts.py` — stdlib-only shared data contracts, constants, and pure validators.
- `src/lockstep/plumbing/` — pure IO, config, OpenSpec, layout, git, AST, markdown, receipt, and cross-platform adapters (zero domain imports).
- `src/lockstep/checks_domain/` — core 1-behavior commit checks, acyclic projections, routing index, and status reporting (live counts in `docs/INDEX.md`).
- `src/lockstep/guard_domain/` — 1-behavior edit-guard, shell-target, session-start, init, and telemetry modules.
- `src/lockstep/ship_domain/` — 1-behavior merge-gate, fast-lane, sprawl, budget, and regen modules.
- `src/aes_addons/full_checks/` — opt-in `profile: full` checks (`changed`, `test-first`, `suppressions`, `docmeta`, `instructions`, `core-model`).
- `src/aes_addons/seams/` — opt-in Python component seam boundary checker (`lockstep check seams`).
- `src/aes_addons/worktree_cleanup/` — 1-behavior worktree-cleanup add-on modules (governed by convention alongside core domains).
- `src/aes_addons/plan_fidelity/` — optional offline task-plan checks (governed by convention alongside core domains).
- `src/aes_addons/feedback_triage/` — optional offline telemetry catch/false-alarm triage and local `agent-feedback.v1` queue (`lockstep feedback`, governed by convention alongside core domains).
- `src/aes_addons/semantic_spectrum/` — optional Semantic Spectrum rung/glossary checker (`lockstep spectrum`) and proportional Human-Attention Review Packet + two-tier provenance gate (`lockstep plan-review`, governed by convention alongside core domains).

Every behavior capability (`openspec/specs/*/spec.md`) with its 1-to-1 module link, plain-English `Status:`, and the live **Projection Flow Map** is indexed automatically in [docs/INDEX.md](docs/INDEX.md).

## Repository shape

The roots declared in [.agentic/repo.yaml](.agentic/repo.yaml) and `document_homes:` in [lockstep.yaml](lockstep.yaml) define where every document belongs; do not create ad-hoc top-level homes or extra architecture files.

## References

- [docs/INDEX.md](docs/INDEX.md) — auto-generated plain-English routing front door (start here).
- [docs/GOAL.md](docs/GOAL.md) — repository purpose, scope, core loop, and falsifiable thesis.
- [docs/architecture/arc42.md](docs/architecture/arc42.md) & [docs/architecture/model.c4](docs/architecture/model.c4) — single architecture document and enforceable component diagram.
- [docs/decisions/DECISIONS.md](docs/decisions/DECISIONS.md) — living decisions log and ruled-out options.
- [docs/REVIEW_BRIEF.md](docs/REVIEW_BRIEF.md) — self-contained current-state briefing and verified evidence.
- [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md) — current direction and remaining work.
- [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe) — adopted project-agnostic methodology authority.
