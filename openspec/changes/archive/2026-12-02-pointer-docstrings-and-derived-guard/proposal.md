# Pointer-only docstrings in layout repos and read-only guard on derived targets

Plan size: small
Wording-only: lockstep-projection/opening-quote-line-declarations-receive-canonical-text, lockstep-projection/projection-rewrites-the-block, lockstep-projection/stale-requirement-text-fails-the-check

## Why

Two issues found in the 2026-12-02 audit (and resolved by Brian's D2-A and D3 decisions):

1. In layout repositories, `src/lockstep/` carried 6,727 lines (31.4% of the package) of generated OpenSpec requirement prose pasted into Python docstrings — with 38 files carrying two copies back-to-back (`Requirement text (generated):` and `[[[cog ...]]]`) — mixing read-only generated spec text with code-owned docstrings and locking edits whenever a spec was reworded.
2. Under Brian's reactive file-projection model, derived targets (`generated/` files and `<!-- lockstep facts: ... -->` blocks) are supposed to auto-update from their owning source of truth and refuse direct hand-edits outside that source — yet `lockstep-hook` had no edit-time write guard on derived targets, and AES's own `PostToolUse` refresh hook was pinned to an older commit (`bc3fd75c`).

## What changes

- `lockstep-plan-format/the-plan-is-openspec-plus-layout-rows`, `lockstep-plan-format/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block`, `lockstep-plan-format/every-refusal-in-a-layout-repository-names-a-layout-command`: layout repos use `Implements:` pointers in Python docstrings (no committed spec prose or `[[[cog` blocks); `lockstep layout` writes clean pointer stubs without running `cog`; edits are not refused as stale for missing spec prose. Legacy `.aes/target.yaml` repos stay unchanged.
- `lockstep-projection/requirement-text-is-written-into-the-implementing-docstring`, `lockstep-projection/a-fixed-planned-file-without-a-plan-copy-is-reported`: in layout repos, `lockstep check project` does not write `Requirement text (generated):` blocks or require `[[[cog` copies in `fixed:` files (and strips legacy generated blocks).
- `portable-template/a-fresh-copy-ships-its-planned-file-layout`: starter files use clean docstrings and `Implements:` pointers instead of `[[[cog` blocks.
- `lockstep-guard/derived-projection-targets-are-read-only-at-edit-time`: `lockstep-hook` refuses (or warns in warn mode) direct edits to `generated/` files (when not git-ignored) and edits inside `<!-- lockstep facts: ... -->` blocks, naming the owning source file and refresh command while allowing edits outside those blocks.
- Strip all `[[[cog` and `Requirement text (generated):` blocks from `src/lockstep/` and `template/`, and unpin AES's `.claude/settings.json` and `.codex/hooks.json` `PostToolUse` commands.

Source: Brian, 2026-12-02, "ok i approve all your reocmmendations" (D2-A and D3).
