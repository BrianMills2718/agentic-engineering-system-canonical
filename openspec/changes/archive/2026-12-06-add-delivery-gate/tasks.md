# Tasks: add-delivery-gate

- [x] Implement `src/lockstep/delivery_gate.py` and wire `--record-delivery-check` / `--delivery-override` into `src/lockstep/ship.py` without growing `ship.py` past 785 lines.
- [x] Extend `src/lockstep/session_start.py` to append red `criteria-list.json` rows when present.
- [x] Add `template/criteria-list.json` and `_exclude` update guard in `copier.yml`.
- [x] Register `src/lockstep/delivery_gate.py` in `lockstep.yaml` and update `.project-brain/now.md`.
- [x] Add `@pytest.mark.req` tests in `tests/test_ship.py`, `tests/lockstep/test_polyrepo_docmeta_session_start.py`, and `tests/test_template_portable.py`.
