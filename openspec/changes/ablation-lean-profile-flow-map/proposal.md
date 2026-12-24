# Proposal: Bucket 1 Ablation, `profile: lean | full`, Live Projection Flow Map, and Blocking Line Cap

Plan size: small

## Verbatim request

Brian (2026-12-23):
- "yeah i wan tthis '1. Clear bloat / excessive docs — recommend cutting now (git history keeps all of it)' but also just the opinated nature anof aes was suppsoed to stop thsi from happening"
- "i approve your recomemndations"

## Prior art

- `lockstep.yaml` already supports per-check `block` / `warn` / `off` modes, `_RETIRED_CHECKS`, and `maintainability.total_mode: block`. Adding `profile: lean | full` layers clean preset defaults on top of the existing config parser without breaking any existing consumer repository.

## Class / Mechanism / YAGNI

- **Class of failure:** One-way feature accumulation and report-only line budgets allowed parked/redundant subsystems (`plan_run`, `check_mutation`, `layout_scaffold`, `symbol_gate`, `project_graph`, 55 redundant per-capability wiki pages, and ~2,000 lines of duplicated generated docstrings) to persist, while `docs/INDEX.md` only showed custom `projections:` instead of the full active `source → target` map.
- **Mechanism:**
  1. Remove Bucket 1 retired bloat (`plan_run.py`, `plumbing/plan_io.py`, `check_mutation.py`, `layout_scaffold.py`, `symbol_gate.py`, `project_graph.py`, and all 55 generated `docs/generated/wiki/*.md` pages), moving `text_after`/`derived_docstring_reason` into `plumbing/hook_io.py` so `edit_guard.py` keeps 100% of its derived-target protection.
  2. Add `profile: lean | full` in `plumbing/checks_config.py` (defaulting `init`, `template/`, and canonical to `profile: lean`, where core projections/docs/arch/layout block and heavy ceremony checks + downward docstring copying default off while staying 1-line overridable).
  3. Add auto-generated `## Projection Flow Map (Source → Target)` (Mermaid `flowchart LR` + table of every active built-in and custom projection) to `docs/INDEX.md`.
  4. Flip canonical's `maintainability.total_mode` from `report` to `block` at `max_prod_lines: 15200` (tight ceiling above the cleaned executable core line count, down from `16,587`).
- **YAGNI:** Keep stricter checks (`trace`, `changed`, `test-first`, `sources`, `suppressions`, `core-model`, `docmeta`, `instructions`, `maintainability`, `seams`, `ship` gates) configurable under `profile: full` / per-check overrides until telemetry proves which ones can be pruned next.

## Shortcuts / Left Out

- **Consumer repos untouched:** Other local repositories stay untouched until canonical lands cleanly and Brian approves rollout.
