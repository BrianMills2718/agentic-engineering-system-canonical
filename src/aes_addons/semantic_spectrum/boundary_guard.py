"""Declarative conceptual boundary allowlist guard (`addons.boundaries` in `lockstep.yaml`).

Status: Active opt-in add-on (`addons.boundaries`, default `off`); validates rule keys, unique rule IDs, and repo-relative roots fail-closed, scans configured source roots for declared boundary regex patterns (including `.jsx`/`.tsx`/`.mts`), fails closed on unreadable files, and blocks unauthorized callers during `lockstep boundaries check` and `lockstep pre-push`.

Implements: boundary-guard/enforce-declarative-conceptual-boundary-allowlists-across-repository-files
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys

from aes_addons.semantic_spectrum.semantic_spectrum import load_addon_section

_DEFAULT_ROOTS = ("src", "apps", "host", "scripts")
_DEFAULT_EXTS = (".py", ".sh", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".mts", ".go", ".rs")
_RULE_KEYS = frozenset({"id", "description", "pattern", "roots", "allowed", "extensions"})
_SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build"})


@dataclass(frozen=True)
class BoundaryRule:
    id: str
    description: str
    pattern: re.Pattern[str]
    roots: tuple[str, ...]
    allowed: frozenset[str]
    extensions: frozenset[str]


@dataclass(frozen=True)
class BoundaryConfig:
    mode: str
    rules: tuple[BoundaryRule, ...]


@dataclass(frozen=True)
class BoundaryFinding:
    rule_id: str
    path: str
    description: str
    allowed: tuple[str, ...]


def _parse_roots(idx: int, rid: str, roots_raw: object) -> tuple[str, ...]:
    if not isinstance(roots_raw, list):
        raise ValueError(f"addons.boundaries.rules[{idx}] ({rid}): roots must be a list")
    clean_roots: list[str] = []
    for raw_r in roots_raw:
        rs = str(raw_r).strip().replace("\\", "/")
        if not rs:
            continue
        p_r = Path(rs)
        if p_r.is_absolute() or rs.startswith("/") or ".." in p_r.parts:
            raise ValueError(f"addons.boundaries.rules[{idx}] ({rid}): root {raw_r!r} must be repo-relative without '..'")
        clean_roots.append(rs.strip("/"))
    if not clean_roots:
        raise ValueError(f"addons.boundaries.rules[{idx}] ({rid}): roots must be a non-empty list of repo-relative paths")
    return tuple(clean_roots)


def _parse_rule(idx: int, item: object) -> BoundaryRule:
    if not isinstance(item, dict):
        raise ValueError(f"addons.boundaries.rules[{idx}] must be a mapping")
    if unknown := sorted(set(item) - _RULE_KEYS):
        raise ValueError(f"addons.boundaries.rules[{idx}] has unknown keys: {', '.join(unknown)}")
    rid = str(item.get("id") or "").strip()
    pat_raw = str(item.get("pattern") or "").strip()
    if not rid or not pat_raw:
        raise ValueError(f"addons.boundaries.rules[{idx}] requires non-empty 'id' and 'pattern'")
    try:
        compiled = re.compile(pat_raw)
    except re.error as err:
        raise ValueError(f"addons.boundaries.rules[{idx}] ({rid}) has invalid regex {pat_raw!r}: {err}") from err
    allowed_raw = item.get("allowed", [])
    exts_raw = item.get("extensions", list(_DEFAULT_EXTS))
    if not isinstance(allowed_raw, list) or not isinstance(exts_raw, list):
        raise ValueError(f"addons.boundaries.rules[{idx}] ({rid}): allowed and extensions must be lists")
    roots = _parse_roots(idx, rid, item.get("roots", list(_DEFAULT_ROOTS)))
    allowed = frozenset(str(a).strip().replace("\\", "/").removeprefix("./").lstrip("/") for a in allowed_raw if str(a).strip())
    exts = frozenset((e if e.startswith(".") else f".{e}").lower() for e in (str(x).strip() for x in exts_raw) if e)
    desc = str(item.get("description") or f"pattern `{pat_raw}` restricted to declared gateway(s)").strip()
    return BoundaryRule(rid, desc, compiled, roots, allowed, exts)


def load_config(root: Path) -> BoundaryConfig:
    """Load and validate `addons.boundaries` from `lockstep.yaml` (default `mode: off`)."""
    mode, sec = load_addon_section(root, "boundaries", "boundary_guard", {"mode", "rules"})
    if not sec:
        return BoundaryConfig("off", ())
    raw_rules = sec.get("rules", [])
    if not isinstance(raw_rules, list):
        raise ValueError("addons.boundaries.rules must be a list of rule mappings")
    rules = tuple(_parse_rule(idx, item) for idx, item in enumerate(raw_rules))
    seen_ids: set[str] = set()
    for r in rules:
        if r.id in seen_ids:
            raise ValueError(f"addons.boundaries.rules has duplicate rule id: {r.id!r}")
        seen_ids.add(r.id)
    return BoundaryConfig(mode, rules)


def _iter_candidate_files(root: Path, rule: BoundaryRule) -> list[tuple[str, Path]]:
    seen: set[str] = set()
    out: list[tuple[str, Path]] = []
    for sub in rule.roots:
        base = root / sub
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or any(part in _SKIP_DIRS for part in path.relative_to(base).parts[:-1]):
                continue
            if rule.extensions and path.suffix.lower() not in rule.extensions:
                continue
            rel = path.relative_to(root).as_posix()
            if rel not in seen and rel not in rule.allowed:
                seen.add(rel)
                out.append((rel, path))
    return out


def check_boundaries(root: Path, rules: tuple[BoundaryRule, ...]) -> list[BoundaryFinding]:
    """Scan configured roots for every rule and return findings for files outside each rule's `allowed` list."""
    findings: list[BoundaryFinding] = []
    for rule in rules:
        allowed_sorted = tuple(sorted(rule.allowed))
        for rel, path in _iter_candidate_files(root, rule):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as err:
                findings.append(BoundaryFinding(rule.id, rel, f"unreadable file ({err})", allowed_sorted))
                continue
            if rule.pattern.search(text):
                findings.append(BoundaryFinding(rule.id, rel, rule.description, allowed_sorted))
    return findings


def _emit_findings(findings: list[BoundaryFinding], rules_count: int, mode: str) -> int:
    for f in findings:
        print(f"boundary-violation       {f.rule_id}  {f.path}  ({f.description}; allowed only in: {', '.join(f.allowed) or 'none'})")
    rc = 1 if (findings and mode == "block") else 0
    print(f"RESULT boundaries rules={rules_count} findings={len(findings)} exit={rc}")
    return rc


def pre_push_check(root: Path) -> int:
    """Run `addons.boundaries` during `lockstep pre-push`."""
    return _run_cli_check(root, quiet_off=True)


def main(argv: list[str]) -> int:
    """CLI entrypoint for `lockstep boundaries check [--repo PATH]`."""
    parser = argparse.ArgumentParser(prog="lockstep boundaries", description="Check declarative conceptual boundary allowlists")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("--repo", type=Path, default=Path.cwd())
    try:
        parsed = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0) if isinstance(exc.code, int) else 2
    return _run_cli_check(parsed.repo, quiet_off=False)


def _run_cli_check(repo: Path, *, quiet_off: bool) -> int:
    try:
        cfg = load_config(repo)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if cfg.mode == "off":
        if not quiet_off:
            print("boundaries: skipped (off)")
        return 0
    return _emit_findings(check_boundaries(repo, cfg.rules), len(cfg.rules), cfg.mode)
