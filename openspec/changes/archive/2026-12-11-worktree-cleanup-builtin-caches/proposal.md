## Why

The worktree cleaner keeps a finished lane whose ignored files that are not caches reach 1 MiB. On 2026-12-11 its log
kept finished lanes in other repositories for `.hypothesis/` (Hypothesis's example database),
`tsconfig.tsbuildinfo` (TypeScript's incremental build cache) and an ignored `uv.lock`. Each is rebuilt by the tool
that wrote it (Hypothesis on the next test run, `tsc --incremental`, `uv lock`), so none of them is work a removal
would lose. They are the same kind of file as the built-in caches (`.pytest_cache`, `.mypy_cache`, `.egg-info`) and
appear in many repositories, so they belong in the built-in list rather than in each repository's
`addons.worktree-cleanup.regenerable` declaration.

Source: the coordinating session's brief of 2026-12-11, following Brian's 2026-12-11 question about why automatic
cleanup is not working; the three names were listed as "reported, not changed" in the previous change
(worktree-cleanup-regenerable-files, PR #1275).

## Verbatim request

> Goal: the worktree-cleanup add-on (src/aes_addons/worktree_cleanup/) keeps finished lanes because ignored files
> `.hypothesis/` (Hypothesis example DB), `tsconfig.tsbuildinfo` / any `*.tsbuildinfo` (TypeScript incremental build
> cache) and an ignored `uv.lock` count as non-cache files. Make them count as built-in regenerable caches.

## What Changes

- `.hypothesis` and `uv.lock` join the built-in cache names, matched against every path component as the other
  names are.
- A path component ending in `.tsbuildinfo` counts as a cache, the same way a component ending in `.egg-info` does
  (so `tsconfig.tsbuildinfo`, `tsconfig.app.tsbuildinfo` and nested ones all count).
- The same name test now also applies to individual files inside an ignored folder that git reports as one entry,
  so a `uv.lock` or `*.tsbuildinfo` inside such a folder counts as a cache too.

`uv.lock` counts only when it is ignored: the check reads only `git status --porcelain --ignored` entries marked
`!!`, which git never gives a tracked file. A changed tracked `uv.lock` still keeps the lane through the
uncommitted-changes check.

## Shortcuts / Left Out

- No new setting: the machine-level `cache_folders` setting and the per-repository `regenerable` declaration stay as
  they are.
- `.import_linter_cache` is in the code's built-in list but not in the requirement text; left as it is.

## Impact

- `src/aes_addons/worktree_cleanup/removal.py`, tests in `tests/aes_addons/test_worktree_cleanup.py`.
- Spec delta: `worktree-cleanup` (requirement "Remove finished lanes and report the rest" gains three names and one
  scenario).

## Prior art

Decision: adopt (the add-on's existing built-in cache list and its `.egg-info` suffix match). See `prior-art.json`.
