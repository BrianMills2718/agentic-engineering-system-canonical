## MODIFIED Requirements

### Requirement: A layout repository generates one wiki page per capability

In a layout repository whose `lockstep.yaml` says `generated_wiki: true`, `lockstep check project` SHALL write `generated/wiki/index.md`, with one line per OpenSpec capability (its summary and a link to its page), and `generated/wiki/<capability>.md` for each capability. Each capability page SHALL be purely navigational: it SHALL link to `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list a one-line summary (first sentence of the requirement text, without copying subsequent paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose docstrings implement it with their `file:line`, each scenario with the tests tagged with its ID, and the requirement's coverage state (unimplemented, untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the same in every checkout; `lockstep status` gives pass or fail. A page for a capability that no longer exists SHALL be removed.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1; purely navigational one-line summaries without verbatim spec prose approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D4).

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a layout repository with `generated_wiki: true`, a multi-sentence requirement implemented by a function and a scenario with a tagged test
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/index.md` has one line for the capability and its page links to the owning spec, shows only a one-line requirement summary (not later sentences or paragraphs), lists deduplicated implementing `file:line` links, the test, and coverage state

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `generated/wiki/` folder is written

### Requirement: AES plans every tracked file

This repository's `lockstep.yaml` SHALL govern `src/lockstep/` (laying out every file tracked under `src/lockstep/` without duplicating non-package files in `layout:`) and SHALL set `file_index: true` so `lockstep check project` generates `generated/files.md` directly from each Git-tracked file's own file-local metadata (module docstring first sentence, Markdown front-matter `description:` / `## Purpose` / `# Heading`, or comment/type fallback), linked from `wiki/index.md`.

Source: Brian, 2026-11-13, AES #849 ("Every Git-tracked file must be reachable and summarized from `wiki/index.md`"); file-local index and shrinking AES `lockstep.yaml` to `src/lockstep/` approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D4).

#### Scenario: Every tracked file has a planned row and the catalog page is current

- **GIVEN** this repository at HEAD
- **WHEN** its tracked files, `lockstep.yaml` and `generated/files.md` are read
- **THEN** `lockstep.yaml` governs `src/lockstep/` with `file_index: true` and no `layout:` rows outside `src/lockstep/`, `generated/files.md` is current with a file-local summary for every tracked file, and `wiki/index.md` links `generated/files.md`
