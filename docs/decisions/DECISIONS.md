# AES canonical decisions

Single living decisions summary and ruled-out options register for `agentic-engineering-system-canonical`.
Existing numbered ADRs ([0008](0008-provider-independent-verification-with-transitive-subjects.md),
[0009](0009-modular-product-design-without-parallel-aca-platform.md),
[0011](0011-inside-success-aes-archived-canonical-is-aes.md),
[0013](0013-truth-lives-where-it-is-edited.md),
[0015](0015-off-the-shelf-documentation-stack.md)) remain authoritative for their deep rationale; new choices
are recorded directly here (`git log` holds history).

## Accepted Decisions

### 2026-12-23 — Enforce standard `docs/` structure with `checks.docs: block` and move generated docs to `docs/INDEX.md` + `docs/generated/`

- Status: accepted
- Governs: docs/GOAL.md, docs/architecture/arc42.md, docs/architecture/model.c4, docs/REVIEW_BRIEF.md, src/lockstep/checks_domain/check_docs.py, src/lockstep/checks_domain/routing_index.py, template/
- Source: Brian, 2026-12-23: "ok do that" (after "i want all of aes canonical to match its own standards. that is how i will judge that we have built what i want" and "ok but the other thing is that aes canoncial i though was suppsoed to enforce that these standards were followed?")

1. **All generated documentation lives inside `docs/`:** Default routing front door moves to `docs/INDEX.md` and generated catalog/capability pages move to `docs/generated/` (`files.md`, `wiki/*.md`), keeping documentation distinct from program runtime outputs while preserving backward-compatible legacy `generated/` detection (`generated_dir: generated` or existing `generated/` folder) for older consumer repos. Hand-written `docs/index.md` is retired (renamed to `docs/GUIDE.md` in `template/`) so `docs/INDEX.md` never collides on case-insensitive Windows/macOS filesystems.
2. **Enforce documentation standards as a configurable blocking check (`lockstep check docs`):** Set to `block` on canonical and fresh template copies (`off` by default when absent so legacy repos do not break unasked), with every sub-rule configurable in `lockstep.yaml` under `docs:`:
   - Required standard `docs/` files (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`) and clean `docs/architecture/` (`arc42.md` + diagrams `*.c4`/`*.mmd`/`*.puml` only unless listed in `docs.architecture_allow_extra`).
   - Forbid hand-maintained `wiki/` in software repositories (`docs.repo_kind: software`, default; allowed only with `docs.repo_kind: research`).
   - Block broken relative Markdown links across `docs/`, `README.md`, and `AGENTS.md`.
   - Require a non-empty plain-English `Status:` line on governed 1-behavior Python modules.
3. **Human-readable grouped `docs/INDEX.md`:** Lead with Goal and `## Start Reading (Architecture & Decisions)` before behaviors, group behaviors by feature folder (from `__init__.py` docstrings), and show a plain-English `What it does` column from each spec's `## Purpose` alongside `Status`, `Coverage`, and compact links.
4. **Canonical self-conformance:** Move `GOAL.md` to `docs/GOAL.md`, rename `lockstep.c4` to `model.c4`, consolidate `SYSTEM_BOUNDARY.md` + `LOCKSTEP.md` + `DOCUMENTATION.md` + `wiki/audit.md` §3 into `docs/architecture/arc42.md` and `docs/REVIEW_BRIEF.md`, remove `wiki/` and legacy `generated/`, and turn on `checks.docs: block` on canonical itself.

### 2026-12-21 — Settled AES core loop, greenfield 1-behavior-per-file layout, and single routing front door

- Status: accepted
- Governs: docs/GOAL.md, docs/architecture/arc42.md, src/lockstep/checks_domain/routing_index.py, template/
- Source: Brian, 2026-12-21: "i approve. lets make sure this is all docuemtned compedniously and in line with aes cnaoncial dogfooding"

Adopt one coherent, zero-rework core loop across canonical, the Copier template, `lockstep init`, and
`aes-config/docs/plans/aes-direction.md`:
1. **3-part core loop:** Normative specs (`openspec/specs/`) → deduplicated downward `Requirement text (generated):`
   docstrings (once per requirement per file) ↔ upward 1-to-1 docstring `Status:` (orientation only, with spec-change
   staleness flag; live commit-bound pass/fail stays in `lockstep status`, never committed inside generated docs or
   `.py` files) → committed `docs/INDEX.md` routing front door (`docs/generated/files.md` for per-file catalog).
2. **1-behavior = 1-spec = 1-code-file = 1-test-file + `contracts.py`:** Adopted across all 4 canonical behavior domains
   and shipped in `template/` so upward `Status:` maps cleanly 1-to-1; existing multi-file brownfield capabilities
   degrade gracefully to per-capability page pointers.
3. **One home per document kind:** `docs/GOAL.md`, active-only `docs/planning/open-questions.json`, single living
   `docs/decisions/DECISIONS.md`, `docs/INDEX.md` + `docs/generated/`, and `wiki/` strictly optional for
   research/knowledge-synthesis repositories.
4. **Parked for later (zero rework when unparked):** standardizing `lockstep run-plan` hidden acceptance tests,
   moving `code2-workspace`/`agent-skills` harness code into `src/aes_addons/`, generated `griffe` contracts pages,
   and brownfield 1-behavior-per-file retrofits.

## Ruled Out (Do Not Re-Propose Without New Evidence)

Before proposing an alternative architecture, tool, or shortcut, check this table. Do not re-propose a ruled-out
option unless you cite concrete new evidence that invalidates the recorded reason.

| Option | Why Ruled Out | Date | Source / Evidence |
| --- | --- | --- | --- |
| Keeping both `docs/index.md` and `docs/INDEX.md` in the same repo | Collides as the exact same file on case-insensitive Windows NTFS and macOS APFS filesystems, silently clobbering hand-written prose; `docs/INDEX.md` is the sole index in `docs/` (`docs/GUIDE.md` holds template workflow notes) | 2026-12-23 | Brian, 2026-12-23 ("ok do that"); PR `#1290` live Windows NTFS test |
| Top-level `generated/` folder for new repositories | Ambiguous with runtime program outputs; moving generated documentation into `docs/INDEX.md` + `docs/generated/` keeps all documentation inside `docs/` while keeping legacy `generated/` working for older consumers | 2026-12-23 | Brian, 2026-12-23 ("ok do that"); PR `#1290` |
| Live test pass/fail or commit hashes inside committed `docs/INDEX.md` or `.py` docstrings | Writing test results mutates the git tree hash, invalidating `.code2check/run.json` and causing infinite check churn; live pass/fail belongs in `lockstep status` or git-ignored build output | 2026-12-21 | Brian, 2026-12-21 ("i approve"); `src/lockstep/checks_domain/status_report.py`, `src/lockstep/checks_domain/project_wiki.py` |
| Karpathy/OKF synthesis `wiki/` as a code-navigation layer in software repositories | Violates Decision 0013 ("truth lives where it is edited") and creates overlapping front doors; `wiki/` is forbidden in software repos (`docs.repo_kind: software`) and allowed only for research repos (`docs.repo_kind: research`) | 2026-12-21 | Brian, 2026-12-21 & 2026-12-23; Decision 0013; `src/lockstep/checks_domain/check_docs.py` |
| Merging `docs/GOAL.md` and `open-questions.json` into `docs/discovery.md` | Creates needless migration churn; `docs/GOAL.md` + active-only `open-questions.json` + `DECISIONS.md` already work cleanly with 1-behavior-per-file code layout | 2026-12-21 | Brian, 2026-12-21 ("i approve") |
| Company Planning merge gates and add-on (`src/aes_addons/company_planning/`) | Zero active consumers enabled `planning.gate` or `one_page_plans`; heavy paperwork with no measured catch lift | 2026-12-11 | PR `#1277`; `aes-direction.md` §3 |
| Environment-variable overrides for repository policy (`PCW_MODE`, `SHIP_ACCEPT_RERUN`) | Silent environment overrides defeat committed, reviewable enforcement; all check/guard modes live in committed `lockstep.yaml` | 2026-12-10 | PR `#1271`; `docs/architecture/arc42.md` §8 |
| Legacy v0.1/v0.2 `.aes/` / `cog` / `pcw` engine on `main` | Retired behind tag `v0.1.0` after collapsing under maintenance weight; replaced by Lean Lockstep + OpenSpec + LikeC4 + `ship` | 2026-12-05 | Tag `v0.1.0` (`df14b9e04`); `aes-direction.md` §3 |
