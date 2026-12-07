# Final cold-review hardening and spec alignment

Plan size: small
Wording-only: lockstep-checks/the-plan-is-openspec-plus-layout-rows, lockstep-guard/shell-commands-are-judged-by-the-paths-they-write, ship/add-on-gates-switch-off-from-the-copier-answers, ship/planning-gates-are-set-in-lockstep-yaml

## Verbatim request

"proceed with all high condience work and esting and reviewing i iteraively until all that remains is stuff i need to weigh tin on"

## Shortcuts / Left Out

- Keeps `ship` `LEFTHOOK_EXCLUDE` focused on Lockstep's own generated pre-push job names (`lockstep-fast`, `lockstep-full`, `lockstep`, `lockstep-project`), preserving `secrets-push` and all custom hooks.
- Does not touch the 4 remaining Brian-owned historical/rollout decisions (`Q2`, `Q44`, `Q56`, `Q58`) or workspace-owned carryover items.

## Prior art

- Builds directly on existing Lockstep modules (`hook.py`, `checks/project.py`, `ship_sprawl.py`, `checks/changed.py`, `intent_gate.py`, `checks/markers.py`, `layout_plan.py`, `init_repo.py`, `ship_fast.py`) and PRs `#1222`–`#1228`. No new dependencies or parallel subsystems added.
