"""Show what one source file must keep true: the requirements its docstrings implement, with their text and scenarios.

Status: Active read-only CLI helper; inspects one file or lists configured check modes without editing files.

Implements: check-show/project-status-and-show-are-lockstep-commands
Implements: check-show/show-prints-what-a-file-must-keep-true
Implements: check-show/status-lists-each-part-with-its-mode-and-last-gate-result

Requirement text (generated):
    check-show/project-status-and-show-are-lockstep-commands: `lockstep check project`, `lockstep
        status` and `lockstep show` SHALL be commands of the one `lockstep` tool; `project` SHALL
        take its mode (block, warn or off) from `lockstep.yaml` like the other checks, and SHALL
        read source and test folders from `[tool.lockstep]` in `pyproject.toml`, else from
        `[tool.code2check]`.
    check-show/show-prints-what-a-file-must-keep-true: `lockstep show FILE` SHALL print each
        requirement the file's docstrings implement, with its text, its scenarios and their status.
    check-show/status-lists-each-part-with-its-mode-and-last-gate-result: `lockstep status --parts`
        SHALL print one row per AES part: each commit check named in `lockstep-checks`' check list
        with its mode (`block`, `warn` or `off`, defaults as the commit checks apply them),
        `planning.gate`, `planning.one_page_plans`, and `planning.intent_check` (default `warn`),
        `planning.validator` only when `lockstep.yaml` sets it, `guard.mode` (`warn (default)` when
        unset) and any explicit `guard.*` feature modes, and `rules` and `feedback` as
        `per-repository control unavailable`. Modes SHALL be read from `lockstep.yaml` in the
        working tree with the same mode normalization as the hook, and the output SHALL say that
        ship reads the planning and `prior-art` settings from the default branch at origin. For
        `planning.gate`, `planning.one_page_plans`, `planning.intent_check`, and `prior-art` the
        last result SHALL be the outcome, time and short head of the newest record (by its `time`)
        among `planning-verdicts/*.jsonl` in ship's log folder (`$SHIP_LOG_DIR`, else
        `~/code2/.ship-logs` where `~/code2` exists, else the XDG state folder) whose `repo` is this
        repository's owner/name from origin, gate `planning gate`, `one-page plans`, `intent check`,
        or `prior-art`; every other row, and a gate with no matching record, SHALL say `no record`.
        A record line that is not JSON SHALL be skipped. `--json` SHALL print the rows as a JSON
        list. The command SHALL exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value
        the commit checks reject.
"""

from pathlib import Path

from lockstep.plumbing.openspec_io import implementers
from lockstep.plumbing.openspec_io import read_plan
from lockstep.checks_domain.status_report import report


def show(root: Path, file: Path | str) -> str:
    """Return the requirements a file implements, each with its text, symbols, scenarios and state.

    Args:
        root: Repository root.
        file: The source file, absolute or relative to root.

    Returns:
        The text to print; empty when the file implements no requirement.
    """
    root = root.resolve()
    path = Path(file) if Path(file).is_absolute() else root / file
    rel = str(path.resolve().relative_to(root))
    symbols: dict[str, list[str]] = {}
    for ident, _, symbol in implementers(root, only=path.resolve()):
        symbols.setdefault(ident, []).append(symbol)
    if not symbols:
        return ""
    result = report(root)
    text = {**read_plan(root).text, **read_plan(root, changes=True).text}
    lines = [f"{rel} implements {len(symbols)} requirement(s); test results: {result.results_note}"]
    for ident, syms in symbols.items():
        row = result.requirements.get(ident)
        lines.append(f"{ident} [{row.state if row else 'unknown ID'}] in {', '.join(syms)}")
        if ident in text:
            lines.append(f"    {text[ident]}")
        for sid, sc in result.scenarios.items():
            if sc.requirement == ident:
                lines.append(f"    scenario {sid} [{sc.state}]: {', '.join(sc.links) or 'no tests'}")
    return "\n".join(lines) + "\n"

# --- Parts summary (`lockstep status --parts`, formerly checks/parts.py) ---

import json
import os
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

from lockstep.plumbing import checks_config as config
from lockstep.plumbing.gate_records import ORIGIN_NAME

# Record `gate` names as ship writes them (ship.py, record_gate_verdict callers) -> the lockstep.yaml key.
GATES = {"planning gate": "planning.gate", "one-page plans": "planning.one_page_plans",
         "intent check": "planning.intent_check", "prior-art": "prior-art"}
NOT_BUILT = ("rules", "feedback")
NOTE = "planning.* and prior-art modes are this working tree's; ship reads them from the default branch at origin."


@dataclass(frozen=True)
class Part:
    """One row: the part, its mode (or setting), and its last recorded result."""

    part: str
    mode: str
    last: str = "no record"


def verdicts_dir() -> Path:
    """ship's planning-verdicts folder: $SHIP_LOG_DIR, else ~/code2/.ship-logs where ~/code2 exists, else XDG state.

    The same rule as ship_run.default_log_dir (re-exported by lockstep.ship, which lockstep.checks may not import;
    .importlinter).
    """
    if os.environ.get("SHIP_LOG_DIR"):
        return Path(os.environ["SHIP_LOG_DIR"]) / "planning-verdicts"
    workspace = Path.home() / "code2"
    if workspace.is_dir():
        return workspace / ".ship-logs" / "planning-verdicts"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "ship" / "logs" / "planning-verdicts"


def _repo_name(repo: Path) -> str:
    """owner/name from origin, computed as record_gate_verdict computes it; the path when there is no origin."""
    done = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    found = ORIGIN_NAME.search(done.stdout.strip()) if done.returncode == 0 else None
    return "/".join(found.groups()) if found else str(repo)


def last_results(repo_name: str, folder: Path) -> dict[str, str]:
    """`<outcome> <time> <head[:8]>` of the newest record per planning key for this repository; bad lines skipped."""
    newest: dict[str, dict] = {}
    for path in sorted(folder.glob("*.jsonl")) if folder.is_dir() else []:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = GATES.get(str(rec.get("gate"))) if isinstance(rec, dict) else None
            if key and rec.get("repo") == repo_name and str(rec.get("time", "")) >= str(newest.get(key, {}).get("time", "")):
                newest[key] = rec
    return {k: f"{r.get('outcome')} {r.get('time')} {str(r.get('head') or '')[:8]}" for k, r in newest.items()}


def parts(repo: Path) -> list[Part]:
    """The rows for `lockstep status --parts`.


    Raises:
        config.ConfigError: lockstep.yaml is not YAML or holds a value the commit checks reject.
    """
    try:
        cfg = config.load(repo)
        path = repo / config.SIDE_FILE
        data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}
    except yaml.YAMLError as exc:
        raise config.ConfigError(f"{config.SIDE_FILE} is not YAML ({exc})") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise config.ConfigError(f"{config.SIDE_FILE} cannot be read ({exc})") from exc
    planning = data.get("planning") or {}
    last = last_results(_repo_name(repo), verdicts_dir())
    rows = [Part(name, cfg.mode(name), last.get(name, "no record")) for name in config.CHECK_NAMES]
    rows += [Part(f"planning.{key}", cfg.planning[key], last.get(f"planning.{key}", "no record"))
             for key in config.PLANNING_KEYS]
    if "validator" in planning:
        rows.append(Part("planning.validator", str(planning["validator"])))
    from lockstep.plumbing.side_file import guard_mode, guard_modes
    rows.append(Part("guard.mode", guard_mode(data) or "warn (default)"))
    for key, mode in sorted(guard_modes(data).items()):
        rows.append(Part(f"guard.{key}", mode))
    rows += [Part(name, "per-repository control unavailable") for name in NOT_BUILT]
    return rows


def as_json(rows: list[Part]) -> str:
    """The rows as a JSON list of {part, mode, last}."""
    return json.dumps([asdict(r) for r in rows], indent=1)


def table(rows: list[Part]) -> str:
    """The rows as a plain-text table with the default-branch note last."""
    width = max(len(r.part) for r in rows)
    mode_w = max(len(r.mode) for r in rows)
    lines = [f"{'part':{width}}  {'mode':{mode_w}}  last result"]
    lines += [f"{r.part:{width}}  {r.mode:{mode_w}}  {r.last}" for r in rows]
    return "\n".join([*lines, "", NOTE])
