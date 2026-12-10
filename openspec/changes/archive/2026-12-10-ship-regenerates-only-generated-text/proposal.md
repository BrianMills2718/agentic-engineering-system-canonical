# ship commits only generated text when it regenerates

PR #1260 made `ship` run `lockstep check project` before the check and commit whatever it wrote. Brian's confirmed
scenarios for issue #1255 recommendation (a) ask for more safety than that:

- A generator that fails partway leaves its half-written files in the tree today. It must put the tree back.
- Today every file the command writes is committed. Only generated text may be committed: whole generated files
  (`generated/`, `docs/status.md`, `docs/links.json`) and the marked generated blocks inside other files. A write
  outside those is refused, with the files named, and the tree put back.
- The `SHIP_REGENERATE` environment variable can replace the command, including with one that does nothing. That
  works as an environment-variable skip, which Brian's rule forbids; turning regeneration off is the committed
  `ship.regenerate: off` setting.
- The log line names the commit it made.

This reverses one choice in the #1260 proposal ("Every file the regenerate command writes is committed").

Source: Brian, 2026-12-10, confirmed the 9 scenarios for #1255(a) ("those look fine to me"), after a ChatGPT
review; Brian, 2026-12-09, "everything should be
configurable" and turning a check off "is a committed settings change, never an environment-variable skip".

## Verbatim request

"those look fine to me" (Brian, 2026-12-10, confirming the 9 scenarios for #1255(a)); "use it" (Brian, 2026-12-10,
choosing #1255(a) as the first full run of the AES loop).

## Prior art

Decision: modify

Reuse `ship_regen.commit_regenerated` from #1260 and the existing `_strip_generated_blocks` from
`lockstep.checks.project` for the docstring blocks. The marked blocks are the four marker kinds
`lockstep check project` writes today: `Requirement text (generated):` docstring blocks, `<!-- lockstep status -->`
plan blocks (and the older `code2check` form), `<!-- lockstep facts: ID -->` projections, and the
`<!-- lockstep:specs:start -->` index in `AGENTS.md`.

Candidates evaluated:

- Keep the fixed list of whole files used after a rebase (`docs/status.md`, `docs/links.json`): rejected, it refuses
  the docstring and plan blocks, which are the common case (#1255).
- Ask the generator to report what it wrote: rejected, the check must not trust the tool whose output it checks.

## Shortcuts / Left Out

- Blank lines are ignored when comparing a file before and after with its generated blocks removed, because the
  generator adds or removes the blank line around a block. A hand edit that only changes blank lines is not caught.
- `SHIP_ACCEPT_RERUN` (another environment override) is out of scope.

Wording-only: ship/regenerate-a-status-page-conflict-and-rerun-hidden-tests-after-ship-s-own-rebase
(only its mention of `SHIP_REGENERATE` is removed; the scenario "An environment variable cannot replace the regenerate command" under ship/ship-regenerates-stale-generated-pages-before-the-check tests that behaviour)
