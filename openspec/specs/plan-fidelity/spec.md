# plan-fidelity Specification

## Purpose

Provides the opt-in stdlib HTTP diff-vs-ask fidelity verifier (`addons.plan-fidelity` in `lockstep.yaml`) paired with offline `plan-contract` validation to catch dropped asks, placeholder stubs, weakened guards, and unrequested scope creep before push.

## Requirements

### Requirement: Diff-vs-plan fidelity verifier checks authored diffs via stdlib HTTP and respects mode

`lockstep plan-fidelity check` and `pre-push` integration SHALL compute the diff from the merge-base excluding configured `exclude_globs` and active plan files, short-circuiting with exit `0` and zero network calls when no authored files changed. When invoked with an active plan or `--ask`/`--ask-file`, it SHALL read the API key solely from the environment variable named by `api_key_env`, call the configured OpenAI-compatible HTTP endpoint via Python's standard library, validate the strict JSON verdict (`PASS` or `FLAG` with `dropped_asks`, `unrequested_changes`, and non-empty `reason`), and log a `check_run` telemetry record. In `block` mode, a `FLAG` verdict SHALL exit `1` and missing API keys, transport errors, or malformed/inconsistent JSON SHALL fail closed with exit `2`; in `warn` mode, findings or transport errors SHALL print a warning and exit `0`.

Source: Brian, 2026-12-27: "ok lets do tier 1" (decomposed offline contract/thresholding into `plan-contract` while keeping HTTP verifier cohesive in `plan-fidelity`); earlier Brian, 2026-12-24 & 2026-12-25.

#### Scenario: Block mode refuses FLAG diffs and transport errors while warn mode warns and excluded-only diffs short-circuit

- **GIVEN** a git repository with an active branch task plan and a mocked OpenAI-compatible endpoint
- **WHEN** `check` and `pre_push_check` run against a `PASS` response, a `FLAG` response in `block` and `warn` modes, a missing API key / malformed JSON response in `block` mode, and a commit touching only excluded generated files
- **THEN** `PASS` exits `0`, `FLAG` exits `1` in `block` mode and `0` with a warning in `warn` mode, missing key and malformed JSON exit `2` in `block` mode, and the excluded-only commit exits `0` with zero HTTP calls
