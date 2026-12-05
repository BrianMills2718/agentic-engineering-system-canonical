## ADDED Requirements

### Requirement: Fresh and initialized repositories start with a default max_prod_lines budget

`template/lockstep.yaml.jinja` and `lockstep init` (`src/lockstep/init_repo.py`) SHALL write an active `maintainability.max_prod_lines` setting into a newly created `lockstep.yaml` (defaulting to `3000` for an empty repository, or existing production Python lines plus 5% headroom rounded up to the nearest `500` when `lockstep init` runs on a repository that already has production Python code).

Source: Brian, 2026-12-05: "but on 2 shouldnt that be part of aes canonical?" and "do all hihg condience work then we will discuss the rest".

#### Scenario: Lockstep init writes a default max_prod_lines budget

- **GIVEN** a repository without `lockstep.yaml`
- **WHEN** `lockstep init` runs
- **THEN** the newly created `lockstep.yaml` includes an active `maintainability.max_prod_lines` integer (at least `3000`, and above any existing production Python line count)
