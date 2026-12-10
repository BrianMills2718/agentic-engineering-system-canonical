"""Read the commit checks' settings from `lockstep.yaml` at the repository root.

Implements: lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml,
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes,
    lockstep-checks/docmeta-folders-and-exclusions-are-configurable,
    lockstep-checks/trace-can-flag-untraced-public-source-modules,
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md

Requirement text (generated):
    lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml: `lockstep check
        <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read
        `checks:` in `lockstep.yaml` at the repository root, where each check is `block` (the
        default when absent or when there is no file), `warn` or `off`; `seams` and `mutation` SHALL
        instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan
        exists and `off` otherwise), `core-model` SHALL be `warn` when absent, and a bare YAML `on`
        SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print
        a `warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and
        exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored
        for backward compatibility, while setting a retired check name to `warn`, `block`, or any
        other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it.
        The file's `sources.human_pattern` (default `brian`), `owner` (no default) and `likec4`
        (default `1.60.0`) settings SHALL be read from the same file. `lockstep check` with no name,
        or only `--repo`, `--base` and `--json`, SHALL keep running the whole-tree plan check.
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes: `lockstep check prior-art`
        and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:`
        in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the
        repository has a `layout:`/`governed:`/`document_homes:` plan and `off` otherwise), and
        `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same
        effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed
        `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.
    lockstep-checks/docmeta-folders-and-exclusions-are-configurable: `lockstep.yaml` MAY declare
        `docmeta.folders` (a non-empty list of repository-relative folder paths, defaulting to
        `["wiki"]`) and `docmeta.exclude` (an optional list of repository-relative folder or file
        prefixes to skip). `lockstep check docmeta` SHALL apply its front matter checks (`type`,
        `status`, `last_checked`, `successor`, `source_of_truth_for`) and two-link reachability from
        `<folder>/index.md` (when that index exists, exempting `index.md`, `log.md`, and
        `README.md`) to every Markdown file under each configured folder that is not excluded.
    lockstep-checks/trace-can-flag-untraced-public-source-modules: `lockstep.yaml` MAY declare
        `trace.untraced_modules` set to `off` (default), `warn`, or `block`, and optional
        `trace.exclude_modules` glob patterns. When `trace.untraced_modules` is `warn` or `block`,
        `lockstep check trace` SHALL inspect configured Python source folders for non-private
        modules (excluding `__init__.py`, `_*.py`, and `trace.exclude_modules` matches) that define
        at least one public class or function and have zero `Implements:` lines. Under `warn`, it
        SHALL print each `untraced-module` finding as a warning and still exit 0 when no other trace
        finding exists; under `block`, any `untraced-module` finding SHALL fail `lockstep check
        trace` with exit 1.
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md: `lockstep check
        core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:`
        so existing consumer repositories receive a non-breaking adopt-when-changed warning until
        they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any
        `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>`
        (including untracked spec files). When no `AGENTS.md` exists at the repository root, or
        `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no
        `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0`
        and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt
        repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current
        Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with
        `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with
        `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or
        failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean
        `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.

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
from lockstep.gitio import default_branch

CHECK_NAMES = ("trace", "arch", "test-first", "sources", "docmeta", "project", "instructions", "changed", "suppressions",
               "prior-art", "layout", "seams", "maintainability", "mutation", "core-model")
# Checks a repository switches on itself: absent from `checks:` means off, not block.
DEFAULT_OFF = ("layout", "seams", "mutation")
# Adopt-when-changed checks defaulting to warn so existing consumer repos are not broken until they opt into block.
DEFAULT_WARN = ("core-model",)
_RETIRED_CHECKS = frozenset({"helper-reuse"})
MODES = ("block", "warn", "off")
_SIZE_MODES = ("block", "report", "off")  # maintainability.file_mode / unused_mode (Brian, 2026-12-10, "Option B")
SIDE_FILE = "lockstep.yaml"
# ship's planning gates (lockstep.yaml `planning:`), read by ship from the default branch (Lean AES v2 plan, git 786ab0cd6:docs/planning/next.goal.md).
PLANNING_KEYS = ("gate", "one_page_plans", "intent_check")
# Absent means off for legacy planning gates; intent_check defaults to warn everywhere (Brian, 2026-12-07).
PLANNING_DEFAULT = "off"
INTENT_CHECK_DEFAULT = "warn"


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
    trace_untraced_modules: str = "off"
    trace_exclude_modules: tuple[str, ...] = ()
    prototype_exempt: bool = False

    def mode(self, name: str) -> str:
        """Return `block`, `warn` or `off` for a check (`layout` defaults to `block` when a layout/AES plan exists, else `off`; `core-model` defaults to `warn`)."""
        if name in self.modes:
            return self.modes[name]
        if name == "layout":
            return "block" if self.has_layout_plan else "off"
        if name in DEFAULT_OFF:
            return "off"
        if name in DEFAULT_WARN:
            return "warn"
        return "block"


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

    Requirement text (generated):
        ship/planning-gates-are-set-in-lockstep-yaml: `ship` SHALL read `planning.gate` (the
            planning-package gate) and `planning.one_page_plans` (the one-page-plan check) from
            `lockstep.yaml` on the default branch at `origin`, never from the branch being shipped.
            Each SHALL be `block`, `warn` or `off`, a bare YAML `true` meaning `block` and `false`
            meaning `off`; an absent file, section or key SHALL mean `off`. A gate SHALL be off when
            either this setting or the `.copier-answers.yml` key says off, and the printed and
            logged line SHALL name the file that said so (`ship: planning gate: off (lockstep.yaml
            planning.gate: off)`). Under `warn`, a plan verdict (a validator rejection, a missing
            planning package, an incomplete one-page plan or a plan-list refusal) SHALL print and
            log `ship: warning: <gate>: <reason>; not refused (lockstep.yaml planning.<key>: warn)`
            and the merge SHALL go on, while a validator that cannot be fetched or cannot run SHALL
            still refuse. Any other value SHALL refuse the merge naming the value, with nothing
            pushed. The prior-art check is configured separately via `checks.prior-art` in
            `lockstep.yaml`.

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
        default = INTENT_CHECK_DEFAULT if key == "intent_check" else PLANNING_DEFAULT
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
    """`checks.<name>` from `lockstep.yaml` on the default branch at origin, ignoring unknown sibling check names.

    Implements: ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch

    Requirement text (generated):
        ship/ship-prior-art-gate-obeys-checks-prior-art-from-the-default-branch: `ship` MUST read
            `checks.prior-art` from `lockstep.yaml` on the default branch at `origin` (defaulting to
            `block`, tolerating unknown sibling check names written by newer Lockstep versions) and
            record each run's verdict in `planning-verdicts/` (shown by `lockstep status --parts`):
            `off` MUST skip the prior-art check, `warn` MUST run it and merge with a warning when a
            change lacks a valid record (still refusing when the check tool itself cannot run), and
            `block` MUST refuse merges with missing or invalid prior-art records.
    """
    try:
        data = yaml.safe_load(_on_default_branch(repo, SIDE_FILE))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{SIDE_FILE} on the default branch is not YAML ({exc})") from exc
    if data is None:
        return "off" if name in DEFAULT_OFF else ("warn" if name in DEFAULT_WARN else "block")
    if not isinstance(data, dict):
        raise ConfigError(f"{SIDE_FILE} on the default branch must hold a mapping")
    checks = data.get("checks") or {}
    if not isinstance(checks, dict):
        raise ConfigError(f"{SIDE_FILE}: checks must map a check name to block, warn or off")
    if name not in checks:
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
    proto = data.get("prototype_exempt", False)
    if not isinstance(proto, bool):
        raise ConfigError(f"{SIDE_FILE}: prototype_exempt must be true or false, not {proto!r}")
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
        addons=_addon_budget(data),
        total_mode=_size_settings(data)["total_mode"],
        addons_mode=_size_settings(data)["addons_mode"],
        docmeta_folders=docmeta_folders,
        docmeta_exclude=docmeta_exclude,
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
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, errors="replace")
        return done.stdout if done.returncode == 0 else ""
    return read("show", f"{default_branch(repo)}:{name}")


def copier_answer_on(repo: Path, key: str) -> bool:
    """False only when `.copier-answers.yml` on the default branch at origin says `key: false`; else True.

    Read from the default branch, never the branch being shipped, so a branch cannot turn its own gate off.

    Implements: ship/add-on-gates-switch-off-from-the-copier-answers

    Requirement text (generated):
        ship/add-on-gates-switch-off-from-the-copier-answers: `scripts/ship.py` SHALL read the keys
            `ship_planning_gate` and `ship_one_page_plans` from `.copier-answers.yml` on the default
            branch at `origin` (never from the branch being shipped, so a branch cannot turn its own
            gate off), reading each as a top-level `key: value` line. When a key's value is `false`
            (any letter case), ship SHALL skip that gate (the whole planning gate with its
            plan-repair and upkeep exceptions, or the one-page-plan check) and print and log `ship:
            planning gate: off (.copier-answers.yml ship_planning_gate: false)` or `ship: one-page
            plans: off (.copier-answers.yml ship_one_page_plans: false)`. A missing file, a missing
            key or any other value SHALL leave the gate on. The prior-art check is governed by
            `checks.prior-art` in `lockstep.yaml` (defaulting to `block`), not
            `.copier-answers.yml`.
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
