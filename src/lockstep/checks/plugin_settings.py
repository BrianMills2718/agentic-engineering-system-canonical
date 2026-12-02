"""`planning.skills`: the Company Planning plugin keys in a repository's `.claude/settings.json`.

`lockstep init` calls `merge` (wrote, skipped or conflict; never overwrites another source or an opt-out `false`);
`lockstep check project` calls `drift` (refusals and warnings). Neither touches the network or `~/.codex/`; Codex has no
per-repository plugin config, so init only prints `codex_commands`.

Implements: lockstep-init/init-writes-the-company-planning-plugin-keys-when-planning-skills-is-on, lockstep-projection/the-project-check-reports-company-planning-plugin-drift
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import NamedTuple

import yaml

MARKETPLACE = "inside-success"
PLUGIN = f"company-planning@{MARKETPLACE}"
SETTINGS = ".claude/settings.json"
SIDE_FILE = "lockstep.yaml"
MODES = ("block", "warn", "off")
INSTALL_LINE = f"claude plugin install {PLUGIN} --scope project"
AGENTS_HEADING = "## Company Planning plugin"
_REPO = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+$")


class Setting(NamedTuple):
    mode: str  # block, warn or off
    marketplace: str | None  # GitHub owner/repo of the marketplace, None when off and unset


def _skills_line(text: str) -> int | None:
    """The 1-based line of `planning.skills` in lockstep.yaml text, or None."""
    try:
        node = yaml.compose(text)
    except yaml.YAMLError:
        return None
    for path in ("planning", "skills"):
        if not isinstance(node, yaml.MappingNode):
            return None
        found = [(k, v) for k, v in node.value if getattr(k, "value", None) == path]
        if not found:
            return None
        key, node = found[0]
    return key.start_mark.line + 1


def read_setting(text: str) -> tuple[Setting, str | None]:
    """The `planning.skills` setting in lockstep.yaml text and its problem (None when sound).

    Absent means off. A bare `false`/`off` means off; otherwise it must be a mapping with `mode` (block, warn or off,
    bare true/false as elsewhere) and `marketplace` (`owner/repo`, required unless off).
    """
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError:
        return Setting("off", None), None  # the side-file check names unreadable YAML
    planning = data.get("planning") if isinstance(data, dict) else None
    raw = planning.get("skills") if isinstance(planning, dict) else None
    off = Setting("off", None)
    if raw is None or raw is False or raw == "off":
        return off, None
    where = f"planning.skills ({SIDE_FILE} line {_skills_line(text)})"
    if not isinstance(raw, dict):
        return off, f"{where}: must be a mapping {{mode: block|warn|off, marketplace: OWNER/REPO}}, not {raw!r}"
    unknown = sorted(str(k) for k in set(raw) - {"mode", "marketplace"})
    if unknown:
        return off, f"{where}: unknown key {unknown[0]!r}; it holds only mode and marketplace"
    mode = raw.get("mode", "off")
    mode = "off" if mode is False else "block" if mode is True else mode
    if mode not in MODES:
        return off, f"{where}: mode is {mode!r}; it must be one of {', '.join(MODES)}"
    market = raw.get("marketplace")
    if market is None:
        if mode != "off":
            return off, f"{where}: marketplace is missing; name the GitHub OWNER/REPO of the Company Planning marketplace"
        return off, None
    if not isinstance(market, str) or not _REPO.match(market):
        return off, f"{where}: marketplace is {market!r}; it must be a GitHub OWNER/REPO such as Inside-Success/company-planning"
    return Setting(str(mode), market), None


def setting(root: Path) -> Setting:
    """The setting in `root/lockstep.yaml` (working tree); off when the file is absent.

    Raises:
        ValueError: The value is not usable (`read_setting`'s problem, with its line).
    """
    path = root / SIDE_FILE
    if not path.is_file():
        return Setting("off", None)
    found, problem = read_setting(path.read_text(encoding="utf-8"))
    if problem:
        raise ValueError(problem)
    return found


def wanted(marketplace: str) -> dict:
    """The two keys `.claude/settings.json` must hold for `marketplace` (GitHub owner/repo)."""
    return {"extraKnownMarketplaces": {MARKETPLACE: {"source": {"source": "github", "repo": marketplace}}},
            "enabledPlugins": {PLUGIN: True}}


def _compare(data: dict, marketplace: str) -> tuple[list[str], list[str]]:
    """(missing, conflicts) for parsed settings: each a dotted key, conflicts with what was found."""
    missing: list[str] = []
    conflicts: list[str] = []
    markets = data.get("extraKnownMarketplaces")
    entry = markets.get(MARKETPLACE) if isinstance(markets, dict) else None
    if entry is None:
        missing.append(f"extraKnownMarketplaces.{MARKETPLACE}")
    else:
        source = entry.get("source") if isinstance(entry, dict) else None
        ok = (isinstance(source, dict) and source.get("source") == "github"
              and str(source.get("repo", "")).lower() == marketplace.lower())
        if not ok:
            conflicts.append(f"extraKnownMarketplaces.{MARKETPLACE} names another source ({json.dumps(source)}),"
                             f" not github {marketplace}")
    plugins = data.get("enabledPlugins")
    value = plugins.get(PLUGIN) if isinstance(plugins, dict) else None
    if value is None:
        missing.append(f"enabledPlugins.{PLUGIN}")
    elif value is not True:
        why = " (opted out)" if value is False else ""
        conflicts.append(f"enabledPlugins.{PLUGIN} is {json.dumps(value)}{why}")
    return missing, conflicts


def _load(path: Path) -> dict:
    """Parsed settings (empty when absent). Raises ValueError when not a JSON object."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))  # json.JSONDecodeError is a ValueError
    if not isinstance(data, dict):
        raise ValueError(f"{SETTINGS} must hold a JSON object")
    return data


def _source_conflict(conflicts: list[str]) -> bool:
    """True when `extraKnownMarketplaces.inside-success` names another source than the setting."""
    return any(c.startswith(f"extraKnownMarketplaces.{MARKETPLACE}") for c in conflicts)


def merge(path: Path, wanted_setting: Setting) -> tuple[str, list[str]]:
    """Add the missing plugin keys to the settings file at `path`, keeping every other key.

    Returns:
        (`wrote` | `skipped` | `conflict`, notes). A conflicting value is never overwritten and is named in the notes;
        a missing key beside it is still added, except `enabledPlugins` while the marketplace names another source. Under `off` nothing is read or written (`skipped`).

    Raises:
        ValueError: The file is not a JSON object.
    """
    if wanted_setting.mode == "off" or not wanted_setting.marketplace:
        return "skipped", []
    data = _load(path)
    missing, conflicts = _compare(data, wanted_setting.marketplace)
    keys = wanted(wanted_setting.marketplace)
    if _source_conflict(conflicts):  # not turned on from another source
        missing = [m for m in missing if not m.startswith("enabledPlugins.")]
    for dotted in missing:
        section, key = dotted.split(".", 1)
        block = data.get(section)
        if not isinstance(block, dict):
            block = data[section] = {}
        block[key] = keys[section][key]
    if missing:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    if conflicts:
        return "conflict", [f"{c}; left as it is" for c in conflicts]
    return ("wrote" if missing else "skipped"), [f"added {m}" for m in missing]


def drift(root: Path) -> tuple[list[str], list[str]]:
    """(refusals, warnings) for `lockstep check project`: `.claude/settings.json` against `planning.skills`.

    A bad setting is a refusal naming its line. A missing key refuses under block and warns under warn; a conflict
    only warns, and a source conflict hides the missing `enabledPlugins` line; off looks at nothing.
    """
    path = root / SIDE_FILE
    if not path.is_file():
        return [], []
    found, problem = read_setting(path.read_text(encoding="utf-8"))
    if problem:
        return [problem], []
    if found.mode == "off" or not found.marketplace:
        return [], []
    fix = "; run: lockstep init"
    try:
        data = _load(root / SETTINGS)
    except ValueError as err:
        return [f"planning.skills: {SETTINGS} is not a JSON object ({err}){fix}"], []
    missing, conflicts = _compare(data, found.marketplace)
    if _source_conflict(conflicts):  # init withholds enabledPlugins until the source is fixed; the warning says so
        missing = [m for m in missing if not m.startswith("enabledPlugins.")]
    lines = [f"planning.skills: {SETTINGS} has no {m}{fix}" for m in missing]
    warnings = [f"planning.skills: {SETTINGS} {c}; lockstep init leaves it as it is (change it by hand, or run"
                f" lockstep init after removing it)" for c in conflicts]
    if found.mode == "block":
        return lines, warnings
    return [], lines + warnings


def codex_commands(marketplace: str) -> list[str]:
    """Register the selected Git marketplace and install the plugin in Codex."""
    return [f"codex plugin marketplace add {marketplace}", f"codex plugin add {PLUGIN}"]


def agents_note(path: Path) -> str:
    """Add the per-clone install line to an existing, non-symlinked AGENTS.md once.

    Returns:
        `wrote`, `skipped` (already there) or `absent` (no file, or a symlink to another repository's source).
    """
    if path.is_symlink() or not path.is_file():
        return "absent"
    text = path.read_text(encoding="utf-8")
    if INSTALL_LINE in text:
        return "skipped"
    note = (f"\n{AGENTS_HEADING}\n\nThis repository's agents use the Company Planning skills (`planning.skills` in"
            f" `lockstep.yaml`). Once per clone, if the `inside-success` marketplace is absent, use the"
            f" registration command shown by `lockstep init`. Then run `{INSTALL_LINE}`. For Codex, run"
            f" `lockstep init` to see the Git marketplace and installation commands.\n")
    path.write_text(text + ("" if text.endswith("\n") else "\n") + note, encoding="utf-8")
    return "wrote"
