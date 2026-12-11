## Why

Finished, merged worktrees of this repository stayed on disk for days. The timer's log said, every 10 minutes,
`keep ... holds ignored non-cache files: .trace-now.txt, docs/links.json, docs/status.md, generated/wiki/results.md`.
Those four files are written by this repository's own `make check` (`lockstep check project` and the trace step)
and are ignored by git. Together they are 1,058,796 bytes, just over the 1 MiB (1,048,576 bytes) keep limit, so
every lane that ran the check was kept. AES's own check blocked AES's own cleanup.

The keep rule is right in general: it protects real run outputs that sit in ignored folders (aes-config
`harness-todo.md`, open item "run outputs written to ignored folders"). So the fix is not to delete ignored files
blindly, but to let each repository say which of its ignored outputs are rebuilt by its own tools.

Source: Brian, 2026-12-11, asking why automatic cleanup is not working (relayed by the coordinating session).

## Verbatim request

> Build a general mechanism, not a hardcoded list in the cleaner: each repository declares its regenerable ignored
> outputs in committed settings, for example `lockstep.yaml` `cleanup.regenerable: [glob, ...]` or under
> `addons.worktree-cleanup`; pick whichever fits the add-on's existing settings reading. The cleaner treats matching
> files like cache. Add canonical's own four paths to canonical's `lockstep.yaml`, and check the template so new
> repositories get a sensible default.

## What Changes

- `lockstep.yaml` gains a top-level `addons:` key. `addons.worktree-cleanup.regenerable` is a list of path globs
  (relative to the repository root) naming ignored outputs that the repository's own tools rebuild. The shape
  matches `addons.worktree-cleanup` in the machine's AES settings file.
- `aes-worktree-cleanup` reads that list from `lockstep.yaml` on the repository's remote default branch (never from
  a lane's own branch or working tree, so a branch cannot mark its own outputs as deletable) and counts matching
  ignored files like caches in every check of ignored files (removal, archive, rescue, leftover clones).
- A missing, unreadable or mistyped declaration counts nothing extra: lanes are kept exactly as before, and the
  sweep of the other repositories goes on.
- `lockstep check` accepts the `addons:` key and reports a `regenerable` value that is not a list of text.
- This repository declares its four files. The Copier template declares the three files `lockstep check project`
  writes in every new repository (`docs/links.json`, `docs/status.md`, `generated/wiki/results.md`);
  `.trace-now.txt` is written only by this repository's own Makefile.

## Shortcuts / Left Out

- No machine-wide `regenerable` list in the AES settings file: the outputs belong to each repository, so the
  repository declares them. The existing machine-level `cache_folders` setting stays for folder names.
- Repositories without `lockstep.yaml` cannot declare anything yet; their lanes behave as before.
- Existing consumer repositories get the declaration when they next take the template or are next changed (the
  pin-propagation rule); this change edits only this repository and its template.
- Other keep reasons seen in the same log (`uv.lock`, `.hypothesis/`, `tsconfig.tsbuildinfo` in other repositories,
  and the "lanes kept per repository" count including locked runtime pins) are reported, not changed here.

The cache definition in "Remove finished lanes and report the rest" now points to the new requirement, which
carries the scenarios and tests:

Wording-only: worktree-cleanup/remove-finished-lanes-and-report-the-rest

## Impact

- `src/aes_addons/worktree_cleanup/removal.py`, `src/aes_addons/worktree_cleanup/settings.py`,
  `src/lockstep/side_file.py` (one accepted key and its type check), `lockstep.yaml`,
  `template/lockstep.yaml.jinja`, tests in `tests/aes_addons/test_worktree_cleanup.py`.
- Spec delta: `worktree-cleanup` (one added requirement).

## Prior art

Decision: adopt (the add-on's existing `cache_folders` setting and the `generated_files` globs of the leftover
check, matched with Python `fnmatch`). See `prior-art.json`.
