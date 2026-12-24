"""Read the commit checks' settings from `lockstep.yaml` at the repository root.


Keys (all optional; a missing file means every default):

    checks:   {trace: block, arch: warn, docmeta: off}   # name -> block | warn | off; default block (off for DEFAULT_OFF)
    mutation: {issue_repo: OWNER/NAME, name: AES}         # `check mutation --issue`'s issue repository (default
                                                          # origin) and the name in its title (default origin's name)
    sources:  {human_pattern: "brian"}                    # regex a `Source:` line must start with to count as human
    owner:    SomeGitHubOwner                             # no default; no commit check reads it yet
    likec4:   "1.60.0"                                    # LikeC4 version `arch` runs through npx
    planning: {intent_check: warn}                        # the intent check's mode (warn | block | off)

The file is data read with `yaml.safe_load`; nothing in it is executed.
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from lockstep.contracts import (
    ConfigError,
    DEFAULT_DOCS_LINK_ROOTS,
    DEFAULT_DOCS_REQUIRED_FILES,
    DEFAULT_HUMAN_PATTERN,
    GENERATED_DIRS,
    LIKEC4,
    SIDE_FILE,
)
from lockstep.plumbing.git_io import default_branch

CHECK_NAMES = ("trace", "arch", "test-first", "sources", "docmeta", "docs", "project", "instructions", "changed", "suppressions",
               "prior-art", "layout", "seams", "maintainability", "core-model")
PROFILES = ("lean", "full")
# Checks enabled at `block` by default under `profile: lean` (Single Source of Truth + Projections core).
LEAN_ON = frozenset({"docs", "project", "arch", "layout"})
# Checks a repository switches on itself under `profile: full`: absent from `checks:` means off, not block.
DEFAULT_OFF = ("layout", "seams", "docs")
# Adopt-when-changed checks defaulting to warn under `profile: full` so existing consumer repos are not broken until they opt into block.
DEFAULT_WARN = ("core-model",)
_RETIRED_CHECKS = frozenset({"helper-reuse", "mutation"})
MODES = ("block", "warn", "off")
_SIZE_MODES = ("block", "report", "off")  # maintainability.file_mode / unused_mode (Brian, 2026-12-10, "Option B")
# lockstep.yaml `planning:` keys: `gate` and `one_page_plans` are legacy knobs retained (default off) for
# `checks/changed.py` plan-size and `status --parts` compatibility; ship planning gates retired 2026-12-11 except prior-art/intent_check.
PLANNING_KEYS = ("gate", "one_page_plans", "intent_check")
# Absent means off for legacy planning gates; intent_check defaults to warn everywhere (Brian, 2026-12-07).
PLANNING_DEFAULT = "off"
INTENT_CHECK_DEFAULT = "warn"




@dataclass(frozen=True)
class DocsConfig:
    """Configurable rules for `lockstep check docs` from the `docs:` section of `lockstep.yaml`."""

    repo_kind: str = "software"
    required_files: tuple[str, ...] = DEFAULT_DOCS_REQUIRED_FILES
    architecture_allow_extra: tuple[str, ...] = ()
    decisions_allow_extra: tuple[str, ...] = ()
    check_links: bool = True
    link_roots: tuple[str, ...] = DEFAULT_DOCS_LINK_ROOTS
    require_status: bool = True
    require_status_review: bool = False


@dataclass(frozen=True)
class Config:
    """The commit checks' settings with defaults filled in."""

    profile: str = "full"
    modes: dict[str, str] = field(default_factory=dict)
    human_pattern: str = DEFAULT_HUMAN_PATTERN
    owner: str | None = None
    likec4: str = LIKEC4
    planning: dict[str, str] = field(
        default_factory=lambda: {
            k: (INTENT_CHECK_DEFAULT if k == "intent_check" else PLANNING_DEFAULT) for k in PLANNING_KEYS
        }
    )
    has_layout_plan: bool = False
    max_prod_lines: int | None = None
    addons: tuple[str, int, dict] | None = None
    total_mode: str = "block"
    addons_mode: str = "block"
    docmeta_folders: tuple[str, ...] = ("wiki",)
    docmeta_exclude: tuple[str, ...] = ()
    docs: DocsConfig = field(default_factory=DocsConfig)
    trace_untraced_modules: str = "off"
    trace_exclude_modules: tuple[str, ...] = ()
    prototype_exempt: bool = False

    def mode(self, name: str) -> str:
        """Return `block`, `warn` or `off` for a check honoring `profile` (`lean` vs `full`) and explicit `checks:` overrides."""
        if name in self.modes:
            return self.modes[name]
        if self.profile == "lean":
            if name == "layout":
                return "block" if self.has_layout_plan else "off"
            return "block" if name in LEAN_ON else "off"
        if name == "layout":
            return "block" if self.has_layout_plan else "off"
        if name in DEFAULT_OFF:
            return "off"
        if name in DEFAULT_WARN:
            return "warn"
        return "block"


def parse_profile(data: object) -> str:
    """Return `lean` or `full` from `lockstep.yaml`'s optional `profile:` key (defaults to `full` when absent)."""
    if not isinstance(data, dict):
        return "full"
    raw = data.get("profile")
    if raw is None:
        return "full"
    if not isinstance(raw, str) or raw not in PROFILES:
        raise ConfigError(f"{SIDE_FILE}: profile must be one of {', '.join(PROFILES)}, got {raw!r}")
    return raw


def planning_modes(data: object) -> dict[str, str]:
    """`block`, `warn` or `off` for each of PLANNING_KEYS from a parsed lockstep.yaml; PLANNING_DEFAULT (`off`) when absent.

    Raises:
        ConfigError: The file or its `planning:` section is not a mapping, a key is unknown, or a mode is not one of MODES.
    """
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ConfigError(f"{SIDE_FILE} must hold a mapping")
    planning = data.get("planning") or {}
    if not isinstance(planning, dict):
        raise ConfigError(f"{SIDE_FILE}: planning must be a mapping")
    prof = parse_profile(data)
    modes = {}
    for key in PLANNING_KEYS:
        default = ("off" if prof == "lean" else INTENT_CHECK_DEFAULT) if key == "intent_check" else PLANNING_DEFAULT
        mode = planning.get(key, default)
        mode = "off" if mode is False else "block" if mode is True else mode  # YAML reads bare on/off as booleans
        if mode not in MODES:
            raise ConfigError(f"{SIDE_FILE}: planning.{key} is {mode!r}; it must be one of {', '.join(MODES)}")
        modes[key] = mode
    unknown = sorted(str(k) for k in set(planning) - set(PLANNING_KEYS) - {"validator", "project_graph"})  # read elsewhere
    if unknown:
        raise ConfigError(f"{SIDE_FILE}: planning has unknown key {unknown[0]!r}; known: {', '.join(PLANNING_KEYS)}, validator, project_graph")
    return modes


def check_modes(data: object) -> dict[str, str]:
    """Parsed `checks:` mapping from `lockstep.yaml` (name -> block|warn|off); raises ConfigError when malformed."""
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ConfigError(f"{SIDE_FILE} must hold a mapping")
    modes = data.get("checks") or {}
    if not isinstance(modes, dict):
        raise ConfigError(f"{SIDE_FILE}: checks must map a check name to block, warn or off")
    # YAML reads a bare `off` as False and a bare `on` as True
    modes = {name: ("off" if mode is False else "block" if mode is True else mode) for name, mode in modes.items()}
    cleaned: dict[str, str] = {}
    for name, mode in modes.items():
        if name in _RETIRED_CHECKS:
            if mode == "off":
                continue
            raise ConfigError(f"{SIDE_FILE}: check {name!r} was retired; remove it from checks:")
        if name not in CHECK_NAMES:
            raise ConfigError(f"{SIDE_FILE}: checks names unknown check {name!r}; known: {', '.join(CHECK_NAMES)}")
        if mode not in MODES:
            raise ConfigError(f"{SIDE_FILE}: check {name} is {mode!r}; it must be one of {', '.join(MODES)}")
        cleaned[name] = mode
    return cleaned


def check_setting(repo: Path, name: str) -> str:
    """`checks.<name>` from `lockstep.yaml` on the default branch at origin, ignoring unknown sibling check names."""
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc
    if data is None:
        return "off" if name in DEFAULT_OFF else ("warn" if name in DEFAULT_WARN else "block")
    if not isinstance(data, dict):
        raise ConfigError(f"{SIDE_FILE} on the default branch must hold a mapping")
    prof = parse_profile(data)
    checks = data.get("checks") or {}
    if not isinstance(checks, dict):
        raise ConfigError(f"{SIDE_FILE}: checks must map a check name to block, warn or off")
    if name not in checks:
        if name == "layout":
            return "block" if _has_layout_plan(repo, data) else "off"
        if prof == "lean":
            return "block" if name in LEAN_ON else "off"
        return "off" if name in DEFAULT_OFF else ("warn" if name in DEFAULT_WARN else "block")
    raw = checks[name]
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES:
        raise ConfigError(f"{SIDE_FILE}: check {name} is {mode!r}; it must be one of {', '.join(MODES)}")
    return str(mode)


def _has_layout_plan(root: Path, data: dict) -> bool:
    """True when `root` has a non-empty `layout:` list, `governed:` folders, or `document_homes:`."""
    return bool(data.get("layout")) or bool(data.get("governed")) or bool(data.get("document_homes"))


def _max_prod_lines(data: dict) -> int | None:
    """Optional positive integer `maintainability.max_prod_lines` from lockstep.yaml; raises ConfigError if invalid."""
    section = data.get("maintainability")
    if section is not None and not isinstance(section, dict):
        raise ConfigError(f"{SIDE_FILE}: maintainability must be a mapping")
    val = (section or {}).get("max_prod_lines")
    if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val <= 0):
        raise ConfigError(f"{SIDE_FILE}: maintainability.max_prod_lines must be a positive integer")
    return val


def _size_settings(data: dict) -> dict:
    """`maintainability` total_mode, addons.mode, file_mode, unused_mode, max_file_bytes, estimate_ratio; ConfigError if invalid."""
    sec = data.get("maintainability") or {}
    raw_addons = sec.get("addons")
    addons: dict = raw_addons if isinstance(raw_addons, dict) else {}
    out = {"total_mode": sec.get("total_mode", "block"), "addons_mode": addons.get("mode", "block"),
           "file_mode": sec.get("file_mode", "block"),
           "unused_mode": sec.get("unused_mode", "report"), "max_file_bytes": sec.get("max_file_bytes"),
           "estimate_ratio": sec.get("estimate_ratio", 1.5)}
    for key, allowed in (("total_mode", ("report", "block")), ("addons_mode", ("report", "block")),
                         ("file_mode", _SIZE_MODES), ("unused_mode", _SIZE_MODES)):
        if out[key] not in allowed:
            label = "addons.mode" if key == "addons_mode" else key
            raise ConfigError(f"{SIDE_FILE}: maintainability.{label} must be one of {allowed}, got {out[key]!r}")
    fb, ratio = out["max_file_bytes"], out["estimate_ratio"]
    if fb is not None and (isinstance(fb, bool) or not isinstance(fb, int) or fb <= 0):
        raise ConfigError(f"{SIDE_FILE}: maintainability.max_file_bytes must be a positive integer")
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or ratio <= 0:
        raise ConfigError(f"{SIDE_FILE}: maintainability.estimate_ratio must be a positive number")
    return out


def _addon_budget(data: dict) -> tuple[str, int, dict] | None:
    """`maintainability.addons` as (root, default add-on limit, caps by add-on folder), or None; ConfigError if invalid."""
    addons = (data.get("maintainability") or {}).get("addons")
    if addons is None:
        return None
    root, caps = (addons.get("root"), addons.get("caps", {})) if isinstance(addons, dict) else (None, None)
    limits = [addons.get("max_prod_lines", 2500), *caps.values()] if isinstance(caps, dict) else [0]
    if not isinstance(root, str) or Path(root).is_absolute() or ".." in Path(root).parts or len(Path(root).parts) < 2 or not all(
            isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in limits):
        raise ConfigError(f"{SIDE_FILE}: maintainability.addons must be {{root: <folder two levels deep>, max_prod_lines: <int > 0>, caps: {{<add-on>: <int > 0>}}}}")
    return root.rstrip("/"), limits[0], dict(caps or {})


def _rel_str_list(value: object, label: str, *, allow_empty: bool = False) -> tuple[str, ...]:
    """Validate a list of repo-relative path/glob strings without `..` or absolute paths."""
    if not isinstance(value, list) or (not allow_empty and not value):
        raise ConfigError(f"{SIDE_FILE}: {label} must be a {'list' if allow_empty else 'non-empty list'} of strings")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip() or Path(item).is_absolute() or ".." in Path(item).parts:
            raise ConfigError(f"{SIDE_FILE}: {label} entry {item!r} must be a repository-relative path")
        out.append(item.strip().rstrip("/"))
    return tuple(out)


def _docmeta_settings(data: dict) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return `(docmeta.folders, docmeta.exclude)` from lockstep.yaml; defaults to `(('wiki',), ())`."""
    section = data.get("docmeta")
    if section is None:
        return ("wiki",), ()
    if not isinstance(section, dict):
        raise ConfigError(f"{SIDE_FILE}: docmeta must be a mapping")
    unknown = sorted(str(k) for k in set(section) - {"folders", "exclude"})
    if unknown:
        raise ConfigError(f"{SIDE_FILE}: docmeta has unknown key {unknown[0]!r}; known: folders, exclude")
    folders = _rel_str_list(section["folders"], "docmeta.folders") if "folders" in section else ("wiki",)
    exclude = _rel_str_list(section["exclude"], "docmeta.exclude", allow_empty=True) if "exclude" in section else ()
    return folders, exclude


_DOCS_KEYS = frozenset({"repo_kind", "required_files", "architecture_allow_extra", "decisions_allow_extra", "check_links", "link_roots", "require_status", "require_status_review"})
_REPO_KINDS = ("software", "research")


def parse_docs_settings(data: dict) -> DocsConfig:
    """Validate and return the `docs:` section of `lockstep.yaml`, filling defaults when absent."""
    section = data.get("docs")
    if section is None:
        return DocsConfig()
    if not isinstance(section, dict):
        raise ConfigError(f"{SIDE_FILE}: docs must be a mapping")
    unknown = sorted(str(k) for k in set(section) - _DOCS_KEYS)
    if unknown:
        raise ConfigError(f"{SIDE_FILE}: docs has unknown key {unknown[0]!r}; known: {', '.join(sorted(_DOCS_KEYS))}")
    repo_kind = section.get("repo_kind", "software")
    if not isinstance(repo_kind, str) or repo_kind not in _REPO_KINDS:
        raise ConfigError(f"{SIDE_FILE}: docs.repo_kind must be one of {', '.join(_REPO_KINDS)}, got {repo_kind!r}")
    required = (_rel_str_list(section["required_files"], "docs.required_files", allow_empty=True)
                if "required_files" in section else DEFAULT_DOCS_REQUIRED_FILES)
    extra = (_rel_str_list(section["architecture_allow_extra"], "docs.architecture_allow_extra", allow_empty=True)
             if "architecture_allow_extra" in section else ())
    decisions_extra = (_rel_str_list(section["decisions_allow_extra"], "docs.decisions_allow_extra", allow_empty=True)
                       if "decisions_allow_extra" in section else ())
    link_roots = (_rel_str_list(section["link_roots"], "docs.link_roots", allow_empty=True)
                  if "link_roots" in section else DEFAULT_DOCS_LINK_ROOTS)
    check_links = section.get("check_links", True)
    require_status = section.get("require_status", True)
    require_status_review = section.get("require_status_review", False)
    if not isinstance(check_links, bool):
        raise ConfigError(f"{SIDE_FILE}: docs.check_links must be true or false, got {check_links!r}")
    if not isinstance(require_status, bool):
        raise ConfigError(f"{SIDE_FILE}: docs.require_status must be true or false, got {require_status!r}")
    if not isinstance(require_status_review, bool):
        raise ConfigError(f"{SIDE_FILE}: docs.require_status_review must be true or false, got {require_status_review!r}")
    return DocsConfig(repo_kind, required, extra, decisions_extra, check_links, link_roots, require_status, require_status_review)


def validate_generated_dir(data: dict) -> str | None:
    """Validate optional `generated_dir` in `lockstep.yaml` (`docs/generated` or `generated`), else raise ConfigError."""
    raw = data.get("generated_dir")
    if raw is None:
        return None
    cleaned = raw.strip().strip("/") if isinstance(raw, str) else ""
    if cleaned not in GENERATED_DIRS:
        raise ConfigError(f"{SIDE_FILE}: generated_dir must be one of {', '.join(GENERATED_DIRS)}, got {raw!r}")
    return cleaned


def _trace_settings(data: dict) -> tuple[str, tuple[str, ...]]:
    """Return `(trace.untraced_modules, trace.exclude_modules)` from lockstep.yaml; defaults to `('off', ())`."""
    section = data.get("trace")
    if section is None:
        return "off", ()
    if not isinstance(section, dict):
        raise ConfigError(f"{SIDE_FILE}: trace must be a mapping")
    unknown = sorted(str(k) for k in set(section) - {"untraced_modules", "exclude_modules"})
    if unknown:
        raise ConfigError(f"{SIDE_FILE}: trace has unknown key {unknown[0]!r}; known: untraced_modules, exclude_modules")
    raw = section.get("untraced_modules", "off")
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES:
        raise ConfigError(f"{SIDE_FILE}: trace.untraced_modules is {mode!r}; it must be one of {', '.join(MODES)}")
    exclude = _rel_str_list(section["exclude_modules"], "trace.exclude_modules", allow_empty=True) if "exclude_modules" in section else ()
    return str(mode), exclude


def load(root: Path) -> Config:
    """Read the commit-check settings from `root/lockstep.yaml`.

    Args:
        root: Repository root.

    Returns:
        The settings; all defaults when the file or a key is absent.

    Raises:
        ConfigError: A mode is not block, warn or off, a check name is unknown, or a value has the wrong type.
    """
    path = root / SIDE_FILE
    if not path.is_file():
        return Config(has_layout_plan=False)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} is not valid YAML ({exc})") from exc
    prof = parse_profile(data)
    modes = check_modes(data)
    sources = data.get("sources") or {}
    if not isinstance(sources, dict):
        raise ConfigError(f"{SIDE_FILE}: sources must be a mapping")
    pattern = sources.get("human_pattern", DEFAULT_HUMAN_PATTERN)
    if not isinstance(pattern, str) or not pattern:
        raise ConfigError(f"{SIDE_FILE}: sources.human_pattern must be a non-empty regex string")
    planning = planning_modes(data)
    owner = data.get("owner")
    likec4 = data.get("likec4")
    max_prod_lines = _max_prod_lines(data)
    docmeta_folders, docmeta_exclude = _docmeta_settings(data)
    docs_cfg = parse_docs_settings(data)
    validate_generated_dir(data)
    trace_untraced, trace_exclude = _trace_settings(data)
    proto = data.get("prototype_exempt", False)
    if not isinstance(proto, bool):
        raise ConfigError(f"{SIDE_FILE}: prototype_exempt must be true or false, not {proto!r}")
    return Config(
        profile=prof,
        modes=dict(modes),
        human_pattern=pattern,
        owner=str(owner) if owner is not None else None,
        likec4=(str(likec4) if str(likec4).startswith("likec4@") else f"likec4@{likec4}") if likec4 is not None else LIKEC4,
        planning=planning,
        has_layout_plan=_has_layout_plan(root, data),
        max_prod_lines=max_prod_lines,
        addons=_addon_budget(data),
        total_mode=_size_settings(data)["total_mode"],
        addons_mode=_size_settings(data)["addons_mode"],
        docmeta_folders=docmeta_folders,
        docmeta_exclude=docmeta_exclude,
        docs=docs_cfg,
        trace_untraced_modules=trace_untraced,
        trace_exclude_modules=trace_exclude,
        prototype_exempt=proto,
    )


def planning_setting(repo: Path, key: str) -> str:
    """`planning.<key>` from `lockstep.yaml` on the default branch at origin, never the branch being shipped, so a
    branch cannot turn its own gate off; see planning_modes.

    Raises:
        ConfigError: That file is not YAML, or its `planning:` section is wrong (planning_modes).
    """
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc
    return planning_modes(data)[key]


def _on_default_branch(repo: Path, name: str) -> str:
    """The text of file `name` on the default branch at origin; empty when it or the branch is missing."""
    import subprocess

    def read(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.stdout if done.returncode == 0 else ""
    return read("show", f"{default_branch(repo)}:{name}")


