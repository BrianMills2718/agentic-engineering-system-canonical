# Change: Extend ship sprawl gate to flat-layout packages and default max_prod_lines in template and init

Plan size: small

## Why

Flat-layout Python repositories (such as `llm_client/`) place production modules in a top-level package directory rather than `src/`, so `ship_sprawl.py` currently reports zero lines and skips newly added eval/benchmark modules for them. In addition, newly created or initialized repositories should start with an active `maintainability.max_prod_lines` budget in `lockstep.yaml` by default instead of requiring manual opt-in.

## What Changes

- Extend `src/lockstep/ship_sprawl.py` to discover top-level flat-layout Python package directories (containing `<pkg>/__init__.py`, excluding non-production directories like `tests/`, `docs/`, `scratch/`) alongside `src/` and `scripts/` when enforcing `max_prod_lines` and refusing newly added `*_evaluation*` / `*_benchmark*` / `*_experiment*` modules.
- Enable `maintainability.max_prod_lines: 3000` by default in `template/lockstep.yaml.jinja` and have `lockstep init` (`src/lockstep/init_repo.py`) write an active `maintainability.max_prod_lines` budget (default `3000`, or existing production lines plus 5% headroom rounded up to the nearest `500`).
- Remove the superseded archived OpenSpec change folder `openspec/changes/archive/2026-12-05-ship-sprawl-budget-gate` per workspace retention policy.

## Prior art

Decision: modify

- Existing `src/lockstep/ship_sprawl.py` (merged in PR `#1190`, `0f9a525e5`) already implements the stdlib-only `max_prod_lines` budget and eval/benchmark filename refusal for `src/` and `scripts/`; extending its root discovery avoids duplicating sprawl checks across repositories.
- `template/lockstep.yaml.jinja` already reserves a commented `maintainability.max_prod_lines: 3000` slot; activating it and writing the matching block in `lockstep init` keeps all default sprawl policy inside AES canonical.

## Impact

- Affected specs: `ship`, `lockstep-guard`
- Affected code: `src/lockstep/ship_sprawl.py`, `src/lockstep/init_repo.py`, `template/lockstep.yaml.jinja`, `tests/test_ship_sprawl.py`, `tests/lockstep/test_lockstep_init.py`, `lockstep.yaml`

Source: Brian, 2026-12-05: "but on 2 shouldnt that be part of aes canonical?" and "do all hihg condience work then we will discuss the rest".
