## Why

1. **Pre-commit policy contradiction:** Policy `lean-commit-hooks-and-docs-fast-lane` (Brian, 2026-12-06: `"i apprve your recommendation"`) requires commit hooks to finish in `<3s` and forbids putting `lockstep-fast` or `make fast` in `pre-commit` (`pre-push` keeps `lockstep-fast`; `ship` runs `make fast` on doc-only branches and `make check` on code/spec branches once at merge time). Both `template/lefthook.yml.jinja` (still running `lockstep-fast` / `make fast` on non-doc commits) and `src/lockstep/init_repo.py` (`lockstep init` writing a multi-invocation `uvx` `lockstep` loop into `pre-commit`) contradict this policy, and `template/AGENTS.md.jinja` still claims `make fast` runs on commit.
2. **Living decision & ruled-out log in starter template:** Fresh repositories created from the Copier template currently ship only `docs/decisions/0001-use-the-code2-layout.md` and have no single living `docs/decisions/DECISIONS.md` holding accepted choices and an explicit `Ruled Out` table to stop agents from re-proposing rejected architectures across sessions.

Plan size: small

## Verbatim request

> "why does this take so long it seems like we ahve prcess maichiner y that is adding ay more friciton across al my projects than the value it provides"
> "i apprve your recommendation" (Brian, 2026-12-06, approving Policy `lean-commit-hooks-and-docs-fast-lane`: commit hooks `<3s`, never put `lockstep-fast` or `make fast` in `pre-commit`, keep `lockstep-fast` in `pre-push`, and run `make fast` / `make check` once in `ship`).

## Prior art

- **Decision: modify** existing Copier template (`template/lefthook.yml.jinja`, `template/AGENTS.md.jinja`, `template/wiki/index.md.jinja`, `template/docs/index.md.jinja`, `template/Makefile`, `copier.yml`) and `src/lockstep/init_repo.py` in place.
- **Our own work checked:** `code2-workspace` `hooks/base.yml` (fast `<3s` pre-commit jobs with `secrets-push` in `pre-push`), `code2-workspace` `docs/capabilities.md` (lefthook + Lockstep + Repo Docs rows), `src/lockstep/ship_fast.py` (`LEFTHOOK_EXCLUDE` skipping duplicate `lockstep-fast` on `ship`'s push), `src/lockstep/decisions.py` and `src/lockstep/checks/sources.py` (globbing only `[0-9]*.md` in `docs/decisions/`).
- **External patterns checked:** MADR decision logs and lightweight ADR index tables (kept as one plain Markdown file `docs/decisions/DECISIONS.md` beside numbered MADR records rather than adding an ADR CLI dependency).

## What Changes

- **Remove slow `pre-commit` checks from template & specs:** Remove `lockstep-fast` / `make fast` / `lockstep check project` from `pre-commit` in `template/lefthook.yml.jinja` (keeping only `<3s` `no-env-file` and `secrets-staged` for `code2_workspace: false`, inheriting shared fast `hooks/base.yml` for `code2_workspace: true`, keeping `results-page` in `post-commit`, and keeping `lockstep-fast` / `make fast` in `pre-push`). Update `template/AGENTS.md.jinja` and `template/Makefile` comments accordingly.
- **Move `lockstep init` hook from `pre-commit` to `pre-push`:** Update `src/lockstep/init_repo.py` (`_lefthook`) to write the `lockstep` command under `pre-push` instead of `pre-commit`, cleanly migrating `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push` while preserving custom hooks and comments. Update `README.md`.
- **Add portable `DECISIONS.md` to Copier template:** Add `template/docs/decisions/DECISIONS.md.jinja` with a compact `## Accepted Decisions` table and an explicit `## Ruled Out (Do Not Re-Propose Without New Evidence)` table, excluded from `copier update` in `copier.yml`, with zero machine-bound text, and linked concisely from `template/wiki/index.md.jinja`, `template/docs/index.md.jinja`, and `template/AGENTS.md.jinja`.

## Shortcuts / Left Out

- Does not change `ship_fast.py` `LEFTHOOK_EXCLUDE` or existing `pre-commit` checks in `code2-workspace/hooks/base.yml`.
- Does not change `[0-9]*.md` ADR parsing in `src/lockstep/decisions.py` or `src/lockstep/checks/sources.py`; `DECISIONS.md` coexists beside numbered ADRs without altering ADR discovery.

## Impact

- Modified specs: `lockstep-guard`, `lockstep-checks`
- Modified code: `src/lockstep/init_repo.py`
- Modified templates/docs/tests: `copier.yml`, `template/lefthook.yml.jinja`, `template/docs/decisions/DECISIONS.md.jinja`, `template/wiki/index.md.jinja`, `template/docs/index.md.jinja`, `template/AGENTS.md.jinja`, `template/Makefile`, `README.md`, `tests/test_template_portable.py`, `tests/lockstep/test_lockstep_init.py`, `tests/lockstep/checks/test_lockstep_doc_projection.py`
