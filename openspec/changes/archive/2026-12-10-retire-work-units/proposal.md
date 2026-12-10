# Retire the work-unit DAG check (`lockstep plan units`)

## Why

`lockstep plan units` and the work-unit problems inside `lockstep plan check` read `docs/planning/work-units.json`.
No repository under `~/code2` has that file (checked 2026-12-10: no `work-units.json` outside this repository's own
test fixtures), and no other repository, skill or script runs `lockstep plan units`. The check has run on nothing
since it was built. It is on the retire list of the Lean AES v2 post-mortem (aes-config
`docs/lineage/postmortem-lean-aes-v2.md`).

## Verbatim request

Brian, 2026-12-10, approving the keep-or-retire sweep of that list: "i want all fo thee done".

## What changes

- REMOVED requirement: Work units form a checked DAG (`src/lockstep/work_units.py` and its tests go).
- MODIFIED requirement: `lockstep plan check` runs only Company Planning's validator; it no longer reads a work-units
  file, and its `--json` object drops `work_units`. `lockstep plan units` exits 2 with a retirement message naming the
  commit that still holds the code.

## Prior art

Decision: modify (the existing `lockstep plan check` keeps its validator path; only the work-unit part is removed).

- The original requirement (Brian, 2026-11-14: "we should always have a dag as part of the plans so we can optimally
  parallelize and stay on track"). Plans today are OpenSpec `tasks.md` lists and GitHub issues; neither uses the file.

## Shortcuts / Left out

- The Company Planning validator path stays: `depended-on` still runs the planning gate at `warn`.
- Restore: `git show 786ab0cd6:src/lockstep/work_units.py`.
