"""Read the commit checks' settings from `lockstep.yaml` at the repository root (`yaml.safe_load`; nothing executed)."""

from dataclasses import dataclass, field
from pathlib import Path

from lockstep.contracts import (ConfigError, DEFAULT_DOCS_LINK_ROOTS, DEFAULT_DOCS_REQUIRED_FILES,
                                DEFAULT_HUMAN_PATTERN, GENERATED_DIRS, LIKEC4, SIDE_FILE)
from lockstep.plumbing.config_io import (
    PROFILES as PROFILES,
    load_default_branch_yaml,
    load_lockstep_yaml,
    parse_profile as parse_profile,
)


@dataclass(frozen=True)
class CheckSpec:
    """Single source of truth for one commit check's defaults, pre-push membership, and verify gate metadata."""

    name: str
    lean_on: bool = False
    full_default: str = "block"
    pre_push: bool = True
    verify_prefixes: tuple[str, ...] = ()
    verify_base: bool = False
    verify_tail: int = 20


CHECK_SPECS: tuple[CheckSpec, ...] = (
    CheckSpec("trace"),
    CheckSpec("arch", lean_on=True, pre_push=False, verify_prefixes=("RESULT arch-check ", "arch: skipped (off)")),
    CheckSpec("test-first", pre_push=False, verify_prefixes=("RESULT test-first ", "test-first: skipped (off)"), verify_base=True),
    CheckSpec("sources", verify_prefixes=("RESULT sources ", "sources: skipped (off)")),
    CheckSpec("docmeta", verify_prefixes=("docmeta: ", "docmeta: skipped (off)")),
    CheckSpec("docs", lean_on=True, full_default="off", verify_prefixes=("RESULT docs ", "docs: skipped (off)")),
    CheckSpec("project", lean_on=True, pre_push=False),
    CheckSpec("instructions"),
    CheckSpec("changed", verify_prefixes=("RESULT changed ", "changed: skipped (off)"), verify_base=True),
    CheckSpec("suppressions", verify_prefixes=("RESULT suppressions ", "suppressions: skipped (off)"), verify_base=True),
    CheckSpec("truncations", full_default="off", verify_prefixes=("RESULT truncations ", "truncations: skipped (off)"), verify_base=True),
    CheckSpec("prior-art"),
    CheckSpec("layout", lean_on=True, full_default="off", pre_push=False),
    CheckSpec("seams", full_default="off", verify_prefixes=("RESULT seams ", "seams: skipped (off)"), verify_tail=30),
    CheckSpec("maintainability", lean_on=True, verify_prefixes=("RESULT maintainability ", "maintainability: skipped (off)"), verify_base=True, verify_tail=30),
    CheckSpec("core-model", full_default="warn", verify_prefixes=("RESULT core-model ", "core-model: skipped (off)"), verify_base=True),
)
CHECK_NAMES = tuple(spec.name for spec in CHECK_SPECS)
LEAN_ON = frozenset(spec.name for spec in CHECK_SPECS if spec.lean_on)
DEFAULT_OFF = tuple(spec.name for spec in CHECK_SPECS if spec.full_default == "off")
DEFAULT_WARN = tuple(spec.name for spec in CHECK_SPECS if spec.full_default == "warn")
PRE_PUSH_CHECKS = tuple(spec.name for spec in CHECK_SPECS if spec.pre_push)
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
class BannedImportRule:
    """One configurable `maintainability.banned_imports` rule forbidding modules inside target folders."""

    folders: tuple[str, ...]
    modules: tuple[str, ...]
    allow: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class SubsystemSpec:
    """One configurable `maintainability.subsystems` anti-sprawl contract and simplification checkpoint."""
    path: str; contract: str; max_commits: int = 15; max_net_lines: int = 1500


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
    check_human_followups: bool = True
    check_spec_trace_active: bool = True
    check_glossary_coverage: bool = True
    glossary_path: str = ""
    glossary_exclude: tuple[str, ...] = ()
    clean_folders: dict[str, tuple[str, ...]] = field(default_factory=dict)


@dataclass(frozen=True)
class Config:
    """The commit checks' settings with defaults filled in."""

    profile: str = "full"
    modes: dict[str, str] = field(default_factory=dict)
    human_pattern: str = DEFAULT_HUMAN_PATTERN
    owner: str | None = None
    likec4: str = LIKEC4
    planning: dict[str, str] = field(default_factory=lambda: {k: (INTENT_CHECK_DEFAULT if k == "intent_check" else PLANNING_DEFAULT) for k in PLANNING_KEYS})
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
    trace_off_reason: str = ""
    trace_specs: dict[str, str] = field(default_factory=dict)
    prototype_exempt: bool = False
    banned_imports: tuple[BannedImportRule, ...] = ()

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


def planning_modes(data: object) -> dict[str, str]:
    """`block`, `warn` or `off` for each of PLANNING_KEYS from a parsed lockstep.yaml; raises ConfigError if malformed."""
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
    data = load_default_branch_yaml(repo)
    if not data:
        return "off" if name in DEFAULT_OFF else ("warn" if name in DEFAULT_WARN else "block")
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
    """`maintainability` modes, direct_openrouter_mode/allow, max_file_bytes, estimate_ratio; ConfigError if invalid."""
    sec = data.get("maintainability") or {}
    addons: dict = sec["addons"] if isinstance(sec.get("addons"), dict) else {}
    raw_or, raw_allow = sec.get("direct_openrouter_mode", "block"), sec.get("direct_openrouter_allow", [])
    if not isinstance(raw_allow, list) or not all(isinstance(p, str) and p.strip() for p in raw_allow):
        raise ConfigError(f"{SIDE_FILE}: maintainability.direct_openrouter_allow must be a list of path prefixes")
    raw_sub_mode = sec.get("subsystem_mode", "block")
    out = {"total_mode": sec.get("total_mode", "block"), "addons_mode": addons.get("mode", "block"),
           "file_mode": sec.get("file_mode", "block"), "unused_mode": sec.get("unused_mode", "report"),
           "direct_openrouter_mode": "off" if raw_or is False else ("block" if raw_or is True else raw_or),
           "direct_openrouter_allow": tuple(p.strip().lstrip("./") for p in raw_allow),
           "subsystem_mode": "off" if raw_sub_mode is False else ("block" if raw_sub_mode is True else raw_sub_mode),
           "subsystems": _subsystem_specs(sec),
           "max_file_bytes": sec.get("max_file_bytes"), "estimate_ratio": sec.get("estimate_ratio", 1.5)}
    for key, allowed in (("total_mode", ("report", "block")), ("addons_mode", ("report", "block")),
                         ("file_mode", _SIZE_MODES), ("unused_mode", _SIZE_MODES), ("direct_openrouter_mode", _SIZE_MODES),
                         ("subsystem_mode", _SIZE_MODES)):
        if out[key] not in allowed:
            label = "addons.mode" if key == "addons_mode" else key
            raise ConfigError(f"{SIDE_FILE}: maintainability.{label} must be one of {allowed}, got {out[key]!r}")
    fb, ratio = out["max_file_bytes"], out["estimate_ratio"]
    if fb is not None and (isinstance(fb, bool) or not isinstance(fb, int) or fb <= 0):
        raise ConfigError(f"{SIDE_FILE}: maintainability.max_file_bytes must be a positive integer")
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or ratio <= 0:
        raise ConfigError(f"{SIDE_FILE}: maintainability.estimate_ratio must be a positive number")
    return out


_SUBSYSTEM_KEYS = frozenset({"path", "contract", "max_commits_since_simplification", "max_net_lines_since_simplification"})


def _subsystem_specs(sec: dict) -> tuple[SubsystemSpec, ...]:
    """Parse optional `maintainability.subsystems` anti-sprawl contract entries; raises ConfigError if invalid."""
    raw = sec.get("subsystems")
    if raw is None: return ()
    if not isinstance(raw, list): raise ConfigError(f"{SIDE_FILE}: maintainability.subsystems must be a list")
    specs: list[SubsystemSpec] = []
    for idx, e in enumerate(raw):
        lbl = f"maintainability.subsystems[{idx}]"
        if not isinstance(e, dict) or (unknown := sorted(str(k) for k in set(e) - _SUBSYSTEM_KEYS)):
            raise ConfigError(f"{SIDE_FILE}: {lbl} invalid mapping or unknown key {unknown[0] if isinstance(e, dict) else e!r}")
        path, contract = str(e.get("path") or "").strip().strip("/"), str(e.get("contract") or f"{str(e.get('path') or '').strip().strip('/')}/SYSTEM.yaml").strip().lstrip("./")
        mc, ml = e.get("max_commits_since_simplification", 15), e.get("max_net_lines_since_simplification", 1500)
        if not path or any(Path(p).is_absolute() or ".." in Path(p).parts for p in (path, contract)) or any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in (mc, ml)):
            raise ConfigError(f"{SIDE_FILE}: {lbl} requires relative path/contract and positive int checkpoint limits")
        specs.append(SubsystemSpec(path=path, contract=contract, max_commits=mc, max_net_lines=ml))
    return tuple(specs)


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


_BANNED_KEYS = frozenset({"folders", "modules", "allow", "reason"})


def _valid_module_names(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{SIDE_FILE}: {label} must be a non-empty list of Python module names")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip() or not all(p.isidentifier() for p in item.strip().split(".")):
            raise ConfigError(f"{SIDE_FILE}: {label} entry {item!r} must be a valid Python module name")
        out.append(item.strip())
    return tuple(out)


def _banned_imports(data: dict) -> tuple[BannedImportRule, ...]:
    raw = (data.get("maintainability") or {}).get("banned_imports")
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ConfigError(f"{SIDE_FILE}: maintainability.banned_imports must be a list of rules")
    rules: list[BannedImportRule] = []
    for idx, entry in enumerate(raw):
        label = f"maintainability.banned_imports[{idx}]"
        if not isinstance(entry, dict):
            raise ConfigError(f"{SIDE_FILE}: {label} must be a mapping")
        if unknown := sorted(str(k) for k in set(entry) - _BANNED_KEYS):
            raise ConfigError(f"{SIDE_FILE}: {label} has unknown key {unknown[0]!r}; known: {', '.join(sorted(_BANNED_KEYS))}")
        folders = _rel_str_list(entry.get("folders"), f"{label}.folders")
        modules = _valid_module_names(entry.get("modules"), f"{label}.modules")
        allow = _rel_str_list(entry["allow"], f"{label}.allow", allow_empty=True) if "allow" in entry else ()
        reason = entry.get("reason", "")
        if not isinstance(reason, str):
            raise ConfigError(f"{SIDE_FILE}: {label}.reason must be a string")
        rules.append(BannedImportRule(folders, modules, allow, reason.strip()))
    return tuple(rules)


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


_DOCS_KEYS = frozenset({"repo_kind", "required_files", "architecture_allow_extra", "decisions_allow_extra", "clean_folders", "check_links", "link_roots", "require_status", "require_status_review", "check_human_followups", "check_spec_trace_active", "check_glossary_coverage", "glossary_path", "glossary_exclude"})
_REPO_KINDS = ("software", "research")


def parse_docs_settings(data: dict) -> DocsConfig:
    """Validate and return the `docs:` section of `lockstep.yaml`, filling defaults when absent."""
    sec = data.get("docs")
    if sec is None: return DocsConfig()
    if not isinstance(sec, dict): raise ConfigError(f"{SIDE_FILE}: docs must be a mapping")
    if unk := sorted(str(k) for k in set(sec) - _DOCS_KEYS): raise ConfigError(f"{SIDE_FILE}: docs has unknown key {unk[0]!r}; known: {', '.join(sorted(_DOCS_KEYS))}")
    kind = sec.get("repo_kind", "software")
    if not isinstance(kind, str) or kind not in _REPO_KINDS: raise ConfigError(f"{SIDE_FILE}: docs.repo_kind must be one of {', '.join(_REPO_KINDS)}, got {kind!r}")
    lists = {k: (_rel_str_list(sec[k], f"docs.{k}", allow_empty=True) if k in sec else d) for k, d in (("required_files", DEFAULT_DOCS_REQUIRED_FILES), ("architecture_allow_extra", ()), ("decisions_allow_extra", ()), ("link_roots", DEFAULT_DOCS_LINK_ROOTS), ("glossary_exclude", ()))}
    flags = {k: sec.get(k, d) for k, d in (("check_links", True), ("require_status", True), ("require_status_review", False), ("check_human_followups", True), ("check_spec_trace_active", True), ("check_glossary_coverage", True))}
    for k, v in flags.items():
        if not isinstance(v, bool): raise ConfigError(f"{SIDE_FILE}: docs.{k} must be true or false, got {v!r}")
    gpath = sec.get("glossary_path", "")
    if not isinstance(gpath, str) or (gpath.strip() and (Path(gpath).is_absolute() or ".." in Path(gpath).parts)): raise ConfigError(f"{SIDE_FILE}: docs.glossary_path must be a repository-relative path, got {gpath!r}")
    raw_cf, clean_folders = sec.get("clean_folders", {}), {}
    if not isinstance(raw_cf, dict): raise ConfigError(f"{SIDE_FILE}: docs.clean_folders must be a mapping of folder -> allowed patterns")
    for folder, pats in raw_cf.items():
        f_key = _rel_str_list([folder], "docs.clean_folders")[0]
        clean_folders[f_key] = _rel_str_list(pats, f"docs.clean_folders[{folder!r}]", allow_empty=True)
    return DocsConfig(kind, lists["required_files"], lists["architecture_allow_extra"], lists["decisions_allow_extra"], flags["check_links"], lists["link_roots"], flags["require_status"], flags["require_status_review"], flags["check_human_followups"], flags["check_spec_trace_active"], flags["check_glossary_coverage"], gpath.strip().rstrip("/"), lists["glossary_exclude"], clean_folders)


def validate_generated_dir(data: dict) -> str | None:
    """Validate optional `generated_dir` in `lockstep.yaml` (`docs/generated` or `generated`), else raise ConfigError."""
    raw = data.get("generated_dir")
    if raw is None: return None
    cleaned = raw.strip().strip("/") if isinstance(raw, str) else ""
    if cleaned not in GENERATED_DIRS: raise ConfigError(f"{SIDE_FILE}: generated_dir must be one of {', '.join(GENERATED_DIRS)}, got {raw!r}")
    return cleaned


def _trace_settings(data: dict) -> tuple[str, tuple[str, ...], str, dict[str, str]]:
    """Return `(trace.untraced_modules, trace.exclude_modules, trace.off_reason, trace.specs)` from lockstep.yaml."""
    sec = data.get("trace")
    if sec is None: return "off", (), "", {}
    if not isinstance(sec, dict): raise ConfigError(f"{SIDE_FILE}: trace must be a mapping")
    if unk := sorted(str(k) for k in set(sec) - {"untraced_modules", "exclude_modules", "off_reason", "specs"}):
        raise ConfigError(f"{SIDE_FILE}: trace has unknown key {unk[0]!r}; known: untraced_modules, exclude_modules, off_reason, specs")
    raw = sec.get("untraced_modules", "off")
    mode = "off" if raw is False else "block" if raw is True else raw
    if mode not in MODES: raise ConfigError(f"{SIDE_FILE}: trace.untraced_modules is {mode!r}; it must be one of {', '.join(MODES)}")
    excl = _rel_str_list(sec["exclude_modules"], "trace.exclude_modules", allow_empty=True) if "exclude_modules" in sec else ()
    reason = sec.get("off_reason", "")
    if reason is not None and (not isinstance(reason, str) or ("off_reason" in sec and not reason.strip())):
        raise ConfigError(f"{SIDE_FILE}: trace.off_reason must be a non-empty string")
    raw_specs, specs = sec.get("specs"), {}
    if raw_specs is not None:
        if not isinstance(raw_specs, dict): raise ConfigError(f"{SIDE_FILE}: trace.specs must be a mapping")
        for cap, sm in raw_specs.items():
            sm_val = "off" if sm is False else "block" if sm is True else sm
            if not isinstance(cap, str) or not cap.strip() or sm_val not in MODES:
                raise ConfigError(f"{SIDE_FILE}: trace.specs[{cap!r}] must map a spec name to {', '.join(MODES)}")
            specs[cap.strip()] = str(sm_val)
    return str(mode), excl, (reason or "").strip(), specs


def silent_trace_off_issue(root: Path) -> str | None:
    """Return an actionable message when `openspec/specs/` exists while `checks.trace` is silently `off`."""
    specs = root / "openspec" / "specs"
    n = sum(1 for _ in specs.glob("*/spec.md")) if specs.is_dir() else 0
    if n == 0 or not (root / SIDE_FILE).is_file(): return None
    try: cfg = load(root)
    except ConfigError: return None
    if cfg.mode("trace") == "off" and not cfg.trace_off_reason:
        return f"openspec/specs/ has {n} spec(s) while checks.trace is off with no trace.off_reason; set `checks.trace: block` or `trace: {{off_reason: \"...\"}}` in {SIDE_FILE}"
    return None


def load(root: Path) -> Config:
    """Read commit-check settings from `root/lockstep.yaml`, filling defaults or raising ConfigError."""
    data = load_lockstep_yaml(root)
    if data is None: return Config(has_layout_plan=False)
    prof, modes = parse_profile(data), check_modes(data)
    sources = data.get("sources") or {}
    if not isinstance(sources, dict): raise ConfigError(f"{SIDE_FILE}: sources must be a mapping")
    pattern = sources.get("human_pattern", DEFAULT_HUMAN_PATTERN)
    if not isinstance(pattern, str) or not pattern: raise ConfigError(f"{SIDE_FILE}: sources.human_pattern must be a non-empty regex string")
    owner, likec4 = data.get("owner"), data.get("likec4")
    docmeta_folders, docmeta_exclude = _docmeta_settings(data)
    docs_cfg = parse_docs_settings(data)
    validate_generated_dir(data)
    trace_untraced, trace_exclude, trace_off_reason, trace_specs = _trace_settings(data)
    proto = data.get("prototype_exempt", False)
    if not isinstance(proto, bool): raise ConfigError(f"{SIDE_FILE}: prototype_exempt must be true or false, not {proto!r}")
    sizes = _size_settings(data)
    return Config(
        profile=prof, modes=dict(modes), human_pattern=pattern, owner=str(owner) if owner is not None else None,
        likec4=(str(likec4) if str(likec4).startswith("likec4@") else f"likec4@{likec4}") if likec4 is not None else LIKEC4,
        planning=planning_modes(data), has_layout_plan=_has_layout_plan(root, data), max_prod_lines=_max_prod_lines(data),
        addons=_addon_budget(data), total_mode=sizes["total_mode"], addons_mode=sizes["addons_mode"],
        docmeta_folders=docmeta_folders, docmeta_exclude=docmeta_exclude, docs=docs_cfg,
        trace_untraced_modules=trace_untraced, trace_exclude_modules=trace_exclude, trace_off_reason=trace_off_reason,
        trace_specs=trace_specs, prototype_exempt=proto, banned_imports=_banned_imports(data),
    )


def planning_setting(repo: Path, key: str) -> str:
    """`planning.<key>` from `lockstep.yaml` on origin's default branch (never the branch being shipped)."""
    return planning_modes(load_default_branch_yaml(repo))[key]


