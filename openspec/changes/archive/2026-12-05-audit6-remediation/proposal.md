# Audit 6 Remediation: Spec Currency and Guard/Seams Bug Fixes

Plan size: small
Wording-only: lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml, lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes

## Why

An independent post-PR-#1177 session audit identified verified bugs across `side_file.py` (`PCW_MODE=warn` forcing `derived_targets` to `block`), `hook.py` (`_normalize_antigravity` discarding edit content and preferring `.agents` cwd), `seams.py` (3 false negatives), `symbol_gate.py` (`__all__.extend`), `.agents/hooks.json` (linked worktree `.venv` fallback), `lane_sweep.py`/`ship_planning.py` (10 untyped exports), `check.py` (`--help`), and three stale wording clauses in `openspec/specs/lockstep-checks/spec.md`.

## What Changes

- Reconcile stale spec wording in `openspec/specs/lockstep-checks/spec.md` for `DEFAULT_OFF` (`seams`, `layout`), `planning.*` default (`off`), `prior-art` in `status --parts`, and `document_homes:` in the effective `layout` default.
- Update `src/lockstep/checks/parts.py` (`NOTE`) to state that `ship` reads both `planning.*` and `prior-art` from the default branch at origin.
- Fix the verified bugs in `side_file.py`, `hook.py` / `hook_clients.py`, `seams.py`, `symbol_gate.py`, `check.py`, `lane_sweep.py`, `ship_planning.py`, `.agents/hooks.json`, `README.md`, and `template/lockstep.yaml.jinja`.

## Prior art

- `lockstep` (`src/lockstep/checks/config.py`, `src/lockstep/checks/parts.py`, `src/lockstep/checks/seams.py`, `src/lockstep/hook.py`, `src/lockstep/symbol_gate.py`): existing modules in this repository already own these checks and guards; this change repairs defects and reconciles existing specs in place rather than adding a new capability.
- Decision: adopt existing modules and patch in place (no new tool or external dependency needed).
