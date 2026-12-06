# Trim Slice 3: Retire Legacy .aes / cog / agentic_engineering_system / pcw Engine from main

Plan size: small
Wording-only: lockstep-checks/the-plan-is-openspec-plus-layout-rows, lockstep-checks/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block, lockstep-checks/every-refusal-in-a-layout-repository-names-a-layout-command, lockstep-checks/a-layout-repository-generates-one-wiki-page-per-capability, lockstep-checks/python-m-lockstep-wiki-prints-the-layout-wiki, lockstep-checks/requirement-text-is-written-into-the-implementing-docstring, lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes, lockstep-guard/a-refusal-lists-the-files-the-plan-allows

## Why

All 5 legacy `.aes/`/`cog`/`evidence` consumers (`lifelike`, `whygame5`, `qc`, `personal-vps/apps/hive-dashboard`, `Team-Brains`) are pinned to older SHAs/wheels, and PEP-440 legacy tag `v0.1.0` (`df14b9e04`) preserves the legacy engine on `origin`. Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05) directs retiring superseded v1 engines from `main` once legacy callers are pinned, shrinking AES toward a lean Lockstep core.

## What Changes

- Move AST export/signature helpers from `src/agentic_engineering_system/characterize_python.py` into `src/lockstep/python_ast.py` (stdlib dataclasses, zero Pydantic/legacy imports).
- Strip `.aes/target.yaml`, `cog`, and `agentic_engineering_system` imports from `check.py`, `hook.py`, `checks/project.py`, `scaffold.py`, `aes_bridge.py`, `wiki.py`, `wiki_reach.py`, `layout_plan.py`, `layout_wiki.py`, `unplanned_files.py`, `checks/config.py`, and `symbol_gate.py`.
- `git rm` `src/agentic_engineering_system/`, `src/pcw/`, the 16 legacy `.aes/`/`cog` bridge modules in `src/lockstep/`, `tests/greenfield/`, and legacy-only tests/fixtures.
- Remove `aes`, `pcw`, `pcw-hook` console entry points and `cogapp` dependency from `pyproject.toml`, update `docs/architecture/lockstep.c4`, regenerate `.importlinter`, and retire the legacy `pcw` and old-route requirements from OpenSpec.
