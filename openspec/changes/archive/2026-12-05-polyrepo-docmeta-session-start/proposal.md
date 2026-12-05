# Configurable Cross-Repo Projections, Docmeta Folders, Untraced Modules, and SessionStart Orientation

Plan size: small

## Why

Teams working across federated polyrepos or with active `docs/` trees hit three deterministic drift gaps in Lockstep:

1. `projections:` cannot reference read-only committed facts from a sibling capability repository without hand-copying or writing bespoke scrapers.
2. `docmeta` only checks `wiki/` (leaving stale unlabelled drafts in `docs/` unchecked), and `trace` only checks spec -> code (missing new `src/` modules with public definitions and zero `Implements:` links).
3. `SessionStart` is not installed by `lockstep init` and only prints `generated/wiki/index.md`, leaving agents without active OpenSpec capability summaries or a local stale-checkout warning before editing.

All three additions must be opt-in or configurable in `lockstep.yaml` and completely shareable (no machine-specific or personal workspace paths).

## Prior art

- `src/lockstep/doc_projection.py`: already validates and projects Markdown/YAML/JSON/Python facts deterministically within one repo.
- `src/lockstep/checks/docmeta.py`: already validates front matter (`type`, `status`, `last_checked`, `successor`, `source_of_truth_for`) and two-link index reachability for `wiki/`.
- `src/lockstep/checks/trace.py` and `src/lockstep/checks/markers.py`: already inspect `src/` AST for `Implements:` docstrings.
- `template/{.claude/settings.json, .codex/hooks.json, .agents/hooks.json}` and `src/lockstep/init_repo.py`: already wire Claude, Codex, and Antigravity hooks.
- Decision: modify
