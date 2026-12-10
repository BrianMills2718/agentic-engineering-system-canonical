# ship regenerates stale generated pages before the check

When generated pages (`generated/wiki/`, `generated/files.md`, `docs/status.md`, `docs/links.json`, requirement
docstrings) are stale, `make check` fails only because of that, and `ship` stops; the agent runs `lockstep check
project`, commits and ships again. Measured cases: #1255 (one extra run) and PR #1257 (`check-copies` stopped on a
stale `generated/wiki/lockstep-checks.md`, one extra run plus an extra privacy read).

What changes: before the privacy read, gates and check, `ship` runs the regenerate command on the clean tree and
commits what it wrote. Configurable: `ship.regenerate: off` in `lockstep.yaml` on the default branch turns it off.
The check still runs unchanged afterward, so a non-generated failure still stops the merge.

Source: issue #1258 (split from #1255 recommendation a, reported at Brian's request 2026-12-09); inferred by agent for the default (on).

## Prior art

Decision: modify

Reuse the existing `REGENERATE` command and `SHIP_REGENERATE` override already used after a rebase, and the
default-branch settings reader used by `ship_check_choice`; add one small module.

Candidates evaluated:

- Run `lockstep check project` only after the check fails: rejected, the check takes 200-350 s, so a rerun doubles the cost; regeneration takes about 8 s.
- A pre-commit hook that regenerates: rejected, commit hooks must stay under 3 s.

## Verbatim request

"When the only `make check` failure is stale generated pages (`lockstep check project` would rewrite them), `ship` should run it, commit the result and continue. ... Must be configurable in lockstep.yaml and must not hide non-generated failures." (issue #1258)

## Shortcuts / Left Out

- Regeneration runs on every ship run in a repository with a `lockstep.yaml`, not only when the check would fail; it costs about 8 s and commits nothing when pages are current.
- Every file the regenerate command writes is committed, not only a fixed list; the command is the repository's own generator.
