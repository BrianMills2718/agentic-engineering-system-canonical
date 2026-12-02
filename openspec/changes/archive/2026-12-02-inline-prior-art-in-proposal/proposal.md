# Inline prior-art check in proposal.md and game-benchmark plugin isolation

Plan size: small

## Why

1. Requiring a separate `prior-art.json` file per OpenSpec change (plus a two-commit archive retirement dance and dated `docs/retired/<date>.md` records) creates file sprawl without adding safety beyond a concise prior-art decision written directly in `proposal.md`.
2. In the 2026-11-27 `aes-gamebench` pilot (`on-1`), user-level Claude plugins (`model-router@model-router`, `company-planning@inside-success`, `sub-agent-compact@sub-agent-compact`) loaded from `~/.claude/settings.json` and silently downgraded subagents mid-run; both ON and OFF arms need clean plugin isolation.

## Prior art

- Checked existing `src/lockstep/prior_art.py` and `prior-art.schema.json` (decision: **modify**): keep `prior-art.json` schema validation backwards-compatible while also accepting a concise `## Prior art` section directly inside `proposal.md` so new changes need zero extra JSON file.
- Checked `claude --help` CLI flags (decision: **adopt** `--settings`): disable all user `enabledPlugins` keys via `--settings` on both ON and OFF arms in `scripts/game_benchmark/run_build.sh` without suppressing repo-local `.claude/settings.json` AES hooks on the ON arm.

## What changes

- `prior-art-check/a-change-that-adds-a-requirement-carries-a-prior-art-record`: `src/lockstep/prior_art.py` accepts either a valid `prior-art.json` or an inline `## Prior art` section in `proposal.md` naming a concrete decision (`adopt`, `combine`, `fork`, `modify`, or `build`) and checked prior art (rejecting empty/TBD/`not yet evaluated` sections).
- `scripts/game_benchmark/run_build.sh`: disable user-level plugins via `--settings` on both arms so personal plugins cannot silently alter benchmark builds.

Source: Brian, 2026-12-02 (keep prior-art check in spirit without extra `prior-art.json` sprawl; clean `aes-gamebench` run).
