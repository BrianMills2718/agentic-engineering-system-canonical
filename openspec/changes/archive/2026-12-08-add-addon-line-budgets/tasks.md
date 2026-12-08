## 1. Budgets

- [x] 1.1 `maintainability.addons` parsed and validated in `checks/config.py` (exit 2 on bad values)
- [x] 1.2 `ship_sprawl.budget_findings` splits core and add-on counts; both budgets read from one `lockstep.yaml`
- [x] 1.3 `lockstep check maintainability` uses the same findings; AES `lockstep.yaml` sets `addons`
- [x] 1.4 test-first base run ignores the current tree's editable path
- [x] 1.5 Tests, layout export rows, generated files; archive the change
