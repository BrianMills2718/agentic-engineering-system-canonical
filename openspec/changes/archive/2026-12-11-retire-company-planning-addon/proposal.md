## Why

Company Planning is being archived (Brian approved the archive order on 2026-12-11; record in
`aes-config/docs/lineage/postmortem-company-planning.md`). Its merge checks lived in the add-on
`src/aes_addons/company_planning/` and were switched on only by `planning.gate` or `planning.one_page_plans`
in `lockstep.yaml` or by the copier answers. The depended-on repository turned its gate off on 2026-12-11, the
nightly company-planning gate and the mirror timer were removed, and no consumer in `~/code2` now sets either
gate to `warn` or `block`. Keeping the add-on loaded by ship would only keep dead code and a planning-package
validator that no longer has a checkout to read.

## What Changes

- Remove the add-on `src/aes_addons/company_planning/` and the `lockstep plan check` command that ran its validator
  (`src/lockstep/plan_check.py`).
- Remove the push-hook helper `scripts/plan_content.py`, which only asked the add-on whether plan content changed.
- Remove the planning-package gate, the one-page-plan gate, their copier-answer switches (`ship_planning_gate`,
  `ship_one_page_plans`) and the plan-list rules from `ship`. `ship` runs only the prior-art gate and the hidden
  acceptance gate, as before.
- `lockstep init` stops writing `planning.gate` and `planning.one_page_plans`; it writes `planning.intent_check` only.
  Existing `planning:` keys in consumer `lockstep.yaml` files are still accepted and do nothing for those two gates.
- The one-page-plan text reader in `src/lockstep/ship_planning.py` stays as a compatibility seam (`PLANS_DIR`,
  `one_page_plans`, `incomplete_pages`, `one_page_plan_gaps`). code2-workspace's `planning-gate.sh` and
  `repo_verdict.py` import it; removing it is a follow-up once those callers are repointed.
- The requirements listed under Impact are removed from `openspec/specs/ship/spec.md` and
  `openspec/specs/lockstep-checks/spec.md`.

## Prior art

Adopt-or-retire decision, not a new mechanism: the change removes a switchable add-on that nothing turns on. The
existing switch mechanism (`checks.*` and `planning.*` settings in `lockstep.yaml`) and the prior-art check stay.
Nothing outside this repository enables the add-on's gates. Checked 2026-12-11 with a read-only GitHub code search
over the Inside-Success organization (`gate: block`, `gate: warn`, `one_page_plans: block`, `one_page_plans: warn`,
`ship_planning_gate`): no match sets a planning gate to `block` or `warn`. The one `one_page_plans` setting found
(`grounded-research` `lockstep.yaml`) is `off`. The local `~/code2` `lockstep.yaml` files were checked the same day
(none sets either gate to `block` or `warn`).

## Impact

- Code: `src/aes_addons/company_planning/`, `src/lockstep/plan_check.py`, `scripts/plan_content.py`, the `plan`
  command in `src/lockstep/cli.py`, the planning-gate and add-on code in `src/lockstep/ship_gates.py` and
  `src/lockstep/ship.py`, the copier questions in `copier.yml`, and the planning section written by
  `src/lockstep/init_repo.py`.
- Specs (REMOVED requirements): `ship`: "Refuse a new repository with no planning package", "A plan repair is never
  refused", "Refuse a planning package the validator rejects", "Hold a new repository to a deployed plan", "Refuse
  goals that do not name their sources", "An upkeep-only change is never refused", "A record-only change is never
  refused", "Validate the planning package only when the merge changes plan content", "Answer the plan-content
  question for the push hook", "Check every one-page plan a merge adds or changes", "settings-come-from-config",
  "Add-on gates switch off from the copier answers", "Planning gates are set in lockstep.yaml", "Every planning-gate
  run is recorded", "Company Planning checks are a switchable add-on". `lockstep-checks`: "`lockstep plan check` runs
  only Company Planning's validator", "The validator's source is set in lockstep.yaml", "The validator can use an
  installed graph schema".
- Requirements kept: the prior-art gate, the hidden acceptance gate, the intent check (`planning.intent_check`), and
  "The project graph is named in lockstep.yaml" (its side-file check in core still applies).
