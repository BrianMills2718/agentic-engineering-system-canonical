## ADDED Requirements

### Requirement: Sync rules renders and checks client instruction files from user config

`lockstep sync-rules` (dispatched lazily by `lockstep.cli:cli` without importing legacy `agentic_engineering_system`) SHALL read a user-local YAML config file (default `~/.config/aes/config.yaml`, overridable via `--config <path>`), falling back to a bundled generic public starter `src/lockstep/defaults/core.md` (`<70` lines, `<4 KB`, packaged via `pyproject.toml`) when `rules.core` (or the default config file itself) is omitted. When `rules.profile` is set, it SHALL expand standalone relative `@file` include lines inside the profile (rejecting missing, escaping, or cyclic includes). It SHALL render one deterministic UTF-8 Markdown document starting with `<!-- synced by lockstep sync-rules from <core> [+ <profile>] -->\n`, enforce `rules.max_bytes` (default `12000`) fail-closed with exit 1 before any write when exceeded, support `--check` (exiting 0 only when every configured client file matches the rendered bytes and size is within `max_bytes`, else printing drift/diff and exiting 1 without writing), and in apply mode write each configured client target (`claude`, `codex`, `antigravity` by default) atomically via a same-directory temp file and `os.replace`, saving overwritten differing content to `<target>.prev`.

Source: inferred by agent (portable cross-client instruction rendering with deterministic provenance, size cap, atomic writes, and a bundled generic public starter so external users can run lockstep sync-rules out of the box).

#### Scenario: Sync rules uses bundled default core when config or core is omitted

- **GIVEN** no user config file exists at the default location (or a config omits `rules.core`) and client paths point into a temporary directory
- **WHEN** `lockstep sync-rules` runs via CLI dispatch
- **THEN** it exits 0 without importing `agentic_engineering_system`, writes the bundled `<70`-line / `<4 KB` generic starter `defaults/core.md` with the `<!-- synced by lockstep sync-rules from lockstep/defaults/core.md -->` header to every configured client target, and a subsequent `--check` exits 0

#### Scenario: Sync rules expands relative profile includes and writes provenance header

- **GIVEN** a user config pointing `rules.core` to a custom `core.md` and `rules.profile` to a `profile.md` containing a relative `@identity.yaml` line
- **WHEN** `lockstep sync-rules --config <path>` runs
- **THEN** the rendered output starts with `<!-- synced by lockstep sync-rules from <core> + <profile> -->\n`, includes the core body followed by the profile with `@identity.yaml` expanded inline, and fails closed (exit 1) when an `@file` include is missing, escapes the profile directory, or cycles

#### Scenario: Sync rules rejects rendered output over max_bytes without writing

- **GIVEN** a user config whose rendered UTF-8 output exceeds `rules.max_bytes`
- **WHEN** `lockstep sync-rules --config <path>` and `lockstep sync-rules --config <path> --check` run
- **THEN** both exit 1 with a byte-count error message and leave all client targets untouched

#### Scenario: Sync rules check mode reports drift and exits non-zero without writing

- **GIVEN** configured client targets where one matches, one differs, and one is missing
- **WHEN** `lockstep sync-rules --config <path> --check` runs
- **THEN** it exits 1, reports missing and differing targets with unified diff output, and modifies no files on disk

#### Scenario: Sync rules writes atomically and backs up differing targets to prev

- **GIVEN** three configured client targets (`claude`, `codex`, `antigravity`) where one already matches, one holds differing prior text, and one does not exist yet
- **WHEN** `lockstep sync-rules --config <path>` runs
- **THEN** all three targets end with identical rendered bytes via `os.replace`, the differing target's prior bytes are saved to `<target>.prev`, the already-matching target creates no `.prev`, and a second run leaves all targets unchanged with exit 0
