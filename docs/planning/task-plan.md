# Task Plan

## Verbatim request

"aes is suppsoed to maks reu that this ... doesnt happen. how can we improve aes? ... i want to fix aes canoncial first and then come back to this" (Add deterministic, configurable glossary-coverage enforcement to `lockstep check docs` so new `docs/architecture/*.c4` modules cannot be added without updating the repository glossary.)

## Deliverables

- Add configurable `docs.check_glossary_coverage` (default `true`), `docs.glossary_path` (auto-detecting `docs/reference/glossary.md` when present, fail-closed `missing_glossary` when explicitly set and missing), and `docs.glossary_exclude` to `DocsConfig` in `src/lockstep/plumbing/checks_config.py`.
- Implement `_check_glossary_coverage` in `src/lockstep/checks_domain/check_docs.py` parsing `metadata { python '<module>' }` from `docs/architecture/*.c4` and blocking uncovered modules with `undocumented_glossary_module`.
- Add OpenSpec requirement and scenario to `openspec/specs/check-docs/spec.md` and positive + negative-control `@pytest.mark.req(...)` tests in `tests/checks/test_check_docs.py`.
- Verify full `lockstep.plumbing.verify` under the `13,750`-line core cap and merge to `main`.

## Shortcuts / Left Out

- Repos without `docs/reference/glossary.md` (and without explicit `docs.glossary_path`) skip glossary coverage cleanly so repos using `docs/model/glossary.yaml` via `addons.semantic-spectrum` or repos without a glossary are not falsely broken.
- Updating `claim-extraction`'s own `docs/reference/glossary.md` and AES pin is a follow-up in `claim-extraction` after this lands.

## Failure modes & controls

- Core line ceiling (`13,750`) exceeded: controlled by keeping the addition compact under `13,750` and verifying via `lockstep check maintainability`.
- False positives on repos without a Markdown glossary or intentional helper modules: controlled by auto-detect no-op when `docs/reference/glossary.md` is absent and committed `docs.glossary_exclude` / `docs.check_glossary_coverage: false` settings in `lockstep.yaml`.

## Decision

- Source: Brian, 2026-12-30: "i want to fix aes canoncial first and then come back to this".
