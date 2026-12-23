# Public Symbol Gate

## Purpose

Stops unapproved changes to public function signatures and blocks hand-edits inside auto-synced requirement comments.

## Requirements

### Requirement: Symbol gate honors **all** when present

When a planned Python source file declares a static `__all__`, `lockstep.symbol_gate` and `lockstep.unplanned_symbols` MUST treat `__all__` as the file's public surface so internal non-`_` helpers omitted from `__all__` are not flagged as undeclared public exports.

Source: Brian, 2026-12-04: "i approve all of these" (unifying public-symbol definition onto `__all__` across seams and symbol gate).

#### Scenario: Helper omitted from **all** is not refused by symbol gate

- **WHEN** a planned Python file defines `__all__ = ["public_fn"]` and adds a helper function `internal_helper()` not in `__all__`
- **THEN** `added_symbol_problems` and `symbol_problems` report no undeclared-export finding for `internal_helper`
