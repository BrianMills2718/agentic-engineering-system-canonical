## MODIFIED Requirements

### Requirement: Requirement text is written into the implementing docstring

In a repository without a `layout:` plan, `lockstep check project` SHALL write the text of each requirement a docstring implements, word for word, in a marked block under its `Implements:` line, and `lockstep check project --check` SHALL fail when a block differs from the spec, writing nothing. In a repository with a `layout:` plan, `lockstep check project` SHALL keep docstrings pointer-only (not writing `Requirement text (generated):` blocks and removing any legacy `Requirement text (generated):` block), while still updating any remaining cog plan copies. It SHALL print one `rewrote <path>` line per file it rewrote, preserve unrelated Python source, and remain idempotent.

Source: Brian, 2026-11-11 ("i approve single tool desing re d4"); pointer-only layout docstrings approved by Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A).

#### Scenario: Opening quote line declarations receive canonical text

- **GIVEN** a non-layout repository with a docstring whose `Implements:` content starts on the opening quote line
- **WHEN** `project` runs
- **THEN** the text is written under it, other source is unchanged, and a second run changes nothing

#### Scenario: Projection rewrites the block

- **GIVEN** a non-layout repository where a spec requirement is reworded after its block was written
- **WHEN** `project` runs
- **THEN** the block holds the new wording once

#### Scenario: Stale requirement text fails the check

- **GIVEN** a non-layout repository where a block differs from the spec
- **WHEN** `project --check` runs
- **THEN** it exits 1, names the file and writes nothing

#### Scenario: A planned file's plan copy follows a reworded requirement

- **GIVEN** a layout repository whose planned file carries a pointer-only `Implements:` docstring (and no cog block), and a legacy `Requirement text (generated):` block
- **WHEN** `project` runs, then runs again
- **THEN** `project` removes the legacy generated block, writes no new `Requirement text (generated):` block, keeps the `Implements:` pointer, and the second run changes nothing

### Requirement: A fixed planned file without a plan copy is reported

In a layout repository, `fixed:` planned Python files hold `Implements:` pointers rather than committed `[[[cog` plan copies, so `lockstep check project` SHALL NOT report `no-copy` for pointer-only files under `fixed:` globs.

Source: Brian, 2026-12-02 ("ok i approve all your reocmmendations", D2-A); supersedes Q53's cog-copy requirement for layout repositories.

#### Scenario: A fixed file with no plan copy fails the check

- **GIVEN** `fixed: ["src/greeter/*"]` and a layout row for `src/greeter/__init__.py` whose file has a clean pointer docstring with no cog block
- **WHEN** `lockstep check project --check` runs
- **THEN** it reports no `no-copy` error and exits 0
