# Tasks: Reconcile AES Core Design

1. Reconcile `aes-config/docs/plans/aes-direction.md` and canonical architecture docs around the 3-part core loop + greenfield 1-behavior-per-file (`contracts.py`) + parked items.
2. Deduplicate downward `Requirement text (generated):` blocks across module and inner symbol docstrings in `src/lockstep/checks/project.py`.
3. Generate `generated/INDEX.md` with goal summary, active open questions, capabilities/behaviors table (1-to-1 upward docstring `Status:` + spec-change staleness flag, graceful brownfield degradation, no live pass/fail), and pre-code contract links in `src/lockstep/layout_wiki.py`, `src/lockstep/checks/project.py`, and `src/lockstep/unplanned_files.py`; prefer `generated/INDEX.md` in `src/lockstep/session_start.py`.
4. Extend `src/lockstep/decisions.py` and `src/lockstep/checks/sources.py` to parse `docs/decisions/DECISIONS.md` entries (`###` sections and `## Accepted Decisions` table rows, `Source:`/`Decider:`, `Governs:`) alongside legacy `[0-9]*.md` ADRs.
5. Update Copier `template/` and `src/lockstep/init_repo.py` for greenfield 1-behavior-per-file + `contracts.py`, `generated/INDEX.md` front door (optional `wiki/`), and single `docs/decisions/DECISIONS.md`.
6. Dogfood on `agentic-engineering-system-canonical`: prune `docs/planning/open-questions.json` to active-only, add `docs/decisions/DECISIONS.md`, regenerate `generated/INDEX.md` and docstrings, and update `.project-brain/now.md`.
7. Verify with `pytest`, `mypy`, `lockstep check` suite (`trace`, `sources`, `project --check`, `changed`, `test-first`, `docmeta`, `instructions`, `suppressions`, `core-model`, `prior-art`, `maintainability`, whole-tree layout check), and independent cold-read audit.
