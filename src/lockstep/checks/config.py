"""Read the commit checks' settings from `lockstep.yaml` at the repository root.

Implements: lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml,
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes,
    lockstep-checks/docmeta-folders-and-exclusions-are-configurable,
    lockstep-checks/trace-can-flag-untraced-public-source-modules

Keys (all optional; a missing file means every default):

    checks:   {trace: block, arch: warn, docmeta: off}   # name -> block | warn | off; default block (off for DEFAULT_OFF)
    mutation: {issue_repo: OWNER/NAME, name: AES}         # `check mutation --issue`'s issue repository (default
                                                          # origin) and the name in its title (default origin's name)
    sources:  {human_pattern: "brian"}                    # regex a `Source:` line must start with to count as human
    owner:    SomeGitHubOwner                             # no default; no commit check reads it yet
    likec4:   "1.60.0"                                    # LikeC4 version `arch` runs through npx
    planning: {gate: block, one_page_plans: warn}         # ship's two planning gates; ship reads them from the
                                                          # default branch (ship/planning-gates-are-set-in-lockstep-yaml)

The file is data read with `yaml.safe_load`; nothing in it is executed.
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from lockstep.checks.arch import LIKEC4
from lockstep.checks.sources import DEFAULT_HUMAN_PATTERN

CHECK_NAMES = ("trace", "arch", "test-first", "sources", "docmeta", "project", "instructions", "changed", "suppressions",
               "prior-art", "layout", "seams", "maintainability", "helper-reuse", "mutation")
# Checks a repository switches on itself: absent from `checks:` means off, not block.
DEFAULT_OFF = ("layout", "seams", "helper-reuse", "mutation")
MODES = ("block", "warn", "off")
SIDE_FILE = "lockstep.yaml"
# ship's two planning gates (lockstep.yaml `planning:`), read by ship from the default branch: docs/planning/next.goal.md.
PLANNING_KEYS = ("gate", "one_page_plans")
# Absent means off unless a repository explicitly opts in (Brian, 2026-12-02: lean AES v2 after 1,800-verdict audit).
PLANNING_DEFAULT = "off"


class ConfigError(ValueError):
    """`lockstep.yaml` holds a value the commit checks cannot use."""


@dataclass(frozen=True)
class Config:
    """The commit checks' settings with defaults filled in."""

    modes: dict[str, str] = field(default_factory=dict)
    human_pattern: str = DEFAULT_HUMAN_PATTERN
    owner: str | None = None
    likec4: str = LIKEC4
    mutation_issue_repo: str | None = None
    mutation_name: str | None = None
    planning: dict[str, str] = field(default_factory=lambda: dict.fromkeys(PLANNING_KEYS, PLANNING_DEFAULT))
    has_layout_plan: bool = False
    max_prod_lines: int | None = None
    docmeta_folders: tuple[str, ...] = ("wiki",)
    docmeta_exclude: tuple[str, ...] = ()
    trace_untraced_modules: str = "off"
    trace_exclude_modules: tuple[str, ...] = ()

    def mode(self, name: str) -> str:
        """Return `block`, `warn` or `off` for a check (`layout` defaults to `block` when a layout/AES plan exists, else `off`)."""
        if name in self.modes:
            return self.modes[name]
        if name == "layout":
            return "block" if self.has_layout_plan else "off"
        return "off" if name in DEFAULT_OFF else "block"

    def explicit_mode(self, name: str) -> str | None:
        """Return the mode explicitly set in `checks:` for `name`, or None when omitted."""
        return self.modes.get(name)


def _mutation_settings(data: dict) -> tuple[str | None, object]:
    """(mutation.issue_repo, mutation.name) from lockstep.yaml's `mutation:` mapping; raises ConfigError when malformed."""
    mutation = data.get("mutation") or {}
    if not isinstance(mutation, dict):
        raise ConfigError(f"{SIDE_FILE}: mutation must be a mapping")
    issue_repo = mutation.get("issue_repo")
    if issue_repo is not None and (not isinstance(issue_repo, str) or "/" not in issue_repo):
        raise ConfigError(f"{SIDE_FILE}: mutation.issue_repo must be OWNER/NAME")
    return issue_repo, mutation.get("name")


def planning_modes(data: object) -> dict[str, str]:
    """`block`, `warn` or `off` for each of PLANNING_KEYS from a parsed lockstep.yaml; PLANNING_DEFAULT (`off`) when absent.

    Implements: ship/planning-gates-are-set-in-lockstep-yaml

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
    modes = {}
    for key in PLANNING_KEYS:
        mode = planning.get(key, PLANNING_DEFAULT)
        mode = "off" if mode is False else "block" if mode is True else mode  # YAML reads bare on/off as booleans
        if mode not in MODES:
            raise ConfigError(f"{SIDE_FILE}: planning.{key} is {mode!r}; it must be one of {', '.join(MODES)}")
        modes[key] = mode
    unknown = sorted(str(k) for k in set(planning) - set(PLANNING_KEYS) - {"validator", "skills", "project_graph"})  # read elsewhere
    if unknown:
        raise ConfigError(f"{SIDE_FILE}: planning has unknown key {unknown[0]!r}; known: {', '.join(PLANNING_KEYS)}, validator, skills, project_graph")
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
    for name, mode in modes.items():
        if name not in CHECK_NAMES:
            raise ConfigError(f"{SIDE_FILE}: checks names unknown check {name!r}; known: {', '.join(CHECK_NAMES)}")
        if mode not in MODES:
            raise ConfigError(f"{SIDE_FILE}: check {name} is {mode!r}; it must be one of {', '.join(MODES)}")
    return dict(modes)


def check_setting(repo: Path, name: str) -> str:
    """`checks.<name>` from `lockstep.yaml` on the default branch at origin, ignoring unknown sibling check names.

    Implements: ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch
    """
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc
    if data is None:
        return "off" if name in DEFAULT_OFF else "block"
    if not isinstance(data, dict):
        raise ConfigError(f"{SIDE_FILE} on the default branch must hold a mapping")
    checks = data.get("checks") or {}
    if not isinstance(checks, dict):
        raise ConfigError(f"{SIDE_FILE}: checks must map a check name to block, warn or off")
    if name not in checks:
        return "off" if name in DEFAULT_OFF else "block"
    raw = checks[name]
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES:
        raise ConfigError(f"{SIDE_FILE}: check {name} is {mode!r}; it must be one of {', '.join(MODES)}")
    return str(mode)


def _has_layout_plan(root: Path, data: dict) -> bool:
    """True when `root` has `.aes/target.yaml`, a non-empty `layout:` list, `governed:` folders, or `document_homes:`."""
    if (root / ".aes" / "target.yaml").is_file():
        return True
    return bool(data.get("layout")) or bool(data.get("governed")) or bool(data.get("document_homes"))


def _max_prod_lines(data: dict) -> int | None:
    """Optional positive integer `maintainability.max_prod_lines` from lockstep.yaml; raises ConfigError if invalid."""
    section = data.get("maintainability")
    if section is None:
        return None
    if not isinstance(section, dict):
        raise ConfigError(f"{SIDE_FILE}: maintainability must be a mapping")
    val = section.get("max_prod_lines")
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise ConfigError(f"{SIDE_FILE}: maintainability.max_prod_lines must be a positive integer")
    return val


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
        return Config(has_layout_plan=(root / ".aes" / "target.yaml").is_file())
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} is not valid YAML ({exc})") from exc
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
    issue_repo, mutation_name = _mutation_settings(data)
    max_prod_lines = _max_prod_lines(data)
    docmeta_folders, docmeta_exclude = _docmeta_settings(data)
    trace_untraced, trace_exclude = _trace_settings(data)
    return Config(
        modes=dict(modes),
        human_pattern=pattern,
        owner=str(owner) if owner is not None else None,
        likec4=(str(likec4) if str(likec4).startswith("likec4@") else f"likec4@{likec4}") if likec4 is not None else LIKEC4,
        mutation_issue_repo=issue_repo,
        mutation_name=str(mutation_name) if mutation_name is not None else None,
        planning=planning,
        has_layout_plan=_has_layout_plan(root, data),
        max_prod_lines=max_prod_lines,
        docmeta_folders=docmeta_folders,
        docmeta_exclude=docmeta_exclude,
        trace_untraced_modules=trace_untraced,
        trace_exclude_modules=trace_exclude,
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
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, errors="replace")
        return done.stdout if done.returncode == 0 else ""
    default = read("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").strip() or "origin/main"
    return read("show", f"{default}:{name}")


def copier_answer_on(repo: Path, key: str) -> bool:
    """False only when `.copier-answers.yml` on the default branch at origin says `key: false`; else True.

    Read from the default branch, never the branch being shipped, so a branch cannot turn its own gate off.

    Implements: ship/add-on-gates-switch-off-from-the-copier-answers
    """
    import re
    found = re.search(rf"^{re.escape(key)}:[ \t]*(\S+)[ \t]*$", _on_default_branch(repo, ".copier-answers.yml"), re.M)
    return not (found and found.group(1).strip("'\"").lower() == "false")


def validator_source(repo: Path) -> tuple[str, str] | None:
    """(address, branch) from `planning.validator` in lockstep.yaml on the default branch at origin, else None.

    Raises:
        ConfigError: That file is not YAML, or `planning.validator` is not a mapping of a text `repo` and optional `ref`.
    """
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE)) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc
    planning = data.get("planning") if isinstance(data, dict) else None
    setting = planning.get("validator") if isinstance(planning, dict) else None
    if setting is None:
        return None
    if (not isinstance(setting, dict) or set(setting) - {"repo", "ref"} or not isinstance(setting.get("repo"), str)
            or not isinstance(setting.get("ref", "main"), str)):
        raise ConfigError(f"{SIDE_FILE}: planning.validator must be a mapping of a text repo and an optional text ref "
                          f"(a branch), not {setting!r}")
    return setting["repo"], setting.get("ref", "main")
