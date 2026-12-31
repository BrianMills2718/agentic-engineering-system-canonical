"""`lockstep init [--repo PATH] [--owner NAME] [--source URL]`: install Lockstep in a repository.

Writes, each only when absent (nothing is overwritten; what was written and what was skipped is printed):
`lockstep.yaml`, `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, `.githooks/pre-push`,
`.gitattributes` (`.githooks/* text eol=lf`, preserving existing rules), and `.gitignore` (`.lockstep/`).
Fixes tracked `.githooks/pre-push` to git mode `100755` (`+x`) or prints a Windows staging hint, sets
`core.hooksPath .githooks` when safe, and prints a worktree `core.hooksPath` note.

Status: Active on Windows and Linux; resolves editable-repo HEAD (fallback `1e184660`), upgrades pinned/unpinned legacy `PCW_MODE` hooks, validates existing hook JSON shapes, installs `profile: lean`, editor hooks, native `.githooks/pre-push`, `.gitattributes` LF rule, `+x` (`100755`) git-index fix/hint, and worktree `core.hooksPath` note.

Implements: init-repo/fresh-and-initialized-repositories-start-with-a-default-max-prod-lines-budget
Implements: init-repo/fresh-template-agents-md-seeds-core-model-and-auto-synced-openspec-index
Implements: init-repo/init-installs-lockstep-in-a-repository-without-overwriting
Implements: init-repo/init-upgrades-its-own-old-hook-command-only-where-lockstep-yaml-sets-the-guard
Implements: init-repo/installed-files-name-no-machine-and-read-their-settings-from-lockstep-yaml
"""

import argparse
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys

from lockstep.contracts import DEFAULT_HUMAN_PATTERN
from lockstep.plumbing.config_io import file_index_enabled, load_lockstep_yaml, wiki_enabled
from lockstep.plumbing.layout_io import generated_paths, standard_document_homes
from lockstep.plumbing.side_file import guard_mode
from lockstep.plumbing.sprawl_io import default_max_prod_lines

SOURCE = "git+https://github.com/BrianMills2718/agentic-engineering-system-canonical"
_PINNED_FALLBACK_REF = "1e184660fe50430b264112189fa7b2e05fb99f8f"
OWNER_PLACEHOLDER = "YOUR-GITHUB-OWNER"
HOOK_NAMES = ("lockstep-hook", "pcw-hook")
_ANTIGRAVITY_MATCHER = "edit_file|write_file|replace_file_content|multi_replace_file_content|write_to_file|run_command"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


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
            return f"git+{url.rstrip('/').removesuffix('.git')}@{commit}"
    pkg_root = Path(__file__).resolve().parents[3]
    if (pkg_root / ".git").exists():
        for ref in ("origin/main", "HEAD"):
            done = _git(pkg_root, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}")
            if done.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", done.stdout.strip()):
                return f"{SOURCE}@{done.stdout.strip()}"
    return f"{SOURCE}@{_PINNED_FALLBACK_REF}"


def owner_from_origin(url: str) -> str | None:
    """The owner in a git remote URL (`https://host/OWNER/name.git` or `git@host:OWNER/name.git`), or None."""
    match = re.search(r"[:/]([^/:\s]+)/[^/\s]+?(?:\.git)?/?$", url.strip())
    return match.group(1) if match else None


def _origin_owner(root: Path) -> str | None:
    done = _git(root, "remote", "get-url", "origin")
    return owner_from_origin(done.stdout) if done.returncode == 0 else None


def lockstep_yaml(owner: str, human_pattern: str = DEFAULT_HUMAN_PATTERN, max_prod_lines: int = 3000) -> str:
    """The text of a fresh `lockstep.yaml`: `profile: lean` single-source-of-truth defaults (any check overridable)."""
    homes = "\n".join(f"  {home}: {json.dumps(what)}" for home, what in standard_document_homes().items())
    return f"""# Lockstep's settings (docs: README.md, "Install Lockstep in a repository").
schema: lockstep.side.v1
profile: lean  # lean (projections + docs/links + arch + layout + maintainability) | full (all strict spec/proposal checks)
generated_wiki: true
file_index: true
session_start:
  specs: false  # docs/INDEX.md already surfaces all capabilities; set true to also dump raw spec summaries

# Override any individual check (`block` | `warn` | `off`). Under `profile: lean`, `project`, `arch`, `layout`, and
# `maintainability` default to `block`; `docs` is `off` here for existing repos until docs/ is ready (`block` on fresh templates).
checks:
  docs: off  # set `block` once docs/GOAL.md, arc42.md, model.c4, DECISIONS.md, and REVIEW_BRIEF.md are in place

# Hard ceiling on tracked production Python lines enforced when `maintainability` is enabled.
maintainability:
  max_prod_lines: {max_prod_lines}

# The GitHub owner of this repository's organization or account.
owner: {owner}

sources:
  # A `Source:` line starting with this regex counts as a human's word; `Source: inferred by agent (...)` never does.
  human_pattern: {json.dumps(human_pattern)}

# The edit guard (the agent hook): warn allows normal source edits while derived_targets blocks direct edits to generated files.
guard:
  mode: warn
  derived_targets: block

# Standard concern roots where each kind of Markdown document belongs (`wiki_methodology` 6+9 taxonomy).
document_homes:
{homes}

# Opt-in stricter settings: switch `profile: full`, or enable individual checks under `checks:`, `project: {{docstring_text: true}}`, or `planning: {{intent_check: warn}}`.
"""


def _guard_command(source: str, client: str, prefix: str = "") -> str:
    guard = f"{prefix}uvx --from {source} lockstep-hook"
    return f"{guard} --client codex" if client == "codex" else f'cd "$CLAUDE_PROJECT_DIR" && {guard}'


def _hook_entry(source: str, client: str) -> dict:
    matcher = "apply_patch|Edit|Write|Bash|shell|exec_command" if client == "codex" else "Edit|Write|MultiEdit|NotebookEdit|Bash"
    return {"matcher": matcher, "hooks": [{"type": "command", "command": _guard_command(source, client), "timeout": 30}]}


_OLD_GUARD_RE = re.compile(r'^(?:cd\s+"\$CLAUDE_PROJECT_DIR"\s+&&\s+)?PCW_MODE=block\s+uvx\s+--from\s+\S+\s+lockstep-hook(?:\s+--client\s+codex)?$')


def _upgrade_old_guard(hooks: list, source: str, client: str, upgrade: bool) -> str | None:
    new = _guard_command(source, client)
    found = [h for e in hooks for h in e.get("hooks", []) if _OLD_GUARD_RE.fullmatch(str(h.get("command") or "").strip())]
    if not found:
        return None
    if not upgrade:
        return "old"
    for h in found:
        h["command"] = new
    return "wrote"


def _merge_hooks(path: Path, entry: dict, event: str = "PreToolUse",
                 upgrade: tuple[str, str, bool] | None = None) -> str:
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(data, dict): raise ValueError(f"{path}: expected a JSON object")
    hooks_obj = data.setdefault("hooks", {})
    if not isinstance(hooks_obj, dict): raise ValueError(f"{path}: expected object under 'hooks'")
    pre = hooks_obj.setdefault(event, [])
    if not isinstance(pre, list) or any(not isinstance(e, dict) or not isinstance(e.get("hooks", []), list)
                                        or any(not isinstance(h, dict) for h in e.get("hooks", [])) for e in pre):
        raise ValueError(f"{path}: expected list of hook objects under 'hooks.{event}'")
    names = ("lockstep refresh",) if event == "PostToolUse" else ("lockstep session-start",) if event == "SessionStart" else HOOK_NAMES
    if any(name in str(h.get("command", "")) for e in pre for h in e.get("hooks", []) for name in names):
        status = _upgrade_old_guard(pre, *upgrade) if upgrade else None
        if status != "wrote": return status or "skipped"
    else:
        pre.append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return "wrote"


def _refresh_entry(source: str, client: str) -> dict:
    command = f"uvx --from {source} lockstep refresh --client {client}"
    if client == "claude":
        command = f'cd "$CLAUDE_PROJECT_DIR" && {command}'
    matcher = "apply_patch|Edit|Write|Bash|shell|exec_command" if client == "codex" else "Edit|Write|MultiEdit|NotebookEdit|Bash"
    return {"matcher": matcher, "hooks": [{"type": "command", "command": command, "timeout": 30}]}


def _session_start_entry(source: str, client: str) -> dict:
    command = f"uvx --from {source} lockstep session-start --client {client}"
    if client == "claude":
        command = f'cd "$CLAUDE_PROJECT_DIR" && {command}'
    return {"hooks": [{"type": "command", "command": command, "timeout": 10}]}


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
    before = _merge_hooks(path, _hook_entry(source, client), upgrade=(source, client, upgrade))
    after = _merge_hooks(path, _refresh_entry(source, client), "PostToolUse")
    start = _merge_hooks(path, _session_start_entry(source, client), "SessionStart")
    if before == "old" and notes is not None:
        notes.append(f"{path.parent.name}/{path.name} keeps PCW_MODE=block in its hook command; add `guard: {{mode: block}}` "
                     "to lockstep.yaml and run `lockstep init` again to move the setting there")
    return "wrote" if "wrote" in (before, after, start) else "skipped"


def _has_guard(root: Path) -> bool:
    try:
        data = load_lockstep_yaml(root, error_cls=ValueError)
    except (ValueError, OSError):
        return False
    return isinstance(data, dict) and guard_mode(data) is not None


def _native_pre_push_script(source: str) -> str:
    return (
        "#!/bin/sh\n"
        "# Installed by `lockstep init`. Runs Lockstep pre-push checks without requiring lefthook.\n"
        'case ",${LEFTHOOK_EXCLUDE:-}," in\n'
        "  *,lockstep,*|*,lockstep-fast,*) exit 0 ;;\n"
        "esac\n"
        f"uvx --from {source} lockstep pre-push || exit $?\n"
        f"uvx --from {source} lockstep check project --check || exit $?\n"
    )


def _install_pre_push_hook(path: Path, source: str, notes: list[str]) -> str:
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="replace")
        if "lockstep pre-push" not in text and "lockstep.cli pre-push" not in text:
            notes.append(
                f"{path.parent.name}/{path.name} already exists without Lockstep; add "
                f"`uvx --from {source} lockstep pre-push || exit $?` and "
                f"`uvx --from {source} lockstep check project --check || exit $?` to run Lockstep on push"
            )
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_native_pre_push_script(source), encoding="utf-8", newline="\n")
    try:
        path.chmod(0o755)
    except OSError:
        pass
    return "wrote"


def _gitattributes(path: Path) -> str:
    """Add `.githooks/* text eol=lf` to `.gitattributes` without removing existing rules."""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if any(not ln.lstrip().startswith("#") and ".githooks/*" in ln and "eol=lf" in ln for ln in text.splitlines()):
        return "skipped"
    sep = "" if not text or text.endswith("\n") else "\n"
    path.write_text(f"{text}{sep}.githooks/* text eol=lf\n", encoding="utf-8", newline="\n")
    return "wrote"


def _ensure_hook_index_mode(root: Path) -> str | None:
    """Fix tracked `.githooks/pre-push` to git mode 100755 (+x), or emit an explicit staging hint."""
    if not (root / ".git").exists() or not (root / ".githooks/pre-push").is_file():
        return None
    ls = _git(root, "ls-files", "-s", ".githooks/pre-push")
    out = ls.stdout.strip() if ls.returncode == 0 else ""
    if out.startswith("100755 "):
        return None
    if out:
        fix = _git(root, "update-index", "--chmod=+x", ".githooks/pre-push")
        return ("marked .githooks/pre-push executable (100755) in git index" if fix.returncode == 0 else
                "run `git update-index --chmod=+x .githooks/pre-push` so POSIX checkouts see mode 100755")
    return ("when staging .githooks/pre-push on Windows, run `git add --chmod=+x .githooks/pre-push` "
            "(or `git update-index --chmod=+x .githooks/pre-push`) so git records mode 100755")


def _configure_hooks_path(root: Path) -> str | None:
    """Set `core.hooksPath .githooks` when safe, and return a worktree or conflict note."""
    if not (root / ".git").exists():
        return None
    is_worktree = (root / ".git").is_file()
    done = _git(root, "config", "--get", "core.hooksPath")
    configured = done.stdout.strip() if done.returncode == 0 else ""
    if configured == ".githooks":
        if is_worktree:
            return ("linked worktree: `core.hooksPath=.githooks` is shared via common git config; commit `.githooks/pre-push` "
                    "so every worktree resolves it (or set `git config --worktree core.hooksPath .githooks` if `extensions.worktreeConfig` is enabled)")
        return None
    if configured:
        return (f"git core.hooksPath is set to {configured!r}, which overrides .githooks/pre-push; "
                "reconcile core.hooksPath or invoke `.githooks/pre-push` from that hooks folder")
    hp_res = _git(root, "rev-parse", "--git-path", "hooks")
    hooks_dir = (Path(hp_res.stdout.strip()) if Path(hp_res.stdout.strip()).is_absolute()
                 else root / hp_res.stdout.strip()) if hp_res.returncode == 0 and hp_res.stdout.strip() else (root / ".git/hooks")
    if hooks_dir.is_dir():
        existing = sorted(p.name for p in hooks_dir.iterdir() if p.is_file() and not p.name.endswith(".sample"))
        if existing:
            return (f"existing git hooks found in .git/hooks ({', '.join(existing)}); left core.hooksPath unset so they "
                    "keep running — run `git config --local core.hooksPath .githooks` or invoke `.githooks/pre-push` from .git/hooks/pre-push")
    if _git(root, "config", "--local", "core.hooksPath", ".githooks").returncode != 0:
        return "could not set git core.hooksPath to .githooks; run `git config --local core.hooksPath .githooks` so `.githooks/pre-push` runs on `git push`"
    prefix = "linked worktree: " if is_worktree else ""
    return (f"{prefix}worktrees share `core.hooksPath=.githooks` via common git config; commit `.githooks/pre-push` "
            "so sibling worktrees resolve it (use `git config --worktree core.hooksPath .githooks` if `extensions.worktreeConfig` is enabled)")


def _gitignore(path: Path) -> str:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if ".lockstep/" in text.splitlines():
        return "skipped"
    path.write_text(text + ("" if not text or text.endswith("\n") else "\n") + ".lockstep/\n", encoding="utf-8")
    return "wrote"


def _missing_generated_note(root: Path, source: str) -> str | None:
    paths = generated_paths(root)
    missing = [rel for flag, rel in ((wiki_enabled(root), paths.index_page.as_posix()),
                                     (file_index_enabled(root), paths.files_page.as_posix()))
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
    upgrade = _has_guard(root)
    if config.exists():
        results.append(("lockstep.yaml", "skipped"))
    else:
        config.write_text(lockstep_yaml(owner, human_pattern, max_prod_lines=default_max_prod_lines(root)), encoding="utf-8")
        results.append(("lockstep.yaml", "wrote"))
    notes: list[str] = []
    results.append((".claude/settings.json", _install_hooks(root / ".claude/settings.json", source, "claude", upgrade, notes)))
    results.append((".codex/hooks.json", _install_hooks(root / ".codex/hooks.json", source, "codex", upgrade, notes)))
    results.append((".agents/hooks.json", _install_antigravity_hooks(root / ".agents/hooks.json", source)))
    results.append((".githooks/pre-push", _install_pre_push_hook(root / ".githooks/pre-push", source, notes)))
    results.append((".gitattributes", _gitattributes(root / ".gitattributes")))
    results.append((".gitignore", _gitignore(root / ".gitignore")))
    for maybe_note in (_ensure_hook_index_mode(root), _configure_hooks_path(root), _missing_generated_note(root, source)):
        if maybe_note:
            notes.append(maybe_note)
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
    except (ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
