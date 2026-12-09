## REMOVED Requirements

### Requirement: Sync rules renders and checks client instruction files from user config

**Reason**: rulesync writes the agent rules for all three clients (agent-skills `scripts/rulesync_sync.sh`), so this command has no caller.

**Migration**: run `scripts/rulesync_sync.sh apply` in agent-skills; `scripts/rules_render.py` joins the core rules and the profile, expands includes and caps the size.
