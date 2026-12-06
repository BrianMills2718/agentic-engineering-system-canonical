# Lean AES v2 live; Trim Slices 1–3 complete (updated 2026-12-06)

**Current state (`main` after Slices 1–3):**

- **One focused tool (`Lockstep + OpenSpec + LikeC4 + ship`):** Lean AES v2 ([docs/planning/next.goal.md](../docs/planning/next.goal.md)) narrows `agentic-engineering-system-canonical` to OpenSpec specs (with inline `## Prior art` in `proposal.md`), Lockstep traceability (`Implements:` pointers + `@pytest.mark.req`), navigational `generated/wiki/` + file-local `generated/files.md`, reactive `PostToolUse` `lockstep refresh`, narrow `PreToolUse` derived-target read-only guard, LikeC4 → `import-linter` layer contracts, and `ship` (with `publish-checker` privacy gate on public repos).
- **Lean defaults & 40/40 Markdown cap (PRs #1137–#1159):** Pointer-only docstrings in layout/wiki/index repos; `planning.gate` and `one_page_plans` default to `off`; 36 OpenSpec specs consolidated into 7 cohesive specs (`lockstep-checks`, `lockstep-guard`, `ship`, `lane-sweep`, `project-graph`, `machine-ops`, `learning-loop`), bringing AES to `40/40` tracked Markdown files with zero `.md-file-cap.yaml` exception while preserving all 244 requirements and 568 scenarios.
- **Multi-client hooks — Claude Code, Codex, and Antigravity CLI (PRs #1168–#1169):** `lockstep-hook` and `lockstep refresh` support `--client antigravity`, `lockstep init` and `template/` ship `.agents/hooks.json`, and live headless `agy` execution in `osint-workbench` logged `PreToolUse` telemetry to `~/.local/state/lockstep/osint-workbench/hook-2026-12-04.jsonl`.
- **Dogfood & validation (2026-12-02 to 2026-12-04):**
  - `dodaf` (PRs `#597`, `#605`, `#612`, `#639`) and `osint-workbench` (PRs `#8`, `#9`, `#16`) are running lean AES v2 with `.agents/hooks.json` and logging real `.lockstep/` telemetry.
  - Standalone multi-session Python benchmarks (`ledgerflow`, `v2-large` `opsledger`, `v3-stress` 118–155 files on Haiku 5.5) confirmed `+4.5%` cost, `-11.4%` turns, `0` AST violations, and `38.5%` read-only refresh skip rate; synthetic benchmarks are paused in favor of real dogfood telemetry.
- **Anti-sprawl merge gates in `ship` (`src/lockstep/ship_sprawl.py`, 2026-12-05):** `ship` now enforces `maintainability.max_prod_lines` from `lockstep.yaml` and refuses newly added `*_evaluation*` / `*_benchmark*` / `*_experiment*` modules under `src/` across every repository merging through `ship` (honoring `checks.maintainability` `block`/`warn`/`off`).
- **Ship fast lane, merge retry, push dedup, and lane-sweep `PYTHONPATH` (`src/lockstep/ship_fast.py`, 2026-12-06):** `ship` now routes doc-only branches (`.md` outside `tests/` and `template/`) in repos with a `Makefile` `fast:` target to `make fast` on a separate lightweight `check-slots-fast` lane, retries transient GitHub `"Base branch was modified"` merge races (keeping `--match-head-commit` pinned), sets `LEFTHOOK_EXCLUDE=lockstep-fast` on `ship`'s post-check push (preserving `secrets-push`), and passes `src/` on `PYTHONPATH` to `lane_sweep.py`.
- **Recent stability & triage fixes (PRs #1161–#1170):**
  - Fixed `ship.py` `.venv` resync (`#1018`/`#1084`), `hook._removed_paths` following `cd` (`#1115`), `cogtext.py` markdown spacing (`#1134`), `template/README.md.jinja` links & `.githooks` fail-closed remote fetch (`#1135`, `#1165`), `layout_wiki.py` 65 KB file summary truncation (`#1165`), mutation-test survivors (`#1163`, `#1167`), all `#1123` replay/record/read-before-write defects (`#1162`, `#1170`), and 3 `shell_targets` parser bugs (`#1121`, partial fix in `#1170`).
  - Closed 200 resolved/retired issues (`455 -> 255` open: `20` active, `235` non-feedback-loop `on-hold`, `0` retired `on-hold + source:feedback-loop`).

## Boundaries & parked work

- **Machine-wide agent rules:** Stay in `code2-workspace/agents/core.md` (`brian-profile` Step 2 parked 2026-12-03, PR `#1164`).
- **Feedback loop timers & ops scripts moved to `code2-workspace` (2026-12-06, Trim Slice 2):** All `feedback-*.timer` units remain disabled; `lane_sweep`, `learning_loop`, and all 33 workstation/ecosystem ops scripts + their 4 OpenSpec specs (`lane-sweep`, `project-graph`, `machine-ops`, `learning-loop`) moved to `code2-workspace` (PR `#1182`) and were removed from AES `main`. Only `scripts/ship.py` and `scripts/plan_content.py` remain as thin shims alongside `src/lockstep/`.
- **Legacy `.aes/`/`cog`/`agentic_engineering_system`/`pcw` engine retired from `main` (2026-12-05, Trim Slice 3):** Removed `src/agentic_engineering_system/`, `src/pcw/`, 16 legacy bridge modules, `tests/greenfield/`, and legacy tests/fixtures; moved Python AST analysis to `src/lockstep/python_ast.py`. Preserved behind PEP-440 tag `v0.1.0` (`df14b9e04`); all 5 legacy consumers are pinned.

## Next

- Let real product sessions accumulate ~1 week of `.lockstep/` and Antigravity hook telemetry on `dodaf` and `osint-workbench` before making further AES design changes.
- Open active backlog: 20 active issues tracked via `#1054` (consolidation) and concrete fixes (`#1107` ship memory check, `#985`/`#986` edge cases, `#1047` Brian's rule decisions).
- Clean-Linux planning validator setup: [wiki/lockstep.md](../wiki/lockstep.md#install-the-planning-validator-on-a-clean-linux-account).
- Pre-2026-12-04 chronological history lives in git (`git show 7e70a70eb:.project-brain/now.md`).
