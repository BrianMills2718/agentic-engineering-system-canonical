"""Client-specific PreToolUse payload normalization and verdict formatting (Claude, Codex, OpenHands, Antigravity).

Implements: lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start,
    lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off

Requirement text (generated):
    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start:
        `lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL
        translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`,
        `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into
        Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout
        contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`).
        Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec
        prose at edit time (requirement statements live in synced docstrings). `lockstep init` and
        the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook
        entry (running from the repository root via `cd ..` because Antigravity runs commands in
        `.agents/`) while preserving other named hooks, and the template SHALL include a flat
        `SessionStart` handler returning `injectSteps` via `lockstep session-start --client
        antigravity` (falling back to `generated/INDEX.md`, then `wiki/index.md`, then
        `generated/wiki/index.md`).
    lockstep-guard/each-edit-guard-feature-is-independently-configurable-as-block-warn-or-off:
        `guard:` in `lockstep.yaml` MUST support independent `block`, `warn`, or `off` settings for
        `derived_targets`, `unplanned_files`, `document_homes`, and `symbols`, falling back to
        `guard.mode` (with `derived_targets` defaulting to `block` unless `guard.mode: off`, and
        invalid values failing closed as `block` and reported by `side_file_problems`). Retired
        guard keys (`context_handover`, `reads`) set to `off` SHALL be tolerated without error for
        backward compatibility, while setting a retired guard key to `warn`, `block`, or another
        active value SHALL be reported by `side_file_problems` naming its retirement. No environment
        variable (including the retired `PCW_MODE`) SHALL override `lockstep.yaml` `guard:`
        settings, and `fixed:` globs MUST remain blocking under an explicit `guard.<feature>: warn`
        (only `off` skips `fixed:`). `lockstep status --parts` MUST show configured `guard.*`
        settings.
"""

from __future__ import annotations

import os
from pathlib import Path

_ANTIGRAVITY_WRITE_TOOLS = {"write_file", "write_to_file"}
_ANTIGRAVITY_EDIT_TOOLS = {"edit_file", "replace_file_content", "multi_replace_file_content"}


def _antigravity_edit_call(name: str, path: str, args: dict) -> dict:
    """Map Antigravity edit/replace args into Lockstep's Edit/MultiEdit tool_input."""
    replace_all = name == "edit_file"
    old_k, new_k = ("Target", "TargetContent", "old_string"), ("Replacement", "ReplacementContent", "new_string")
    raw_list = args.get("Edits") if isinstance(args.get("Edits"), list) else args.get("ReplacementChunks")
    if isinstance(raw_list, list):
        edits = []
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            old = next((item[k] for k in old_k if isinstance(item.get(k), str)), None)
            new = next((item[k] for k in new_k if isinstance(item.get(k), str)), None)
            if old is not None and new is not None:
                edits.append({"old_string": old, "new_string": new, "replace_all": replace_all})
        if edits:
            return {"tool_name": "MultiEdit", "tool_input": {"file_path": path, "edits": edits}}
    old = next((args[k] for k in old_k if isinstance(args.get(k), str)), None)
    new = next((args[k] for k in new_k if isinstance(args.get(k), str)), None)
    tin: dict = {"file_path": path}
    if old is not None and new is not None:
        tin.update({"old_string": old, "new_string": new, "replace_all": replace_all})
    return {"tool_name": "Edit", "tool_input": tin}


def normalize_antigravity(payload: dict) -> dict:
    """Translate Antigravity camelCase hook payloads into Lockstep's tool_name/tool_input shape."""
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return payload
    name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        args = {}
    raw_cwd = payload.get("cwd")
    # Antigravity invokes hooks with cwd=.agents and hooks.json runs `cd ..`; prefer os.getcwd() over `.agents`.
    cwd = os.getcwd() if (not raw_cwd or Path(str(raw_cwd)).name == ".agents") else raw_cwd
    base = {"cwd": cwd, "tool_use_id": tool_call.get("id") or payload.get("tool_use_id")}
    if name == "run_command":
        return {**base, "tool_name": "Bash", "tool_input": {"command": args.get("CommandLine") or args.get("command") or ""}}
    if name in _ANTIGRAVITY_WRITE_TOOLS:
        path = args.get("Path") or args.get("TargetFile") or args.get("file_path") or args.get("path") or ""
        tin: dict = {"file_path": path}
        content = next((args[k] for k in ("Content", "CodeContent", "content", "file_text") if isinstance(args.get(k), str)), None)
        if content is not None:
            tin["content"] = content
        return {**base, "tool_name": "Write", "tool_input": tin}
    if name in _ANTIGRAVITY_EDIT_TOOLS:
        path = args.get("Path") or args.get("TargetFile") or args.get("file_path") or args.get("path") or ""
        return {**base, **_antigravity_edit_call(name, path, args)}
    return {**base, "tool_name": name, "tool_input": args}


def format_client_result(client: str, result: dict | None) -> dict | None:
    """Format an internal PreToolUse verdict for `client` (`claude`, `codex`, `openhands`, `antigravity`)."""
    if result is None:
        return {"decision": "allow"} if client in ("openhands", "antigravity") else None
    output = result["hookSpecificOutput"]
    if client == "antigravity":
        ans = {"decision": output.get("permissionDecision", "allow")}
        if msg := output.get("permissionDecisionReason") or output.get("additionalContext"):
            ans["reason"] = msg
        return ans
    if client == "openhands":
        ans = {"decision": output.get("permissionDecision", "allow")}
        for src, dst in (("permissionDecisionReason", "reason"), ("additionalContext", "additionalContext")):
            if output.get(src):
                ans[dst] = output[src]
        return ans
    # Codex rejects permissionDecision:allow without updatedInput and drops its context; Claude Code reads allow as
    # bypassing the user's permission prompt. Emit context-only on allow while keeping deny/reason intact.
    trimmed = dict(output)
    if trimmed.get("permissionDecision") == "allow":
        trimmed.pop("permissionDecision")
        trimmed.pop("permissionDecisionReason", None)
    return {**result, "hookSpecificOutput": trimmed}
