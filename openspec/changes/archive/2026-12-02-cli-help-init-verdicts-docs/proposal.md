# CLI help, init defaults, skipped gate verdicts, and docs refresh

Plan size: small

## Why

An audit on 2026-12-02 found four small operator-facing defects in Lockstep and `ship`:

1. `lockstep --help` exits 2 with the legacy `usage: pcw check ...` line instead of listing its subcommands.
2. `lockstep init` still writes `planning: {gate: block, one_page_plans: block}`, contradicting `template/lockstep.yaml.jinja` (`warn`) and blocking external adopters who lack private `company-planning` access.
3. `ship` records `"outcome": "pass"` in `planning-verdicts/*.jsonl` even when zero one-page plans were touched or the planning validator was skipped because no plan content changed, hiding skipped runs as passes in `lockstep status --parts`.
4. `wiki/open-questions.md` drifted 13 open questions behind `docs/planning/open-questions.json`, and `README.md` / `AGENTS.md` understated what `make check` runs.

## What changes

- `lockstep-package/lockstep-installs-from-aes-canonical`: `lockstep --help` prints the available subcommands and exits 0.
- `lockstep-init/init-installs-lockstep-in-a-repository-without-overwriting`: `lockstep init` writes `planning: {gate: warn, one_page_plans: warn}` to match the template.
- `ship/every-planning-gate-run-is-recorded`: `ship` records `"outcome": "skipped"` with the reason when zero one-page plans are touched or plan content is unchanged instead of recording `"pass"`.
- `wiki/open-questions.md` is projected from `docs/planning/open-questions.json` via `lockstep.yaml` `projections:`, and `README.md` / `AGENTS.md` match `Makefile`.

Source: Brian, 2026-12-02, "ok i approve all your reocmmendations" after the 2026-12-02 audit.
