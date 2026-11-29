# lockstep record keeps each file version a command's run saves

Plan size: small

## Why

`lockstep replay --store` shows each saved file version, but no recorder is in this repository (issue #1129).
The one used so far is a script outside git, started and stopped by hand. Without a store, a replay shows
only the text each write call sent, so files written by shell commands are not shown.

## What changes

- `lockstep record --store DIR [--watch PATH] [--every S] -- COMMAND...` runs the command, saves each file
  version under the watched folder while it runs, once more after it exits, and then stops.
- The store format is unchanged, so earlier stores still replay.

Source: Brian, 2026-11-28, "i aprpove", to the audit report's recommendation "Move the recorder into git
first" (replies offered: "recorder first, then accept"). Wrapping the command instead of a second process
started by hand, and not following symbolic links, are inferred by agent.

## Limits

The folder is read at intervals: a version that is replaced within one interval is not saved, and what a
background process writes after the command exits is not saved. The store holds copies of every watched
file, including any secrets in them, so it stays on this machine. Each recording needs a new store.
