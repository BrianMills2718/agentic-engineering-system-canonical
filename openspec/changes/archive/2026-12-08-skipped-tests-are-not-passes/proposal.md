# A skipped test is not a pass

## Verbatim request

Brian, 2026-12-08, after the history backtest review: "go" (approving fix D: a test may no longer count as
passed when it skipped itself because a tool such as `node` was missing; "ignorance cannot render green").

## Why

A test that calls `pytest.skip("node not installed")` leaves the suite exit 0, so `ship` merges as if the behavior
was checked. Measured 2026-12-08: `graph_application_toolkit` reports green with 29 tests skipped (whole provider
slices that cannot import `onto_canon6`); `process_tracing` skips its Cloudflare worker test when `node` is
missing and a holdout test when a local data pool is absent; this repository skips a mutation test when `mutmut`
is not installed. pytest has only pass and fail exit codes, so a skip is invisible at the gate.

## What changes

- Lockstep's pytest plugin (`lockstep.checks.plugin`, loaded through `pytest11` wherever Lockstep is installed)
  reports a skipped test as failed, naming the skip reason, unless the test carries
  `@pytest.mark.skip_ok("<why skipping is right here>")` with a non-empty reason.
- A test file that skips at collection (a module-level `pytest.importorskip` or `pytest.skip(allow_module_level=True)`)
  is reported as a collection error with the same message.
- Expected failures (`xfail`) are unchanged.

## Prior art

- `pytest-error-for-skips` (PyPI) turns every skip into an error with `--error-for-skips`; last released 2016,
  no allow marker, and it must be passed on every run.
- The Pants repository's `conftest.py` adds a `--noskip` option with a `no_error_if_skipped` marker: the same
  shape as this change, but as a local conftest that cannot be shared.
- pytest itself has no setting that fails on skips (`-rs` only lists them).

Decision: modify (adopt the Pants pattern, an allow marker plus fail-on-skip, inside Lockstep's existing
`pytest11` plugin, so every Lockstep consumer gets it on its next pin bump with no flag to remember).

## Shortcuts / Left Out

- Repositories that do not install Lockstep (`process_tracing`, `graph_application_toolkit` today) are not
  covered until they join the code2 format.
- No per-repository off switch: an explicit `skip_ok` reason on each test is the only allow.
- A collection-time skip cannot carry a marker; the fix there is to move the import into the test.
