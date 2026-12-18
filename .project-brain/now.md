# Lean AES v2 live — core + worktree-cleanup add-on, Ember-sweep hardened & docs reconciled (updated 2026-12-18)

**Current state (`main`):**

- **One focused tool (`Lockstep + OpenSpec + LikeC4 + ship`) + switchable add-ons:** `src/lockstep/` ships OpenSpec traceability (`Implements:` + synced `Requirement text (generated):` docstrings guarded at edit time, `@pytest.mark.req`), LikeC4 → `import-linter` contracts, 15 configurable commit checks, navigational `wiki/index.md` → `generated/wiki/` + `generated/files.md`, reactive `PostToolUse` `lockstep refresh` and narrow `PreToolUse` guards for Claude Code / Codex / Antigravity CLI (with worktree `.venv` fallbacks), pinned `lockstep init` / Copier template, and `ship` (fast doc lane, memory admission, post-check rebase guard, anti-sprawl single-file + newly-unused blocking with `total_mode: report`, deletion guards, `prior-art`, `publish-checker`, `criteria-list.json` delivery gate, UI-critic receipt gate, and default-`warn` `planning.intent_check`). Direction: [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md).
- **4 active OpenSpec specs:** `lockstep-checks`, `lockstep-guard`, `ship`, and `worktree-cleanup` (core stays under 15,000 prod lines; add-on under its own 2,500-line budget in `src/aes_addons/worktree_cleanup/`, command `aes-worktree-cleanup`, configured via `~/.config/aes/config.yaml` with built-in defaults).
- **Recent landed work (2026-12-10 to 2026-12-18):**
  - **2026-12-18 (Phase A docs & register reconciliation):** Reconciled retired `lockstep plan` (`cli.py` exits 2 naming git `786ab0cd6`; spec and `wiki/lockstep.md` updated) and removed retired Company Planning Copier answers from `lockstep-guard/spec.md`; closed/transferred 15 stale open questions in `docs/planning/open-questions.json` (leaving 4 genuinely open: `Q25`, `Q57`, `Q59`, `Q71`); documented `SYSTEM_BOUNDARY.md` env-var exceptions and add-on governance tier; aligned `mutmut==3.8.1` pin; deduplicated front-door docs and removed Dec 11 archived OpenSpec folders.
  - **2026-12-17 (Ember-sweep hardening, PRs `#1278`–`#1280`):** Fixed `init_repo()` silent `PCW_MODE=block` downgrade, `contract_lock` early-return and base-SyntaxError bypasses, `NotebookEdit` `notebook_path` guard gap, `req_markers` class qualification, `worktree_cleanup` bundle collisions / post-move busy check / relative `gitdir:` / fail-closed `idle_minutes` / cwd `OSError`, `shell_targets` `bash -c` redirects / copy-into-dir / mutating `sort`/`git branch`/`git tag`, malformed-YAML fail-closed hooks, wired `side_file_problems()` into `lockstep check`, and removed personal quote from external template ADR 0001.
  - **2026-12-11 (PRs `#1275`–`#1277`):** Retired Company Planning add-on (`src/aes_addons/company_planning/`) and `ship` planning gates (`planning.gate` stays only as a default-`off` compatibility knob in `lockstep check changed`); updated `worktree-cleanup` for built-in caches and regenerable files.
  - **2026-12-10 (PRs `#1265`–`#1274`):** Retired `lockstep plan units` (git `786ab0cd6`), switched `maintainability.total_mode` to `report` (blocking single-file bloat and newly-unused symbols), and completed the keep-or-retire doc sweep (ADRs 0010/0012/0014, `ODD.md`, `next.goal.md` preserved at git `786ab0cd6`).
- **Dogfood & validation:** Active consumer repos run Lean AES v2 with unified hook telemetry (`lockstep telemetry --days 7`), backed by `code2-workspace` `scripts/aes_pin_drift.py`. Synthetic benchmarks remain paused in favor of live dogfood telemetry against pre-declared keep/cut thresholds in [wiki/audit.md](../wiki/audit.md#3-concerns-and-risks).

## Boundaries & parked work

- **Machine-wide agent rules, ops scripts & disabled feedback timers:** Moved to `code2-workspace` (Trim Slice 2, 2026-12-06, PR `#1182`).
- **Legacy `.aes/` / `cog` / `agentic_engineering_system` / `pcw` engine:** Retired from `main` behind PEP-440 tag `v0.1.0` (`df14b9e04`, Trim Slice 3, 2026-12-05).
- **Pre-2026-12-10 chronological history:** Preserved in git (`git show 559e8d376:.project-brain/now.md` and `git show 7e70a70eb:.project-brain/now.md`).

## Next

- Ongoing 1-week live dogfood evaluation (`Q71`) across active consumer repos using `lockstep telemetry --days 7` with TP/FP labelling against `GOAL.md` / `wiki/audit.md` thresholds.
- Remaining genuinely open local questions (`docs/planning/open-questions.json`): `Q25` (fresh-user default hook loading), `Q57` (laptop-only Project Meta data custody check), `Q59` (next add-on choice), and `Q71` (dogfood outcome).
