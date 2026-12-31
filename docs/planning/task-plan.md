# Task Plan

## Verbatim request

"/code-vs-agent" / "i approve" (executing the AES canonical subtraction cleanup before the consumer repo cleanup).

## Deliverables

- Subtract brittle file-guessing globs (`src/**/contracts.py`, `src/**/models.py`, `src/**/schema.py`, `config/*.toml`, `fixtures/**/*`, `evals/**/*`), hardcoded extension/prefix/filename allowlists (`_FILE_EXTS`, `_ENFORCING_EXTS`, `_ENFORCING_NAMES`, `_ENFORCING_PREFIXES`), and silent JSON truncation slices from `src/aes_addons/semantic_spectrum/spectrum_project.py`.
- Replace hardcoded authority path allowlists with one general rule: any existing non-Markdown/non-text file outside `docs/` and `openspec/` (including `Dockerfile`, `compose.yaml`, `.importlinter`, `.toml`, code/tests) counts as `verified_ref`, while `docs/`/`openspec/`/`*.md` stay `policy_ref`.
- Fix the 15x live `hook:post_refresh` runtime error in `src/aes_addons/semantic_spectrum/plan_workflow.py` by resolving `default_merge_base(root, "HEAD")` instead of hardcoding `"origin/main"`.
- Update `openspec/specs/spectrum-project/spec.md`, `docs/decisions/DECISIONS.md`, `.project-brain/now.md`, and regression tests (including verifying `Dockerfile` as `verified_ref` and zero errors on local-only repos without `origin/main`).

## Shortcuts / Left Out

- Committed `docs/generated/concept.json` and `docs/INDEX.md` remain tracked so external dashboards and locked `starter-template` specs keep working without breakage.
- `docs.architecture_allow_extra` and `docs.decisions_allow_extra` remain backward-compatible aliases alongside `docs.clean_folders` in `check_docs.py`.

## Failure modes & controls

- Non-Python enforcing artifact (`Dockerfile`, `compose.yaml`) falsely rejected as ungrounded: prevented by removing closed extension allowlists and verified by test in `test_spectrum_project.py`.
- Repo without `origin/main` crashing `PostToolUse` `lockstep refresh`: prevented by `default_merge_base()` guard in `plan_workflow.py`, verified by regression test in `test_plan_workflow.py`.
- Add-on complexity or file-size regressions: verified via `lockstep pre-push` and `python -m lockstep.plumbing.verify`.

## Output & Scale Check

- Verified net subtraction in `spectrum_project.py` (493 -> ~445 lines), zero hardcoded extension/filename allowlists, zero silent JSON truncation in `concept.json`, and zero `post_refresh` errors on local-only repositories without `origin/main`.

## Decision

- Source: Brian, 2026-12-30: "/code-vs-agent" / "i approve" (recorded in `docs/decisions/DECISIONS.md`).
