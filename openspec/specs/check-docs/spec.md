# Documentation Standards & Link Check

## Purpose

Checks required `docs/` files, clean `architecture/` and `decisions/` folders, software-repo `wiki/` bans, relative links, and `Status:` lines.

## Requirements

### Requirement: Docs check enforces standard docs layout and clean architecture folder

When `checks.docs` is enabled in `lockstep.yaml` (`off` by default when absent; configurable as `block`, `warn`, or `off`), `lockstep check docs` SHALL verify that every path listed in `docs.required_files` (defaulting to `docs/GOAL.md`, `docs/architecture/arc42.md`, `docs/architecture/model.c4`, `docs/decisions/DECISIONS.md`, and `docs/REVIEW_BRIEF.md`; setting `required_files: []` disables this sub-check) exists as a file, that all non-ignored files recursively under `docs/architecture/` (when present) are only `arc42.md`, diagram files (`*.c4`, `*.mmd`, `*.puml`), or relative paths inside `docs/architecture/` explicitly listed in `docs.architecture_allow_extra`, that all non-ignored files recursively under `docs/decisions/` (when present) are only `DECISIONS.md` or relative paths inside `docs/decisions/` explicitly listed in `docs.decisions_allow_extra`, and that every folder declared under optional `docs.clean_folders` (a mapping from repo-relative folder path to a list of allowed relative filenames or `*.ext` patterns, default `{}`) contains ONLY matching non-ignored files (reporting `extra_folder_doc` for any unexpected file). Every finding SHALL name the missing or unexpected file and the recovery action (`docs.required_files`, `docs.architecture_allow_extra`, `docs.decisions_allow_extra`, `docs.clean_folders`, or consolidating into the single owning file), and malformed `docs:` settings SHALL exit 2.

Source: Brian, 2026-12-30: "files must be justified in their existence (i.e. they can't just proliferate)" / "i want to do this '(1) fix single-repo AES anti-drift and Semantic Spectrum upward projections'"; earlier Brian, 2026-12-23.

#### Scenario: Missing required doc or extra architecture file blocks under checks docs block

- **GIVEN** a repository with `checks: {docs: block}` that is missing `docs/REVIEW_BRIEF.md`, has an undeclared `docs/architecture/EXTRA.md` alongside `arc42.md` and `model.c4`, has an undeclared legacy `docs/decisions/0001-old.md` alongside `DECISIONS.md`, and configures `docs.clean_folders: {"docs/planning": ["open-questions.json"], "docs/model": ["*.yaml", "*.json"]}` with undeclared `docs/planning/shadow-plan.md` and `docs/model/essay.md`
- **WHEN** `lockstep check docs` runs, and again after `docs/REVIEW_BRIEF.md` is added and undeclared files are removed (or allowed via `docs.architecture_allow_extra`, `docs.decisions_allow_extra`, or `docs.clean_folders`)
- **THEN** the first run exits 1 naming `docs/REVIEW_BRIEF.md`, `docs/architecture/EXTRA.md`, `docs/decisions/0001-old.md`, `docs/planning/shadow-plan.md`, and `docs/model/essay.md`, and the second run exits 0

### Requirement: Docs check forbids wiki folder in software repositories

When `checks.docs` is enabled in `lockstep.yaml`, `lockstep check docs` SHALL read `docs.repo_kind` (`software` by default, or `research`; any other value SHALL exit 2). When `docs.repo_kind` is `software`, any tracked or non-ignored Markdown file under `wiki/` SHALL be reported as a blocking finding directing the author to remove `wiki/` (software repositories use auto-generated `docs/INDEX.md` and `docs/generated/files.md`) or explicitly set `docs: {repo_kind: research}` in `lockstep.yaml`. When `docs.repo_kind` is `research`, files under `wiki/` SHALL be allowed.

Source: Brian, 2026-12-23: "ok do that" (approving configurable software vs. research `wiki/` enforcement).

#### Scenario: Hand-maintained wiki blocks in a software repo and is allowed in a research repo

- **GIVEN** a repository with `checks: {docs: block}` and a committed `wiki/index.md`
- **WHEN** `lockstep check docs` runs with default `docs.repo_kind` (`software`) and again with `docs: {repo_kind: research}`
- **THEN** the software run exits 1 naming `wiki/index.md` and `repo_kind: research`, and the research run exits 0

### Requirement: Docs check blocks broken relative Markdown links

When `checks.docs` is enabled and `docs.check_links` is `true` (the default; setting `check_links: false` disables link checking), `lockstep check docs` SHALL scan non-ignored Markdown files under `docs.link_roots` (defaulting to `["docs", "README.md", "AGENTS.md"]`) outside fenced code blocks and inline code spans, and SHALL report every relative Markdown link (`[text](target)`, image link `![alt](target)`, or reference definition `[label]: target` — stripping `#fragment` and `?query`, URL-decoding percent escapes, and ignoring URI schemes such as `http:`, `https:`, `mailto:`, `tel:`, `data:`, and pure `#anchor` links) whose target file or folder does not exist or escapes the repository root.

Source: Brian, 2026-12-23: "ok do that" (approving broken relative Markdown link check across `docs/`, `README.md`, and `AGENTS.md`).

#### Scenario: Broken relative Markdown link blocks while valid links and fenced examples pass

- **GIVEN** a repository with `checks: {docs: block}` where `docs/GOAL.md` links to a nonexistent `../openspec/specs/missing/spec.md`, while a fenced code block shows `[example](missing.md)` and a valid link points to `architecture/arc42.md`
- **WHEN** `lockstep check docs` runs, and again after the broken link is fixed or `docs.check_links: false` is set
- **THEN** the first run exits 1 naming `docs/GOAL.md` and `../openspec/specs/missing/spec.md` without flagging the fenced example or valid link, and fixing the link or setting `check_links: false` exits 0

### Requirement: Docs check requires Status docstring on governed behavior modules

When `checks.docs` is enabled and `docs.require_status` is `true` (the default; setting `require_status: false` disables it), `lockstep check docs` SHALL verify that every non-ignored non-`__init__.py`/`__main__.py` Python module under `lockstep.yaml`'s `governed:` folders declares a non-empty `Status:` line in its module docstring, reporting each missing module with recovery guidance.

Source: Brian, 2026-12-23: "ok do that" (approving required plain-English `Status:` line on governed 1-behavior Python modules).

#### Scenario: Governed behavior module without Status line blocks until Status is added

- **GIVEN** a repository with `checks: {docs: block}` and `governed: [src/pkg/]` containing `src/pkg/feature.py` whose module docstring has no `Status:` line (and `src/pkg/__init__.py` without `Status:`)
- **WHEN** `lockstep check docs` runs, and again after adding `Status: Active; runs feature.` to `src/pkg/feature.py`
- **THEN** the first run exits 1 naming `src/pkg/feature.py` (ignoring `__init__.py`), and the second run exits 0

### Requirement: Docs check requires Status review when governed code changes

When `checks.docs` is enabled and `docs.require_status_review` is `true` in `lockstep.yaml` (`false` by default when absent), `lockstep check docs` SHALL compare every modified non-`__init__.py`/`__main__.py` Python module under `governed:` against the branch's merge base (`origin/HEAD`/`origin/main` or local `main`/`master` when on a feature branch), ignoring docstring-only or auto-synced `Requirement text (generated):` changes via docstring-stripped AST comparison. When a module's executable code changed while its `Status:` line stayed identical, `lockstep check docs` SHALL report `status_not_reviewed` and exit 1 unless the author either updated `Status:` in that module or recorded a per-file attestation `Status-unchanged: <path-or-filename-or-stem> — <reason>` (at least 3 words; accepting `—`, `--`, `:`, or ` - ` so hyphenated filenames parse cleanly, with no blanket `all` bypass) in a branch commit message or a proposal modified on the current branch (unrelated unarchived proposals SHALL NOT exempt modified modules).

A status edit or attestation SHALL cover only the executable version reviewed. A subsequent executable change requires a fresh review even if the branch already changed the status or edited the proposal elsewhere. Short names SHALL identify a single governed module.

Source: Brian, 2026-12-23: "Yes proceed" (tightening per-file `Status-unchanged:` binding after independent review); earlier Brian, 2026-12-23 ("force an update to the status even if its a 'no significant change' message").

Source: Brian, 2026-12-31: "ok i approve all your recommendations" (AES dialogue and delivery audit).

#### Scenario: Review covers one module at its reviewed version

- **GIVEN** reviewed code with an updated status or per-file explanation in a commit or proposal
- **WHEN** subsequent changes edit documentation alone and then change behavior
- **THEN** the documentation edit remains covered and the behavior change requires a fresh review
- **AND** a short name shared by two governed files cannot attest either file

#### Scenario: Modified governed code without Status update or attestation blocks until reviewed

- **GIVEN** a git repository with `checks: {docs: block}`, `docs: {require_status_review: true}`, and `governed: [src/pkg/]` where a feature branch modifies Python code in `src/pkg/feature.py` without changing its `Status:` line
- **WHEN** `lockstep check docs` runs before updating `Status:`, again with an attestation naming a different file (`Status-unchanged: other.py — unrelated refactor only`), again after a docstring-only edit, again after adding `Status-unchanged: feature.py — internal refactor without behavior change` in a commit message, and again after updating `Status:`
- **THEN** both the unmodified-`Status:` code change and the wrong-file attestation exit 1 naming `status_not_reviewed` and `src/pkg/feature.py`, while docstring-only edits, a matching per-file `Status-unchanged:` attestation (3+ words), or an updated `Status:` line all exit 0

### Requirement: Docs check requires grounded human follow-ups

When `checks.docs` is enabled and `docs.check_human_followups` is `true` (the default; setting `check_human_followups: false` disables it; non-boolean values SHALL exit 2), `lockstep check docs` SHALL scan non-ignored Markdown files under `docs.link_roots` outside fenced code blocks for any heading starting with `Human Follow-Up` or `Human Follow-Ups` (case-insensitive, with optional hyphen/space and suffix), and SHALL verify that every list item under that section (joining indented continuation lines; excluding `None` placeholders) contains either a grounded locator (a Markdown link `[label](target)` / `[label][ref]` outside inline code, whose relative targets are verified on disk by `check_links`, or an `http(s)://` URL) or an explicit `[runtime-action]` marker. Any ungrounded list item SHALL be reported as `ungrounded_human_followup` naming the file, line number, and recovery guidance.

Source: Brian, 2026-12-29: "i approve" (approving fail-closed enforcement against phantom human follow-ups citing nonexistent artifacts or stranded cross-repo milestones).

#### Scenario: Ungrounded human follow-up blocks while linked or runtime-action passes

- **GIVEN** a repository with `checks: {docs: block}` whose `docs/GOAL.md` has a `## Human Follow-Ups` bullet asking the owner to pick from an unlinked shortlist (`Pick one project from the Track 3 shortlist.`)
- **WHEN** `lockstep check docs` runs on the bare prose bullet, again after linking a nonexistent file `[shortlist](planning/missing.md)`, again after creating `docs/planning/shortlist.md` and linking it alongside a `[runtime-action]` bullet and an external URL bullet, and again with `docs: {check_human_followups: false}` on the bare bullet
- **THEN** the bare prose bullet exits 1 with `ungrounded_human_followup`, the nonexistent-file link exits 1 with `broken_link`, and both the grounded bullets (existing relative link, external URL, `[runtime-action]`) and the `check_human_followups: false` setting exit 0

### Requirement: Docs check refuses silent trace off when specs exist

When `checks.docs` is enabled and `docs.check_spec_trace_active` is `true` (the default; setting `check_spec_trace_active: false` disables it; non-boolean values SHALL exit 2), `lockstep check docs` SHALL check whether `openspec/specs/*/spec.md` contains at least one specification file while `checks.trace` resolves to `off` (including when omitted under `profile: lean`) without a non-empty committed `trace.off_reason` string in `lockstep.yaml`. When that silent opt-out occurs, `lockstep check docs` SHALL report `silent_trace_off` on `lockstep.yaml` naming the spec count and recovery options (`checks.trace: block`, `trace.off_reason`, or `docs.check_spec_trace_active: false`) and exit 1.

Source: Brian, 2026-12-29: "ok lets do that" (refusing silent `trace: off` when a repository has `openspec/specs/` so spec-to-docstring-to-test traceability is never quietly skipped).

#### Scenario: Silent trace off with specs blocks until trace blocks or off reason is recorded

- **GIVEN** a repository with `profile: lean`, `checks: {docs: block}`, and `openspec/specs/demo/spec.md` where `checks.trace` is omitted (`off`) and `trace.off_reason` is absent
- **WHEN** `lockstep check docs` runs on the silent opt-out, again with `checks: {docs: block, trace: block}`, again with `checks: {docs: block, trace: off}` plus `trace: {off_reason: "shell-only repo"}`, and again with `docs: {check_spec_trace_active: false}`
- **THEN** the silent opt-out exits 1 with `silent_trace_off`, and each explicit configuration (`checks.trace: block`, non-empty `trace.off_reason`, or `docs.check_spec_trace_active: false`) exits 0

### Requirement: Docs check enforces glossary coverage of architecture modules

When `checks.docs` is enabled and `docs.check_glossary_coverage` is `true` (the default; setting `check_glossary_coverage: false` disables it; non-boolean values SHALL exit 2), `lockstep check docs` SHALL locate the repository glossary at `docs.glossary_path` when configured (reporting `missing_glossary` and exiting 1 if that explicit path does not exist, or exiting 2 if the path is invalid) or auto-detect `docs/reference/glossary.md` when `docs.glossary_path` is omitted (skipping cleanly when neither exists). Whenever a glossary file and at least one non-ignored `docs/architecture/*.c4` file exist, `lockstep check docs` SHALL extract every `metadata { python '<module>' }` target from `docs/architecture/*.c4`, skip any module matching `docs.glossary_exclude` (by full dotted module name or final stem), and verify that each remaining module is covered in the glossary (matching the full module path, `<stem>.py`, the identifier stem, or space/hyphen-separated stem words, case-insensitively). Any uncovered architecture module SHALL be reported as `undocumented_glossary_module` naming the glossary path, architecture file, module, and recovery options (`docs.glossary_exclude` or `docs.check_glossary_coverage: false`) and exit 1.

Source: Brian, 2026-12-30: "aes is suppsoed to maks reu that this ... doesnt happen. how can we improve aes? ... i want to fix aes canoncial first and then come back to this" (blocking stale glossaries when new architecture components are added without updating the glossary).

#### Scenario: Uncovered architecture module blocks until documented, excluded, or disabled

- **GIVEN** a repository with `checks: {docs: block}`, `docs/architecture/model.c4` declaring `metadata { python 'pkg.existing_mod' }` and `metadata { python 'pkg.new_pipeline' }`, and `docs/reference/glossary.md` documenting only `existing_mod.py`
- **WHEN** `lockstep check docs` runs on the uncovered module, again after adding `pkg.new_pipeline` to `docs.glossary_exclude`, again after documenting `new_pipeline.py` in `docs/reference/glossary.md`, again with a missing explicit `docs.glossary_path`, and again with `docs.check_glossary_coverage: false`
- **THEN** the uncovered module exits 1 with `undocumented_glossary_module` naming `pkg.new_pipeline`, a missing explicit `docs.glossary_path` exits 1 with `missing_glossary`, and documenting the module, excluding it via `docs.glossary_exclude`, or setting `docs.check_glossary_coverage: false` all exit 0
