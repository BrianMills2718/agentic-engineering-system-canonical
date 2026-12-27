"""Client-specific PreToolUse payload normalization and verdict formatting (Claude, Codex, OpenHands, Antigravity).

Requirement text (generated):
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
    base: dict = {"cwd": cwd, "tool_use_id": tool_call.get("id") or payload.get("tool_use_id")}
    if sid := (payload.get("session_id") or payload.get("sessionId") or payload.get("conversationId") or payload.get("conversation_id")):
        base["session_id"] = str(sid)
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
