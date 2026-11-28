# ship refuses to publish commits no privacy check read

Plan size: small

## Why

On a public repository, pushing a branch publishes it. A written rule says to run the privacy check
first; of 29 merges between 2026-11-27 and 2026-11-28, 23 carried commits that no check had read
(issue #1122), and the audit of 2026-11-24 found the same.

## What changes

- Before it pushes, `ship` refuses a public repository (or one whose visibility it cannot read) when a
  commit that adds content has no recorded privacy read.
- `ship --record-privacy-check <sha> --by <who>` records the read; `--privacy-override "<reason>"` ships
  anyway and records why.

Source: Brian, 2026-11-28, "continue", to the audit report's recommendation "I'd make `ship` enforce the
privacy check (AES #1122)". Refusing rather than warning, and the override, are inferred by agent.

## Limits

The record is the caller's statement that a check ran; it cannot prove one did. A branch pushed by
hand before `ship` is already public. Commits that only delete are not checked, messages included.
