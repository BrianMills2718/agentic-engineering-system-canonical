# Task Plan

## Verbatim request

"i approve your recommendation ... i only want 1 personal key and i want all my personal stuff to be forced to go through llm_client" — enforce a configurable `ship` merge gate (`maintainability.direct_openrouter_mode` + `maintainability.direct_openrouter_allow`) that refuses newly added direct OpenRouter HTTP calls or raw `OPENROUTER_API_KEY` reads outside `llm_client`.

## Deliverables

- Add configurable `maintainability.direct_openrouter_mode` (`block` default, `report`, `off`) and `maintainability.direct_openrouter_allow` in `src/lockstep/plumbing/checks_config.py`.
- Enforce the merge gate in `src/lockstep/ship_domain/ship_sprawl.py` while staying within `max_prod_lines: 13750`.
- Add negative-control and configurability tests in `tests/ship/test_ship_sprawl.py`.

## Shortcuts / Left Out

- Existing legacy calls on the base branch are not retroactively blocked; only newly added direct OpenRouter calls or raw `OPENROUTER_API_KEY` reads on a branch are refused so unrelated merges are not disrupted.

## Decision

- Source: Brian, 2026-12-30: "i approve your recommendation ... i only want 1 personal key and i want all my personal stuff to be forced to go through llm_client"
- Agent call: confidence: high, reversible: true, reason: configurable `maintainability.direct_openrouter_mode` (default `block`, overridable via committed `lockstep.yaml`) enforces Brian's approved `llm_client`-only policy at merge time.
