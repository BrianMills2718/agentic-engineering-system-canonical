# Agentic Engineering System (AES), canonical

AES helps autonomous coding agents deliver software that stays true to its intent.
Every behavior has one specification, one code file, and one test file; Lockstep keeps them, the package boundary diagram, and `docs/INDEX.md` in sync automatically ([DECISIONS.md](docs/decisions/DECISIONS.md), [AES direction plan](https://github.com/BrianMills2718/aes-config/blob/main/docs/plans/aes-direction.md)).

**Normative Specs (`openspec/specs/`) ↔ Code Docstrings (`Implements:` + 1-to-1 `Status:`) ↔ Generated Routing Index (`docs/INDEX.md`)**

Start at the auto-generated [routing index (docs/INDEX.md)](docs/INDEX.md):

- [Goal & thesis (docs/GOAL.md)](docs/GOAL.md): what this system is for, its core loop, and its falsifiable thesis.
- [Architecture & visual diagram (docs/architecture/arc42.md)](docs/architecture/arc42.md#5-building-block-view): constraints, boundaries, Lockstep mechanisms, visual component diagram (auto-projected from editable [model.c4](docs/architecture/model.c4)), and honest risks.
- [Decisions & ruled-out options (docs/decisions/DECISIONS.md)](docs/decisions/DECISIONS.md): single uniform log of settled choices and approaches already ruled out.
- [Review brief (docs/REVIEW_BRIEF.md)](docs/REVIEW_BRIEF.md) & [current state (.project-brain/now.md)](.project-brain/now.md): current-state briefing, verified runs, and active open questions.
- [Complete file catalog (docs/generated/files.md)](docs/generated/files.md): auto-generated 1-line summary of every tracked file rebuilt from file docstrings and headings.

An earlier 2026 prototype engine was retired to git tag `v0.1.0`; Lockstep in `src/lockstep/` (plus optional add-ons in `src/aes_addons/`) is the current tool.

## Install and test

- Python 3.11 or newer is required ([pyproject.toml](pyproject.toml)).
- Install with uv: `uv venv .venv && uv pip install -e ".[dev]"` (Lockstep fails a test that skips without an explicit reason).
- Run all checks natively on Windows or Linux: `uv run --all-extras python -m lockstep.plumbing.verify` (or `make check`). Honors `profile: lean` (projections, `docs`, `arch`, `layout`, plus any explicit check overrides in `lockstep.yaml`) or `profile: full`, followed by `mypy` and `pytest` without slow tests.
- Full slow end-to-end suite: `uv run --all-extras python -m lockstep.plumbing.verify --step full` (or `make check-full`).

## Make a repository

This repository holds the starter template ([copier.yml](copier.yml) and [template/](template/)). Make a new repository with:

```
uvx copier copy --trust gh:BrianMills2718/agentic-engineering-system-canonical <dir>
```

It needs `git`, [uv](https://docs.astral.sh/uv/) (Python package runner), [gitleaks](https://github.com/gitleaks/gitleaks) (secret scanner), [Node.js](https://nodejs.org/) (`npx`, required when `checks.arch` validates `docs/architecture/*.c4` via LikeC4 CLI), and for `ship` a logged-in GitHub CLI (`gh`). Fresh copies ship a lean cross-platform stack (`pytest`, `ruff`, `import-linter`, native `.githooks/` git hooks without `lefthook`, and `lockstep pre-push` / `ship.check` working natively on Windows and Linux without POSIX `Makefile` assumptions).

A fresh copy ships:
- A lean `lockstep.yaml` (`profile: lean`) with `generated_wiki: true`, `file_index: true`, `checks.docs: block`, `checks.maintainability: block`, and standard `document_homes:` (with stricter checks and `profile: full` opt-in).
- A greenfield 1-behavior-per-file starter (`openspec/specs/core/spec.md` ↔ `src/<pkg>/core.py` with `Status:` ↔ `tests/test_core.py`) plus shared typed `contracts.py`.
- Standard normative docs (`docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, `docs/REVIEW_BRIEF.md`, `docs/GUIDE.md`, active-only `docs/planning/open-questions.json`) and auto-generated `docs/INDEX.md` (with live Projection Flow Map) + `docs/generated/files.md` (no hand-maintained `wiki/` in software repos).
- Native before-edit, after-edit, and session-start hooks across Claude Code, Codex, and Antigravity CLI (`lockstep-hook`, `lockstep refresh`, `lockstep session-start`).

Spec: [starter-template](openspec/specs/starter-template/spec.md); why this stack: [Off-the-shelf documentation and planning stack](docs/decisions/DECISIONS.md#2026-10-15--off-the-shelf-documentation-and-planning-stack).

## Merge a branch safely (`ship`)

A repository made from the template already depends on this package. From any feature worktree, merge cleanly with:

```
uv run ship
```

`ship` runs locally on Windows and Linux without WSL, regenerates stale generated text when safe, verifies checks, privacy, sprawl budgets, and deletion guards, posts the `ship` commit status, and merges via GitHub PR. Spec: [ship-merge](openspec/specs/ship-merge/spec.md).

## Install Lockstep in an existing repository

In the root of any git repository (needs [uv](https://docs.astral.sh/uv/)):

```
uvx --from git+https://github.com/BrianMills2718/agentic-engineering-system-canonical lockstep init
```

It writes only what is missing, never overwrites existing files, pins hook commands to an immutable `@<sha-or-tag>` revision, and prints one line per file (`wrote` or `skipped`):

- `lockstep.yaml`: `profile: lean` single-source-of-truth defaults (`project`, `arch`, and `layout` at `block`; `docs` at `off` until opted in; switch to `profile: full` or override any check under `checks:`), `guard:`, `maintainability.max_prod_lines`, and `document_homes:`.
- `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json`: before-edit (`lockstep-hook`), after-edit (`lockstep refresh`), and session-start (`lockstep session-start`, preferring `docs/INDEX.md`) hooks.
- `.githooks/pre-push`: native executable `lockstep pre-push` + `lockstep check project --check` hook (no `lefthook` binary required; auto-activates `core.hooksPath .githooks` when no conflicting hooks exist).
- `.gitignore`: `.lockstep/` for older logs (new guard logs live outside the checkout under `~/.local/state/lockstep/<repo>/` or `$LOCKSTEP_LOG_DIR`).

After staging your initial files, run `uv run lockstep check project` once to generate `docs/INDEX.md` and `docs/generated/files.md`.

### Commit checks (`lockstep check <name>`)

All 15 checks are configurable in `lockstep.yaml` via `profile: lean | full` and per-check `checks:` overrides (`block`, `warn`, or `off`):
`trace`, `arch`, `test-first`, `sources`, `docmeta`, `docs`, `project`, `instructions`, `changed`, `suppressions`, `prior-art`, `layout`, `seams`, `maintainability`, `core-model`.

```yaml
checks:
  docs: block     # enforce standard docs/ files, clean docs/architecture/ & docs/decisions/, no wiki/ in software repos, relative links, governed Status:
  trace: warn     # prints a warning and passes
  docmeta: off    # skipped
```

Other CLI commands: `lockstep doctor [--json] [--online]`, `lockstep upgrade [--ref SHA] [--check]`, `lockstep planning <status|check [--render]>`, `lockstep status [--parts|--json|--md]`, `lockstep show <file>`, `lockstep pre-push`, `lockstep seams scaffold`, `lockstep telemetry --days 7`, `lockstep feedback <review|label|log|close|digest|learn|outcome|results>`, `lockstep spectrum <check|terms>`, `lockstep plan-review <render|check>`, and `ship-ruleset`.

## Decide whether a check helps

Set `LOCKSTEP_TASK_ID` once for the work being delivered, such as an issue URL. Use the same value across retries and repositories for that task. Clear it before starting unrelated work. Keep the ID free of private data. The feedback log stays local.

1. Run `lockstep feedback review --json` to see findings, targets and source lines. A warning that becomes a block on the same task remains the same case. Historical labels covering an entire check cannot dismiss a new case.
2. Use `lockstep feedback label "<key>" false_alarm --reason "fixture outside the delivery" --evidence "tests/test_import.py:34"`. Use `true_catch` for a real defect and `paperwork` for a requirement met without improving the result. Add `--task-id` for a known but unrecorded task, `--cause` for a supported explanation and `--fix` for a remedy. A new label replaces that case's assessment.
3. Run `lockstep feedback digest --days 30` when reviewing controls. [The decision criteria](docs/GOAL.md) use one vote per distinct task per check. Only tasks first observed in the window count. The digest also links evidence for causes that recur after closure. Unidentified cases, conflicting judgments and missing evidence stay out of the rate. Review the original observations before changing any rule.
4. Link related cases across repositories with `lockstep feedback learn --incident "<key>" --incident "<item-id>" --cause "fixture classified as shipped input" --action simplify --change "read the packaging manifest" --evidence "build.log:12"`. Prefer removing redundant work. Use `--stage provisional` for an urgent safeguard. For `--stage verified`, cite separate `--original`, `--ordinary` and `--preserved` checks. Explain why a simpler change failed with `--simpler` for other actions. The reviewer must inspect the evidence.
5. To compare a proposed change, record each task once with `lockstep feedback outcome --comparison docs-1 --cohort baseline --repo demo --task issue-72 --goal "fix import" --strategy "warn" --result "imported" --evidence "build.log:12" --delivery-minutes 32 --correction-minutes 2 --violations 0 --avoidable-minutes 4 --maintenance-minutes 1`. Omit unknown measurements. For shared work, use a globally unique task ID and record one whole-task observation. A later entry for the same comparison and task replaces the earlier measurement across repositories. Repeat for distinct tasks with `--cohort trial` and inspect `lockstep feedback results --comparison docs-1`. Compare similar work and inspect outliers. Differences alone do not establish cause.

An optional trial in `lockstep.yaml` can temporarily make a warning block. Set a decision date and remove the entry to end the trial early. On the stated date at 00:00 UTC the check resumes warning. Checks configured as blocking or off keep their existing behavior. The digest flags trials due for review, even if none of their checks failed. Include the trial period in the lookback window. No feedback command changes configuration.

```yaml
checks:
  docs: warn
addons:
  feedback-triage:
    trials:
      docs: {id: docs-1, until: 2027-02-01}
```

## Follow a change through the project

Start with `lockstep map` for the goal, unresolved questions, open work and evidence status. From the project root, use the commands below to find where a fact is written and who relies on it.

```bash
lockstep map src/lockstep/checks_domain/status_report.py
lockstep map status-report/open-ids-of-a-plan-are-listed
lockstep map --changes --base origin/main
lockstep map --check --base origin/main
```

The first two lookups lead to the same example. A failed item and a missing item both stay open. The example belongs to the spec. The linked test owns its assertion. Only a run for the current revision establishes a pass. Read the implementation and its callers before concluding that a link is complete.

Use `--json` for machine-readable lookups. An unqualified `lockstep map --json` returns the structural inventory. It is computed locally from current inputs. `lockstep check project` also writes it under `map` in `docs/links.json` in enabled projects, preserving the original top-level links. Keep this local file out of public documentation unless its contents are cleared for that audience. Use a typed key to distinguish identical names. Static links cannot identify every dynamic or external consumer.

**When adding a file**, look for an existing owner first. Explain the responsibility where the file is maintained and connect it to its consumer. A marked acceptance test already declares a relationship. A filename or catalog listing alone is insufficient. Stage the intended paths before checking. The comparison covers committed, staged and tracked working changes. Keep disposable scratch outside Git.

Configure the pilot in `lockstep.yaml`. Select only examples worth seeing inline. A selected example brings its requirement and test references into the protected docstring region even on the lean profile. Change the source and run `lockstep check project` to refresh.

```yaml
addons:
  system-map:
    mode: warn
project:
  docstring_examples:
    - status-report/open-ids-of-a-plan-are-listed
```

Existing consumers default to off. Warning mode reports evidence gaps. Blocking mode refuses them. Review legitimate additions and known bad changes in warning mode before enabling block. Run the check against the merge base of the submitted change in automation too. A missing comparison base cannot pass a blocking check.

For a reversible pilot, keep `mode: warn` and add `trial: {id: file-purpose-1, until: 2027-02-01}` alongside it under `addons.system-map`. Use your own trial ID and end date. Only unexplained additions block during the trial. A file losing its last reader still warns. At midnight UTC on the end date additions return to warnings automatically. A candidate cannot turn off the target branch's active trial or permanent block. To end a trial early, remove its declaration in a separate change.

Every enabled comparison writes one local `check_run` event with a run ID, the checked-out revision, the comparison commit and each affected path, reason and action. Set `LOCKSTEP_TASK_ID` to a stable work item ID to connect retries. The trial ID, end date and active flag remain visible after expiry while configured. An unavailable comparison records an error. Review individual findings against their actual uses before changing enforcement.

Links to Markdown, reStructuredText and plain text count as navigation. A link to a data file appears under `references` in `--changes`. Direct Python reads such as `Path("operations/sample.json").read_text()` and `open("operations/sample.json", "rb")` identify a consumer when the literal path resolves from the project root. These are static clues. Verify actual use separately.

For a manual procedure, name the runbook or section that references the input. A comment in source code is insufficient. Omit `purpose` when the file description or layout already supplies it. Both the map and catalog inherit that summary and the check flags a conflicting exception. The following example supplies the purpose for an otherwise undescribed file.

```yaml
file_exceptions:
  - path: operations/sample.json
    purpose: Exercise recovery from an empty queue without production data
    used_by: operations/recovery.md#empty-queue
    lifetime: lasting
    separate_because: The recovery command accepts a standalone JSON file
```

Use `record` for retained evidence, `generated` for declared outputs and `temporary` for time-limited work. Temporary entries require an `end_condition` date in YYYY-MM-DD format. An expired entry calls for review. No files are deleted by the check.

## Project source-owned facts

Artifact descriptions, lifecycle status, native evidence fields, and Python signatures can be projected statically into Markdown without executing project code:

```yaml
projections:
  - id: public-api
    source: src/api.py
    symbol: greet
    target: docs/architecture/arc42.md
    fields: [description, signature]
```

Wrap the target block in `<!-- lockstep facts: public-api -->` ... `<!-- /lockstep facts: public-api -->`, then run `lockstep refresh` or `lockstep check project`. Spec: [project-facts](openspec/specs/project-facts/spec.md).

## Lineage

Replaced `Inside-Success/agentic-engineering-system` ([canonical AES decision](docs/decisions/DECISIONS.md#2026-09-26--this-repository-is-the-canonical-aes-inside-success-aes-is-archived)) and adopts [wiki_methodology@0cddc6b1](https://github.com/BrianMills2718/wiki_methodology/tree/0cddc6b1d75a9dbc39019cfa2ce6183aac790cbe) ([AGENTS.md](AGENTS.md)).
