# Remove `lockstep sync-rules`

rulesync now writes the agent rules for Claude Code, Codex and Antigravity (agent-skills `scripts/rulesync_sync.sh`, with
`scripts/rules_render.py` joining core and profile rules and capping the size). `lockstep sync-rules` and its bundled
starter rules (`defaults/core.md`) have no remaining caller, so they are removed.

Source: Brian, 2026-12-09: "the decision to use ruelysnc, add what we want that it doesnt have then archvie the rest of my
hand done code", then "you are suppsoed to build those capabilties into rulesync i thoguth so that we could dlete them".
aes-config `docs/plans/aes-direction.md` section 5.1.
