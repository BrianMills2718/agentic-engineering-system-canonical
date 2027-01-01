# file-brief Specification

## Purpose

Optional context handover per file and current set of governing facts (`guard.file_brief: on | off`, default `off`) that attaches a compact (`<= 600` UTF-8 bytes) reminder of governing `DECISIONS.md` titles and `Implements:` requirement titles on the first allowed edit and when that context changes.

## Requirements

### Requirement: Once-per-session per-file brief hands over governing decisions and requirement titles on allowed edits

When `guard.file_brief` is enabled (`on` / `true`, default `off`) in `lockstep.yaml` (keeping retired `guard.context_handover` retired), `edit_guard.decide()` SHALL invoke `file_brief` ONLY after all guard checks allow a file edit with no denial and no warning (never on shell commands, never on denied or warned edits, and never burning dedupe state when another file in a multi-file patch is denied). For an edited file carrying `Implements:` pointers, acting as an owning spec or linked test, or governed by non-superseded entries in `docs/decisions/DECISIONS.md`, `file_brief` SHALL emit a single compact reminder capped at `600` UTF-8 bytes prioritizing exact-file and `Implements:` ID matches before broad folder matches, resolving requirement titles solely from the referenced capability specs without parsing unrelated specs. It SHALL return `None` when a file has no governing decisions or linked requirements, dedupe consecutive identical contexts per `(session_id or ISO date, repo_root, rel_path)` in `log_dir(root) / "file-brief-seen.json"` (pruned to at most `200` entries, written atomically, failing open if unwritable or corrupt), preserve `session_id` / `sessionId` / `conversationId` in Antigravity payloads, surface `guard.file_brief` in `lockstep status --parts`, and record an `"allow"` telemetry event with `why: "file_brief"`.

A single-file lookup SHALL recognize the same implementation markers in code and supported templates as the repository scan. For a scenario test it SHALL resolve the parent requirement. In a spec it SHALL show its requirements. The brief SHALL refresh in-session when a linked requirement, its examples or an applicable decision changes. For overflow it SHALL provide counts and the `lockstep map` lookup without cutting an identifier in half.

Source: Brian, 2026-12-31 approved the AES system map, including the starter configuration and same-session freshness controls. Brian, 2026-12-27: "ok lets do tier 1" (Tier 1C: capped, deduped once-per-session per-file brief from AI Astronauts Tab 7).

#### Scenario: First allowed edit emits capped brief once per session, skips unrelated or denied edits, and preserves Antigravity session_id

- **GIVEN** a repository with `guard.file_brief: on`, a `DECISIONS.md` entry governing `src/app.py` (plus a superseded entry), and an `Implements:` pointer in `src/app.py`
- **WHEN** `edit_guard` processes an allowed edit to `src/app.py` twice in the same session, then in a new session, then on a denied multi-file patch touching `src/app.py` and `docs/INDEX.md`, then on an ungoverned file, and via Antigravity `sessionId`
- **THEN** the first allowed edit emits a `<= 600` UTF-8 byte brief naming the active governing decision and requirement title (excluding superseded decisions), the second edit in the same session emits nothing, the new session emits the brief once again, the denied patch neither emits a brief nor burns dedupe state, the ungoverned file emits nothing, and Antigravity preserves `sessionId` for per-session dedupe

#### Scenario: File context follows current rules across formats

- **GIVEN** a template with comment markers, an owning spec, and a test with a scenario marker
- **WHEN** the agent visits each file, revisits after an example or decision changes in the same session, and opens a template with many markers
- **THEN** it sees the relevant requirement from each location, receives refreshed guidance only when the linked context changes, and can reach the complete list from a capped brief
