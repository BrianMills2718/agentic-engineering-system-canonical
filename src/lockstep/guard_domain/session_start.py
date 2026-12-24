"""Configurable, shareable SessionStart orientation hook for Claude Code, Codex, and Antigravity CLI.

Status: Active; sends `docs/INDEX.md`, stale-branch alerts, and open criteria when an agent session starts.

Implements: session-start/sessionstart-hook-provides-configurable-orientation-and-stale-checkout-warning
Implements: session-start/sessionstart-includes-red-criteria-rows-and-fresh-copies-start-with-criteria-list-json

Requirement text (generated):
    session-start/sessionstart-hook-provides-configurable-orientation-and-stale-checkout-warning:
        `lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short,
        deterministic orientation block formatted for the chosen client
        (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for
        Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode:
        on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`,
        `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled,
        it SHALL include active `openspec/specs/` capability summaries, any configured
        `baseline_docs` paths, `docs/INDEX.md` when present (falling back to `generated/INDEX.md`,
        then `wiki/index.md`, then `docs/generated/wiki/index.md`, then `generated/wiki/index.md`),
        and a local-only `git rev-list --count HEAD..<upstream>` warning (with no network call)
        whenever `HEAD` is behind `origin/HEAD` or `origin/main`. When `session_start.mode` is `off`
        or no context applies, it SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0.
        `lockstep init` SHALL install `SessionStart` hooks for Claude Code, Codex, and Antigravity
        idempotently while preserving existing hooks.
    session-start/sessionstart-includes-red-criteria-rows-and-fresh-copies-start-with-criteria-list-json:
        When a repository contains `criteria-list.json` at its root, `lockstep session-start`
        (`build_context`) SHALL append a concise summary of declared criteria counts and up to 12
        red (`not built`, `unproven`, or `partly`, excluding `cut`) rows for `claude`, `codex`, and
        `antigravity`, failing open on malformed JSON without breaking orientation output. Fresh
        copier template copies SHALL include a portable `criteria-list.json` starter (`{"lists":
        []}`) containing no machine-bound or owner-specific strings and excluded from `copier
        update` so existing repositories keep their own list.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys

import yaml


@dataclass(frozen=True)
class SessionStartConfig:
    """Optional `session_start:` settings parsed from `lockstep.yaml`."""

    enabled: bool = True
    specs: bool = True
    wiki_index: bool = True
    stale_checkout: bool = True
    baseline_docs: tuple[str, ...] = ()


def load_config(root: Path) -> SessionStartConfig:
    """Read optional `session_start:` settings from `root/lockstep.yaml`; defaults keep orientation enabled."""
    path = root / "lockstep.yaml"
    if not path.is_file():
        return SessionStartConfig()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return SessionStartConfig()
    section = data.get("session_start")
    if section is None:
        return SessionStartConfig()
    if not isinstance(section, dict):
        raise ValueError("lockstep.yaml: session_start must be a mapping")
    raw_mode = section.get("mode", "on")
    mode = "off" if raw_mode is False else "on" if raw_mode is True else str(raw_mode)
    if mode not in ("on", "off"):
        raise ValueError(f"lockstep.yaml: session_start.mode must be 'on' or 'off', got {raw_mode!r}")
    docs_raw = section.get("baseline_docs") or []
    if not isinstance(docs_raw, list) or any(
        not isinstance(d, str) or not d.strip() or Path(d).is_absolute() or ".." in Path(d).parts
        for d in docs_raw
    ):
        raise ValueError("lockstep.yaml: session_start.baseline_docs must be a list of repository-relative paths")
    return SessionStartConfig(
        enabled=(mode == "on"),
        specs=bool(section.get("specs", True)),
        wiki_index=bool(section.get("wiki_index", True)),
        stale_checkout=bool(section.get("stale_checkout", True)),
        baseline_docs=tuple(d.strip() for d in docs_raw),
    )


def _spec_summary(spec_path: Path) -> str:
    """Extract a one-line summary from `## Purpose` or the first requirement heading of an OpenSpec file."""
    lines = spec_path.read_text(encoding="utf-8", errors="replace").splitlines()
    in_purpose = False
    first_req = ""
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            in_purpose = stripped.lower() == "## purpose"
            continue
        if in_purpose and stripped and not stripped.startswith("#"):
            return stripped[:140]
        if not first_req and stripped.startswith("### Requirement:"):
            first_req = stripped.removeprefix("### Requirement:").strip()[:140]
    return first_req or "active specification"


def _active_specs(root: Path) -> list[tuple[str, str]]:
    """Return sorted `(capability_name, one_line_summary)` pairs from `openspec/specs/*/spec.md`."""
    specs_dir = root / "openspec" / "specs"
    if not specs_dir.is_dir():
        return []
    out: list[tuple[str, str]] = []
    for spec in sorted(specs_dir.glob("*/spec.md")):
        out.append((spec.parent.name, _spec_summary(spec)))
    return out


def stale_checkout_warning(root: Path) -> str | None:
    """Local-only check (`git rev-list --count HEAD..<upstream>`, zero network); return warning if behind."""
    if not (root / ".git").exists():
        return None
    sym = subprocess.run(
        ["git", "-C", str(root), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    candidates: list[str] = []
    if sym.returncode == 0 and sym.stdout.strip():
        candidates.append(sym.stdout.strip())
    candidates.extend(["origin/main", "origin/master"])
    for ref in dict.fromkeys(candidates):
        rev = subprocess.run(
            ["git", "-C", str(root), "rev-list", "--count", f"HEAD..{ref}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if rev.returncode == 0 and rev.stdout.strip().isdigit():
            behind = int(rev.stdout.strip())
            if behind > 0:
                return f"WARNING: Local checkout is {behind} commit(s) behind {ref}. Run `git pull` before designing or editing."
            return None
    return None


def _criteria_status(row: dict[str, object]) -> str:
    raw = str(row.get("status") or "not built").strip().lower()
    if raw.startswith(("built", "accepted")):
        return "built"
    return "partly" if raw in ("partly", "partial", "unproven") else "not_built"


def _format_criteria_section(root: Path, item: dict[str, object]) -> str:
    rows: list[dict[str, object]] = []
    files_val = item.get("files")
    if not isinstance(files_val, list):
        return ""
    try:
        for rel in files_val:
            data = json.loads((root / str(rel)).read_text(encoding="utf-8"))
            raw_rows = (data.get("entries") or data.get("rows") or []) if isinstance(data, dict) else []
            rows.extend(r for r in raw_rows if isinstance(r, dict))
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return ""
    active = [r for r in rows if "cut" not in r]
    red = [r for r in active if _criteria_status(r) != "built"]
    if not red:
        return ""
    cut = len(rows) - len(active)
    counts = {k: sum(_criteria_status(r) == k for r in active) for k in ("built", "partly", "not_built")}
    cut_s = f", {cut} cut" if cut else ""
    header = (
        f"Unmet criteria ({item.get('source') or 'criteria-list.json'}): "
        f"{counts['built']} built, {counts['partly']} partly, {counts['not_built']} not built{cut_s}."
    )
    bullets = [
        f"- {r.get('id', '?')} [{_criteria_status(r)}]: {str(r.get('criterion') or r.get('what') or '')[:110]}"
        for r in red[:12]
    ]
    if len(red) > 12:
        bullets.append(f"- ... and {len(red) - 12} more unmet rows")
    return "\n".join([header, *bullets])


def _criteria_red_rows(root: Path) -> str:
    """Return a concise summary of unmet (`not built`/`unproven`/`partly`) rows from `criteria-list.json`, failing open."""
    decl_path = root / "criteria-list.json"
    if not decl_path.is_file():
        return ""
    try:
        decl = json.loads(decl_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    if not isinstance(decl, dict):
        return ""
    lists = ([decl] if isinstance(decl.get("files"), list) else []) + [
        x for x in (decl.get("lists") or []) if isinstance(x, dict)
    ]
    return "\n\n".join(sec for item in lists if (sec := _format_criteria_section(root, item)))


def _has_exact_file(root: Path, rel: str) -> bool:
    """Case-exact existence check so lowercase `docs/index.md` never masquerades as `docs/INDEX.md` on Windows/macOS."""
    path = root / rel
    if not path.is_file():
        return False
    return path.name in {entry.name for entry in path.parent.iterdir()}


def _wiki_index_block(root: Path) -> str | None:
    """Return the SessionStart routing/wiki-index block preferring `docs/INDEX.md`, then legacy `generated/INDEX.md`, `wiki/index.md`, and generated wiki index."""
    for rel in ("docs/INDEX.md", "generated/INDEX.md", "wiki/index.md", "docs/generated/wiki/index.md", "generated/wiki/index.md"):
        if _has_exact_file(root, rel):
            return f"The project routing index ({rel}), handed over at session start:\n\n" + (root / rel).read_text(encoding="utf-8")
    return None


def build_context(root: Path) -> str:
    """Build the short deterministic SessionStart orientation text for `root`, or `''` if disabled/empty."""
    cfg = load_config(root)
    if not cfg.enabled:
        return ""
    blocks: list[str] = []
    if cfg.stale_checkout:
        warn = stale_checkout_warning(root)
        if warn:
            blocks.append(warn)
    red = _criteria_red_rows(root)
    if red:
        blocks.append(red)
    specs = _active_specs(root) if cfg.specs else []
    if specs or cfg.baseline_docs:
        lines = ["Current working baseline (start from these specs/docs; challenge only by naming the baseline and concrete reason):"]
        for name, summary in specs:
            lines.append(f"- spec `{name}`: {summary}")
        for rel in cfg.baseline_docs:
            lines.append(f"- baseline doc: `{rel}`")
        blocks.append("\n".join(lines))
    if cfg.wiki_index and (wiki_block := _wiki_index_block(root)):
        blocks.append(wiki_block)
    return "\n\n".join(blocks)


def format_output(client: str, context: str) -> str:
    """Format SessionStart output JSON for `claude`, `codex`, or `antigravity`."""
    if client == "antigravity":
        if not context:
            return "{}"
        return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": context}}]})
    if not context:
        return ""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}})


def session_start_cli(argv: list[str]) -> int:
    """`lockstep session-start --client claude|codex|antigravity [--repo PATH]`: emit SessionStart context."""
    import time
    from lockstep.guard_domain.hook_telemetry import log_session_start

    t0 = time.monotonic()
    ap = argparse.ArgumentParser(prog="lockstep session-start", description="emit deterministic SessionStart orientation")
    ap.add_argument("--client", choices=("claude", "codex", "antigravity"), default="claude")
    ap.add_argument("--repo", type=Path, default=None)
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    default_dir = os.environ.get("CLAUDE_PROJECT_DIR") if args.client == "claude" else None
    root = (args.repo or Path(default_dir or os.getcwd())).resolve()
    try:
        text = build_context(root)
    except (ValueError, OSError, yaml.YAMLError) as err:
        log_session_start(root, args.client, "", int((time.monotonic() - t0) * 1000), error=str(err))
        print(f"error: {err}", file=sys.stderr)
        return 2
    log_session_start(root, args.client, text, int((time.monotonic() - t0) * 1000))
    out = format_output(args.client, text)
    if out:
        print(out)
    return 0
