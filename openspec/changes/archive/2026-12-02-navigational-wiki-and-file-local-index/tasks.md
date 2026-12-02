# Tasks

- [x] Update tests in `tests/lockstep/test_lockstep_layout_wiki.py` and `tests/lockstep/test_aes_plans_every_file.py` for purely navigational capability wiki pages (one-line summary + spec link, no multi-paragraph prose, deduplicated implementers) and file-local `generated/files.md` with `lockstep.yaml` scoped to `src/lockstep/`.
- [x] Update `src/lockstep/layout_wiki.py`, `src/lockstep/checks/project.py`, and `src/lockstep/side_file.py` to render navigational capability pages and file-local `generated/files.md` when `file_index: true`.
- [x] Shrink `lockstep.yaml` to `governed: ["src/lockstep/"]` and `src/lockstep/` layout rows, enable `file_index: true`, remove `projection-file-catalog`, and regenerate `generated/wiki/` and `generated/files.md`.
- [x] Remove the four verified-dead scripts (`check_capability_aliases.py`, `discovery_journey.py`, `pane_diagrams.py`, `project_meta_ledger.py`) and their tests.
- [x] Run full `make check`, `publish-checker`, and merge via `ship`.
