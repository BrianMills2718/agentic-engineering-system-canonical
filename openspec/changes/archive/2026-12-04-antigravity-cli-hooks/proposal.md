# Antigravity CLI hooks for Lockstep guard, refresh, and session start

Plan size: small

Closes: lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start

## Why

Active coding sessions running in Antigravity CLI on dogfood repositories (`dodaf`, `osint-workbench`) currently record zero `PreToolUse`/`PostToolUse` telemetry because `lockstep init` and the starter template only install `.claude/settings.json` and `.codex/hooks.json`. Antigravity discovers project lifecycle hooks from `.agents/hooks.json` using camelCase `toolCall` payloads and JSON stdout responses.

## What changes

- Add `--client antigravity` to `lockstep-hook` (`src/lockstep/hook.py`) and `lockstep refresh` (`src/lockstep/doc_projection.py`), translating Antigravity `toolCall` payloads (`edit_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) and returning Antigravity's JSON contract (`{"decision": "allow"|"deny", "reason": ...}` for `PreToolUse`, `{}` for `PostToolUse`).
- Install/merge `.agents/hooks.json` (under the `"lockstep"` hook entry, preserving other named hooks) in `lockstep init` (`src/lockstep/init_repo.py`) and ship `template/.agents/hooks.json` (with `PreToolUse`, `PostToolUse`, and flat `SessionStart` wiki handover).

## Prior art

Decision: modify

- Antigravity's built-in `.agents/hooks.json` lifecycle contract (`agy-customizations/docs/hooks.md`): native project hook discovery, no custom wrapper daemon needed.
- `agent-skills/hooks/outbound_mail_gate.py` (`--client antigravity`): already uses the same camelCase `toolCall.{name,args}` normalizer and `{"decision": "allow"|"deny"}` stdout format on this machine.
