# Tasks

- [x] Update tests first for `checks/config.py` and `checks/parts.py` so retired `helper-reuse` and `planning.skills` fail on `origin/main`.
- [x] Remove retired modules (`replay.py`, `replay.html`, `read_before_write.py`, `record.py`, `checks/helper_reuse.py`, `checks/prompts/helper_reuse/`, `checks/plugin_settings.py`, `wiki.py`) and their tests, CLI wiring, `lockstep.yaml` layout rows, `pyproject.toml`, and `Makefile` references.
- [x] Strip legacy `.aes/` `documents:`/`files:`/`rubrics:` validation paths from `side_file.py` and `unplanned_files.py`, keeping `unplanned_reason`, `governing_folder`, and `allowed_listing` intact for opt-in `layout:` and `governed:`.
- [x] Retire `docs/rules/legacy-dispositions.yaml`, `docs/architecture/aes.c4`, and `docs/architecture/pane/{aes_parts,aes_loop}.txt`, updating inbound links.
- [x] Archive the OpenSpec change, run `lockstep check project`, verify `>=2,000` prod lines reclaimed and `FORCE_FULL_CHECK=1 make check` passes, run `publish-checker`, and merge via `ship`.
