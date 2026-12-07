"""`lockstep init [--repo PATH] [--owner NAME] [--source URL]`: install Lockstep in a repository.

Implements: lockstep-guard/init-installs-lockstep-in-a-repository-without-overwriting
Implements: lockstep-guard/installed-files-name-no-machine-and-read-their-settings-from-lockstep-yaml
Implements: lockstep-guard/init-upgrades-its-own-old-hook-command-only-where-lockstep-yaml-sets-the-guard
Implements: lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start
Implements: lockstep-guard/sessionstart-hook-provides-configurable-orientation-and-stale-checkout-warning
Implements: lockstep-guard/fresh-and-initialized-repositories-start-with-a-default-max-prod-lines-budget
Implements: lockstep-guard/fresh-template-agents-md-seeds-core-model-and-auto-synced-openspec-index

Requirement text (generated):
    lockstep-guard/init-installs-lockstep-in-a-repository-without-overwriting: `lockstep init` SHALL
        write, for each of these that is absent, `lockstep.yaml` (setting `generated_wiki: true`,
        `file_index: true`, a `checks:` map setting every commit check to `block` — including
        `layout: block` so its `document_homes:` and `research/` wall are enforced immediately —
        except the opt-in checks `seams` and `mutation` set to `off` and `core-model` set to `warn`
        with a comment saying what each does, `maintainability.max_prod_lines`, `owner`,
        `sources.human_pattern`, a `planning:` section setting `gate` and `one_page_plans` to `off`
        and `intent_check` to `warn` with comments saying what each does, a `guard:` section setting
        `mode: warn` and `derived_targets: block` with a comment saying what each does, and standard
        `document_homes:` covering the adopted `wiki_methodology` concern roots without forcing
        `layout:` rows), `wiki/index.md` as the navigational front door when absent, a Claude Code
        hook config in `.claude/settings.json`, a Codex hook config in `.codex/hooks.json`, neither
        setting `PCW_MODE`, Antigravity hooks in `.agents/hooks.json`, a `lockstep` `pre-push`
        command in `lefthook.yml` (keeping `pre-commit` free of slow Lockstep checks and migrating
        `init`'s own exact earlier generated `pre-commit` `lockstep` command to `pre-push`), and
        `.lockstep/` in `.gitignore`. When git's `core.hooksPath` is configured to a folder that
        overrides `lefthook.yml`, `lockstep init` SHALL print an explicit note warning that
        `lefthook.yml` hooks may not fire until `core.hooksPath` is reconciled. It SHALL print one
        line per file it wrote or skipped, SHALL leave an existing `lockstep.yaml` and
        `wiki/index.md` unchanged, SHALL add its hooks to existing settings or hooks files without
        removing other keys, and a second run SHALL change nothing.
    lockstep-guard/installed-files-name-no-machine-and-read-their-settings-from-lockstep-yaml: Files
        `lockstep init` writes SHALL contain no absolute path and no `/home/`; the hook commands
        SHALL install Lockstep from a pinned git address (`@<commit-sha-or-tag>`) with `uvx` by
        default (resolving the installed package's PEP 610 `direct_url.json` git commit ID when
        installed from the canonical git repository, else a pinned canonical commit or release tag,
        with `--source` overriding). `--owner` SHALL set `owner:` in `lockstep.yaml`, else the owner
        of the git `origin` remote, else a placeholder. `--human-pattern` SHALL set
        `sources.human_pattern`, else the checks' own default. The checks SHALL read their modes,
        `owner` and `sources.human_pattern` from `lockstep.yaml`, so a file copied from one
        repository works in another.
    lockstep-guard/init-upgrades-its-own-old-hook-command-only-where-lockstep-yaml-sets-the-guard:
        When a settings or hooks file holds the edit-guard command an earlier `lockstep init` wrote
        (exactly `PCW_MODE=block uvx --from <source> lockstep-hook`, with its client prefix or
        suffix), `lockstep init` SHALL rewrite that command to the current one when the repository's
        `lockstep.yaml` has a `guard:` section that sets `mode`, and SHALL otherwise leave it
        unchanged and print a line saying to add `guard: {mode: block}` to `lockstep.yaml` and run
        `lockstep init` again. Any other Lockstep hook command SHALL be left unchanged.
    lockstep-guard/antigravity-cli-hooks-run-lockstep-guard-refresh-and-session-start:
        `lockstep-hook --client antigravity` and `lockstep refresh --client antigravity` SHALL
        translate Antigravity's camelCase `toolCall` payloads (`edit_file`, `write_file`,
        `replace_file_content`, `multi_replace_file_content`, `write_to_file`, `run_command`) into
        Lockstep's guard and refresh checks, log guard decisions, and emit Antigravity's JSON stdout
        contract (`{"decision": "allow"|"deny", ...}` for `PreToolUse`, `{}` for `PostToolUse`).
        Normal edits to implementing source files SHALL allow cleanly without injecting OpenSpec
        prose at edit time (requirement statements live in synced docstrings). `lockstep init` and
        the starter template SHALL install `.agents/hooks.json` under a named `"lockstep"` hook
        entry (running from the repository root via `cd ..` because Antigravity runs commands in
        `.agents/`) while preserving other named hooks, and the template SHALL include a flat
        `SessionStart` handler returning `injectSteps` via `lockstep session-start --client
        antigravity` (falling back to `wiki/index.md`, then `generated/wiki/index.md`).
    lockstep-guard/sessionstart-hook-provides-configurable-orientation-and-stale-checkout-warning:
        `lockstep session-start --client claude|codex|antigravity [--repo PATH]` SHALL emit a short,
        deterministic orientation block formatted for the chosen client
        (`hookSpecificOutput.additionalContext` for Claude Code and Codex; `injectSteps` for
        Antigravity) controlled by optional `session_start:` settings in `lockstep.yaml` (`mode:
        on|off`, `specs: true|false`, `wiki_index: true|false`, `stale_checkout: true|false`,
        `baseline_docs: [...]`, all defaulting to enabled with empty `baseline_docs`). When enabled,
        it SHALL include active `openspec/specs/` capability summaries, any configured
        `baseline_docs` paths, `wiki/index.md` when present (falling back to
        `generated/wiki/index.md` when `wiki/index.md` is absent), and a local-only `git rev-list
        --count HEAD..<upstream>` warning (with no network call) whenever `HEAD` is behind
        `origin/HEAD` or `origin/main`. When `session_start.mode` is `off` or no context applies, it
        SHALL emit a clean client no-op (`""` or `"{}"`) and exit 0. `lockstep init` SHALL install
        `SessionStart` hooks for Claude Code, Codex, and Antigravity idempotently while preserving
        existing hooks.
    lockstep-guard/fresh-and-initialized-repositories-start-with-a-default-max-prod-lines-budget:
        `template/lockstep.yaml.jinja` and `lockstep init` (`src/lockstep/init_repo.py`) SHALL write
        an active `maintainability.max_prod_lines` setting into a newly created `lockstep.yaml`
        (defaulting to `3000` for an empty repository, or existing production Python lines plus 5%
        headroom rounded up to the nearest `500` when `lockstep init` runs on a repository that
        already has production Python code).
    lockstep-guard/fresh-template-agents-md-seeds-core-model-and-auto-synced-openspec-index:
        `template/AGENTS.md.jinja` SHALL include a compact `## Core Model` section (10–25 lines
        covering core primitives, explicit non-primitives/boundaries, and `<!-- lockstep:specs:start
        -->` ... `<!-- lockstep:specs:end -->` markers for the auto-synced OpenSpec capability
        index) directly above a `## UI Object Model` section, containing zero owner-specific
        references when `code2_workspace` is `false` and keeping the rendered `AGENTS.md` within the
        `12,000`-byte root instruction budget (`lockstep check instructions`), and
        `template/Makefile.jinja` SHALL run `lockstep check core-model --base origin/main` in its
        `check` target.

Writes, each only when absent (nothing is overwritten; what was written and what was skipped is printed):

    lockstep.yaml          generated_wiki, file_index, commit checks (layout: block, seams/mutation: off),
                           max_prod_lines, owner, sources.human_pattern, planning (intent_check: warn),
                           `guard: {mode: warn, derived_targets: block}`, and standard document_homes
    wiki/index.md          progressive-disclosure front door linking generated wiki, files, and docs
    .claude/settings.json  PreToolUse guard, PostToolUse refresh, and SessionStart orientation hooks
    .codex/hooks.json      the same three hooks for Codex (merged into an existing file)
    .agents/hooks.json     the same three hooks for Antigravity CLI (merged under `lockstep`)
    lefthook.yml           a `lockstep` pre-push command (added to an existing file; migrates init's old pre-commit command)
    .gitignore             a `.lockstep/` line, the edit guard's log folder

The hook and lefthook commands install Lockstep from a git address with `uvx`, so no file holds an absolute path.
The hook command sets no `PCW_MODE`; an earlier init's `PCW_MODE=block` command is rewritten only when lockstep.yaml
already has a `guard:` section, so an installed repository never drops from refusing to warning unasked.
"""

import argparse
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from lockstep.checks.config import CHECK_NAMES, DEFAULT_OFF, DEFAULT_WARN
from lockstep.checks.sources import DEFAULT_HUMAN_PATTERN
from lockstep.layout_plan import standard_document_homes
from lockstep.ship_sprawl import default_max_prod_lines
from lockstep.side_file import guard_mode

SOURCE = "git+https://github.com/BrianMills2718/agentic-engineering-system-canonical"
_PINNED_FALLBACK_REF = "v0.2.0"
OWNER_PLACEHOLDER = "YOUR-GITHUB-OWNER"
HOOK_NAMES = ("lockstep-hook", "pcw-hook")


def _default_source() -> str:
    """Return an immutable canonical git source (`...@<sha-or-tag>`), never floating `main`."""
    try:
        raw = importlib.metadata.distribution("agentic-engineering-system").read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        raw = None
    if raw:
        try:
            info = json.loads(raw)
        except ValueError:
            info = {}
        vcs = info.get("vcs_info") if isinstance(info, dict) else None
        commit = vcs.get("commit_id") if isinstance(vcs, dict) else None
        url = info.get("url") if isinstance(info, dict) else None
        if (isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit)
                and isinstance(url, str) and url.startswith(("https://", "http://"))):
            base = url.rstrip("/").removesuffix(".git")
            return f"git+{base}@{commit}"
    pkg_root = Path(__file__).resolve().parents[2]
    if (pkg_root / ".git").exists():
        for ref in ("origin/main", "HEAD"):
            done = subprocess.run(["git", "-C", str(pkg_root), "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"],
                                  capture_output=True, text=True)
            sha = done.stdout.strip()
            if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha):
                return f"{SOURCE}@{sha}"
    return f"{SOURCE}@{_PINNED_FALLBACK_REF}"


def owner_from_origin(url: str) -> str | None:
    """The owner in a git remote URL (`https://host/OWNER/name.git` or `git@host:OWNER/name.git`), or None."""
    match = re.search(r"[:/]([^/:\s]+)/[^/\s]+?(?:\.git)?/?$", url.strip())
    return match.group(1) if match else None


def _origin_owner(root: Path) -> str | None:
    done = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True)
    return owner_from_origin(done.stdout) if done.returncode == 0 else None


def lockstep_yaml(owner: str, human_pattern: str = DEFAULT_HUMAN_PATTERN, max_prod_lines: int = 3000) -> str:
    """The text of a fresh `lockstep.yaml`: Lean AES v2 defaults aligned with the Copier starter template."""
    notes = {"layout": "document_homes, research promotion wall, and optional layout rows",
             "seams": "opt-in: component __all__ typed seams and no external imports of package internals",
             "maintainability": "new broad excepts, bare except-pass, complexity, duplicate blocks, file growth",
             "mutation": "nightly mutmut run listing surviving mutants (needs mutmut)",
             "core-model": "adopt-when-changed: warn when openspec/specs/ changes while AGENTS.md lacks ## Core Model"}
    init_off = set(DEFAULT_OFF) - {"layout"}
    init_warn = set(DEFAULT_WARN)
    checks = "\n".join(
        f"  {name}: off  # {notes[name]}; set block or warn to switch on" if name in init_off
        else (f"  {name}: warn  # {notes[name]}" if name in init_warn else f"  {name}: block")
        for name in CHECK_NAMES
    )
    homes = "\n".join(f"  {home}: {json.dumps(what)}" for home, what in standard_document_homes().items())
    return f"""# Lockstep's settings (docs: README.md, "Install Lockstep in a repository").
schema: lockstep.side.v1
generated_wiki: true
file_index: true

# Each commit check (`lockstep check <name>`) is block (fail the commit), warn (print and pass) or off (skip).
checks:
{checks}

# Hard ceiling on tracked production Python lines enforced by `ship` (lower it when dead code is retired).
maintainability:
  max_prod_lines: {max_prod_lines}

# The GitHub owner of this repository's organization or account.
owner: {owner}

sources:
  # A `Source:` line starting with this regex counts as a human's word; `Source: inferred by agent (...)` never does.
  human_pattern: {json.dumps(human_pattern)}

# The planning part: ship's planning gates, each block, warn (print the plan verdict and merge) or off.
# ship reads them from the default branch, so a branch cannot change its own gate.
planning:
  gate: off              # opt-in: Company Planning package (docs/planning/planning-package.json) validator
  one_page_plans: off    # opt-in: one-page plan check under docs/plans/
  intent_check: warn     # warn | block | off: OpenSpec proposal verbatim-intent & cold-read receipt check in ship
  # validator:            # where the validator comes from; unset means your local company-planning checkout
  #   repo: <git address of Company Planning or its mirror>
  #   ref: main

# The edit guard (the agent hook): warn allows normal source edits while derived_targets blocks direct edits to generated files.
guard:
  mode: warn
  derived_targets: block

# Standard concern roots where each kind of Markdown document belongs (`wiki_methodology` 6+9 taxonomy).
document_homes:
{homes}

# Opt-in file-level layout plan (`governed:` folders and `layout:` rows). Uncomment to enforce per-file rows.
# governed: []
# layout: []
"""


def _guard_command(source: str, client: str, prefix: str = "") -> str:
    """The edit-guard command for `client`; `prefix` is what an earlier init put before uvx (`PCW_MODE=block `)."""
    guard = f"{prefix}uvx --from {source} lockstep-hook"
    return f"{guard} --client codex" if client == "codex" else f'cd "$CLAUDE_PROJECT_DIR" && {guard}'


def _hook_entry(source: str, client: str) -> dict:
    """One PreToolUse entry for `client` (`claude` or `codex`): the edit guard, installed from `source` by uvx.

    No `PCW_MODE` in the command: the hook reads `guard.mode` from lockstep.yaml, which init writes.
    """
    matcher = "apply_patch|Edit|Write|Bash|shell|exec_command" if client == "codex" else "Edit|Write|MultiEdit|NotebookEdit|Bash"
    return {"matcher": matcher, "hooks": [{"type": "command", "command": _guard_command(source, client), "timeout": 30}]}


def _upgrade_old_guard(hooks: list, source: str, client: str, upgrade: bool) -> str | None:
    """Rewrite the exact command an earlier init wrote (`PCW_MODE=block uvx ...`) when `upgrade`.

    Returns `wrote` after a rewrite, `old` when the old command is there but `upgrade` is False, None when it is absent.
    """
    olds = {_guard_command(source, client, "PCW_MODE=block "), _guard_command(SOURCE, client, "PCW_MODE=block ")}
    new = _guard_command(source, client)
    found = [h for e in hooks for h in e.get("hooks", []) if h.get("command") in olds]
    if not found:
        return None
    if not upgrade:
        return "old"
    for h in found:
        h["command"] = new
    return "wrote"


def _merge_hooks(path: Path, entry: dict, event: str = "PreToolUse",
                 upgrade: tuple[str, str, bool] | None = None) -> str:
    """Add `entry` to the file's `event` hooks, keeping everything else. Returns `wrote`, `skipped` or `old`.

    `upgrade` is (source, client, allowed) for the PreToolUse guard: its old generated command is rewritten when
    allowed, else left and `old` returned.
    """
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    pre = data.setdefault("hooks", {}).setdefault(event, [])
    names = ("lockstep refresh",) if event == "PostToolUse" else ("lockstep session-start",) if event == "SessionStart" else HOOK_NAMES
    if any(name in h.get("command", "") for e in pre for h in e.get("hooks", []) for name in names):
        status = _upgrade_old_guard(pre, *upgrade) if upgrade else None
        if status != "wrote":
            return status or "skipped"
    else:
        pre.append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "wrote"


def _refresh_entry(source: str, client: str) -> dict:
    """Native PostToolUse hook: update declared source-owned fact projections only."""
    command = f"uvx --from {source} lockstep refresh --client {client}"
    if client == "claude":
        command = f'cd "$CLAUDE_PROJECT_DIR" && {command}'
    matcher = "apply_patch|Edit|Write|Bash|shell|exec_command" if client == "codex" else "Edit|Write|MultiEdit|NotebookEdit|Bash"
    return {"matcher": matcher, "hooks": [{"type": "command", "command": command, "timeout": 30}]}


def _session_start_entry(source: str, client: str) -> dict:
    """Native SessionStart hook: emit configurable orientation and local stale-checkout warning."""
    command = f"uvx --from {source} lockstep session-start --client {client}"
    if client == "claude":
        command = f'cd "$CLAUDE_PROJECT_DIR" && {command}'
    return {"hooks": [{"type": "command", "command": command, "timeout": 10}]}


_ANTIGRAVITY_MATCHER = "edit_file|write_file|replace_file_content|multi_replace_file_content|write_to_file|run_command"


def _install_antigravity_hooks(path: Path, source: str) -> str:
    """Install/merge Lockstep PreToolUse, PostToolUse, and SessionStart hooks into `.agents/hooks.json` under `lockstep`."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    entry = data.setdefault("lockstep", {})
    if not isinstance(entry, dict):
        raise ValueError(f"{path}: expected object under 'lockstep'")
    changed = False
    for event, names, cmd in (
        ("PreToolUse", HOOK_NAMES, f"cd .. && uvx --from {source} lockstep-hook --client antigravity"),
        ("PostToolUse", ("lockstep refresh",), f"cd .. && uvx --from {source} lockstep refresh --client antigravity"),
    ):
        groups = entry.setdefault(event, [])
        if not any(name in h.get("command", "") for g in groups for h in g.get("hooks", []) for name in names):
            groups.append({"matcher": _ANTIGRAVITY_MATCHER, "hooks": [{"type": "command", "command": cmd, "timeout": 30}]})
            changed = True
    ss_groups = entry.setdefault("SessionStart", [])
    ss_cmd = f"cd .. && uvx --from {source} lockstep session-start --client antigravity"
    if not any("lockstep session-start" in h.get("command", "") for h in ss_groups if isinstance(h, dict)):
        ss_groups.append({"type": "command", "command": ss_cmd, "timeout": 10})
        changed = True
    if not changed:
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "wrote"


def _install_hooks(path: Path, source: str, client: str, upgrade: bool = False, notes: list[str] | None = None) -> str:
    """Install guard, refresh, and SessionStart hooks; `upgrade` allows rewriting init's old `PCW_MODE=block` guard command."""
    before = _merge_hooks(path, _hook_entry(source, client), upgrade=(source, client, upgrade))
    after = _merge_hooks(path, _refresh_entry(source, client), "PostToolUse")
    start = _merge_hooks(path, _session_start_entry(source, client), "SessionStart")
    if before == "old" and notes is not None:
        notes.append(f"{path.parent.name}/{path.name} keeps PCW_MODE=block in its hook command; add `guard: {{mode: block}}` "
                     "to lockstep.yaml and run `lockstep init` again to move the setting there")
    return "wrote" if "wrote" in (before, after, start) else "skipped"


def _has_guard(config: Path) -> bool:
    """True when lockstep.yaml's `guard:` sets a mode (an empty `guard:` or an unreadable file counts as not set)."""
    try:
        data = YAML(typ="safe").load(config.read_text(encoding="utf-8")) if config.is_file() else None
    except (YAMLError, OSError, UnicodeDecodeError):  # unreadable: do not rewrite the hook
        return False
    return isinstance(data, dict) and guard_mode(data) is not None


def _load_lefthook(path: Path) -> tuple[YAML, dict, dict]:
    """Load `lefthook.yml` and return `(yaml, root_mapping, pre_push_commands)` or raise ValueError on bad YAML/shape."""
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    try:
        data = yaml.load(path) if path.is_file() else None
    except YAMLError as err:
        raise ValueError(f"{path}: invalid YAML: {err}") from err
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping at root")
    pre_push = data.get("pre-push")
    if pre_push is None:
        pre_push = {}
        data["pre-push"] = pre_push
    if not isinstance(pre_push, dict):
        raise ValueError(f"{path}: expected a YAML mapping under 'pre-push'")
    commands = pre_push.get("commands")
    if commands is None:
        commands = {}
        pre_push["commands"] = commands
    if not isinstance(commands, dict):
        raise ValueError(f"{path}: expected a YAML mapping under 'pre-push.commands'")
    return yaml, data, commands


def _migrate_old_pre_commit(data: dict, generated: tuple[str, ...]) -> bool:
    """Remove init's own exact unmodified earlier generated `pre-commit.commands.lockstep`, pruning empty parents."""
    pre_commit = data.get("pre-commit")
    if not isinstance(pre_commit, dict):
        return False
    pre_cmds = pre_commit.get("commands")
    if not isinstance(pre_cmds, dict):
        return False
    old_pre = pre_cmds.get("lockstep")
    if not (isinstance(old_pre, dict) and set(old_pre.keys()) == {"run"} and old_pre.get("run") in generated):
        return False
    del pre_cmds["lockstep"]
    if not pre_cmds:
        del pre_commit["commands"]
    if not pre_commit:
        del data["pre-commit"]
    return True


def _lefthook(path: Path, source: str) -> str:
    """Add a `lockstep` pre-push command to lefthook.yml (created if absent), migrating init's old pre-commit command. Returns `wrote` or `skipped`."""
    # `""` already runs the whole-tree layout check, so omit `layout` here to avoid running it twice.
    names = " ".join(name for name in CHECK_NAMES if name not in ("arch", "test-first", "project", "mutation", "layout"))
    prev_names = " ".join(name for name in CHECK_NAMES if name not in ("arch", "test-first", "project", "mutation", "layout", "core-model"))
    legacy_names = " ".join(name for name in CHECK_NAMES if name not in ("arch", "test-first", "project", "mutation", "core-model"))
    # `lockstep check` with no name diffs against HEAD, which a repository's first commit does not have yet.
    skip_first = '[ -z "$c" ] && ! git rev-parse -q --verify HEAD >/dev/null && continue'
    old_run = f'for c in "" {names}; do {skip_first}; uvx --from {source} lockstep check $c || exit 1; done'
    prev_old = f'for c in "" {prev_names}; do {skip_first}; uvx --from {source} lockstep check $c || exit 1; done'
    legacy_old = f'for c in "" {legacy_names}; do {skip_first}; uvx --from {source} lockstep check $c || exit 1; done'
    freshness = f'uvx --from {source} lockstep check project --check'
    run = f'{old_run} && {freshness}'
    prev_run = f'{prev_old} && {freshness}'
    legacy_run = f'{legacy_old} && {freshness}'
    unpinned_old = f'for c in "" {names}; do {skip_first}; uvx --from {SOURCE} lockstep check $c || exit 1; done'
    unpinned_prev = f'for c in "" {prev_names}; do {skip_first}; uvx --from {SOURCE} lockstep check $c || exit 1; done'
    unpinned_legacy = f'for c in "" {legacy_names}; do {skip_first}; uvx --from {SOURCE} lockstep check $c || exit 1; done'
    unpinned_fresh = f'uvx --from {SOURCE} lockstep check project --check'
    upgradable = (old_run, prev_old, prev_run, legacy_old, legacy_run, unpinned_old, unpinned_prev, unpinned_legacy,
                  f'{unpinned_old} && {unpinned_fresh}', f'{unpinned_prev} && {unpinned_fresh}',
                  f'{unpinned_legacy} && {unpinned_fresh}')
    yaml, data, commands = _load_lefthook(path)
    changed = _migrate_old_pre_commit(data, (*upgradable, run))
    existing = commands.get("lockstep")
    if existing is None:
        commands["lockstep"] = {"run": run}
        changed = True
    elif isinstance(existing, dict) and existing.get("run") == run:
        pass
    elif isinstance(existing, dict) and existing.get("run") in upgradable:
        # Only an exact known generated command is safe to upgrade in place.
        existing["run"] = run
        changed = True
    else:
        # Preserve custom policy, including old/custom Lockstep loops; add a separate gate.
        guard = commands.get("lockstep-project")
        if guard is not None:
            if not (isinstance(guard, dict) and guard.get("run") == freshness):
                raise ValueError(
                    "lefthook command lockstep-project is custom; keep it and add lockstep check project --check under a free command name"
                )
        else:
            commands["lockstep-project"] = {"run": freshness}
            changed = True
    if not changed:
        return "skipped"
    with path.open("w", encoding="utf-8") as fh:
        yaml.dump(data, fh)
    return "wrote"


def _gitignore(path: Path) -> str:
    """Add the `.lockstep/` line to .gitignore. Returns `wrote` or `skipped`."""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if ".lockstep/" in text.splitlines():
        return "skipped"
    path.write_text(text + ("" if not text or text.endswith("\n") else "\n") + ".lockstep/\n", encoding="utf-8")
    return "wrote"


def _wiki_index(path: Path) -> str:
    """Create the progressive-disclosure `wiki/index.md` front door when absent. Returns `wrote` or `skipped`."""
    if path.exists():
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Project wiki\n\n"
        "Progressive-disclosure front door for people and agents working in this repository (Lockstep navigation). "
        "Follow each link to its owning source.\n\n"
        "- [Generated capability wiki](../generated/wiki/index.md) — OpenSpec capabilities, pre-code contracts, implementing code, and tagged tests.\n"
        "- [Complete file catalog](../generated/files.md) — Every tracked file with a one-line file-local summary.\n"
        "- [Documentation index](../docs/index.md) — Curated reading order for goal, architecture, diagrams, and decisions.\n"
        "- [Lockstep configuration](../lockstep.yaml) — Active checks, guard modes, and `document_homes:` concern roots.\n",
        encoding="utf-8",
    )
    return "wrote"


def _hooks_path_note(root: Path) -> str | None:
    """Warn when git's `core.hooksPath` overrides `lefthook.yml` so users verify active hook execution (`Q27`)."""
    done = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True, text=True)
    configured = done.stdout.strip() if done.returncode == 0 else ""
    if configured and configured not in (".githooks", ".git/hooks"):
        return (f"git core.hooksPath is set to {configured!r}, which overrides lefthook.yml; "
                "reconcile core.hooksPath or invoke `lefthook run pre-push` from that hooks folder")
    return None


def _missing_generated_note(root: Path, source: str) -> str | None:
    """Remind users to run `lockstep check project` when enabled generated navigation files do not yet exist."""
    from lockstep.layout_wiki import FILES_PAGE, WIKI_DIR, _file_index_enabled, enabled

    missing = [rel for flag, rel in ((enabled(root), f"{WIKI_DIR.as_posix()}/index.md"),
                                     (_file_index_enabled(root), FILES_PAGE.as_posix()))
               if flag and not (root / rel).is_file()]
    if not missing:
        return None
    return (f"generated navigation is not built yet ({', '.join(missing)}); stage your files and run "
            f"`uvx --from {source} lockstep check project` before your first push")


def init_repo(root: Path, owner: str | None = None, source: str | None = None,
              human_pattern: str = DEFAULT_HUMAN_PATTERN) -> int:
    """Install Lockstep in `root`, printing one line per file. Returns 0."""
    root = root.resolve()
    source = source or _default_source()
    owner = owner or _origin_owner(root) or OWNER_PLACEHOLDER
    results: list[tuple[str, str]] = []
    config = root / "lockstep.yaml"
    if config.exists():
        results.append(("lockstep.yaml", "skipped"))
    else:
        config.write_text(lockstep_yaml(owner, human_pattern, max_prod_lines=default_max_prod_lines(root)), encoding="utf-8")
        results.append(("lockstep.yaml", "wrote"))
    results.append(("wiki/index.md", _wiki_index(root / "wiki/index.md")))
    upgrade = _has_guard(config)
    notes: list[str] = []
    results.append((".claude/settings.json", _install_hooks(root / ".claude/settings.json", source, "claude", upgrade, notes)))
    results.append((".codex/hooks.json", _install_hooks(root / ".codex/hooks.json", source, "codex", upgrade, notes)))
    results.append((".agents/hooks.json", _install_antigravity_hooks(root / ".agents/hooks.json", source)))
    results.append(("lefthook.yml", _lefthook(root / "lefthook.yml", source)))
    results.append((".gitignore", _gitignore(root / ".gitignore")))
    if hooks_note := _hooks_path_note(root):
        notes.append(hooks_note)
    if gen_note := _missing_generated_note(root, source):
        notes.append(gen_note)
    for rel, what in results:
        print(f"{what:7} {rel}")
    for note in notes:
        print(f"note    {note}")
    print(f"RESULT init wrote={sum(w == 'wrote' for _, w in results)} skipped={sum(w == 'skipped' for _, w in results)} exit=0")
    return 0


def init_cli(argv: list[str]) -> int:
    """`lockstep init` with its options; returns the exit status (2 when the options or an existing file cannot be read)."""
    ap = argparse.ArgumentParser(prog="lockstep init", description="install Lockstep in a repository")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--owner", help="the GitHub owner to write in lockstep.yaml (default: the git origin's owner)")
    ap.add_argument("--source", default=None, help="the git address uvx installs Lockstep from (default: pinned canonical ref)")
    ap.add_argument("--human-pattern", default=DEFAULT_HUMAN_PATTERN,
                    help="regex a `Source:` line must start with to count as a person's word (default: %(default)s)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0) if isinstance(exit_.code, int) else 2
    try:
        return init_repo(args.repo, args.owner, args.source, args.human_pattern)
    except (ValueError, OSError) as err:  # an existing settings or lefthook file that is not valid JSON or YAML
        print(f"error: {err}", file=sys.stderr)
        return 2
