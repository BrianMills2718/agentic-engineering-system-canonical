# Lean ship planning defaults, layout-free template, and focused 1-tool goal doc

Plan size: small
Wording-only: ship/off-in-lockstep-yaml-on-the-default-branch-skips-the-gate, ship/a-branch-cannot-switch-its-own-planning-gate-off-in-lockstep-yaml, ship/warn-passes-a-plan-verdict, ship/warn-still-refuses-a-validator-that-cannot-be-fetched, ship/a-bad-planning-mode-refuses, lockstep-init/a-second-run-changes-nothing, lockstep-init/existing-settings-keep-their-other-keys, lockstep-guard/a-governed-file-outside-every-fixed-glob-is-warned-about, lockstep-guard/a-file-under-a-fixed-glob-is-refused, lockstep-guard/guard-mode-block-refuses-an-unplanned-governed-file, lockstep-guard/pcw-mode-overrides-guard-mode

## Why

Empirical review of 1,800 logged `ship` verdicts showed `one-page plans` caught 0 issues in 913 runs and all 72 `planning gate` warns were identical stale-package noise. Under the settled lean AES v2 design (2026-12-02), AES canonical is 1 focused tool (`Lockstep + OpenSpec + LikeC4 + ship`), `planning.gate` and `one_page_plans` default to `off` unless explicitly opted in, and a fresh Copier copy ships a lean `lockstep.yaml` (`generated_wiki: true`, `file_index: true`, `document_homes:`, no `layout:` rows or mid-turn coding blocks required).

## Prior art

- Checked existing `src/lockstep/checks/config.py`, `src/lockstep/init_repo.py`, `template/lockstep.yaml.jinja`, and `docs/planning/next.goal.md` (decision: **modify** in place rather than adding a parallel template or config format).

## What changes

- `ship/planning-gates-are-set-in-lockstep-yaml`: absent `planning:` file, section, or key defaults to `off` instead of `warn` (explicit `block` or `warn` continues to work unchanged).
- `lockstep-init/init-installs-lockstep-in-a-repository-without-overwriting`: `lockstep init` writes `planning:` with `gate: off` and `one_page_plans: off`.
- `portable-template/a-fresh-copy-ships-its-planned-file-layout` and `lockstep-guard/an-unplanned-file-is-refused-where-the-plan-marks-it-fixed-and-warned-about-elsewhere`: fresh Copier copies ship a lean `lockstep.yaml` with `generated_wiki: true`, `file_index: true`, and `document_homes:` (no `layout:`, `governed:`, or `fixed:` by default); `PreToolUse` refuses direct edits to `generated/` while allowing new `.py` files without blocking mid-turn; `PostToolUse` runs `lockstep refresh`.
- Update `docs/planning/next.goal.md` in place to the settled 1-tool boundary and retire merged `openspec/changes/archive/2026-12-02-*` folders.

Source: Brian, 2026-12-02 (lean AES v2 design settled in `/grill-me` and `/goal`).
