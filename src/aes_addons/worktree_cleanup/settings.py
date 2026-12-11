"""Settings of the worktree-cleanup add-on: the AES settings file, the machine's graph-config, and the log folder.

The add-on's own switches come from `addons.worktree-cleanup` in the YAML file that the AES machine config
(`$AES_CONFIG`, default `~/.config/aes/config.yaml`) names under `settings:`; with none, built-in defaults apply.
Account wrappers, the owner and the canonical-lock tool stay in `graph-config.yaml` beside the project graph.
Everything is read when needed, never at import.

Implements: worktree-cleanup/switch-and-tune-the-add-on-from-the-aes-settings-file, worktree-cleanup/settings-come-from-config

Requirement text (generated):
    worktree-cleanup/switch-and-tune-the-add-on-from-the-aes-settings-file: `aes-worktree-cleanup`
        SHALL read its settings from the `addons.worktree-cleanup` mapping of the YAML file named by
        the `settings:` key of the AES machine config (`$AES_CONFIG`, default
        `~/.config/aes/config.yaml`; `~` expanded). The keys are `on` (default true; a YAML 1.1
        reader turns a bare `on:` key into the boolean true, and that key SHALL be read as `on`),
        `idle_minutes` (default 30), `rescue_after_hours` (default 72), `cache_folders` (extra
        folder names counted as regenerable caches, default none) and `review_issue_repo`
        (`<owner>/<name>` of the repository that gets the review issue, default none), and the
        leftover switches of "Remove leftovers the sweep can verify as safe". A missing machine
        config, a config with no `settings:` key, a missing settings file, or a settings file with
        no `addons.worktree-cleanup` mapping SHALL give the defaults, so a machine with no AES
        configuration sweeps as described here. A settings file that is not valid YAML, or a key
        with a value of the wrong type, SHALL make the command print the file and key and exit 2
        without changing anything. With `on: false` the command SHALL print one line saying the
        add-on is off and exit 0, reading no repository and changing nothing. Command-line flags and
        the `LANE_SWEEP_*` environment variables SHALL override the file. The settings SHALL be read
        when the command runs, never at import.
    worktree-cleanup/settings-come-from-config: The gh command that asks GitHub for a merged pull
        request SHALL be `$LANE_SWEEP_GH` when set, else the wrapper `github_accounts:` in
        `graph-config.yaml` (beside `$PROJECT_GRAPH`, default
        `~/code2/aes-config/PROJECT_GRAPH.json`) names for the repository's owner, else the one it
        names for the top-level `owner:`, else `gh`. The canonical-lock tool SHALL be
        `$LANE_SWEEP_CANONICAL_LOCK`, else the `canonical_lock:` key; when neither names one, a
        primary checkout moves with `git merge --ff-only`. Settings SHALL be read when needed, never
        at import, so a machine without the file still sweeps.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

ADDON = "worktree-cleanup"
DEFAULT_MACHINE_CONFIG = "~/.config/aes/config.yaml"
CONFIG = Path(os.environ.get("PROJECT_GRAPH") or Path.home() / "code2/aes-config/PROJECT_GRAPH.json").parent / "graph-config.yaml"


class SettingsError(Exception):
    """A settings file that cannot be read as the add-on needs it; the message names the file and key."""


@dataclass(frozen=True)
class AddonSettings:
    """The add-on's switches, with the built-in defaults a machine with no AES configuration gets."""

    on: bool = True
    idle_minutes: float = 30.0
    rescue_after_hours: float = 72.0
    cache_folders: tuple[str, ...] = ()
    review_issue_repo: str | None = None
    launcher_locks: bool = True
    launcher_lock_reasons: tuple[str, ...] = ("ui-open launcher",)
    stale_unit_locks: bool = True
    empty_folders: bool = True
    standalone_clones: bool = True
    broken_registrations: bool = True
    generated_files: tuple[str, ...] = ("uv.lock", "*/uv.lock", "node_modules/*", "*/node_modules/*", "*/__pycache__/*", "*/.vite/*")

_SWITCHES = ("launcher_locks", "stale_unit_locks", "empty_folders", "standalone_clones", "broken_registrations")
_LISTS = ("launcher_lock_reasons", "generated_files")


def _yaml_mapping(path: Path) -> dict:
    """The YAML mapping in path, {} when the file does not exist; SettingsError when it is not a mapping."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise SettingsError(f"{path}: cannot be read: {exc}") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise SettingsError(f"{path}: not valid YAML: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise SettingsError(f"{path}: must be a YAML mapping")
    return data


def _number(path: Path, key: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SettingsError(f"{path}: addons.{ADDON}.{key} must be a number, not {value!r}")
    return float(value)


def _leftover_keys(path: Path, section: dict, found: AddonSettings) -> dict:
    """The leftover switches (true or false) and lists (non-empty text) of a settings section; SettingsError when mistyped."""
    extra: dict = {}
    for key in _SWITCHES:
        extra[key] = section.get(key, getattr(found, key))
        if not isinstance(extra[key], bool):
            raise SettingsError(f"{path}: addons.{ADDON}.{key} must be true or false, not {extra[key]!r}")
    for key in _LISTS:
        value = section.get(key, list(getattr(found, key)))
        if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
            raise SettingsError(f"{path}: addons.{ADDON}.{key} must be a list of non-empty text")
        extra[key] = tuple(value)
    return extra


def addon_settings() -> AddonSettings:
    """Read `addons.worktree-cleanup` from the file named by `settings:` in the AES machine config."""
    machine = Path(os.environ.get("AES_CONFIG") or DEFAULT_MACHINE_CONFIG).expanduser()
    target = _yaml_mapping(machine).get("settings")
    if not target:
        return AddonSettings()
    if not isinstance(target, str):
        raise SettingsError(f"{machine}: settings must be a file path")
    path = Path(target).expanduser()
    addons = _yaml_mapping(path).get("addons") or {}
    section = addons.get(ADDON) if isinstance(addons, dict) else None
    if section is None:
        return AddonSettings()
    if not isinstance(section, dict):
        raise SettingsError(f"{path}: addons.{ADDON} must be a mapping")
    found = AddonSettings()
    # A YAML 1.1 reader (PyYAML) turns a bare `on:` key into the boolean True.
    on = section.get("on", section.get(True, found.on))
    if not isinstance(on, bool):
        raise SettingsError(f"{path}: addons.{ADDON}.on must be true or false, not {on!r}")
    folders = section.get("cache_folders", [])
    if not isinstance(folders, list) or not all(isinstance(f, str) and f and "/" not in f for f in folders):
        raise SettingsError(f"{path}: addons.{ADDON}.cache_folders must be a list of folder names")
    repo = section.get("review_issue_repo")
    if repo is not None and not (isinstance(repo, str) and re.fullmatch(r"[\w.-]+/[\w.-]+", repo)):
        raise SettingsError(f"{path}: addons.{ADDON}.review_issue_repo must be <owner>/<name>, not {repo!r}")
    extra = _leftover_keys(path, section, found)
    return AddonSettings(
        **extra,
        on=on,
        idle_minutes=_number(path, "idle_minutes", section.get("idle_minutes", found.idle_minutes)),
        rescue_after_hours=_number(path, "rescue_after_hours", section.get("rescue_after_hours", found.rescue_after_hours)),
        cache_folders=tuple(folders),
        review_issue_repo=repo,
    )


def extra_cache_folders() -> frozenset[str]:
    """Folder names counted as caches beyond the built-in list: LANE_SWEEP_REBUILDABLE, else `cache_folders`."""
    raw = os.environ.get("LANE_SWEEP_REBUILDABLE")
    if raw is None:
        return frozenset(addon_settings().cache_folders)
    return frozenset(t.strip(" \"'[]") for t in re.split(r"[,\s]+", raw) if t.strip(" \"'[]"))


def regenerable_globs(text: str | None) -> tuple[str, ...]:
    """`addons.worktree-cleanup.regenerable` from the text of a repository's lockstep.yaml, () when unusable.

    A missing file, invalid YAML or a value that is not a list of non-empty text counts nothing extra, so the
    repository's lanes are kept as before and the sweep of other repositories goes on.

    Implements: worktree-cleanup/count-ignored-files-a-repository-declares-regenerable-as-caches

    Requirement text (generated):
        worktree-cleanup/count-ignored-files-a-repository-declares-regenerable-as-caches:
            `aes-worktree-cleanup` SHALL read `addons.worktree-cleanup.regenerable`, a list of path
            globs relative to the repository root, from `lockstep.yaml` on the repository's remote
            default branch, and SHALL count an ignored path as a regenerable cache when the path, or
            any folder above it, matches one of the globs (Python `fnmatch`, where `*` also matches
            `/`). This applies to every check of ignored non-cache files ("Remove finished lanes and
            report the rest", archive, rescue and leftover clones) and to files inside an ignored
            folder that git reports as one entry; a folder holding only declared files is not
            listed. A declaration that exists only on a lane's own branch or working tree SHALL NOT
            count. A repository with no `lockstep.yaml` on that branch, no such key, a file that is
            not valid YAML, or a value that is not a list of non-empty text SHALL count nothing
            extra, so its lanes are kept as before, and the sweep SHALL go on. `lockstep.yaml` SHALL
            accept a top-level `addons:` mapping, and `lockstep check` SHALL report an
            `addons.worktree-cleanup.regenerable` that is not a list of non-empty text. A repository
            made from the template SHALL declare `docs/links.json`, `docs/status.md` and
            `generated/wiki/results.md`, which `lockstep check project` writes and the template's
            `.gitignore` ignores.
    """
    if not text:
        return ()
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return ()
    addons = data.get("addons") if isinstance(data, dict) else None
    section = addons.get(ADDON) if isinstance(addons, dict) else None
    globs = section.get("regenerable") if isinstance(section, dict) else None
    if not isinstance(globs, list) or not all(isinstance(g, str) and g.strip() for g in globs):
        return ()
    return tuple(g.strip().rstrip("/") for g in globs)


def default_log_dir(name: str) -> Path:
    """~/code2/.<name>-logs where the ~/code2 workspace exists (its scripts read it), else
    ${XDG_STATE_HOME:-~/.local/state}/<name>/logs, so another machine gets no ~/code2 folder."""
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / f".{name}-logs"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / name / "logs"


def config_text() -> str:
    """The text of graph-config.yaml beside the project graph, or "" when there is none."""
    try:
        return CONFIG.read_text(encoding="utf-8")
    except OSError:
        return ""


def setting(key: str, env: str) -> str | None:
    """One value from the environment, else top-level `key:` in graph-config.yaml, else None."""
    named = os.environ.get(env)
    if named:
        return named
    found = re.search(rf"^{re.escape(key)}:[ \t]*([^\s#]+)", config_text(), re.MULTILINE)
    return found.group(1) if found else None


def github_accounts() -> dict[str, str]:
    """The `github_accounts:` block of graph-config.yaml: GitHub account to the gh wrapper that can read it."""
    block = re.search(r"^github_accounts:[^\n]*\n((?:[ \t]+[^\n]*\n?)*)", config_text(), re.MULTILINE)
    pairs = re.findall(r"^[ \t]+([^\s:#]+):[ \t]*([^\s#]+)", block.group(1), re.MULTILINE) if block else []
    return dict(pairs)


def gh_for(slug: str) -> str:
    """The gh command for a repository: LANE_SWEEP_GH, else the wrapper for its owner, else for `owner:`, else gh."""
    named = os.environ.get("LANE_SWEEP_GH")
    if named:
        return named
    accounts = github_accounts()
    return accounts.get(slug.split("/", 1)[0]) or accounts.get(owner() or "") or "gh"


def owner() -> str | None:
    """The person's GitHub account: PROJECT_GRAPH_OWNER, else `owner:` in graph-config.yaml."""
    return setting("owner", "PROJECT_GRAPH_OWNER")


def canonical_lock() -> Path | None:
    """The canonical-lock tool named by `canonical_lock:` (or LANE_SWEEP_CANONICAL_LOCK), or None."""
    named = setting("canonical_lock", "LANE_SWEEP_CANONICAL_LOCK")
    return Path(named).expanduser() if named else None
