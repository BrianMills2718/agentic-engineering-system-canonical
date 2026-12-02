# Purely navigational generated wiki, file-local file index, and dead script cleanup

Plan size: small

## Why

Two issues found in the 2026-12-02 audit (and resolved by Brian's D4 and D6 decisions):

1. `generated/wiki/<capability>.md` was pasting every OpenSpec requirement's full multi-paragraph prose verbatim — duplicating normative specs instead of acting as a purely navigational index linking to the owning spec, implementing code (`file:line`), and tests.
2. `lockstep.yaml` grew to 3,449 lines (653 `layout:` rows covering every tracked file in the repository) to drive `generated/files.md`, violating Decision 0013 (truth lives where it is edited) and forcing unrelated catalog churn whenever any doc, test, or archived change changed.
3. Four scripts in `scripts/` (`check_capability_aliases.py`, `discovery_journey.py`, `pane_diagrams.py`, `project_meta_ledger.py`) and their tests have zero callers across the repository, `code2-workspace`, and systemd timers.

## What changes

- `lockstep-plan-format/a-layout-repository-generates-one-wiki-page-per-capability`: `generated/wiki/<capability>.md` renders a purely navigational page — linking to `index.md` and `openspec/specs/<capability>/spec.md`, showing a concise one-line summary (first sentence) per requirement linking to the spec (never pasting full multi-paragraph spec prose), deduplicated implementing `file:line` links, scenario test links, and coverage state.
- `lockstep-plan-format/aes-plans-every-tracked-file`: `lockstep check project` generates `generated/files.md` directly from each tracked file's own metadata (Python docstring first sentence, Markdown front-matter `description:` / `## Purpose` / `# Heading`, or comment/type fallback) when `file_index: true` is set in `lockstep.yaml`. AES's `lockstep.yaml` shrinks from 653 rows (`governed: [".", "src/lockstep/"]`) down to `src/lockstep/` only, keeping `wiki/index.md` linked to `generated/files.md`.
- Delete the four verified-uncalled scripts and their four test files (`check_capability_aliases.py`, `discovery_journey.py`, `pane_diagrams.py`, `project_meta_ledger.py`).

Source: Brian, 2026-12-02, "ok i approve all your reocmmendations" (D4 and D6).
