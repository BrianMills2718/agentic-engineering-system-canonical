## Tasks

- [x] 1. Update `template/lefthook.yml.jinja`, `template/AGENTS.md.jinja`, and `template/Makefile` so `pre-commit` never runs `lockstep-fast` or `make fast` while keeping `no-env-file`, `secrets-staged`, `post-commit` `results-page`, and `pre-push` `lockstep-fast`.
- [x] 2. Update `src/lockstep/init_repo.py` (`_lefthook`) and `README.md` so `lockstep init` writes `lockstep` under `pre-push` and cleanly migrates its own exact earlier generated `pre-commit` `lockstep` command to `pre-push`.
- [x] 3. Add `template/docs/decisions/DECISIONS.md.jinja` with living decisions and `## Ruled Out (Do Not Re-Propose Without New Evidence)`, exclude it on `copier update` in `copier.yml`, and link it concisely from `template/wiki/index.md.jinja`, `template/docs/index.md.jinja`, and `template/AGENTS.md.jinja`.
- [x] 4. Update tests in `tests/test_template_portable.py`, `tests/lockstep/test_lockstep_init.py`, and `tests/lockstep/checks/test_lockstep_doc_projection.py` with exact `@pytest.mark.req(...)` markers.
- [x] 5. Archive the OpenSpec change, refresh projected docs/docstrings/wiki/file index and `.project-brain/now.md`, run targeted tests, cross-family review, `gitleaks` + privacy check, and merge via `ship`.
