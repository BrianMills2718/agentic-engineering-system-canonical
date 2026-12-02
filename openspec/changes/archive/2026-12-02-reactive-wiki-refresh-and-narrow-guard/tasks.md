# Tasks

- [x] Add failing tests in `tests/lockstep/test_lockstep_layout_wiki.py`, `tests/lockstep/test_lockstep_doc_projection.py`, and `tests/lockstep/test_lockstep_hook.py` for layout-free `generated_wiki`/`file_index`, PostToolUse `lockstep refresh` updating `generated/wiki/` and `generated/files.md`, and layout-free narrow `PreToolUse` derived-target guard.
- [x] Update `src/lockstep/layout_wiki.py`, `src/lockstep/wiki.py`, `src/lockstep/wiki_reach.py`, and `src/lockstep/checks/project.py` to decouple `generated_wiki` and `file_index` from requiring `layout:`.
- [x] Extend `src/lockstep/doc_projection.py` (`refresh_cli`) to auto-refresh `generated/wiki/` and `generated/files.md` alongside declared `projections:` on PostToolUse, and wire PostToolUse refresh into `template/.claude/settings.json` and `template/.codex/hooks.json`.
- [x] Narrow `src/lockstep/hook.py` so layout-free `lockstep.yaml` repos always deny direct edits to `generated/` and `<!-- lockstep facts: -->` while allowing normal `.py` edits and new files mid-turn.
- [x] Run full `make check`, `publish-checker`, and merge via `ship --keep-lane`.
