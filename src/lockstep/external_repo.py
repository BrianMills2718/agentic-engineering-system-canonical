"""Generic, shareable sibling-repository resolution and read-only committed-ref reading for projections.

Implements: lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories

Requirement text (generated):
    lockstep-checks/projections-can-read-committed-facts-from-sibling-repositories: A `projections:`
        entry in `lockstep.yaml` MAY declare an optional `repo` slug (matching
        `^[A-Za-z0-9][A-Za-z0-9._-]*$`, never `..` or path separators) and an optional `ref`
        (defaulting to the sibling repository's default remote branch `origin/HEAD`, then
        `origin/main`, then `HEAD`). Lockstep SHALL resolve `repo` generically without hardcoded
        machine paths—checking `LOCKSTEP_REPO_MAP` (a JSON/YAML slug-to-path mapping or list of
        `{id, path}` records), then `LOCKSTEP_REPO_ROOT/<repo>`, then `<repo_parent>/<repo>`—and
        read the source file read-only from the committed git ref (or safe relative file when the
        sibling is not a git repo). Invalid `repo` slugs, invalid `source` paths, or missing source
        files/fields in a present sibling repository SHALL fail closed with exit 2 without writing.
        If the sibling repository is absent locally (for example offloaded or in a single-repo
        clone), projection and `--check` SHALL skip that entry with an explicit warning rather than
        failing or silently claiming it was verified.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess

import yaml

REPO_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@-]*$")


def validate_repo_slug(slug: object) -> str:
    """Validate a sibling repository slug; reject path traversal, separators, or whitespace."""
    if not isinstance(slug, str) or not REPO_SLUG.fullmatch(slug) or ".." in slug:
        raise ValueError(f"projection repo must be a safe slug without path traversal: {slug!r}")
    return slug


def validate_rel_source(value: object) -> str:
    """Validate a repository-relative source path without `..` or absolute prefix."""
    if not isinstance(value, str) or not value or Path(value).is_absolute() or ".." in Path(value).parts:
        raise ValueError(f"projection path must be repository-relative without traversal: {value!r}")
    return value


def validate_ref(ref: object) -> str | None:
    """Validate an optional git ref name (must not start with `-` or contain spaces/traversal)."""
    if ref is None:
        return None
    if not isinstance(ref, str) or not _SAFE_REF.fullmatch(ref) or ".." in ref:
        raise ValueError(f"projection ref is invalid: {ref!r}")
    return ref


def _load_repo_map(map_path: Path) -> dict[str, Path]:
    """Read a JSON/YAML `{slug: path}` mapping or `[{id, path}, ...]` list into a slug -> Path dict."""
    raw = map_path.read_text(encoding="utf-8")
    data = json.loads(raw) if map_path.suffix.lower() == ".json" else yaml.safe_load(raw)
    if isinstance(data, dict):
        return {str(k): Path(os.path.expanduser(str(v))) for k, v in data.items() if isinstance(v, str) and v}
    if isinstance(data, list):
        out: dict[str, Path] = {}
        for row in data:
            if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("path"), str):
                out[row["id"]] = Path(os.path.expanduser(row["path"]))
        return out
    raise ValueError(f"LOCKSTEP_REPO_MAP must hold a mapping or list of {{id, path}} records: {map_path}")


def resolve_repo(root: Path, slug: str) -> Path | None:
    """Resolve `slug` via LOCKSTEP_REPO_MAP, LOCKSTEP_REPO_ROOT, or `<root.parent>/<slug>`; None if absent locally."""
    validate_repo_slug(slug)
    map_env = os.environ.get("LOCKSTEP_REPO_MAP", "").strip()
    if map_env:
        map_path = Path(os.path.expanduser(map_env))
        if map_path.is_file():
            mapped = _load_repo_map(map_path).get(slug)
            if mapped is not None:
                return mapped.resolve() if mapped.is_dir() else None
    root_env = os.environ.get("LOCKSTEP_REPO_ROOT", "").strip()
    if root_env:
        cand = Path(os.path.expanduser(root_env)) / slug
        if cand.is_dir():
            return cand.resolve()
    sibling = root.resolve().parent / slug
    return sibling.resolve() if sibling.is_dir() else None


def default_ref(repo: Path) -> str:
    """Return `origin/HEAD` short name, else `origin/main` if present, else `HEAD`."""
    sym = subprocess.run(
        ["git", "-C", str(repo), "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True,
    )
    if sym.returncode == 0 and sym.stdout.strip():
        return sym.stdout.strip()
    for cand in ("origin/main", "origin/master"):
        if subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", cand], capture_output=True).returncode == 0:
            return cand
    return "HEAD"


def read_external_source(repo: Path, rel_source: str, ref: str | None = None) -> tuple[str, str]:
    """Read `rel_source` from `repo` at committed `ref` (or safe relative file if non-git); return `(text, used_ref)`."""
    validate_rel_source(rel_source)
    checked_ref = validate_ref(ref)
    if (repo / ".git").exists():
        used_ref = checked_ref or default_ref(repo)
        done = subprocess.run(
            ["git", "-C", str(repo), "show", f"{used_ref}:{rel_source}"],
            capture_output=True, text=True,
        )
        if done.returncode != 0:
            raise ValueError(f"external projection source not found: {repo.name}:{rel_source} at {used_ref}")
        return done.stdout, used_ref
    target = repo / rel_source
    if not target.resolve().is_relative_to(repo.resolve()) or not target.is_file():
        raise ValueError(f"external projection source does not exist: {repo.name}:{rel_source}")
    return target.read_text(encoding="utf-8"), "working-tree"
