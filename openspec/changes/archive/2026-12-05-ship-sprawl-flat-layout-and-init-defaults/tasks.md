## Tasks

- [ ] Extend `src/lockstep/ship_sprawl.py` to discover flat-layout Python packages alongside `src/` and `scripts/`, and add `default_max_prod_lines(repo: Path) -> int`.
- [ ] Enable `maintainability.max_prod_lines: 3000` in `template/lockstep.yaml.jinja` and emit `maintainability.max_prod_lines` from `src/lockstep/init_repo.py`.
- [ ] Add `@pytest.mark.req` tests in `tests/test_ship_sprawl.py` and `tests/lockstep/test_lockstep_init.py`.
- [ ] Remove archived `openspec/changes/archive/2026-12-05-ship-sprawl-budget-gate`, archive this OpenSpec change, refresh `docs/specs` and `generated/`, run `make check`, run `Publish Checker`, and ship.
