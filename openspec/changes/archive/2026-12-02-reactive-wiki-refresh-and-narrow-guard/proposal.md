# Reactive wiki/file-index refresh on PostToolUse and narrow layout-free PreToolUse guard

Plan size: small
Wording-only: lockstep-plan-format/a-repository-without-the-switch-gets-no-pages, lockstep-doc-facts/refresh-only-updates-declared-facts, lockstep-guard/editing-inside-a-projected-fact-block-is-refused-naming-the-source, lockstep-guard/editing-prose-outside-a-projected-fact-block-is-allowed

## Why

In lean AES v2 (settled 2026-12-02), `layout:` file rows are opt-in while navigational `generated/wiki/` and file-local `generated/files.md` are on by default, kept in sync reactively on `PostToolUse` (`lockstep refresh`), and protected from hand-editing by a narrow `PreToolUse` read-only guard that never blocks normal coding mid-turn.

## Prior art

- Checked existing `src/lockstep/layout_wiki.py`, `src/lockstep/doc_projection.py`, and `src/lockstep/hook.py` (decision: **modify**): reuse the existing wiki renderer, file-local index builder, PostToolUse `lockstep refresh` CLI, and PreToolUse derived-target guard rather than adding a new daemon or file watcher.

## What changes

- `lockstep-plan-format/a-layout-repository-generates-one-wiki-page-per-capability`: `generated_wiki: true` and `file_index: true` work in any repository with `lockstep.yaml` (and no `.aes/target.yaml`) without requiring a `layout:` list.
- `lockstep-doc-facts/installed-edit-and-merge-paths-maintain-facts`: `lockstep refresh` also refreshes `generated/wiki/` and `generated/files.md` on PostToolUse when `.py`, test, `openspec/`, `lockstep.yaml`, or non-generated `.md` files are edited; `template/.claude/settings.json` and `template/.codex/hooks.json` wire `PostToolUse` `lockstep refresh`.
- `lockstep-guard/derived-projection-targets-are-read-only-at-edit-time`: `lockstep-hook` enforces the derived-target read-only guard (`generated/` and `<!-- lockstep facts: -->`) in layout-free `lockstep.yaml` repos (always denying derived-target writes unless guard mode is `off`) while never blocking normal `.py` edits, new files, or new public symbols mid-turn without `layout:`.

Source: Brian, 2026-12-02 (lean AES v2 design settled in `/grill-me` and `/goal`).
