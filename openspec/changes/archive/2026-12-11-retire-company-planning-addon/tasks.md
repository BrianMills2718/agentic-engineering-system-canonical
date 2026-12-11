## 1. Specs

- [ ] 1.1 Spec delta under `ship` removes the Company Planning gate requirements (REMOVED only)
- [ ] 1.2 Spec delta under `lockstep-checks` removes the plan-check and validator requirements (REMOVED only)
- [ ] 1.3 Archive with `openspec archive retire-company-planning-addon --yes`; regenerate the generated requirement text with `uv run lockstep check project`

## 2. Code

- [ ] 2.1 Delete the add-on package, `plan_check.py`, `scripts/plan_content.py` and the plan-check test
- [ ] 2.2 Remove the `plan` command from `src/lockstep/cli.py`
- [ ] 2.3 Remove the planning-gate and add-on code from `src/lockstep/ship_gates.py` and `src/lockstep/ship.py`
- [ ] 2.4 Remove the copier planning questions and the test that checks them
- [ ] 2.5 `lockstep init` writes `planning.intent_check` only

## 3. Tests

- [ ] 3.1 Remove the tests that exercise the retired gates and the plan-check command; keep the prior-art, acceptance and intent-check tests
- [ ] 3.2 Targeted pytest runs (`tests/test_ship.py`, `tests/lockstep/`), exit codes recorded in the PR
