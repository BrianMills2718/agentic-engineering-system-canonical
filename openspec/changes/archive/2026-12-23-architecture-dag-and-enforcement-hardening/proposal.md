# Proposal: Acyclic Package DAG and Enforcement Hardening (Independent Review Priority 1)

Plan size: small

## Verbatim request

Brian (2026-12-23):
- After independent cold-read review surfaced circular domain dependencies in `model.c4`, Windows UTF-8 omissions, a branch-wide `Status-unchanged:` bypass, unguarded `arch-diagram` / `lockstep:specs` markers, concurrent rebase conflicts on `docs/INDEX.md`, illusory `mutation: block`, and WSL-only `md_file_cap.py` lookup: "Yes proceed"

## Prior art

- `src/lockstep/plumbing/` already serves as the zero-domain-import layer beneath `checks_domain/`, `guard_domain/`, `ship_domain/`, and `aes_addons/`. Moving the remaining shared pure AST/symbol, line-budget, and hook-payload/telemetry helpers into `plumbing/` (`symbol_io.py`, `sprawl_io.py`, `hook_io.py`) breaks all domain cycles cleanly while keeping 100% backward-compatible re-exports on the owning domain modules.

## Class / Mechanism / YAGNI

- **Class of failure:** False-green enforcement and subtle bypasses — circular imports allowed by `model.c4`, missing `encoding="utf-8"` on Windows writes/subprocesses, branch-wide `Status-unchanged:` exemption, unguarded `arch-diagram` blocks, rebase conflicts on `docs/INDEX.md`, and `lockstep.yaml` claiming `mutation: block` when `verify.py` does not run mutation testing.
- **Mechanism:**
  1. Extract pure shared helpers to `plumbing/{symbol_io,sprawl_io,hook_io}.py`, update `docs/architecture/model.c4` to a strict acyclic DAG (including `aes_addons`), and regenerate `.importlinter` + `arc42.md` §5 Mermaid diagram.
  2. Add explicit `encoding="utf-8"` to `project_facts.py:345` and all `subprocess.run(..., text=True)` calls across `src/`.
  3. Bind `Status-unchanged: <target> — <reason>` per file (scanning only branch commits and branch-modified proposals) with a negative-control test.
  4. Guard `<!-- lockstep arch-diagram -->` and `<!-- lockstep:specs:start -->` in `edit_guard.py` and fix `_LAYOUT_POINTER` for layout-free repos.
  5. Auto-settle `is_generated_doc_path()` conflicts in `ship_merge.py`, set truthful `mutation: off` in canonical `lockstep.yaml`, keep `md_file_cap.py` opt-in on Windows (the legacy workspace script uses POSIX `signal.SIGHUP` and retired `wiki/index.md`, whereas `lockstep check docs` enforces canonical's standard cross-platform), and remove dead `evidence/runs/` paths in `open-questions.json`.
- **YAGNI:** Keep starter template cross-platform migration (`template/` + `init_repo.py`) and telemetry/INDEX upgrades in the immediately following PR B so each PR stays focused and bisectable.

## Shortcuts / Left Out

- **PR B follows immediately:** Native-Windows `template/` & `init_repo.py`, `docs/INDEX.md` status/mode clarity, and check-level dogfood telemetry ship in PR B right after this PR lands.
- **Status-unchanged for pure mechanical refactor and UTF-8 subprocess sweep modules:**
  Status-unchanged: worktree_gitlane.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: worktree_primary.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: worktree_rescue.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: worktree_review.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_arch.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_changed.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_core_model.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_layout.py — moved symbol helper import to plumbing and added UTF-8 subprocess encoding
  Status-unchanged: check_maintainability.py — moved sprawl_io import to plumbing and added UTF-8 subprocess encoding
  Status-unchanged: check_mutation.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_show.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_suppressions.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: check_test_first.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: layout_scaffold.py — moved declared_all import to plumbing without changing scaffold behavior
  Status-unchanged: project_wiki.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: status_report.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: hook_telemetry.py — moved telemetry writers to plumbing with identical re-exports
  Status-unchanged: init_repo.py — moved helper imports to contracts/plumbing and added UTF-8 subprocess encoding
  Status-unchanged: session_start.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: shell_targets.py — moved read-only shell helpers to plumbing with identical re-exports
  Status-unchanged: symbol_gate.py — moved pure AST helpers to plumbing with identical re-exports
  Status-unchanged: intent_gate.py — switched outside_fences import to contracts without changing gate behavior
  Status-unchanged: plan_run.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: prior_art.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: privacy_gate.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: ship_budget.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: ship_check_choice.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: ship_fast_lane.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: ship_regen.py — added explicit UTF-8 encoding to subprocess calls without behavior change
  Status-unchanged: ship_sprawl.py — moved pure budget helpers to plumbing and added UTF-8 subprocess encoding
  Status-unchanged: ship_status.py — added explicit UTF-8 encoding to subprocess calls without behavior change

Closes: check-docs/docs-check-requires-status-review-when-governed-code-changes

<!-- lockstep status: generated by `lockstep check project`; do not edit -->

- `check-docs/docs-check-requires-status-review-when-governed-code-changes`: implemented by `lockstep.checks_domain.check_docs`; tests `tests/checks/test_check_docs.py::test_modified_governed_code_requires_status_review_or_attestation`

<!-- /lockstep status -->
