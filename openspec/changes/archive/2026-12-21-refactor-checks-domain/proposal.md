# Refactor `lockstep-checks` into 1-behavior specs & retire canonical `layout:` table (PR 4)

Plan size: small

## Verbatim request

> i am fine purusing the ismpler version if it doesnt mean we have to redo a bunch of stuff to then imlemnt the parkted version. ok this "In this repo, the ship feature is spread across 10 Python files (ship.py, ship_fast.py, ship_budget.py, ship_sprawl.py, ship_regen.py, and 5 more). Today's note says:" seems to be the antithesis of the way this is suppsed to work where every behavior gets "gets one spec file, one Python file, and one test file with matching names, plus a shared typed contracts.py." this sese like exactlyt he thign aeas is suppoed to prevent. / i fel like a full refcgor might be wrarranted / /plan ok lets do that

## Why

`openspec/specs/lockstep-checks/spec.md` held 90 requirements spread across 37 files in `src/lockstep/` and `src/lockstep/checks/`, preventing 1-to-1 upward docstring `Status:` projection in `generated/INDEX.md` and requiring a 975-line hand-maintained `layout:` table in canonical's `lockstep.yaml`. Splitting `lockstep-checks` into 22 focused 1-behavior capabilities under `src/lockstep/checks_domain/` (plus `symbol-gate` in `guard_domain/` and `a-fresh-copy-rewrites-its-results-page-after-each-commit` in `starter-template`), extracting pure shared helpers to `src/lockstep/plumbing/`, and extending `governed:` enforcement to check 1-behavior OpenSpec capability convention directly completes canonical's dogfooding of its greenfield architecture.

## Prior art

Decision: modify

- No off-the-shelf tool replaces Lockstep's internal OpenSpec traceability and layout enforcement; this change reorganizes existing Lockstep modules along the settled greenfield 1-behavior = 1-spec = 1-file architecture already adopted in PR 2 (`ship_domain/`) and PR 3 (`guard_domain/`).
- Adopted tools remain unchanged: `pytest` (test execution and `pytest11` plugin), `import-linter` + `likec4` (architecture boundary checks), `ruff` (maintainability), `mutmut` (mutation testing), `PyYAML`, `jsonschema`.

## What changes

- Splits `openspec/specs/lockstep-checks/spec.md` into 22 1-behavior capabilities (`check-trace`, `check-arch`, `check-test-first`, `check-sources`, `check-docmeta`, `check-instructions`, `check-changed`, `check-suppressions`, `check-maintainability`, `check-mutation`, `check-seams`, `check-core-model`, `check-layout`, `layout-scaffold`, `project-docstrings`, `project-facts`, `project-wiki`, `routing-index`, `status-report`, `check-show`, `pytest-plugin`, `symbol-gate`) and moves `a-fresh-copy-rewrites-its-results-page-after-each-commit` into `starter-template`.
- Updates `check-layout/lockstep-governs-its-own-package` and `check-layout/aes-plans-every-tracked-file` to enforce 1-behavior convention governance on `src/lockstep/*_domain/` folders directly without a hand-maintained `layout:` table, while preserving legacy `layout:` support for consumer repositories.
- Moves pure shared plumbing modules into `src/lockstep/plumbing/` (zero `Implements:`, zero `*_domain` imports), keeps `src/lockstep/checks/plugin.py` as a backward-compatible `pytest11` alias shim, updates `docs/architecture/lockstep.c4` and `.importlinter`, and updates `src/lockstep/plumbing/verify.py` changed-test mapping.

## Shortcuts / Left Out

- No CLI flag, output format, or consumer `lockstep.yaml` breaking changes (`lockstep.checks.plugin` stays as a `pytest11` alias shim and legacy `layout:` repos remain supported).
- No deletion of any of the 15 checks yet (waits on `Q71` live dogfood telemetry).
- `src/aes_addons/worktree_cleanup/` stays outside this 1-behavior refactor.
- `code2-workspace` / `agent-skills` add-on consolidation stays parked.

## Requirements covered

- `check-arch/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure`
- `check-arch/arch-a-likec4-run-ends-without-its-caller`
- `check-arch/arch-code-imports-match-the-diagram`
- `check-arch/arch-committed-contracts-match-the-diagram`
- `check-arch/arch-diagram-becomes-import-contracts`
- `check-changed/changed-a-changed-statement-needs-a-changed-scenario-or-a-wording-only-declaration`
- `check-changed/changed-and-test-first-the-base-is-where-the-branch-started`
- `check-changed/changed-count-line-and-exit-status`
- `check-changed/changed-documents-that-quote-a-listed-requirement-are-listed-with-it`
- `check-changed/changed-every-listed-requirement-is-named-by-a-plan-in-the-same-change-set`
- `check-changed/changed-every-plan-that-names-a-listed-requirement-states-its-size`
- `check-changed/changed-requirements-that-differ-from-the-base-are-listed-with-their-code-and-tests`
- `check-core-model/core-model-spec-changes-check-for-core-model-in-agents-md`
- `check-docmeta/docmeta-count-line-and-exit-status`
- `check-docmeta/docmeta-current-pages-are-checked-within-60-days`
- `check-docmeta/docmeta-every-current-page-is-within-two-links-of-the-index`
- `check-docmeta/docmeta-every-wiki-page-declares-its-type`
- `check-docmeta/docmeta-field-values-have-their-allowed-form`
- `check-docmeta/docmeta-folders-and-exclusions-are-configurable`
- `check-docmeta/docmeta-one-page-owns-each-topic`
- `check-docmeta/docmeta-superseded-pages-name-a-successor`
- `check-instructions/instructions-a-nested-file-repeats-nothing-from-its-parents`
- `check-instructions/instructions-count-line-and-exit-status`
- `check-instructions/instructions-no-claude-md-with-its-own-content`
- `check-instructions/instructions-the-agent-chain-fits-its-budget`
- `check-layout/a-document-outside-its-home-is-reported`
- `check-layout/a-layout-row-lists-what-its-file-implements`
- `check-layout/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block`
- `check-layout/aes-plans-every-tracked-file`
- `check-layout/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml`
- `check-layout/every-refusal-in-a-layout-repository-names-a-layout-command`
- `check-layout/generated-wiki-pages-need-no-layout-row`
- `check-layout/lockstep-cli-entrypoint-does-not-import-legacy-agentic-engineering-system`
- `check-layout/lockstep-governs-its-own-package`
- `check-layout/lockstep-installs-from-aes-canonical`
- `check-layout/prior-art-and-layout-checks-obey-lockstep-yaml-modes`
- `check-layout/the-plan-is-openspec-plus-layout-rows`
- `check-maintainability/maintainability-defaults-to-block-with-500-line-file-cap-and-honors-warn-or-off`
- `check-maintainability/maintainability-enforces-an-opt-in-max-prod-lines-repository-budget`
- `check-maintainability/maintainability-only-findings-the-branch-adds-fail`
- `check-mutation/mutation-lists-surviving-mutants-per-repository`
- `check-mutation/mutation-off-unless-switched-on-and-set-per-repository`
- `check-mutation/mutation-one-agent-issue-carries-the-survivors`
- `check-mutation/mutation-survivors-are-a-report-and-a-broken-run-is-a-failure`
- `check-seams/seams-component-public-interfaces-are-declared-in-python-and-enforced-at-check-time`
- `check-show/project-status-and-show-are-lockstep-commands`
- `check-show/show-prints-what-a-file-must-keep-true`
- `check-show/status-lists-each-part-with-its-mode-and-last-gate-result`
- `check-sources/sources-every-normative-item-names-its-source`
- `check-sources/sources-the-statement-comes-before-its-source-line`
- `check-suppressions/suppressions-an-added-import-linter-ignore-names-its-reason`
- `check-suppressions/suppressions-an-added-suppression-comment-names-its-reason`
- `check-suppressions/suppressions-count-line-and-exit-status`
- `check-test-first/test-first-a-changed-scenario-needs-a-test-that-fails-before-the-change`
- `check-test-first/test-first-a-missing-base-revision-is-reported-not-crashed`
- `check-test-first/test-first-a-test-run-that-cannot-start-fails-the-check`
- `check-test-first/test-first-new-scenario-tests-fail-before-the-change`
- `check-test-first/test-first-tests-for-existing-behavior-are-exempt-and-counted`
- `check-trace/trace-a-marked-quote-matches-its-requirement`
- `check-trace/trace-can-flag-untraced-public-source-modules`
- `check-trace/trace-comment-lines-in-configured-files-implement-requirements`
- `check-trace/trace-every-requirement-has-an-implementer`
- `check-trace/trace-every-scenario-has-a-test`
- `check-trace/trace-ids-from-changes-in-progress-are-known`
- `check-trace/trace-source-folders-are-configurable`
- `check-trace/trace-test-folders-are-configurable`
- `check-trace/trace-unknown-ids-fail`
- `layout-scaffold/layout-sync-updates-exports-from-python-ast-without-hand-editing-yaml`
- `project-docstrings/a-fixed-planned-file-without-a-plan-copy-is-reported`
- `project-docstrings/project-syncs-openspec-capability-index-into-agents-md-markers`
- `project-docstrings/requirement-text-is-written-into-the-implementing-docstring`
- `project-docstrings/status-flows-back-into-the-plan`
- `project-facts/declared-record-arrays-project-as-rows`
- `project-facts/declared-source-facts-have-one-authority`
- `project-facts/installed-edit-and-merge-paths-maintain-facts`
- `project-facts/invalid-input-is-not-a-pass`
- `project-facts/projections-can-read-committed-facts-from-sibling-repositories`
- `project-wiki/a-generated-wiki-shows-test-results-at-this-checkout`
- `project-wiki/a-layout-repository-generates-one-wiki-page-per-capability`
- `project-wiki/project-check-fails-on-stale-or-unreachable-wiki-pages`
- `pytest-plugin/a-skipped-test-fails-unless-it-says-why-skipping-is-right`
- `pytest-plugin/the-pytest-plugin-ships-as-a-pytest11-entry-point`
- `routing-index/generated-routing-index-surfaces-goal-open-questions-and-1-to-1-upward-docstring-status`
- `starter-template/a-fresh-copy-rewrites-its-results-page-after-each-commit`
- `status-report/a-plan-closes-requirement-ids-only-when-they-pass`
- `status-report/links-show-planned-files-and-exports`
- `status-report/status-links-each-requirement-to-its-code-and-tests`
- `status-report/status-reads-test-results-from-this-revision`
- `status-report/the-docs-site-shows-coverage-at-its-commit`
- `symbol-gate/symbol-gate-honors-all-when-present`
