## Why

BrianMills2718/personal-file-infra#383 (2026-11-28): a `likec4 export json` process was still using a full CPU core
more than four hours after the test run that started it had been stopped. The run was stopped while the export was
starting. The export then wrote its model, found nobody reading its output pipe, and never exited. Reproduced: with a
reader on its output the export of this repository takes 5 s; with the reader gone it writes the model and runs until
killed. Lockstep ran it through pipes and with no time limit.

## What Changes

- Lockstep sends LikeC4's output to a temporary file, not a pipe, so a run whose caller has gone finishes and exits.
- Each LikeC4 run has a time limit of 600 s. GNU `timeout`, where installed, holds the limit and stops the whole
  process group even after Lockstep itself has been killed; elsewhere Lockstep holds it while it is alive.
- A run past the limit is a tool failure, never an invalid diagram.

Plan size: small
