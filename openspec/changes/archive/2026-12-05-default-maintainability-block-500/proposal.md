# Default Maintainability Check to Block with 500-Line File-Growth Cap

Plan size: small
Wording-only: lockstep-checks/maintainability-only-findings-the-branch-adds-fail

## Why

A 12-repo workspace scan showed `checks.maintainability` was off in 11 of 12 repositories (~802,000 production Python lines total) because it defaulted to `off` in `lockstep.checks.config.DEFAULT_OFF` and was commented out in `template/lockstep.yaml.jinja`. Because `maintainability` is a diff-only ratchet (existing code never fails), defaulting it to `block` with a `500`-line file-growth cap prevents new spaghetti across every repository without breaking existing debt.

## What Changes

- Remove `"maintainability"` from `DEFAULT_OFF` in `src/lockstep/checks/config.py` so `checks.maintainability` defaults to `block` (still configurable as `block`, `warn`, or `off`).
- Lower the default `--max-lines` file-growth cap in `src/lockstep/checks/maintainability.py` and `src/lockstep/checks/cli.py` from `800` to `500`.
- Uncomment `checks.maintainability: block` in `template/lockstep.yaml.jinja` and update tests and specs accordingly.

## Prior art

- `lockstep.checks.maintainability` and `lockstep.checks.config`: existing ratchet check and check-mode config already support `block | warn | off` and `--max-lines`.
- Decision: modify existing defaults (`DEFAULT_OFF` and `max_lines=500`) in place rather than adding a new check.
