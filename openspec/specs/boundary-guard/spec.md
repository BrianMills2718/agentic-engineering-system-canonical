# boundary-guard Specification

## Purpose

Mechanically enforces declarative conceptual boundary allowlists declared in `lockstep.yaml` (such as single external notification or API gateways) across Python and non-Python repository files during `lockstep boundaries check` and `lockstep pre-push`.

## Requirements

### Requirement: Enforce declarative conceptual boundary allowlists across repository files

When `addons.boundaries` is configured in `lockstep.yaml` (`mode: off | warn | block`, default `off`, with `rules: [{id, description, pattern, roots, allowed, extensions}]`), `lockstep boundaries check` (and `lockstep pre-push` when enabled) SHALL scan every matching text file under `roots` (default `["src", "apps", "host", "scripts"]`) for regular expression `pattern`. Any matching file whose repo-relative POSIX path is not listed in `allowed` SHALL produce a `boundary-violation` finding naming the rule `id`, offending path, description, and allowed gateway path(s), exiting `1` in `block` mode (`0` with warnings in `warn` mode, skipped when `off`). Invalid or malformed boundary rules SHALL fail closed with exit `2`.

Source: Brian, 2026-12-30: "look at the normative architecture of something and see whether i agree with it conceptually, then aes should enforce that is what is built" / "make sure to document all the decisions and any open questions and do any other documentation updating then proceed".

#### Scenario: Authorized gateway passes and unauthorized caller is blocked

- **GIVEN** a repository with `addons.boundaries: {mode: block}` declaring a rule allowing `api\.telegram\.org` only in `apps/relay.py`
- **WHEN** `apps/relay.py` calls `api.telegram.org` and a second file `apps/worker.py` also calls `api.telegram.org`
- **THEN** `lockstep boundaries check` allows `apps/relay.py`, flags `apps/worker.py` with a `boundary-violation` finding naming the rule and allowed gateway, and exits `1`

#### Scenario: Warn mode reports violations without blocking and off mode skips

- **GIVEN** a repository with an unauthorized boundary match and `addons.boundaries.mode` set to `warn` (and separately `off`)
- **WHEN** `lockstep boundaries check` runs
- **THEN** `warn` prints the finding and exits `0`, and `off` skips scanning and exits `0`
