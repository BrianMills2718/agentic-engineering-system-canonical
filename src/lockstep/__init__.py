"""Lockstep: keep OpenSpec requirements, code `Implements:` pointers, generated navigation, and architecture contracts in step.

Implements: lockstep-checks/lockstep-governs-its-own-package, lockstep-checks/aes-plans-every-tracked-file

Requirement text (generated):
    lockstep-checks/lockstep-governs-its-own-package: The design this repository ships says: Its
        opinionated approach starts with planned structure: name the behavioral units, the files
        that hold them, their public typed seams, the requirements they implement and the tests or
        other checks that establish success. Then implement inside those boundaries. In the layout
        route, OpenSpec owns behavior and `lockstep.yaml` owns file purpose, requirement links, test
        paths and optional exports. This repository SHALL follow it for its own package: its
        `lockstep.yaml` SHALL list `src/lockstep/` under `governed:`, SHALL mark it `fixed:`, and
        SHALL have one `layout:` row for every file tracked under `src/lockstep/`; its
        `.claude/settings.json` and `.codex/hooks.json` SHALL run `lockstep-hook` before edits.
    lockstep-checks/aes-plans-every-tracked-file: This repository's `lockstep.yaml` SHALL govern
        `src/lockstep/` (laying out every file tracked under `src/lockstep/` without duplicating
        non-package files in `layout:`) and SHALL set `file_index: true` so `lockstep check project`
        generates `generated/files.md` directly from each Git-tracked file's own file-local metadata
        (module docstring first sentence, Markdown front-matter `description:` / `## Purpose` / `#
        Heading`, or comment/type fallback), linked from `wiki/index.md`.
"""
