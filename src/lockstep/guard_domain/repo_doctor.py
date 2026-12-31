"""`lockstep doctor` and `lockstep upgrade`: diagnose Lockstep health and update pinned canonical refs safely.

Status: Active on Windows and Linux; diagnoses config, active git hooks (including linked worktrees), editor hooks, canonical pin alignment (`rev`/`tag`), host tools, silent `trace: off` and missing-source-dir guards (warning on missing optional secondary source folders), offline `fetch.prune` git-hygiene, `remote-backup` (local-only repos), `gate-drift` (off `spec_first`/`docs`), and optional `--online` GitHub ruleset and `deleteBranchOnMerge` status, and rewrites pinned canonical refs atomically while preserving EOLs (forcing LF on `.githooks/pre-push`).

Implements: repo-doctor/doctor-checks-repo-lockstep-health-offline-with-actionable-fix-commands
Implements: repo-doctor/upgrade-rewrites-pinned-canonical-refs-atomically-and-safely-across-repo-files
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from lockstep.contracts import ConfigError, SIDE_FILE
from lockstep.guard_domain.init_repo import _default_source
from lockstep.plumbing.checks_config import load as load_checks_config, silent_trace_off_issue
from lockstep.plumbing.gate_records import ORIGIN_NAME
from lockstep.plumbing.openspec_io import missing_source_dirs, source_dirs
from lockstep.plumbing.side_file import guard_feature_mode, load_side_file, side_file_problems

_VALID_REF_RE = re.compile(r"^(?:[0-9a-f]{40}|v[0-9]+\.[0-9]+\.[0-9][0-9A-Za-z._-]*)$")
_CANON_URL_RE = re.compile(r"(?P<prefix>(?:git\+)?https?://github\.com/BrianMills2718/agentic-engineering-system-canonical(?:\.git)?)(?:@(?P<ref>[^\s\"'`,;)]+))?")
_PYPROJECT_SRC_RE = re.compile(r'(?m)^([ \t]*agentic-engineering-system[ \t]*=[ \t]*\{[^\n]*?)(rev|tag|branch)([ \t]*=[ \t]*")([^"]+)(")')
_PIN_FILES = (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json", ".githooks/pre-push", SIDE_FILE, "pyproject.toml")
_PRE_PUSH_TOKENS = ("lockstep pre-push", "lockstep.cli pre-push")


@dataclass(frozen=True)
class CheckResult:
    """Single diagnostic check result emitted by `lockstep doctor`."""

    name: str
    status: str  # PASS | WARN | FAIL
    detail: str
    fix: str | None = None


def _git(root: Path, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        return done.returncode, done.stdout.strip()
    except (OSError, subprocess.SubprocessError): return 1, ""


def _check_config(root: Path) -> CheckResult:
    if not (root / SIDE_FILE).is_file(): return CheckResult("config", "FAIL", f"{SIDE_FILE} is missing", "uv run lockstep init")
    problems = side_file_problems(root, {})
    try: load_checks_config(root)
    except ConfigError as exc: problems.append(str(exc))
    return CheckResult("config", "FAIL", "; ".join(problems[:3]), f"fix the reported keys in {SIDE_FILE}") if problems else CheckResult("config", "PASS", f"{SIDE_FILE} is valid")


def _check_git_hooks(root: Path) -> CheckResult:
    if not (root / ".git").exists(): return CheckResult("git-hooks", "WARN", "not a git repository", "git init")
    rc, raw_hp = _git(root, "config", "--get", "core.hooksPath")
    hp = raw_hp.strip().rstrip("/\\") if rc == 0 else ""
    if hp: hook_path = (Path(hp) if Path(hp).is_absolute() else (root / hp)) / "pre-push"
    else:
        prc, rel_hook = _git(root, "rev-parse", "--git-path", "hooks/pre-push")
        hook_path = (Path(rel_hook) if Path(rel_hook).is_absolute() else root / rel_hook) if prc == 0 and rel_hook else (root / ".git/hooks/pre-push")
    if not hook_path.is_file():
        extra = " (stale lefthook.yml found with no active pre-push hook)" if (root / "lefthook.yml").is_file() else ""
        if (root / ".githooks/pre-push").is_file():
            return CheckResult("git-hooks", "FAIL", f"no active pre-push hook at {hook_path.name}{extra}; .githooks/pre-push exists but core.hooksPath is unset", "git config --local core.hooksPath .githooks")
        return CheckResult("git-hooks", "FAIL", f"no active git pre-push hook{extra}", "uv run lockstep init")
    raw = hook_path.read_bytes()
    if not any(tok in raw.decode("utf-8", errors="replace") for tok in _PRE_PUSH_TOKENS):
        return CheckResult("git-hooks", "FAIL", f"active pre-push hook ({hook_path}) does not run `lockstep pre-push`", "add `lockstep pre-push` to the active pre-push hook or run `lockstep init`")
    if b"\r\n" in raw:
        return CheckResult("git-hooks", "FAIL", f"active pre-push hook ({hook_path}) has CRLF line endings (breaks /bin/sh)", "convert .githooks/pre-push to LF and add `.githooks/* text eol=lf` in .gitattributes")
    if sys.platform != "win32" and not os.access(hook_path, os.X_OK):
        return CheckResult("git-hooks", "FAIL", f"active pre-push hook ({hook_path}) is not executable", f"chmod +x {hook_path}")
    if hp and hook_path.resolve() == (root / ".githooks/pre-push").resolve():
        mrc, mode_out = _git(root, "ls-files", "-s", ".githooks/pre-push")
        if mrc == 0 and mode_out and not mode_out.startswith("100755 "):
            return CheckResult("git-hooks", "WARN", ".githooks/pre-push is tracked as 100644 (works on Windows; POSIX needs 100755)", "git update-index --chmod=+x .githooks/pre-push")
    return CheckResult("git-hooks", "PASS", f"active pre-push hook verified ({hook_path.relative_to(root).as_posix() if hook_path.resolve().is_relative_to(root.resolve()) else hook_path})")


def _hook_commands(data: dict, rel: str, event: str) -> list[str]:
    groups = (data.get("lockstep") if rel == ".agents/hooks.json" else data.get("hooks"))
    groups = groups.get(event) if isinstance(groups, dict) else None
    if not isinstance(groups, list): return []
    if rel == ".agents/hooks.json" and event == "SessionStart":
        return [str(h.get("command", "")) for h in groups if isinstance(h, dict)]
    return [str(h.get("command", "")) for g in groups if isinstance(g, dict) for h in (g.get("hooks") or []) if isinstance(h, dict)]


def _check_editor_hooks(root: Path) -> CheckResult:
    required = (("PreToolUse", ("lockstep-hook", "lockstep.hook")), ("PostToolUse", ("lockstep refresh", "lockstep.cli refresh")),
                ("SessionStart", ("lockstep session-start", "lockstep.cli session-start")))
    missing_files, broken = [], []
    for rel in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json"):
        path = root / rel
        if not path.is_file(): missing_files.append(rel); continue
        try: data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc: broken.append(f"{rel} (invalid JSON: {exc})"); continue
        if not isinstance(data, dict): broken.append(f"{rel} (root is not a JSON object)"); continue
        broken.extend(f"{rel} missing {ev}" for ev, toks in required if not any(t in cmd for cmd in _hook_commands(data, rel, ev) for t in toks))
    if broken: return CheckResult("editor-hooks", "FAIL", "; ".join(broken[:4]), "uv run lockstep init")
    if missing_files: return CheckResult("editor-hooks", "WARN", f"missing editor hook file(s): {', '.join(missing_files)}", "uv run lockstep init")
    return CheckResult("editor-hooks", "PASS", "Claude Code, Codex, and Antigravity hooks configured")


def _extract_pins(root: Path) -> tuple[dict[str, set[str]], list[str]]:
    pins: dict[str, set[str]] = {}
    floating: list[str] = []
    for rel in _PIN_FILES:
        path = root / rel
        if not path.is_file(): continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in _CANON_URL_RE.finditer(text):
            ref = m.group("ref")
            if not ref:
                if rel != "pyproject.toml" or not re.search(r"\b(?:rev|tag)\s*=", text[m.end():m.end() + 80]):
                    floating.append(f"{rel} (unpinned canonical URL)")
            elif not _VALID_REF_RE.fullmatch(ref): floating.append(f"{rel} (@{ref})")
            else: pins.setdefault(rel, set()).add(ref)
        if rel == "pyproject.toml":
            for m in _PYPROJECT_SRC_RE.finditer(text):
                kind, val = m.group(2), m.group(4)
                if kind == "branch" or not _VALID_REF_RE.fullmatch(val): floating.append(f"pyproject.toml ({kind} = {val!r})")
                else: pins.setdefault(rel, set()).add(val)
    return pins, floating


def _check_pins(root: Path) -> CheckResult:
    pins, floating = _extract_pins(root)
    if floating: return CheckResult("pins", "FAIL", f"floating or unpinned canonical ref(s): {', '.join(dict.fromkeys(floating))}", "lockstep upgrade --ref <40-char-sha>")
    unique = sorted({ref for refs in pins.values() for ref in refs})
    if len(unique) > 1:
        summary = ", ".join(f"{rel}={','.join(sorted(refs))}" for rel, refs in sorted(pins.items()))
        return CheckResult("pins", "FAIL", f"mixed canonical pins ({summary})", f"lockstep upgrade --ref {unique[-1]}")
    if not unique:
        return CheckResult("pins", "PASS", "canonical source repo (no external pin needed)" if (root / "src/lockstep").is_dir() else "no external canonical @ref pins found")
    return CheckResult("pins", "PASS", f"all {len(pins)} pinned file(s) aligned at {unique[0][:12]}")


def _find_gitleaks() -> str | None:
    if found := shutil.which("gitleaks"): return found
    if local := os.environ.get("LOCALAPPDATA"):
        base = Path(local) / "Microsoft" / "WinGet"
        return next((str(c) for c in (base / "Links" / "gitleaks.exe", *sorted(base.glob("Packages/*Gitleaks*/gitleaks.exe"))) if c.is_file()), None)
    return None


def _check_host_tools() -> CheckResult:
    if missing_req := [t for t in ("git", "uv") if not shutil.which(t)]:
        return CheckResult("host-tools", "FAIL", f"missing required tool(s): {', '.join(missing_req)}", "install git and uv (https://docs.astral.sh/uv/)")
    if not _find_gitleaks():
        return CheckResult("host-tools", "WARN", "git and uv found; gitleaks not found on PATH or WinGet", "install gitleaks (https://github.com/gitleaks/gitleaks)")
    return CheckResult("host-tools", "PASS", "git, uv, and gitleaks available")


def _check_git_hygiene(root: Path) -> CheckResult:
    if not (root / ".git").exists(): return CheckResult("git-hygiene", "WARN", "not a git repository", "git init")
    rc, val = _git(root, "config", "--get", "--bool", "fetch.prune")
    if rc == 0 and val.lower() == "true": return CheckResult("git-hygiene", "PASS", "git fetch.prune is enabled")
    return CheckResult("git-hygiene", "WARN", "git fetch.prune is not enabled (deleted remote branches stay stale locally)", "git config --global fetch.prune true")


def _check_remote_backup(root: Path) -> CheckResult:
    if not (root / ".git").exists(): return CheckResult("remote-backup", "WARN", "not a git repository", "git init")
    rc, url = _git(root, "remote", "get-url", "origin")
    if rc == 0 and url: return CheckResult("remote-backup", "PASS", f"git origin remote configured ({url})")
    return CheckResult("remote-backup", "WARN", "no git origin remote configured (repo is local-only and not backed up)", f"gh repo create {root.name} --private --source . --remote origin --push")


def _check_gate_drift(root: Path) -> CheckResult:
    if not (root / SIDE_FILE).is_file() or not ((root / "src").is_dir() or (root / "openspec/specs").is_dir()):
        return CheckResult("gate-drift", "PASS", "no src/ or openspec/specs/ yet")
    try: cfg, side = load_checks_config(root), load_side_file(root)
    except (ConfigError, ValueError): return CheckResult("gate-drift", "WARN", f"{SIDE_FILE} invalid; gate drift not evaluated", f"fix {SIDE_FILE}")
    off = [n for n, on in (("guard.spec_first", guard_feature_mode(side, "spec_first") != "off"), ("checks.docs", cfg.mode("docs") != "off")) if not on]
    return CheckResult("gate-drift", "WARN", f"recommended lean gate(s) off: {', '.join(off)}", f"enable guard.spec_first: block and checks.docs: block|warn in {SIDE_FILE}") if off else CheckResult("gate-drift", "PASS", "recommended lean gates active (guard.spec_first, checks.docs)")


def _gh_api_json(root: Path, name: str, suffix: str, fix_tpl: str) -> tuple[str | None, object | None, CheckResult | None]:
    if not shutil.which("gh"): return None, None, CheckResult(name, "WARN", f"gh CLI not installed; cannot inspect {name}", "install gh and run `gh auth login`")
    rc, url = _git(root, "remote", "get-url", "origin")
    found = ORIGIN_NAME.search(url) if rc == 0 else None
    if not found: return None, None, CheckResult(name, "WARN", "no GitHub origin remote detected", "configure origin remote")
    slug = f"{found.group(1)}/{found.group(2)}"
    try: done = subprocess.run(["gh", "api", f"repos/{slug}{suffix}"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.SubprocessError) as exc: return None, None, CheckResult(name, "WARN", f"gh api failed ({exc})", fix_tpl.format(slug=slug))
    if done.returncode != 0: return None, None, CheckResult(name, "WARN", f"could not query {name} for {slug}", fix_tpl.format(slug=slug))
    try: return slug, json.loads(done.stdout or "null"), None
    except ValueError: return slug, None, None


def _check_ruleset_online(root: Path) -> CheckResult:
    slug, rulesets, err = _gh_api_json(root, "ruleset", "/rulesets", "ship-ruleset --repo {slug}")
    if err: return err
    if isinstance(rulesets, list) and any(isinstance(r, dict) and (r.get("name") == "ship" or "ship" in json.dumps(r)) for r in rulesets):
        return CheckResult("ruleset", "PASS", f"`ship` GitHub ruleset active on {slug}")
    return CheckResult("ruleset", "WARN", f"no `ship` GitHub ruleset active on {slug}", f"ship-ruleset --repo {slug}")


def _check_branch_delete_online(root: Path) -> CheckResult:
    slug, info, err = _gh_api_json(root, "branch-delete", "", "gh repo edit {slug} --delete-branch-on-merge")
    if err: return err
    if isinstance(info, dict) and info.get("delete_branch_on_merge") is True:
        return CheckResult("branch-delete", "PASS", f"deleteBranchOnMerge enabled on {slug}")
    return CheckResult("branch-delete", "WARN", f"deleteBranchOnMerge is disabled on {slug}", f"gh repo edit {slug} --delete-branch-on-merge")


def _check_trace_guard(root: Path) -> CheckResult:
    if msg := silent_trace_off_issue(root):
        return CheckResult("trace-guard", "FAIL", msg.replace(" is off ", " is silently off "), f"set checks.trace: block in {SIDE_FILE} (or record trace.off_reason)")
    specs = root / "openspec" / "specs"
    n = sum(1 for _ in specs.glob("*/spec.md")) if specs.is_dir() else 0
    if n == 0 or not (root / SIDE_FILE).is_file(): return CheckResult("trace-guard", "PASS", "no openspec/specs yet")
    missing, cands = missing_source_dirs(root)
    if missing:
        fix = f"set [tool.lockstep] source = {cands!r} in pyproject.toml" if cands else "fix [tool.lockstep] source in pyproject.toml"
        return CheckResult("trace-guard", "FAIL", f"source folder(s) missing: {', '.join(missing)}", fix)
    dirs = source_dirs(root)
    partial = [d.relative_to(root).as_posix() for d in dirs if not d.is_dir()] if any(d.is_dir() for d in dirs) else []
    if partial:
        return CheckResult("trace-guard", "WARN", f"optional secondary source folder(s) missing: {', '.join(partial)}", "create the folder or remove it from [tool.lockstep] source in pyproject.toml")
    try: cfg = load_checks_config(root)
    except ConfigError: return CheckResult("trace-guard", "WARN", f"{SIDE_FILE} invalid; trace check not evaluated", f"fix {SIDE_FILE}")
    if cfg.mode("trace") == "block": return CheckResult("trace-guard", "PASS", f"spec traceability active ({n} spec(s), checks.trace: block)")
    return CheckResult("trace-guard", "WARN", f"checks.trace is {cfg.mode('trace')} for {n} spec(s)" + (f" (reason: {cfg.trace_off_reason})" if cfg.trace_off_reason else ""), f"set checks.trace: block in {SIDE_FILE}")


def diagnose(root: Path, *, online: bool = False) -> list[CheckResult]:
    """Run all read-only Lockstep health checks against `root`."""
    root = root.resolve()
    results = [_check_config(root), _check_git_hooks(root), _check_editor_hooks(root), _check_pins(root), _check_host_tools(), _check_trace_guard(root), _check_git_hygiene(root), _check_remote_backup(root), _check_gate_drift(root)]
    if online: results.extend((_check_ruleset_online(root), _check_branch_delete_online(root)))
    return results


def doctor_cli(argv: list[str]) -> int:
    """CLI entrypoint for `lockstep doctor [--repo PATH] [--json] [--online]`."""
    ap = argparse.ArgumentParser(prog="lockstep doctor", description="diagnose Lockstep config, hooks, pins, and host tools")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--json", action="store_true", dest="as_json", help="emit JSON results")
    ap.add_argument("--online", action="store_true", help="also query GitHub rulesets via `gh api`")
    try: args = ap.parse_args(argv)
    except SystemExit as exc: return int(exc.code or 0) if isinstance(exc.code, int) else 2
    results = diagnose(args.repo, online=args.online)
    fails, warns, passes = sum(r.status == "FAIL" for r in results), sum(r.status == "WARN" for r in results), sum(r.status == "PASS" for r in results)
    if args.as_json: print(json.dumps({"checks": [asdict(r) for r in results], "pass": passes, "warn": warns, "fail": fails, "exit": int(bool(fails))}, indent=2))
    else:
        for r in results: print(f"{r.status:4} {r.name:13} {r.detail}" + (f"  [fix: {r.fix}]" if r.fix and r.status != "PASS" else ""))
        print(f"RESULT doctor pass={passes} warn={warns} fail={fails} exit={int(bool(fails))}")
    return int(bool(fails))


def _resolve_target_ref(raw_ref: str | None) -> str:
    if raw_ref is None:
        src = _default_source()
        raw_ref = src.split("@", 1)[1] if "@" in src else ""
    ref = raw_ref.strip()
    if not _VALID_REF_RE.fullmatch(ref): raise ValueError(f"invalid --ref {raw_ref!r}: expected a 40-char lowercase hex commit SHA or v<semver> tag (never a branch name)")
    return ref


def _rewrite_file_text(rel: str, text: str, target_ref: str) -> str:
    updated = _CANON_URL_RE.sub(lambda m: m.group(0) if rel == "pyproject.toml" and not m.group("ref") else f"{m.group('prefix')}@{target_ref}", text)
    return _PYPROJECT_SRC_RE.sub(lambda m: f'{m.group(1)}rev{m.group(3)}{target_ref}{m.group(5)}', updated) if rel == "pyproject.toml" else updated


def upgrade_repo(root: Path, ref: str | None = None, *, check: bool = False) -> tuple[int, str, list[str]]:
    """Update pinned canonical Lockstep refs in `root`; under `check=True`, exit 1 if stale without writing."""
    root, target = root.resolve(), _resolve_target_ref(ref)
    changed, pending = [], []
    for rel in _PIN_FILES:
        path = root / rel
        if not path.is_file(): continue
        raw_bytes = path.read_bytes()
        original = raw_bytes.decode("utf-8").replace("\r\n", "\n")
        eol = "\n" if rel == ".githooks/pre-push" else ("\r\n" if b"\r\n" in raw_bytes else "\n")
        updated = _rewrite_file_text(rel, original, target)
        if updated == original: continue
        if rel.endswith(".json"):
            try: json.loads(updated)
            except ValueError as exc: raise ValueError(f"refusing to write invalid JSON to {rel}: {exc}") from exc
        changed.append(rel); pending.append((path, updated, eol))
    if not check:
        for path, updated, eol in pending: path.write_text(updated, encoding="utf-8", newline=eol)
    return (1 if check and changed else 0), target, changed


def upgrade_cli(argv: list[str]) -> int:
    """CLI entrypoint for `lockstep upgrade [--repo PATH] [--ref REF] [--check]`."""
    ap = argparse.ArgumentParser(prog="lockstep upgrade", description="update pinned canonical Lockstep refs across repo files")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--ref", default=None, help="target 40-char commit SHA or v<semver> tag (default: current canonical ref)")
    ap.add_argument("--check", action="store_true", help="report stale pins and exit 1 without writing")
    try: args = ap.parse_args(argv)
    except SystemExit as exc: return int(exc.code or 0) if isinstance(exc.code, int) else 2
    try: rc, target, changed = upgrade_repo(args.repo, args.ref, check=args.check)
    except (ValueError, OSError) as exc: print(f"error: {exc}", file=sys.stderr); return 2
    verb, key = ("stale  ", "stale") if args.check else ("updated", "updated")
    for rel in changed: print(f"{verb} {rel}")
    print(f"RESULT upgrade ref={target[:12]} {key}={len(changed)} exit={rc}")
    return rc
