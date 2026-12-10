## Why

Core Lockstep is over its own size limit (15,104 production lines against `max_prod_lines: 15000`), and the Company
Planning merge checks (the planning-package gate, the one-page-plan check, the plan-repair and upkeep exemptions)
are used only by repositories that turn them on; both gates default to `off`. The first add-on
(`src/aes_addons/worktree_cleanup/`) already has its own 2,500-line budget outside core, so the planning checks
move there and core shrinks.

Source: Brian, 2026-12-10, "i want all fo thee done" (the plan item "split ship.py"; direction: a core plus
switchable add-ons, Brian, 2026-12-08).

## Verbatim request

> Move the Company Planning merge checks (`src/lockstep/ship_planning.py` [...] plus their one-page-plan and
> planning-gate pieces) out of core into an add-on such as `src/aes_addons/company_planning/`. Settings are
> unchanged: `planning.gate` and `planning.one_page_plans` in `lockstep.yaml`, still default off. `ship` calls the
> add-on through the same loader pattern worktree-cleanup uses. Behavior for repositories that turned them on
> (company-planning runs the gate in warn mode) must be identical; prove it with the existing tests, moved. Core
> production lines should end under `max_prod_lines` 15000.

## What Changes

- New add-on `src/aes_addons/company_planning/gates.py` holds the code that moved out of `ship.py` and
  `ship_planning.py`: the planning-package gate and its validator launch, the new-repository and plan-list rules,
  the one-page-plan refusal, and the plan-repair, upkeep-only and record-only exemptions.
- `ship` loads the add-on in-process only for a gate that is on. If the add-on cannot be imported, that gate
  refuses as "unavailable" (never passes silently).
- Core keeps the shared helpers: the default check, environment preparation, the merge base, one-page-plan
  reading, and the settings reader.
- `lockstep plan check` and `scripts/plan_content.py` read the same functions from the add-on.
- No setting, message, refusal or exit status changes for a repository with the gates on or off.

## Shortcuts / Left Out

- The tests stay in `tests/test_ship.py` and are repointed to the add-on's names (a move into
  `tests/aes_addons/` needs shared fixtures split first; left for a later change). They pass unchanged otherwise.
- The add-on is loaded in-process (an import), not as a subprocess like `aes-worktree-cleanup`: the gates need the
  run's log and step runner, and a subprocess would change the output order the tests check.
- The `SHIP_PLANNING_VALIDATOR` and `SHIP_COMPANY_PLANNING` environment variables are untouched (out of scope).
- Splitting `ship.py` into smaller modules is a separate change after this one.
- With the add-on missing, a refused gate goes straight to a refusal: the plan-repair and upkeep-only exemptions
  live in the add-on, so they cannot run either. This fails closed and only applies when the add-on cannot be imported.
- `ship.PLANS_DIR` and `ship.incomplete_pages` stay importable from `lockstep.ship`, because code2-workspace's
  `git-hooks/planning-gate.sh` reads them; the other moved names (`ship.plan_unchanged_since` and the planning
  constants) are no longer re-exported. `scripts/plan_content.py` was repointed.

## Impact

- `src/lockstep/ship.py`, `src/lockstep/ship_planning.py`, `src/lockstep/plan_check.py`, `scripts/plan_content.py`,
  `lockstep.yaml` (layout rows), `src/aes_addons/company_planning/`, tests.
- Spec delta: `ship` (one added requirement).

## Prior art

Decision: adopt (the worktree-cleanup add-on pattern and the add-on size budget already in `lockstep.yaml`
`maintainability.addons`). See `prior-art.json`.
