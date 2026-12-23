# AES canonical — self-conformance, visual diagram projection, unified `DECISIONS.md`, and `checks.docs: block` (updated 2026-12-23)

**Current state (`main`):**

- **One focused tool (`Lockstep + OpenSpec + LikeC4 + ship`) + optional add-ons:** `src/lockstep/` ships OpenSpec traceability (`Implements:` + synced `Requirement text (generated):` docstrings guarded at edit time, `@pytest.mark.req`), 1-to-1 upward docstring `Status:` projection into `docs/INDEX.md` (source-labeled, grouped with core Lockstep first and optional add-ons after, with `## Start Reading` normative links and a `## Fact Projections` map; live test pass/fail strictly in `lockstep status`, never committed), LikeC4 → `import-linter` contracts + auto-projected Mermaid diagram in `docs/architecture/arc42.md` §5, unified living `DECISIONS.md` (while preserving legacy ADR parsing for older consumers), 16 configurable commit checks (15 fast checks + optional `mutation` testing, with `checks.docs: block`), reactive editor hooks across Claude Code / Codex / Antigravity CLI, Copier starter template, and native Windows + Linux `ship`. Direction: [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md) and [DECISIONS.md](../docs/decisions/DECISIONS.md).
- **Active OpenSpec specs:** Every Python behavior module across `checks_domain/`, `guard_domain/`, `ship_domain/`, and `src/aes_addons/worktree_cleanup/` (plus the Copier `starter-template`) follows 1-behavior = 1-spec = 1-file and is governed by convention in `lockstep.yaml` with zero hand-maintained `layout:` rows (live computed counts in `docs/INDEX.md`).
- **Recent landed work (2026-12-10 to 2026-12-23):**
  - **2026-12-23 (Unified `DECISIONS.md`, clean `docs/decisions/` enforcement & end-to-end human-reader polish):** Folded the 5 legacy numbered ADRs (`0008`, `0009`, `0011`, `0013`, `0015`) into one uniform `docs/decisions/DECISIONS.md`, added `docs.decisions_allow_extra` enforcement to `lockstep check docs`, fixed clipped Mermaid labels in `model.c4`, reordered `docs/INDEX.md` groups so core Lockstep appears before optional add-ons, added `arch-diagram` to `## Fact Projections`, added back-links and word-boundary summaries to `docs/generated/wiki/`, removed unrelated `Q57`, and aligned all front-door docs in plain English.
  - **2026-12-23 (`#1290`–`#1293` Configurable `check-docs`, canonical self-conformance, projection visibility & Mermaid diagram):** Added `lockstep check docs`, moved generated docs to `docs/INDEX.md` + `docs/generated/`, retired `wiki/`, `docs/index.md`, and legacy `generated/`, enabled `checks.docs: block` on canonical and `template/`, labeled every projected section/column in `docs/INDEX.md`, and auto-projected a visual Mermaid diagram from `model.c4` into `arc42.md` §5 (`892 passed, 109 skipped with explicit reasons`).
  - **2026-12-21 (`#1282`–`#1289` Full 1-behavior refactor & native Windows dogfooding):** Made `ship` and `verify.py` native Windows + Linux, refactored all 4 domains into 1-behavior modules with `contracts.py` and zero-domain `plumbing/`, retired canonical's 975-line `layout:` table, and fixed 58 missing `encoding="utf-8"` file IO calls across `src/`.
  - **2026-12-10 to 2026-12-18 (`#1265`–`#1280`):** Retired Company Planning add-on/gates (`#1277`) and closed 15 stale open questions.
- **Dogfood & validation:** Synthetic benchmarks remain paused in favor of live dogfood telemetry (`lockstep telemetry --days 7`) against pre-declared keep/cut thresholds in [docs/architecture/arc42.md](../docs/architecture/arc42.md#11-risks-honest-benchmark-status-and-technical-debt) and [docs/REVIEW_BRIEF.md](../docs/REVIEW_BRIEF.md).

## Boundaries & parked work

- **Machine-wide agent rules, ops scripts & background timers:** Moved to `code2-workspace` (December 2026).
- **Retired 2026 prototype engine (`.aes/`, `cog`, `pcw`):** Preserved at git tag `v0.1.0` (`df14b9e04`, December 2026).
- **Pre-2026-12-10 chronological history:** Preserved in git (`git show 559e8d376:.project-brain/now.md`).

## Next

- Review canonical's unified `docs/INDEX.md`, visual diagram in `arc42.md` §5, and unified `docs/decisions/DECISIONS.md` with Brian before rolling out updates to other local repositories.
- Ongoing 1-week live dogfood evaluation (`lockstep telemetry --days 7`) measuring real catches vs. false alarms against `docs/GOAL.md` thresholds.
- Remaining active open questions in `docs/planning/open-questions.json`: fresh-user default session hook loading (`Q25`), next optional add-on after worktree-cleanup (`Q59`), and live dogfood outcome evaluation (`Q71`).
