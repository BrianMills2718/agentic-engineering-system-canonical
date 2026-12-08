## Why

`ship` checks the prior-art record (the search for existing tools before building) only at merge time. In the 30
days to 2026-12-08 it refused 126 merges for a missing record, and every one was paperwork: the record was written 18
to 60 seconds after the refusal, after the code was already built. A search done after the build cannot change what
was built. Brian approved moving the rule to proposal time on 2026-12-08 ("2 i aprpve").

## What Changes

- The edit hook refuses a write to a code file while an unarchived OpenSpec change in the repository needs a
  prior-art record and has no decided one. Writes inside `openspec/`, `docs/`, `generated/`, and Markdown, text,
  JSON, YAML and TOML files stay allowed, so the proposal and its record can be written first. The mode follows
  `checks.prior-art` (block refuses, warn lets the write through with a warning, off skips).
- `ship` keeps its existing check that the record exists and is valid, and adds one more: the commit that first holds
  the record must be the same as, or earlier than, the first commit in the merge that touches a code file. A record
  already on the default branch counts as earlier than everything.
- The record format (`prior-art.json` or an inline `## Prior art` section in `proposal.md`) does not change.

## Verbatim request

Brian, 2026-12-08: "2 i aprpve", answering the coordinator's item: "move the prior-art rule from merge time to
proposal time ... the record should be required when the OpenSpec proposal is written, before any code ... Ship
should then only confirm the record exists and was committed before the first code commit of that change. Keep the
record format."

## Shortcuts / Left Out

- The edit hook blocks code writes for the whole repository while any unarchived change lacks its record, not only
  writes that belong to that change: nothing ties a code file to a change before the change is written. One worktree
  per change keeps this narrow.
- The hook guards Edit/Write tool calls and shell writes it can parse; a write it cannot see (for example a script
  that writes files) is caught only at merge time by ship's ordering check.
- "Code file" means any file outside `openspec/`, `docs/`, `generated/`, `wiki/`, `.project-brain/` whose suffix is
  not `.md`, `.txt`, `.rst`, `.json`, `.yaml`, `.yml` or `.toml`. Tests count as code, so the record also comes
  before test-first tests.
- Ship's ordering check reads the record's presence at each commit (the file exists, or `proposal.md` has a
  `## Prior art` section naming a decision); it does not re-run the schema at each commit. The full schema check
  still runs on the final tree.
- Ship compares each record with the first code commit of the whole merge, not of its own change: nothing ties a
  commit to a change. A branch carrying two changes needs both records before its first code commit.
- Branches already in flight whose record was written after their code will be refused by ship when
  `checks.prior-art` is `block`; they need the record committed first (rebase) or `checks.prior-art: warn`.

## Prior art

Decision: modify. Candidates: Lockstep's own `prior_art.py` (`changes_in`, `adds_requirement`, `created_date`,
`problems`) already decides which change needs a record and whether it is decided, so the hook and the ordering
check reuse it instead of writing the rules again. OpenSpec's own `openspec validate` has no hook for custom checks
and does not run at edit time, so it cannot stop code being written; the edit hook already runs before every
agent write. Git's own commit order (`git rev-list --reverse`) gives the timing without new storage.

## Impact

- `src/lockstep/prior_art_timing.py` (new), `src/lockstep/hook.py`, `src/lockstep/ship.py`, `lockstep.yaml`, tests.
- Consumers get it when their pinned lockstep moves past this commit.
