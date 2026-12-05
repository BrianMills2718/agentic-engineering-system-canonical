## REMOVED Requirements

### Requirement: Closure needs all five gates, judged by the verifier

**Reason**: Retired concern repair verifier (`scripts/concern_repair_*.py`) had zero live callers and was removed in Trim Slice 1 under Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05: "ui approve rpoceed").
**Migration**: None needed; `git log` retains history prior to removal.

### Requirement: A recurrence proof that cannot fail does not count

**Reason**: Retired concern repair verifier (`scripts/concern_repair_*.py`) had zero live callers and was removed in Trim Slice 1 under Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05: "ui approve rpoceed").
**Migration**: None needed; `git log` retains history prior to removal.

### Requirement: The collector reads the frozen copy and never writes to a register

**Reason**: Retired `collect_feedback.py` and its disabled timer (`feedback-collector.timer`) were removed in Trim Slice 1 under Policy `anti-sprawl-repo-budgets` (Brian, 2026-12-05: "ui approve rpoceed").
**Migration**: Active manual feedback recording continues through `scripts/learning_loop/feedback_log.py`.

## MODIFIED Requirements

### Requirement: The loop runs without Project Meta

The retained feedback loop scripts that file concerns or send notices (`label_items.py`, `alert.py`, `notify.py`) SHALL call only the concern adapter `scripts/concern_issue.py` and the push sender `scripts/learning_loop/notify.py` from this repository. They SHALL NOT call any script under a Project Meta checkout.

Source: inferred by agent (retirement plan slice 2, docs/planning/project-meta-retirement-plan.md; commit 0fb6cfe12, 2026-11-16; updated 2026-12-05 after removing retired timer scripts under Policy `anti-sprawl-repo-budgets`).

#### Scenario: no-project-meta-path

- **WHEN** the retained loop scripts are read
- **THEN** none of them builds a path to `project-meta/scripts`
