## Why

The 2026-12-06 repository audit identified four interlocking structural contradictions in Lean AES v2:

1. **Dual wiki front doors (`1A`, `Q64`):** `AGENTS.md` and `wiki/index.md` vs. `SessionStart` hooks and Copier templates pointing only to `generated/wiki/index.md`, while `generated/wiki/` omitted pre-code contracts (LikeC4/UML diagrams, schemas, domain models, semantic spectra, `UI Object Model`, and `research/` synthesis).
2. **Contradictory planning templates (`3A`, `Q66`, `Q70`):** `planning.gate` defaults to `off`, yet `template/docs/GOAL.md.jinja`, `template/docs/GOAL.sources.json`, `template/AGENTS.md.jinja`, `template/docs/index.md.jinja`, and `checks/changed.py` still required Company Planning's `goal_provenance.py` and `Plan size:`/`Planning package:` ceremonies, and `template/AGENTS.md.jinja` still stated pointer-only docstrings after Slice 2 (`2B`) enabled synced requirement docstrings.
3. **Partial concern roots and unguarded research wall (`4A`, `Q67`):** `template/lockstep.yaml.jinja` declared only a subset of the adopted `wiki_methodology` 6+9 concern roots, AES's own `lockstep.yaml` lacked `document_homes:`, and nothing prevented normative `### Requirement:` or `Implements:` declarations from creeping into non-normative `research/`.
4. **Template vs. `lockstep init` drift (`Q72`):** `lockstep init` still wrote legacy `guard: {mode: block}`, `layout: []`, no `generated_wiki`/`file_index`, no `document_homes:`, and no `wiki/index.md`.

Plan size: small

## Verbatim request

> "i apprve all yoru recomemdnaitons" (Brian, 2026-12-06, approving recommendations 1A, 3A, 4A, and `lockstep init` alignment from the 2026-12-06 audit and `/grill-me` review).

## Prior art

Reuses the adopted `BrianMills2718/wiki_methodology@0cddc6b1d` concern-root taxonomy (`docs/architecture/REPOSITORY_CONCERN_ROOTS.md`) and extends existing Lockstep modules (`session_start.py`, `layout_wiki.py`, `layout_plan.py`, `checks/changed.py`, `init_repo.py`) and Copier templates in place with zero new external dependencies.

## What Changes

- **Single navigational front door (`1A`):** Add `template/wiki/index.md.jinja` (excluded on `copier update`), update `lockstep session-start` (`session_start.py`) and all Claude/Codex/Antigravity `SessionStart` hooks (both template and AES itself) to prefer `wiki/index.md` with fallback to `generated/wiki/index.md`, and auto-index pre-code contracts (`.c4`/UML, schemas, domain models, semantic spectra, `UI Object Model`, `research/` synthesis) in `generated/wiki/index.md` with one-line file-local summaries and zero duplicated prose.
- **Crisp 1-page forward-intent planning template (`3A`):** Rewrite `template/docs/GOAL.md.jinja` as a 1-page forward-intent contract (outcome, binary done-when checks, `Out of Scope / Parked`), remove `template/docs/GOAL.sources.json`, add `template/docs/planning/open-questions.json`, update `template/AGENTS.md.jinja`, `template/docs/index.md.jinja`, and `template/README.md.jinja` to align with synced docstrings and `planning.gate: off`, and update `lockstep check changed` so missing `Plan size:` fails only when `planning.gate` is `warn` or `block` (still checking `Planning package:` whenever `Plan size: full` is explicitly written).
- **Standard concern roots and deterministic research promotion wall (`4A`):** Expand `document_homes:` in `template/lockstep.yaml.jinja`, `init_repo.py`, and AES's `lockstep.yaml` to the standard `wiki_methodology` 6+9 roots; scaffold `template/research/raw/.gitkeep` and `template/research/README.md`; add deterministic zero-LLM `research_promotion_problems` in `layout_plan.py` (enforced by `layout_problems` and `lockstep check`) refusing normative `### Requirement:` headings or `Implements:` declarations under `research/`.
- **Align `lockstep init`:** Emit `generated_wiki: true`, `file_index: true`, `guard: {mode: warn, derived_targets: block}`, standard `document_homes:`, and scaffold `wiki/index.md` when absent.

## Shortcuts / Left Out

- Pre-implementation intent-alignment check in `ship` (`5A`) is intentionally deferred to the next independent slice so this change stays cohesive and focused on navigation, templates, concern roots, and `init`.
- No LLM-maintained wiki over editable code/specs is added; upstream `research/` stays strictly non-normative with a deterministic promotion wall into `openspec/specs/`.

## Impact

- Modified specs: `lockstep-checks`, `lockstep-guard`
- Modified code: `src/lockstep/session_start.py`, `src/lockstep/layout_wiki.py`, `src/lockstep/layout_plan.py`, `src/lockstep/check.py`, `src/lockstep/checks/changed.py`, `src/lockstep/init_repo.py`
- Modified templates/config/hooks: `copier.yml`, `template/`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, `lockstep.yaml`
