## MODIFIED Requirements

### Requirement: A layout repository generates one wiki page per capability

In a repository with `lockstep.yaml` (and no `.aes/target.yaml`) whose `lockstep.yaml` says `generated_wiki: true` (with or without a `layout:` section), `lockstep check project` SHALL write `generated/wiki/index.md`, with one line per OpenSpec capability (its summary and a link to its page), and `generated/wiki/<capability>.md` for each capability; when `file_index: true` is set, it SHALL also write `generated/files.md` from file-local metadata without requiring `layout:`. Each capability page SHALL be purely navigational: it SHALL link to `index.md` and to the owning `openspec/specs/<capability>/spec.md`, and for each requirement SHALL list a one-line summary (first sentence of the requirement text, without copying subsequent paragraphs or full normative prose) linking to the spec, the deduplicated symbols whose docstrings implement it with their `file:line`, each scenario with the tests tagged with its ID, and the requirement's coverage state (unimplemented, untested, or implemented and tested). The pages SHALL hold no commit hash and no pass or fail result, so they are the same in every checkout; `lockstep status` gives pass or fail. A page for a capability that no longer exists SHALL be removed.

Source: Brian, 2026-11-27, plan doc "AES next steps: plan for discussion", Milestone 1 step 1; purely navigational one-line summaries approved 2026-12-02 (D4); decoupling `generated_wiki` and `file_index` from `layout:` approved by Brian, 2026-12-02 (`/grill-me` and `/goal`).

#### Scenario: A capability page shows requirement, code and tests

- **GIVEN** a repository with `lockstep.yaml` setting `generated_wiki: true` (with or without `layout:`), a multi-sentence requirement implemented by a function and a scenario with a tagged test
- **WHEN** `lockstep check project` runs
- **THEN** `generated/wiki/index.md` has one line for the capability and its page links to the owning spec, shows only a one-line requirement summary (not later sentences or paragraphs), lists deduplicated implementing `file:line` links, the test, and coverage state

#### Scenario: A repository without the switch gets no pages

- **GIVEN** a layout repository without `generated_wiki`
- **WHEN** `lockstep check project` runs
- **THEN** no `generated/wiki/` folder is written
