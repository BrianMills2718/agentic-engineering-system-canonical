## Why

A read-only review of which merge-time refusals catch real problems (2026-12-08, aes-config
`docs/plans/harness-todo.md`, "Gate review") found three kinds of refusal in `ship` and Lockstep that caught nothing
in 30 days and only cost a stop and a retry each: generated text out of date (about 94 check failures plus 42 "the
check changed the tree" refusals), a repository with no `make check` (104 false alarms), and the Lockstep plan-size
line (6 refusals, each fixed by adding one line). Brian approved fixing the high-confidence findings on 2026-12-08.

## What Changes

- `ship` regenerates generated text itself: in a repository whose Makefile runs `lockstep check project`, it runs the
  regenerate command before the gates and commits what changed; when the check passes but rewrote tracked files or
  wrote under `generated/`, it commits them and checks once more instead of refusing.
- `ship` picks a check when the repository has no Makefile `check:` target: `ship.check` from `lockstep.yaml` on the
  default branch, else a default built from what the repository holds (`git diff --check`, `npm test`, pytest).
- `lockstep check changed` reports a missing `Plan size:` line as a warning that no longer fails the check.
  `no-planning-package` and every other Lockstep content check stay as they are.

## Verbatim request

Brian, 2026-12-08: "i approve all hgih conidence or low singicnae recs", answering the gate review, whose verdicts
were: generated text out of date, "Make automatic: ship or the commit hook regenerates and commits these files instead
of refusing"; no `make check`, "Make automatic: when there is no Makefile, ship should say so before the run or use a
declared default, not fail"; Lockstep content checks, "Demote the plan-size check to a warning ... Keep trace, sources
and suppressions for now".

## Shortcuts / Left Out

- In a public repository the commit `ship` makes for regenerated text is a new commit, so the privacy read (a safety
  gate, Brian's call, out of scope) asks for a read of it like any other commit. Not changed here.
- The edit hook is unchanged: its "requirement text out of date" refusal was already removed (last fired 2026-11-29),
  and its refusal of hand edits to generated files is correct (the fix is to regenerate, which the `PostToolUse`
  refresh does).
- The detected default check is a floor, not a full check, and in a repository with no tests and no `package.json`
  test script it is only `git diff --check` (whitespace errors and conflict markers). That is what agents passed by
  hand in most of the 104 refused runs; a repository that needs more declares `ship.check`.
- After a passing check, `ship` commits only generated files (under `generated/`, `docs/status.md`,
  `docs/links.json`); a check that rewrites source, a lock file or a fixture is still refused. Before the check, the
  regenerate command (Lockstep itself) may rewrite tracked files such as docstring requirement text, and those are
  committed.
- Regeneration only runs where the repository's Makefile mentions `lockstep check project` (a plain text match).
- The UI-critic receipt and the hidden-test record are tied to the exact head, like the privacy read: when ship adds
  a commit for regenerated text, those gates ask for a fresh receipt or run (they fail safe, as a refusal).
- A declared `ship.check` replaces `make check` too, and a declared or detected check does not take the doc-only fast
  lane (that lane is only for `make check`).
- The pre-check regeneration commit is made before the gates; if a gate then refuses, the commit stays on the local
  branch, unpushed.
- After a passing check, generator output outside `generated/`, `docs/status.md` and `docs/links.json` is still
  refused, not committed.
- Consumers get this when their pinned Lockstep moves past this commit.

Plan size: small

Wording-only: ship/merge-only-the-commit-whose-check-passed

## Prior art

Decision: modify. Candidates: `regenerate()` in `src/lockstep/ship.py` already regenerates `docs/status.md` after a
rebase conflict with `SHIP_REGENERATE`; this change reuses that command and extends when it runs. `resolve_doc_fast_check`
in `ship_fast.py` already chooses a different check for doc-only branches; the new choice runs before it.
`config._on_default_branch` already reads `lockstep.yaml` from the default branch for the planning gates and the
prior-art mode. Outside: pre-commit.ci's autofix commits (it commits what hooks rewrote) is the same idea for hosted
CI, which this workspace does not use (Decision 0008); `lefthook` `stage_fixed: true` does this at commit time for
formatters, and the shared hooks already use it for Markdown.

## Impact

- `src/lockstep/ship_paperwork.py` (new), `src/lockstep/ship.py`, `src/lockstep/checks/changed.py`,
  `src/lockstep/checks/cli.py`, `lockstep.yaml`, tests.
