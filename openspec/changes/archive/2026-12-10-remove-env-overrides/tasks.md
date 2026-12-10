## 1. Edit guard

- [x] 1.1 Remove the `PCW_MODE` read from `src/lockstep/hook.py` and the `env_override` parameter from `side_file.guard_feature_mode`
- [x] 1.2 Update the declared export signature in `lockstep.yaml`
- [x] 1.3 Convert every test that set `PCW_MODE` to write `guard:` settings; add the proof that a set `PCW_MODE` no longer changes the mode and `guard.mode: block` still refuses

## 2. Ship

- [x] 2.1 Read the hidden-test rerun command from `ship.accept_rerun` on the default branch, refusing a malformed value
- [x] 2.2 Move the rerun tests onto the committed setting; add a test that a branch-only setting is ignored

## 3. Docs and specs

- [x] 3.1 Spec deltas for `lockstep-guard`, `lockstep-checks` and `ship`; README guard sentence
- [x] 3.2 Regenerate synced requirement text (`lockstep check project`)
