# Change: Canonical reliability, pinning, docstring-sync safety, default-warn intent check, and Lean AES v2 authority cleanup

## Verbatim request

- Brian (2026-12-07): "ok lets plan out how to resovle these concerns."
- Brian (2026-12-07): "can you have opus do a round of investigation and assess quesiton critique and advise nt hsi and give consturcive ciritism and do the same with chatgpt throughte chatgpt bridge"
- Brian (2026-12-07): "this is a lot i auto accompove any high confidence low singicane work. is there anythign else we need to discuss? yes ont his \" 3. Should we turn planning.intent_check: warn on in dodaf and osint-workbench during dogfood so we get real data on it?\" why nto jsut turn it on everythwere?"
- Brian (2026-12-07): "yeah do it"

## Why

Two independent reviews (Claude Opus read-only local investigation and ChatGPT Plus architectural review) plus direct fact-checking on `main` (`9a1b7b9b5`) surfaced six concrete reliability and authority problems that must be fixed before freezing a canonical SHA and upgrading dogfood repositories:

1. `lockstep init` hardcodes an unpinned `main` URL (`init_repo.py:114`), so upstream changes silently affect initialized consumers.
2. Template and repository Claude/Codex hooks lacked the git-common-dir `.venv` fallback that Antigravity hooks already use, causing worktrees to either create duplicate virtualenvs or silently exit `0` without logging events.
3. `_sync_docstrings` read `effective_plan(root)` (including unaccepted `openspec/changes/` drafts), rewriting `.py` docstrings across the repository on draft proposals and risking cross-worktree merge conflicts; `hook.py` did not guard `Requirement text (generated):` blocks from hand-edits; `project --check` gave no opt-out or category hint when `.py` docstrings were stale; and AES's own `lockstep.yaml` projected full `docstring` into `LOCKSTEP.md` and `wiki/lockstep.md` (creating a 7.4 KB table cell).
4. `planning.intent_check` defaulted to `off` on existing repositories instead of `warn`, yielding zero real-world signal unless opted in per repo.
5. `openspec/specs/lockstep-checks/spec.md` contradicted `config.py` on retired `helper-reuse: off`, and retired guard keys (`guard.context_handover`, `guard.reads`) had no retired-key contract tests.
6. Four older architecture docs (`GOAL.md`, `SYSTEM_BOUNDARY.md`, `ECOSYSTEM.md`, `FEEDBACK_AND_POLICY.md`) still described the retired 5-part umbrella, while `.project-brain/now.md` and `wiki/audit.md` needed honest full-range benchmark reporting and pre-declared dogfood keep/cut thresholds.

## What Changes

- **`ship` (`planning.intent_check`):** Change default when absent in `lockstep.yaml` from `off` to `warn` (explicit `off` still skips, `block` still refuses).
- **`lockstep-guard` (pinning & derived-target guard):**
  - Pin `lockstep init`'s default `--source` to an immutable revision (PEP 610 `direct_url.json` `vcs_info.commit_id` when installed from the canonical git repo, else resolved canonical `origin/main` SHA or release tag fallback), while preserving `--source` override and upgrading older unpinned generated commands cleanly.
  - Update template and canonical Claude/Codex/Antigravity hooks to check `.venv/bin/...`, then `$(git rev-parse --path-format=absolute --git-common-dir)/../.venv/bin/...`, then `uv run --quiet ...`.
  - Extend `PreToolUse` derived-target protection in `hook.py` to refuse file edits that modify lines inside an existing `Requirement text (generated):` docstring block in a `.py` file (while allowing normal Python code edits, authored docstring edits outside generated blocks, and deleting/moving whole symbols).
  - Tolerate retired guard keys (`guard.context_handover: off`, `guard.reads: off`) while reporting explicit retirement problems when set to active values (`warn`/`block`).
- **`lockstep-checks` (docstring sync, diagnostics, projection cleanliness, retired-key spec alignment):**
  - Sync `Requirement text (generated):` docstrings from accepted `openspec/specs/` (`read_plan(root)`) only, never unaccepted `openspec/changes/` drafts; `PostToolUse` refresh triggers full docstring re-sync on `openspec/specs/` or `lockstep.yaml` edits only.
  - Clarify `lockstep check project --check` stale output to separate `.py` requirement docstrings from other generated files and print the exact sync and `project: {docstring_text: false}` opt-out hint when `.py` docstrings are stale.
  - Switch AES's own `lockstep.yaml` `LOCKSTEP.md`/`wiki/lockstep.md` projection from `docstring` to `description` so the Markdown tables stay concise without changing `fields: [docstring]`'s existing contract.
  - Align `lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml` with retired-key compatibility (`off` ignored; `warn`/`block`/other values exit 2 naming retirement) and add regression tests across retired check and guard keys.
- **Documentation & authority cleanup:**
  - `git rm` superseded `docs/architecture/ECOSYSTEM.md` and `docs/architecture/FEEDBACK_AND_POLICY.md`, reconcile `docs/architecture/GOAL.md`, `docs/architecture/SYSTEM_BOUNDARY.md`, `docs/architecture/arc42.md`, and inbound links (`README.md`, `AGENTS.md`, `docs/index.md`, `wiki/index.md`, `wiki/audit.md`, `wiki/open-questions.md`, `docs/decisions/0014-*.md`, `docs/planning/open-questions.json`, `.project-brain/now.md`).
  - Record honest full-range benchmark overhead (`+4.5%` to `+136%`, no proven quality lift yet), existing hook-log audit findings, and pre-declared dogfood keep/cut thresholds in `wiki/audit.md` and `.project-brain/now.md`.

## Shortcuts / Left Out

- Live `codex-cli 0.174.0` hook capture (`apply_patch` allow/deny/refresh/SessionStart and `$CODEX_PROJECT_DIR` verification) is deferred to the immediate follow-up PR branched from this merged commit, per the recommended `PR 1 -> PR 2 (Codex) -> freeze SHA -> dogfood upgrades` order.
- Upgrading `dodaf` and `osint-workbench` to the frozen post-Codex SHA is deferred to their own repository PRs immediately after PR 2.
- Paid paired ON vs. OFF task replays are deferred until after the upgraded dogfood observation window.
- Dispute classifier (`#1181`), upward docstring-to-spec sync, and new telemetry infrastructure remain parked/omitted.
- Legacy pre-v2 top-level keys (`documents:`, `files:`, `rubrics:`) are not given a migration engine; legacy consumers stay pinned to their older revisions.

## Prior art

- **Immutable install pinning:** Reuse Python standard library `importlib.metadata` PEP 610 `direct_url.json` (`vcs_info.commit_id`) and `git rev-parse`, with zero external packages. No custom version-registry service needed.
- **Worktree `.venv` fallback:** Reuse git's native `git rev-parse --path-format=absolute --git-common-dir` pattern already proven in `.agents/hooks.json`.
- **Accepted-spec docstring sync:** Reuse existing `lockstep.checks.spec.read_plan(root)` instead of `effective_plan(root)`.
- **Generated docstring edit guard:** Reuse existing `lockstep.symbol_gate.text_after` and Python standard library `ast` in `hook.py`.

Wording-only: lockstep-checks/a-planned-file-s-plan-copy-follows-a-reworded-requirement,
  lockstep-checks/a-stale-implements-block-names-the-command-that-fixes-it,
  lockstep-checks/posttooluse-refresh-updates-implementing-docstrings-on-spec-or-code-edits,
  lockstep-checks/projection-rewrites-the-block,
  lockstep-checks/the-three-switched-on-checks-are-off-when-absent,
  lockstep-guard/context-handover-can-be-switched-off-while-derived-target-protection-blocks,
  ship/off-mode-and-pure-archive-deletion-commits-skip-the-intent-check
