# Tasks

1. Implement `src/lockstep/ui_critic_gate.py` with structural UI file classification, `origin/main..HEAD` diff detection, SHA-bound `$SHIP_STATE_DIR/ui_critic.jsonl` receipt storage, `--record-ui-critic`, and `--ui-critic-override`.
2. Wire `ui_critic_gate` into `src/lockstep/ship.py` (`add_arguments`, `_dispatch_record`, `_pre_check_refusal`, `_check_and_verify_fresh`) without increasing `src/lockstep/ship.py` line count.
3. Add unit and end-to-end tests in `tests/test_ui_critic_gate.py` covering all five scenarios and file-matching edge cases.
4. Register `src/lockstep/ui_critic_gate.py` in `lockstep.yaml`, archive the OpenSpec change, and refresh generated projections.
5. Run targeted `pytest`, `ruff check`, `mypy`, and Lockstep format checks.
