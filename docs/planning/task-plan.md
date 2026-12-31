# Task Plan

## Verbatim request

Add configurable subsystem sprawl contract and simplification checkpoint gate to ship_sprawl

## Deliverables

- Parse configurable `maintainability.subsystem_mode` (`block | report | off`) and `maintainability.subsystems` entries (`path`, `contract`, `max_commits_since_simplification`, `max_net_lines_since_simplification`) in `src/lockstep/plumbing/checks_config.py`.
- Enforce subsystem sprawl contracts (`store`, `brain`, `sender` declarations in `SYSTEM.yaml`) and automatic simplification checkpoints in `src/lockstep/ship_domain/ship_sprawl.py` without exceeding the `13750`-line core production budget or `C901` complexity limits.
- Specify the requirement and scenarios in `openspec/specs/ship-sprawl/spec.md`.
- Cover known-bad refusals (undeclared scheduler/store/brain, exceeded simplification checkpoint) and clean passes (declared contract update, shrinking branch, `report`/`off` modes) in `tests/ship/test_ship_sprawl.py`.

## Shortcuts / Left Out

- Opt-in per repository via committed `lockstep.yaml` `maintainability.subsystems` so existing repositories without subsystem contracts are unaffected until configured.
- Backfilling `SYSTEM.yaml` into downstream consumer repositories (`personal-root`, `osd-vault`) is handled in each consumer repository after this gate lands.

## Failure modes & controls

- Undeclared parallel timers, JSON state files, or LLM brain modules added silently: blocked by `_check_one_subsystem` unless declared in `SYSTEM.yaml`.
- Unbounded feature drift without simplification: blocked by `_checkpoint_finding` on growing branches while shrinking branches remain allowed.
- Complexity or line-budget regressions in AES itself: verified by `lockstep check maintainability` (`0` new findings) and `ship` core line budget (`13742 <= 13750`).
