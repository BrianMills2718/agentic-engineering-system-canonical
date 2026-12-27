"""Offline upfront task-plan contract: strict config, scaffolding, failure-modes validation, and changed-line thresholding.

Status: Active (opt-in under `addons.plan-fidelity`); loads config via centralized `config_io`, scaffolds `docs/planning/task-plan.md` with optional `## Failure modes & controls`, validates plans offline, and enforces `require_plan_lines` across authored diffs.

Implements: plan-contract/plan-contract-settings-are-validated-strictly-from-lockstep-yaml
Implements: plan-contract/lightweight-upfront-task-plan-scaffolds-failure-modes-and-validates-active-branch-plans-offline
Implements: plan-contract/offline-line-threshold-requires-an-active-branch-plan-on-substantive-diffs
"""

from __future__ import annotations

from dataclasses import dataclass
import fnmatch
from pathlib import Path
import re
import sys
from typing import Any

from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import default_merge_base, git_read

ADDON_KEY = "plan-fidelity"
_ALLOWED_KEYS = frozenset({
    "mode", "require_plan", "require_plan_lines", "require_failure_modes",
    "plan_file", "model", "api_base", "api_key_env",
    "timeout_seconds", "max_diff_chars", "exclude_globs",
})
_MODES = frozenset({"off", "warn", "block"})
_PLACEHOLDER_DELIVERABLES = "<list 1-6 concrete, verifiable outcomes>"
_PLACEHOLDER_SHORTCUTS = "<list anything deferred or out of scope, or write None>"
_PLACEHOLDER_FAILURE_MODES = "<optional: list concrete failure modes and controls, or write None>"
_PLACEHOLDER_WHOLE = frozenset({"tbd", "todo", "tba", "...", "n/a", "<tbd>", "<todo>"})
_HEADING_RE = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class FidelityError(ValueError):
    """Configuration or transport/response error that fails closed with exit code 2."""


@dataclass(frozen=True)
class PlanFidelityConfig:
    """Validated `addons.plan-fidelity` settings from `lockstep.yaml`."""

    mode: str = "off"
    require_plan: bool = False
    require_plan_lines: int = 0
    require_failure_modes: bool = False
    plan_file: str = "docs/planning/task-plan.md"
    model: str = "meta/muse-ember-1.1"
    api_base: str = "https://openrouter.ai/api/v1/chat/completions"
    api_key_env: str = "OPENROUTER_API_KEY"
    timeout_seconds: int = 60
    max_diff_chars: int = 75000
    exclude_globs: tuple[str, ...] = ("docs/INDEX.md", "docs/generated/*", "uv.lock")


def _int_setting(raw: object, key: str, *, minimum: int = 1) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < minimum:
        kind = "a positive integer" if minimum == 1 else "a non-negative integer"
        raise FidelityError(f"addons.{ADDON_KEY}.{key} must be {kind}, got {raw!r}")
    return raw


def _bool_setting(raw: object, key: str) -> bool:
    if not isinstance(raw, bool):
        raise FidelityError(f"addons.{ADDON_KEY}.{key} must be true or false, got {raw!r}")
    return raw


def _validate_rel_path(raw: object, key: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise FidelityError(f"addons.{ADDON_KEY}.{key} must be a non-empty relative path")
    norm = raw.strip().replace("\\", "/")
    if norm.startswith("/") or Path(norm).is_absolute() or ".." in Path(norm).parts:
        raise FidelityError(f"addons.{ADDON_KEY}.{key} must stay inside the repository: {raw!r}")
    return norm


def _parse_section(section: dict[str, Any]) -> PlanFidelityConfig:
    unknown = sorted(set(section) - _ALLOWED_KEYS)
    if unknown:
        raise FidelityError(f"addons.{ADDON_KEY} has unknown key(s): {', '.join(unknown)}")
    raw_mode = section.get("mode", "off")
    mode = "off" if raw_mode is False else (raw_mode.strip().lower() if isinstance(raw_mode, str) else "")
    if mode not in _MODES:
        raise FidelityError(f"addons.{ADDON_KEY}.mode must be off, warn, or block; got {raw_mode!r}")
    defaults = PlanFidelityConfig()
    api_base = str(section.get("api_base", defaults.api_base)).strip()
    if not api_base.startswith(("https://", "http://")):
        raise FidelityError(f"addons.{ADDON_KEY}.api_base must start with http:// or https://")
    api_key_env = str(section.get("api_key_env", defaults.api_key_env)).strip()
    if not _ENV_NAME_RE.fullmatch(api_key_env):
        raise FidelityError(f"addons.{ADDON_KEY}.api_key_env must be an environment variable name, got {api_key_env!r}")
    globs_raw = section.get("exclude_globs", list(defaults.exclude_globs))
    if not isinstance(globs_raw, list) or not all(isinstance(g, str) and g.strip() for g in globs_raw):
        raise FidelityError(f"addons.{ADDON_KEY}.exclude_globs must be a list of non-empty glob patterns")
    model = str(section.get("model", defaults.model)).strip()
    if not model:
        raise FidelityError(f"addons.{ADDON_KEY}.model must be non-empty")
    return PlanFidelityConfig(
        mode=mode,
        require_plan=_bool_setting(section.get("require_plan", False), "require_plan"),
        require_plan_lines=_int_setting(section.get("require_plan_lines", 0), "require_plan_lines", minimum=0),
        require_failure_modes=_bool_setting(section.get("require_failure_modes", False), "require_failure_modes"),
        plan_file=_validate_rel_path(section.get("plan_file", defaults.plan_file), "plan_file"),
        model=model,
        api_base=api_base,
        api_key_env=api_key_env,
        timeout_seconds=_int_setting(section.get("timeout_seconds", defaults.timeout_seconds), "timeout_seconds"),
        max_diff_chars=_int_setting(section.get("max_diff_chars", defaults.max_diff_chars), "max_diff_chars"),
        exclude_globs=tuple(g.strip() for g in globs_raw),
    )


def load_config(root: Path) -> PlanFidelityConfig:
    """Load and strictly validate `addons.plan-fidelity` from `lockstep.yaml` via centralized `config_io`."""
    try:
        data = load_lockstep_yaml(root, error_cls=FidelityError)
    except OSError as exc:
        raise FidelityError(f"lockstep.yaml cannot be read: {exc}") from exc
    if data is None:
        return PlanFidelityConfig()
    addons = data.get("addons")
    if addons is None:
        return PlanFidelityConfig()
    if not isinstance(addons, dict):
        raise FidelityError("lockstep.yaml: addons must be a mapping")
    if "plan_fidelity" in addons:
        raise FidelityError("lockstep.yaml: use hyphenated `addons.plan-fidelity`, not `addons.plan_fidelity`")
    section = addons.get(ADDON_KEY)
    if section is None:
        return PlanFidelityConfig()
    if not isinstance(section, dict):
        raise FidelityError(f"lockstep.yaml: addons.{ADDON_KEY} must be a mapping")
    return _parse_section(section)


def _extract_sections(text: str) -> dict[str, str]:
    """Extract normalized level-2 Markdown sections strictly outside fenced code blocks."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        if m := _FENCE_RE.match(line):
            marker = m.group(1)
            if not fence_char:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and line.strip() == marker:
                fence_char, fence_len = "", 0
            continue
        if fence_char:
            continue
        if h := _HEADING_RE.match(line):
            norm = re.sub(r"\s*/\s*", " / ", " ".join(h.group(1).strip().lower().split()))
            current = norm
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _has_meaningful_body(body: str) -> bool:
    cleaned = body.strip()
    if not cleaned:
        return False
    if any(p in cleaned for p in (_PLACEHOLDER_DELIVERABLES, _PLACEHOLDER_SHORTCUTS, _PLACEHOLDER_FAILURE_MODES)):
        return False
    stripped = re.sub(r"^[-*]\s*", "", cleaned).strip().lower()
    return bool(stripped) and stripped not in _PLACEHOLDER_WHOLE


def validate_plan_text(rel: str, text: str, *, require_failure_modes: bool = False) -> list[str]:
    """Validate required sections of a task plan or OpenSpec proposal outside fenced code blocks."""
    secs = _extract_sections(text)
    errors: list[str] = []
    ask = secs.get("verbatim request") or secs.get("verbatim ask") or ""
    if not _has_meaningful_body(ask):
        errors.append(f"{rel}: missing or unfilled `## Verbatim request` (or `## Verbatim ask`) section")
    scope = secs.get("deliverables") or secs.get("what changes") or ""
    if not _has_meaningful_body(scope):
        errors.append(f"{rel}: missing or unfilled `## Deliverables` (or `## What Changes`) section")
    cuts = secs.get("shortcuts / left out") or ""
    if not _has_meaningful_body(cuts):
        errors.append(f"{rel}: missing or unfilled `## Shortcuts / Left Out` section")
    if require_failure_modes:
        fm = secs.get("failure modes & controls") or secs.get("failure modes and controls") or ""
        if not _has_meaningful_body(fm):
            errors.append(f"{rel}: missing or unfilled `## Failure modes & controls` section")
    return errors


def resolve_merge_base(root: Path, base: str | None) -> str | None:
    """Resolve the merge-base commit for `base`, failing closed with FidelityError on invalid explicit refs."""
    if base:
        if base == "HEAD":
            return "HEAD"
        mb = git_read(root, "merge-base", base, "HEAD")
        if mb and mb.strip():
            return mb.strip()
        rev = git_read(root, "rev-parse", "-q", "--verify", f"{base}^{{commit}}")
        if rev and rev.strip():
            return rev.strip()
        raise FidelityError(f"base ref {base!r} is not a commit")
    return default_merge_base(root, "HEAD") or ("HEAD" if git_read(root, "rev-parse", "-q", "--verify", "HEAD") else None)


def branch_changed_files(root: Path, merge_base: str | None) -> list[str]:
    """Return sorted repository-relative paths changed since `merge_base` plus non-ignored untracked files."""
    if not merge_base:
        return []
    tracked = (git_read(root, "diff", "--name-only", merge_base) or "").splitlines()
    untracked = (git_read(root, "ls-files", "--others", "--exclude-standard") or "").splitlines()
    return sorted({p.strip().replace("\\", "/") for p in (*tracked, *untracked) if p.strip()})


def find_active_plans(root: Path, changed: list[str], cfg: PlanFidelityConfig) -> list[str]:
    """Return active changed OpenSpec proposal(s), else the branch-modified task plan file."""
    proposals = [
        p for p in changed
        if p.startswith("openspec/changes/") and not p.startswith("openspec/changes/archive/")
        and p.endswith("/proposal.md") and (root / p).is_file()
    ]
    if proposals:
        return proposals
    if cfg.plan_file in changed and (root / cfg.plan_file).is_file():
        return [cfg.plan_file]
    return []


def is_excluded(rel: str, patterns: tuple[str, ...]) -> bool:
    """True when `rel` matches any configured exclusion glob."""
    return any(fnmatch.fnmatch(rel, pat) for pat in patterns)


def authored_added_lines(root: Path, merge_base: str | None, authored: list[str]) -> int:
    """Count added lines across `authored` tracked diffs (`--numstat`) plus non-binary untracked files."""
    if not authored or not merge_base:
        return 0
    total = 0
    numstat = git_read(root, "diff", "--numstat", merge_base, "--", *authored) or ""
    for line in numstat.splitlines():
        parts = line.split("\t", 2)
        if len(parts) >= 2 and parts[0].isdigit():
            total += int(parts[0])
    untracked = set((git_read(root, "ls-files", "--others", "--exclude-standard") or "").splitlines())
    for rel in authored:
        if rel in untracked and (target := root / rel).is_file():
            raw = target.read_bytes()
            if b"\x00" not in raw[:8192]:
                total += len(raw.decode("utf-8", errors="replace").splitlines())
    return total


def cmd_init(root: Path, cfg: PlanFidelityConfig, ask: str, force: bool, base: str | None = None) -> int:
    """Scaffold `cfg.plan_file` (refusing to clobber a branch-modified plan without `--force`)."""
    target = root / cfg.plan_file
    if target.exists() and not force:
        changed = branch_changed_files(root, resolve_merge_base(root, base))
        if cfg.plan_file in changed:
            print(f"error: {cfg.plan_file} already modified on this branch (pass --force to overwrite)", file=sys.stderr)
            return 1
    if not ask.strip():
        print("error: --ask must be non-empty", file=sys.stderr)
        return 2
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"# Task Plan\n\n## Verbatim request\n\n{ask.strip()}\n\n"
        f"## Deliverables\n\n- {_PLACEHOLDER_DELIVERABLES}\n\n"
        f"## Shortcuts / Left Out\n\n- {_PLACEHOLDER_SHORTCUTS}\n\n"
        f"## Failure modes & controls\n\n- {_PLACEHOLDER_FAILURE_MODES}\n",
        encoding="utf-8",
    )
    print(f"wrote {cfg.plan_file}; fill `## Deliverables` and `## Shortcuts / Left Out` before pushing")
    return 0


def cmd_check_plan(root: Path, cfg: PlanFidelityConfig, base: str | None) -> int:
    """Validate the active branch plan offline (zero LLM calls)."""
    changed = branch_changed_files(root, resolve_merge_base(root, base))
    active = find_active_plans(root, changed, cfg)
    if not active:
        print(
            f"missing-plan  no active branch task plan ({cfg.plan_file} or changed openspec/changes/*/proposal.md); "
            f"run `lockstep plan-fidelity init --ask \"...\"`",
        )
        print("RESULT plan-fidelity check-plan findings=1 exit=1")
        return 1
    errors = [
        e for rel in active
        for e in validate_plan_text(rel, (root / rel).read_text(encoding="utf-8"), require_failure_modes=cfg.require_failure_modes)
    ]
    for err in errors:
        print(f"invalid-plan  {err}")
    print(f"RESULT plan-fidelity check-plan plan={','.join(active)} findings={len(errors)} exit={int(bool(errors))}")
    return int(bool(errors))
