## Why

An independent cold-start adversarial audit across Slices 1–4 (`PR #1222`, `PR #1224`, `PR #1225`, `PR #1226`) uncovered 5 high-severity bugs and contract bypasses (docstring sync data loss when text immediately follows `Implements:`, `intent_gate` receipt invalidation across `openspec archive`, `intent_gate` fail-open bypasses on renames/non-ASCII/fenced headings/UTF-8 BOM, Copier `make fast` bypassing `document_homes`/`research/`/`docmeta`, and `lockstep init` disabling its own `document_homes:` via `checks.layout: off`), plus 3 stale OpenSpec specs contradicting Slices 1–2, medium hardening gaps (`ship.py` eager gate evaluation, `hook.py` shell `document_homes` check in layout repos, `maintainability.py` base cache key, `effective_plan` in `checks/project.py`, `#### Requirement:` + BOM in `research_promotion_problems`), and high-confidence quick wins (`Q61` `pytest.param` req marker detection, `Q27` `core.hooksPath` init warning, `Q24`/`Q47`/`Q48`/`Q71` doc reconciliation).

Plan size: small

Wording-only: lockstep-checks/installed-edit-and-merge-paths-maintain-facts, lockstep-checks/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block, lockstep-checks/lockstep-cli-entrypoint-does-not-import-legacy-agentic-engineering-system

## Verbatim request

> "/goal l proceed with all high condience work and esting and reviewing i iteraively until all that remains is stuff i need to weigh tin on" (Brian, 2026-12-07).

## Prior art

Decision: modify existing Lockstep modules (`checks/project.py`, `ship_sprawl.py`, `intent_gate.py`, `ship.py`, `hook.py`, `init_repo.py`, `layout_plan.py`, `checks/maintainability.py`, `checks/markers.py`, `checks/trace.py`, `template/Makefile`) and OpenSpec specs in place; no new subsystems or external dependencies are needed.

## What Changes

- **Fix docstring sync data loss & counting (`checks/project.py`, `ship_sprawl.py`):** Bound generated-block removal and counting strictly to lines indented deeper than `Requirement text (generated):`, append a trailing blank line when docstring content immediately follows `Implements:`, switch to `effective_plan(root)`, hoist `_docstring_text_enabled(root)`, and handle `'''` escaping.
- **Harden `intent_gate.py` & `ship.py`:** Canonicalize `openspec/changes/archive/<date>-<change>/proposal.md` to match pre-archive paths so pre-implementation receipts survive `openspec archive`; use `-z --no-renames --diff-filter=AM`, `utf-8-sig`, and `outside_fences()`; catch `OSError` cleanly; log `--intent-override` in `planning-verdicts/*.jsonl` with `outcome="warn"` and `override:` reason; short-circuit `_pre_check_refusal` in `ship.py`.
- **Close fast-lane & `init` bypasses (`template/Makefile`, `init_repo.py`, `hook.py`, `layout_plan.py`, `checks/maintainability.py`):** Add `lockstep check layout` and `lockstep check docmeta` to `template/Makefile` `fast:`; set `checks.layout: block` in `lockstep init` so its 22 `document_homes:` and `research/` wall are active immediately, warn when `core.hooksPath` overrides `lefthook.yml` (`Q27`), and JSON-escape `document_homes:` descriptions; enforce `document_homes:` on shell writes in layout repos (`hook.py:decide_shell`); match `#{3,4}\s+Requirement:` with `utf-8-sig` in `research_promotion_problems`; include `ship_sprawl.py` in `maintainability.py`'s base cache key.
- **Refuse hidden `pytest.param` req markers (`Q61`):** Detect `pytest.param(..., marks=pytest.mark.req(...))` in `checks/markers.py` + `checks/trace.py` and emit a `param-req-marker` finding.
- **Reconcile stale OpenSpec specs and current-state docs:** Update the 3 stale `lockstep-checks` specs, refresh `LOCKSTEP.md`, `wiki/{index,lockstep,audit}.md`, `README.md`, `template/README.md.jinja`, `docs/planning/next.goal.md`, `.project-brain/now.md`, and `docs/planning/open-questions.json` (`Q24`, `Q27`, `Q47`, `Q48`, `Q61`, `Q71`).

## Shortcuts / Left Out

- `init_repo.py:_lefthook` stays backward-compatible with existing `test_lockstep_init.py` upgrade tests (`lockstep check project --check`) rather than breaking existing `init` callers.
- `Q26` (needs a live Codex session to capture a real `apply_patch` payload) and human-owner questions (`Q2`, `Q44`, `Q56`, `Q58`) are intentionally left for Brian.

## Impact

- Modified specs: `lockstep-checks`, `lockstep-guard`, `ship`
- Modified code: `src/lockstep/checks/project.py`, `src/lockstep/ship_sprawl.py`, `src/lockstep/intent_gate.py`, `src/lockstep/ship.py`, `src/lockstep/hook.py`, `src/lockstep/init_repo.py`, `src/lockstep/layout_plan.py`, `src/lockstep/checks/maintainability.py`, `src/lockstep/checks/markers.py`, `src/lockstep/checks/trace.py`, `template/Makefile`
