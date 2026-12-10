## 1. Move the code

- [x] 1.1 Create `src/aes_addons/company_planning/` with the planning gates moved out of `ship.py` and `ship_planning.py`
- [x] 1.2 Load the add-on from `ship` only for a gate that is on; refuse as unavailable when it cannot be imported
- [x] 1.3 Repoint `lockstep plan check`, `scripts/plan_content.py` and the tests; update `lockstep.yaml` layout rows

## 2. Specs and checks

- [x] 2.1 Spec delta under `ship`; regenerate synced text (`lockstep check project`)
- [x] 2.2 Test that an unimportable add-on refuses an enabled gate as unavailable
