# AES canonical decisions

Single living decisions summary and ruled-out options register for `agentic-engineering-system-canonical`.
Existing numbered ADRs ([0008](0008-provider-independent-verification-with-transitive-subjects.md),
[0009](0009-modular-product-design-without-parallel-aca-platform.md),
[0011](0011-inside-success-aes-archived-canonical-is-aes.md),
[0013](0013-truth-lives-where-it-is-edited.md),
[0015](0015-off-the-shelf-documentation-stack.md)) remain authoritative for their deep rationale; new choices
are recorded directly here (`git log` holds history).

## Accepted Decisions

### 2026-12-21 — Settled AES core loop, greenfield 1-behavior-per-file layout, and single routing front door

- Status: accepted
- Governs: docs/architecture/GOAL.md, docs/architecture/LOCKSTEP.md, src/lockstep/routing_index.py, template/
- Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding"

Adopt one coherent, zero-rework core loop across canonical, the Copier template, `lockstep init`, and
`aes-config/docs/plans/aes-direction.md`:
1. **3-part core loop:** Normative specs (`openspec/specs/`) → deduplicated downward `Requirement text (generated):`
   docstrings (once per requirement per file) ↔ upward 1-to-1 docstring `Status:` (orientation only, with spec-change
   staleness flag; live commit-bound pass/fail stays in `lockstep status`, never committed inside `generated/` or
   `.py` files) → committed `generated/INDEX.md` routing front door (`generated/files.md` for per-file catalog).
2. **Greenfield 1-behavior = 1-spec = 1-code-file = 1-test-file + `contracts.py`:** Shipped in `template/` now so
   upward `Status:` maps cleanly 1-to-1 without rework; existing multi-file brownfield capabilities degrade gracefully
   to per-capability page pointers in `generated/INDEX.md`.
3. **One home per document kind:** `docs/GOAL.md`, active-only `docs/planning/open-questions.json` (prune closed
   items; promote settled choices here), single living `docs/decisions/DECISIONS.md` (parsed by `decisions.read` and
   `sources.check` alongside legacy `[0-9]*.md` ADRs), `generated/INDEX.md`, and `wiki/` strictly optional for
   research/knowledge-synthesis repositories.
4. **Parked for later (zero rework when unparked):** standardizing `lockstep run-plan` hidden acceptance tests,
   moving `code2-workspace`/`agent-skills` harness code into `src/aes_addons/`, generated `griffe` contracts pages,
   and brownfield 1-behavior-per-file retrofits.

## Ruled Out (Do Not Re-Propose Without New Evidence)

Before proposing an alternative architecture, tool, or shortcut, check this table. Do not re-propose a ruled-out
option unless you cite concrete new evidence that invalidates the recorded reason.

| Option | Why Ruled Out | Date | Source / Evidence |
| --- | --- | --- | --- |
| Live test pass/fail or commit hashes inside committed `generated/INDEX.md` or `.py` docstrings | Writing test results mutates the git tree hash, invalidating `.code2check/run.json` and causing infinite check churn; live pass/fail belongs in `lockstep status` or git-ignored build output | 2026-12-21 | Brian, 2026-12-21 ("i approve"); `src/lockstep/checks/status.py`, `src/lockstep/layout_wiki.py` |
| Karpathy/OKF synthesis `wiki/` as a code-navigation layer in software repositories | Violates Decision 0013 ("truth lives where it is edited") and creates overlapping front doors; `wiki/` is reserved strictly for research/knowledge-synthesis repositories while software repos use auto-generated `generated/INDEX.md` | 2026-12-21 | Brian, 2026-12-21; Decision 0013; `wiki/audit.md` §6 |
| Merging `docs/GOAL.md` and `open-questions.json` into `docs/discovery.md` | Creates needless migration churn; `docs/GOAL.md` + active-only `open-questions.json` + `DECISIONS.md` already work cleanly with 1-behavior-per-file code layout | 2026-12-21 | Brian, 2026-12-21 ("i approve") |
| Company Planning merge gates and add-on (`src/aes_addons/company_planning/`) | Zero active consumers enabled `planning.gate` or `one_page_plans`; heavy paperwork with no measured catch lift | 2026-12-11 | PR `#1277`; `aes-direction.md` §3 |
| Environment-variable overrides for repository policy (`PCW_MODE`, `SHIP_ACCEPT_RERUN`) | Silent environment overrides defeat committed, reviewable enforcement; all check/guard modes live in committed `lockstep.yaml` | 2026-12-10 | PR `#1271`; `docs/architecture/SYSTEM_BOUNDARY.md` |
| Legacy v0.1/v0.2 `.aes/` / `cog` / `pcw` engine on `main` | Retired behind tag `v0.1.0` after collapsing under maintenance weight; replaced by Lean Lockstep + OpenSpec + LikeC4 + `ship` | 2026-12-05 | Tag `v0.1.0` (`df14b9e04`); `aes-direction.md` §3 |
