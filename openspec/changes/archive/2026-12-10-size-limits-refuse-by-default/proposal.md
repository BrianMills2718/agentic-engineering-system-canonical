# Size limits refuse by default; add-on limits have their own setting

## Why

# 1261 made the total line limit report-only by default, for AES's core total (Brian's "Option B"). The same switch

also governed the add-on limits, and the default applied to every repository. So AES's 2,500-line add-on limit stopped
refusing, and six other repositories (claim-extraction, data-contracts, epistemic-warrant, grounded-research,
llm_client, onto-canon6) would have lost their refusing line limit at their next AES pin bump.

## Verbatim request

Brian, 2026-12-10, on whether this is configurable: "is this configurable/ i trus tyour jdugement ont he dfautl
settings".

## What changes

- `maintainability.total_mode` defaults to `block`; AES's own `lockstep.yaml` keeps `total_mode: report`.
- New `maintainability.addons.mode` (`block` default, or `report`) governs add-on limits, in both `ship` and
  `lockstep check maintainability`.

## Prior art

- #1261 (`total_mode`) and #1263 (per-mode size settings in `_size_settings`); this reuses `_size_settings`.

## Shortcuts / Left out

- No per-add-on mode; one `addons.mode` covers every add-on folder until a second need appears.
