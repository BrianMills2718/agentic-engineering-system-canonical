# repo-doctor Specification

## Purpose

Offline repository health diagnostic (`lockstep doctor`) and deterministic canonical pin updater (`lockstep upgrade`) so consumer repositories never silently run with unplugged git hooks, drifted editor hooks, or stale/floating Lockstep pins.

## Requirements

### Requirement: Doctor checks repo Lockstep health offline with actionable fix commands

`lockstep doctor [--repo PATH] [--json] [--online]` SHALL inspect a repository read-only (making zero network calls unless `--online` is passed) and report `PASS`, `WARN`, or `FAIL` with a runnable recovery command for each issue across: (1) `config` (`lockstep.yaml` existence plus both `side_file_problems` and `checks_config.load`), (2) `git-hooks` (resolving active `pre-push` via `git rev-parse --git-path hooks/pre-push` across normal checkouts and linked worktrees, normalizing `core.hooksPath`, requiring `lockstep pre-push` or `lockstep.cli pre-push`, checking LF line endings and executable bit on POSIX — plus `WARN` when tracked `.githooks/pre-push` is `100644` instead of `100755` — and flagging stale `lefthook.yml` with `.sample`-only `.git/hooks/`), (3) `editor-hooks` (checking `.claude/settings.json`, `.codex/hooks.json`, and `.agents/hooks.json` including Antigravity's flat `SessionStart` list for `PreToolUse`, `PostToolUse`, and `SessionStart` Lockstep commands), (4) `pins` (detecting floating branch pins, unpinned `uvx` canonical URLs, or mixed/divergent canonical refs across hooks, `.githooks/pre-push`, `lockstep.yaml`, and `pyproject.toml`, while passing repos that pin only in `pyproject.toml` or canonical itself), (5) `host-tools` (`git` and `uv` as `FAIL` if missing; `gitleaks` checking `PATH` and Windows WinGet standard folders as `WARN` if missing), (6) `trace-guard` (`FAIL` when `openspec/specs/*/spec.md` exists and `checks.trace` resolves to `off` without a committed `trace.off_reason`, or when `missing_source_dirs` finds missing configured/default `source` folders alongside real Python packages, `WARN` when `checks.trace` is `warn` or opted out with `trace.off_reason`, and `PASS` when `checks.trace` is `block` or no specs exist), (7) `git-hygiene` (checking `git config --get --bool fetch.prune` offline, reporting `PASS` when `true` and `WARN` with `git config --global fetch.prune true` otherwise), and (8) optional `--online` checks: `ruleset` (querying `gh api repos/<owner>/<repo>/rulesets` for an active `ship` ruleset as `WARN` when missing or unavailable) and `branch-delete` (querying `gh api repos/<owner>/<repo>` for `delete_branch_on_merge: true`, reporting `PASS` when enabled and `WARN` with `gh repo edit <owner>/<repo> --delete-branch-on-merge` otherwise). It SHALL exit `0` when zero checks are `FAIL`, `1` when any check is `FAIL`, and `2` on invalid CLI usage.

Source: Brian, 2026-12-27: "ok lets do tier 1" (Tier 1A: `lockstep doctor` prevents unplugged Windows hooks and stale consumer pins); Brian, 2026-12-29: "ok lets do that" (`trace-guard` refuses silent `trace: off` when `openspec/specs/` exists); Brian, 2026-12-30: "yes" (add offline `fetch.prune` and `--online` `deleteBranchOnMerge` hygiene checks to `lockstep doctor`).

#### Scenario: Doctor passes on healthy initialized repo and flags unplugged hooks, stale lefthook, mixed pins, and bad config

- **GIVEN** a freshly initialized git repository, a broken copy with `.sample`-only `.git/hooks/` and stale `lefthook.yml`, a copy with mismatched canonical SHAs across hook files, and a copy with malformed `lockstep.yaml`
- **WHEN** `lockstep doctor --repo` (and `--json`) runs on each (including inside a linked git worktree)
- **THEN** the healthy repo and its linked worktree exit `0` with zero `FAIL` checks, while unplugged hooks, mixed/floating pins, and bad config each exit `1` with actionable fix commands and structured JSON output

### Requirement: Upgrade rewrites pinned canonical refs atomically and safely across repo files

`lockstep upgrade [--repo PATH] [--ref REF] [--check]` SHALL resolve the target canonical revision from `--ref` (or `init_repo._default_source()` when omitted), strictly validate that the revision is a 40-character lowercase hex commit SHA or `v<semver>` release tag (refusing floating branch names like `main` with exit `2`), and rewrite existing canonical pins across `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, `.githooks/pre-push`, `lockstep.yaml`, and the `agentic-engineering-system` entry in `pyproject.toml` (leaving unrelated dependencies in `pyproject.toml` untouched). It SHALL validate rewritten JSON files parse before writing, write `.githooks/pre-push` with LF line endings (`newline="\n"`), and under `--check` SHALL report stale pins and exit `1` without writing (`0` when already aligned).

Source: Brian, 2026-12-27: "ok lets do tier 1" (Tier 1A: one-command deterministic pin upgrades across all Lockstep files).

#### Scenario: Upgrade updates all canonical pins preserving unrelated deps, rejects branch refs, and supports read-only check mode

- **GIVEN** a repository with old canonical pins across editor hooks, `.githooks/pre-push`, `lockstep.yaml`, and `pyproject.toml` (alongside an unrelated pinned `[tool.uv.sources]` package)
- **WHEN** `lockstep upgrade --ref main` runs, then `--ref <new-sha> --check`, then `--ref <new-sha>`, and then `--ref <new-sha> --check` again
- **THEN** `--ref main` exits `2` without writing, the first `--check` exits `1` without writing, the upgrade rewrites every canonical pin (keeping LF on `.githooks/pre-push`, valid JSON, and the unrelated dependency's `rev` untouched) and exits `0`, and the second `--check` exits `0`
