## 1. Implementation

- [x] 1.1 Move `wait_for_memory` before `with check_slot(...)` in `src/lockstep/ship.py` and disable host memory gating in `tests/test_ship.py` `make_repo()`
- [x] 1.2 Broaden `_is_doc_only_path` and `resolve_doc_fast_check` in `src/lockstep/ship_fast.py`
- [x] 1.3 Exclude both `lockstep-fast` and `lockstep-full` in `src/lockstep/ship_fast.py` `push_env()`
- [x] 1.4 Cap `pytest` xdist workers in `Makefile` (`-n $${PYTEST_XDIST_AUTO_NUM_WORKERS:-2}`)
- [x] 1.5 Skip pure docs-only staged commits in `template/lefthook.yml.jinja` `pre-commit` `lockstep-fast`
- [x] 1.6 Add/update `@pytest.mark.req` tests in `tests/test_ship_fast.py` and `tests/test_template_portable.py`
- [x] 1.7 Archive OpenSpec change, update `.project-brain/now.md`, refresh generated docs, and ship
