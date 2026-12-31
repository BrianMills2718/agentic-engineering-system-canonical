# Task Plan

## Verbatim request

> the one thing i might say is that how much first prinicples thingking abnd priospeicifcation vs experimentation is i think dpedent on the proecjt and we should decide wisely based on gaols and heuristics over rules in my opinion.

> i want you to actually update my repo(s) on github

## Deliverables

- Explain how project risk and uncertainty guide the depth of planning in AES.
- Align the early planning check with the existing offline push check. A small change with an active plan should surface missing sections early.
- Exercise both entry points on plan-only edits, incomplete plans and corrected plans.

## Shortcuts / Left Out

- Preserve existing thresholds, authorization, approvals and release policy.
- Workspace instructions and reusable workflows live in independent repositories.

## Failure modes & controls

- Counting the plan itself could trigger a requirement when only planning text changed. Exclude active plans from authored files in both checks.
- A required code versus agent section could disappear from early validation. Exercise that option explicitly.

## Code vs. Agent Boundaries

Agents choose how to investigate the decision. Code applies the configured requirements consistently.

Agent call: Reuse the offline check's scope and section validation in planning.
- confidence: high
- reversible: true
- reason: Both checks read the same branch and configuration. Reverting the shared helpers restores the previous behavior without migrating data.
