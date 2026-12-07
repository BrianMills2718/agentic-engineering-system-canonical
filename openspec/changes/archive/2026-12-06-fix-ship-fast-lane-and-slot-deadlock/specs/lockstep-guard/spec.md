## MODIFIED Requirements

### Requirement: The commit check stages rewritten files that git tracks

When staged files are non-empty and every staged path is doc-only (under `openspec/changes/archive/`, `raw/sources/`, or `notes/`, or a `.md`, `.txt`, or `.rst` file outside `tests/`, `template/`, and `openspec/`), the `lockstep-fast` pre-commit job of a copy SHALL exit 0 without running `lockstep check project` or `make fast`. Otherwise, it SHALL stage each file `lockstep check project` reports as rewritten, except a file git ignores, and SHALL then run `make fast`. An ignored rewritten file SHALL NOT make the commit fail.

Source: inferred by agent (archived change 2026-11-22-hook-skips-ignored-rewrites, proposal.md: the 2026-11-22 second-user test failure, exit 123); updated Brian, 2026-12-06, "i apprve your recommendation" (skipping slow `make fast` pre-commit checks on pure docs-only commits).

#### Scenario: An ignored status page does not block a commit

- **GIVEN** a copy whose `.gitignore` lists `docs/status.md`
- **WHEN** the job runs and `lockstep check project` reports `rewrote docs/status.md` and `rewrote src/demo/a.py`
- **THEN** the job exits 0, `src/demo/a.py` is staged and `docs/status.md` is not

#### Scenario: A pure docs-only commit skips make fast

- **GIVEN** a copy with only doc-only paths staged (`docs/guide.md`, `notes/s.txt`, `raw/sources/item.json`, `openspec/changes/archive/2026-12-06-x/proposal.md`), and separately a commit staging `openspec/specs/core/spec.md`, `tests/fixture.md`, or `src/demo/a.py`
- **WHEN** the `lockstep-fast` pre-commit job runs
- **THEN** the pure docs-only commit exits 0 without running `lockstep check project` or `make fast`, while each non-doc or active spec commit runs the full job
