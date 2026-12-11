## REMOVED Requirements

### Requirement: Refuse a new repository with no planning package

Removed with the Company Planning add-on (`aes_addons.company_planning`), which is archived.

### Requirement: A plan repair is never refused

Removed with the Company Planning add-on, which is archived.

### Requirement: Refuse a planning package the validator rejects

Removed with the Company Planning add-on, which is archived.

### Requirement: Hold a new repository to a deployed plan

Removed with the Company Planning add-on, which is archived.

### Requirement: Refuse goals that do not name their sources

Removed with the Company Planning add-on, which is archived.

### Requirement: An upkeep-only change is never refused

Removed with the Company Planning add-on, which is archived.

### Requirement: A record-only change is never refused

Removed with the Company Planning add-on, which is archived.

### Requirement: Validate the planning package only when the merge changes plan content

Removed with the Company Planning add-on, which is archived.

### Requirement: Answer the plan-content question for the push hook

Removed: `scripts/plan_content.py` is deleted; its only caller was the add-on.

### Requirement: Check every one-page plan a merge adds or changes

Removed: `ship` no longer refuses merges for one-page plans. The text reader stays in `src/lockstep/ship_planning.py` for code2-workspace callers.

### Requirement: settings-come-from-config

Removed: the plan-list settings reader belonged to the Company Planning add-on.

### Requirement: Add-on gates switch off from the copier answers

Removed: `ship_planning_gate` and `ship_one_page_plans` are no longer copier questions and no gate reads them.

### Requirement: Planning gates are set in lockstep.yaml

Removed for `planning.gate` and `planning.one_page_plans`: no gate runs. `planning.intent_check` keeps its own requirement.

### Requirement: Every planning-gate run is recorded

Removed: no planning gate runs, so none is recorded. The prior-art and intent-check records are unchanged.

### Requirement: Company Planning checks are a switchable add-on

Removed: the add-on is archived.
