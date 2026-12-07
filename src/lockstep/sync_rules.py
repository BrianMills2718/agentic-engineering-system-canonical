"""Render and drift-check cross-client agent instruction files from user-local config.

Implements: lockstep-checks/sync-rules-renders-and-checks-client-instruction-files-from-user-config

Requirement text (generated):
    lockstep-checks/sync-rules-renders-and-checks-client-instruction-files-from-user-config:
        `lockstep sync-rules` (dispatched lazily by `lockstep.cli:cli` without importing legacy
        `agentic_engineering_system`) SHALL read a user-local YAML config file (default
        `~/.config/aes/config.yaml`, overridable via `--config <path>`), falling back to a bundled
        generic public starter `src/lockstep/defaults/core.md` (`<70` lines, `<4 KB`, packaged via
        `pyproject.toml`) when `rules.core` (or the default config file itself) is omitted. When
        `rules.profile` is set, it SHALL expand standalone relative `@file` include lines inside the
        profile (rejecting missing, escaping, or cyclic includes). It SHALL render one deterministic
        UTF-8 Markdown document starting with `<!-- synced by lockstep sync-rules from <core> [+
        <profile>] -->\\n`, enforce `rules.max_bytes` (default `12000`) fail-closed with exit 1
        before any write when exceeded, support `--check` (exiting 0 only when every configured
        client file matches the rendered bytes and size is within `max_bytes`, else printing
        drift/diff and exiting 1 without writing), and in apply mode write each configured client
        target (`claude`, `codex`, `antigravity` by default) atomically via a same-directory temp
        file and `os.replace`, saving overwritten differing content to `<target>.prev`.
"""
from __future__ import annotations

import argparse
import difflib
import os
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

import yaml

DEFAULT_CONFIG, DEFAULT_MAX_BYTES = Path("~/.config/aes/config.yaml"), 12_000
DEFAULT_CORE, DEFAULT_CORE_LABEL = Path(__file__).resolve().parent / "defaults" / "core.md", "lockstep/defaults/core.md"
DEFAULT_CLIENTS: dict[str, str] = {"claude": "~/.claude/CLAUDE.md", "codex": "~/.codex/AGENTS.md", "antigravity": "~/.gemini/config/AGENTS.md"}


class SyncError(ValueError):
    """Fail-closed config, input, include, or byte-budget error."""

class SyncConfig(NamedTuple):
    """Resolved inputs, byte limit, and client targets."""
    core_path: Path
    core_label: str
    profile_path: Path | None
    max_bytes: int
    clients: dict[str, Path]

def _path(raw: object, base: Path, field: str) -> Path | None:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if not isinstance(raw, str):
        raise SyncError(f"config `{field}` must be a string path")
    p = Path(raw.strip()).expanduser()
    return p.resolve() if p.is_absolute() else (base / p).resolve()

def load_config(config_path: Path | None = None) -> SyncConfig:
    """Load config from `--config` or `~/.config/aes/config.yaml`, else bundled defaults."""
    path = (config_path or DEFAULT_CONFIG).expanduser()
    defaults = {k: Path(v).expanduser() for k, v in DEFAULT_CLIENTS.items()}
    if not path.is_file():
        if config_path is not None:
            raise SyncError(f"config file not found: {path}")
        return SyncConfig(DEFAULT_CORE, DEFAULT_CORE_LABEL, None, DEFAULT_MAX_BYTES, defaults)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SyncError(f"cannot read config {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(rules := data.get("rules") or {}, dict):
        raise SyncError(f"config {path} and `rules` must be YAML mappings")
    base, limit = path.parent.resolve(), rules.get("max_bytes", DEFAULT_MAX_BYTES)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise SyncError(f"config `rules.max_bytes` must be a positive integer, got {limit!r}")
    core, profile = _path(rules.get("core"), base, "rules.core"), _path(rules.get("profile"), base, "rules.profile")
    raw_c = data.get("clients")
    if raw_c is not None and (not isinstance(raw_c, dict) or not raw_c):
        raise SyncError("config `clients` must be a non-empty mapping")
    clients = defaults if raw_c is None else {k.strip(): _path(v, base, f"clients.{k}") for k, v in raw_c.items() if isinstance(k, str) and k.strip()}
    if raw_c is not None and (len(clients) != len(raw_c) or any(v is None for v in clients.values())):
        raise SyncError("each `clients` entry must map a non-empty name to a path")
    return SyncConfig(core or DEFAULT_CORE, str(core) if core else DEFAULT_CORE_LABEL, profile, limit, {k: v for k, v in clients.items() if v is not None})

def expand_includes(path: Path, seen: frozenset[Path] | None = None) -> str:
    """Inline standalone relative `@file` lines outside fenced code blocks."""
    resolved = path.resolve()
    active, text, out, fence = (seen or frozenset({resolved})), resolved.read_text(encoding="utf-8"), [], ""
    for line in text.splitlines():
        s = line.strip()
        if fence:
            out.append(line)
            fence = "" if s.startswith(fence[0] * len(fence)) and not s.lstrip(fence[0]).strip() else fence
        elif s.startswith(("```", "~~~")):
            fence = s[0] * (len(s) - len(s.lstrip(s[0])))
            out.append(line)
        elif s.startswith("@") and len(s) > 1 and not any(c.isspace() for c in s):
            rel, target = s[1:], (resolved.parent / s[1:]).resolve()
            if Path(rel).is_absolute() or rel.startswith("~") or not target.is_relative_to(resolved.parent):
                raise SyncError(f"include path must stay within profile directory: {s}")
            if target in active or not target.is_file():
                raise SyncError(f"cyclic include detected: {target}" if target in active else f"included file not found: {rel}")
            out.append(expand_includes(target, active | {target}).rstrip("\n"))
        else:
            out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")

def render_rules(cfg: SyncConfig) -> tuple[str, bytes]:
    """Render deterministic Markdown rules + provenance comment and enforce `max_bytes`."""
    parts = [cfg.core_path.read_text(encoding="utf-8").rstrip("\n")]
    if cfg.profile_path is not None:
        parts.append(expand_includes(cfg.profile_path).rstrip("\n"))
    rendered = f"<!-- synced by lockstep sync-rules from {cfg.core_label}{f' + {cfg.profile_path}' if cfg.profile_path else ''} -->\n" + "\n\n".join(parts) + "\n"
    data = rendered.encode("utf-8")
    if len(data) > cfg.max_bytes:
        raise SyncError(f"rendered rules are {len(data)} bytes, exceeding max_bytes ({cfg.max_bytes})")
    return rendered, data

def _atomic_write(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)
    except OSError:
        Path(tmp).unlink(missing_ok=True)
        raise

def sync_rules(cfg: SyncConfig, *, check: bool = False) -> tuple[int, list[str]]:
    """Render and either check drift or atomically sync all configured client targets."""
    rendered, data = render_rules(cfg)
    lines, drifted = [], 0
    for name, target in cfg.clients.items():
        if target.is_dir():
            raise SyncError(f"client target is a directory: {target}")
        old = target.read_bytes() if target.is_file() else None
        if check and old != data:
            drifted += 1
            lines.append(f"drift {name} ({target}): " + ("missing" if old is None else f"differs ({len(old)} vs {len(data)} bytes)"))
            if old is not None:
                lines.extend(difflib.unified_diff(old.decode("utf-8", errors="replace").splitlines(), rendered.splitlines(), fromfile=str(target), tofile="rendered", lineterm=""))
        elif not check and old == data and not target.is_symlink():
            lines.append(f"unchanged {name}: {target}")
        elif not check:
            bak = target.with_name(target.name + ".prev") if old is not None and old != data else None
            if bak is not None and old is not None:
                _atomic_write(bak, old)
            _atomic_write(target, data)
            lines.append(f"wrote {name}: {target}" + (f" (backup: {bak})" if bak else ""))
    tag = f"{len(data)}/{cfg.max_bytes} bytes"
    summary = f"sync-rules: {'drift detected (' + str(drifted) + '/' if drifted else 'ok ('}{len(cfg.clients)} targets, {tag})" if check else f"sync-rules: synced {len(cfg.clients)} targets ({tag})"
    return (1 if check and drifted else 0), [*lines, summary]

def sync_rules_cli(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `lockstep sync-rules [--config PATH] [--check]`."""
    p = argparse.ArgumentParser(prog="lockstep sync-rules", description="Render or check client instruction files.")
    p.add_argument("--config", type=Path, default=None, help="YAML config path (default: ~/.config/aes/config.yaml)")
    p.add_argument("--check", action="store_true", help="check targets for drift without writing")
    try:
        args = p.parse_args(argv)
        code, lines = sync_rules(load_config(args.config), check=args.check)
    except (SyncError, OSError) as exc:
        print(f"sync-rules: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return code
