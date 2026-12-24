"""`lockstep check --repo PATH [--base REF] [--json]`: is a whole working tree still on its plan?

The edit hook (`lockstep.hook`) judges one edit while an agent works. This judges every
change at once, after the agent stops, before commit or merge.

A change is every file that differs from `--base` (default HEAD), staged or not,
plus every untracked file git does not ignore. For each one:

  - under a governed folder and not named in `lockstep.yaml` `layout:`: block;
  - a planned file deleted: block;
  - a planned Python source file to which the change adds a public function or class the plan does not declare,
    or gives a declared function another signature (`lockstep.guard_domain.symbol_gate`): block;
  - a planned file whose layout and symbols match: allowed;
  - Lockstep's side file (`lockstep.yaml`) changed: allowed and reported, because the check reads the side file
    as it is at `--base`, never from the tree it judges, so a change cannot loosen its own rules;
  - anything else (outside governed folders): ignored, counted.

Nothing from the checked tree is executed. Git runs with hooks, fsmonitor,
external diff drivers and textconv turned off.

Exit 0 allow, 1 block, 2 the check could not run. Text output is one line per checked
file and a final `OUTCOME` line; `--json` prints the same as one object.

Status: Active in verify and pre-push; `layout:` rows are opt-in while `document_homes:` blocks.

Implements: check-layout/a-document-outside-its-home-is-reported
Implements: check-layout/a-layout-row-lists-what-its-file-implements
Implements: check-layout/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block
Implements: check-layout/aes-plans-every-tracked-file
Implements: check-layout/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml
Implements: check-layout/every-refusal-in-a-layout-repository-names-a-layout-command
Implements: check-layout/generated-wiki-pages-need-no-layout-row
Implements: check-layout/lockstep-cli-entrypoint-does-not-import-legacy-agentic-engineering-system
Implements: check-layout/lockstep-governs-its-own-package
Implements: check-layout/lockstep-installs-from-aes-canonical
Implements: check-layout/prior-art-and-layout-checks-obey-lockstep-yaml-modes
Implements: check-layout/the-plan-is-openspec-plus-layout-rows
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from lockstep.plumbing.layout_io import artifact_for_path, find_root
from lockstep.plumbing.layout_io import document_homes, layout_problems, misplaced_documents, research_promotion_problems
from lockstep.plumbing.side_file import SIDE_FILE, side_file_problems

SAFE_GIT = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *SAFE_GIT, "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()[:300]}")
    return proc.stdout


def changed_files(repo: Path, base: str = "HEAD") -> list[tuple[str, bool]]:
    """(path relative to the repository, still exists) for every change against `base`."""
    paths = [p for p in _git(repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "--no-textconv",
                             base).splitlines() if p]
    paths += [p for p in _git(repo, "ls-files", "--others", "--exclude-standard").splitlines() if p]
    seen: dict[str, bool] = {}
    for p in paths:
        seen.setdefault(p, (repo / p).exists())
    return sorted(seen.items())


def _added_symbols(root: Path, base: str, rel: str) -> list[str]:
    """The undeclared public symbols and changed declared signatures this change adds to `rel`."""
    from lockstep.plumbing.symbol_io import added_symbol_problems

    try:
        before: str | None = _git(root, "show", f"{base}:{rel}")
    except Exception:  # noqa: BLE001  # absent at the base: a new file, judged whole
        before = None
    return added_symbol_problems(root, rel, (root / rel).read_text(encoding="utf-8"), before)


def _unadopted_or_document_homes(repo: Path, base: str) -> dict:
    """Whole-tree document_homes, research promotion-wall, and convention-governed folder check for a layout-free repo."""
    if not (repo / SIDE_FILE).is_file():
        return {"decision": "allow", "adopted": False, "files": [], "ignored": 0,
                "summary": "Not a Lockstep layout repository (no `layout:` in lockstep.yaml); nothing checked."}
    side_errs = side_file_problems(repo, {})
    gov_roots = _governed_at(repo, base)
    if not side_errs and not document_homes(repo) and not (repo / "research").is_dir() and not gov_roots:
        return {"decision": "allow", "adopted": False, "files": [], "ignored": 0,
                "summary": "Not a Lockstep layout repository (no `layout:` in lockstep.yaml); nothing checked."}
    problems = side_errs + misplaced_documents(repo) + research_promotion_problems(repo)
    files: list[dict] = [{"path": SIDE_FILE, "kind": "layout", "blocks": True, "reason": p} for p in problems]
    ignored = 0
    if gov_roots:
        for rel, exists in changed_files(repo, base):
            if rel == SIDE_FILE:
                files.append({"path": rel, "kind": "side_file", "blocks": False,
                              "reason": f"{rel} changes here. Convention governance checks governed folders against OpenSpec capabilities."})
                continue
            unplanned = unplanned_reason(repo, rel, base) if exists else None
            if unplanned:
                files.append({"path": rel, "kind": "unplanned", "blocks": True, "reason": unplanned})
            elif exists and is_governed(repo, rel, base):
                cap = convention_capability(repo, rel) or "planned"
                files.append({"path": rel, "kind": "planned", "artifact": cap, "blocks": False,
                              "reason": f"{rel} matches OpenSpec capability `{cap}`."})
            else:
                ignored += 1
    counts = {k: sum(f["kind"] == k for f in files)
              for k in ("planned", "unplanned", "stale", "symbols", "deleted", "side_file")}
    block = any(f["blocks"] for f in files)
    summary = ("Held: " + " ".join(f["reason"] for f in files if f["blocks"]) if block else
               f"Lockstep: {counts['planned']} governed file{'s' if counts['planned'] != 1 else ''} and document_homes checked.")
    return {"decision": "block" if block else "allow", "adopted": True, "base": base, "files": files,
            "ignored": ignored, "counts": counts, "summary": summary}


def check(repo: Path, base: str = "HEAD") -> dict:
    """The decision for a working tree, with one plain-words reason per checked file."""
    repo = repo.resolve()
    root = find_root(repo)
    if root is None or root.resolve() != repo:
        return _unadopted_or_document_homes(repo, base)
    files: list[dict] = [
        {"path": SIDE_FILE, "kind": "layout", "blocks": True, "reason": p}
        for p in side_file_problems(root, {}) + layout_problems(root)
    ]
    ignored = 0
    for rel, exists in changed_files(repo, base):
        art = artifact_for_path(root, rel)
        if art is not None and not exists:
            files.append({"path": rel, "kind": "deleted", "artifact": art, "blocks": True,
                          "reason": f"{rel} is a planned file ({art}) and the change deletes it."})
            continue
        if art is None and rel == SIDE_FILE:
            files.append({"path": rel, "kind": "side_file", "blocks": False,
                          "reason": f"{rel} changes here. This check reads the side file as it is at {base}, "
                                    "so the change cannot loosen the rules it is judged by; "
                                    "the new version applies once it is committed on its own."})
            continue
        if art is None:
            unplanned = unplanned_reason(root, rel, base) if exists else None
            if unplanned:
                files.append({"path": rel, "kind": "unplanned", "blocks": True, "reason": unplanned})
            else:
                ignored += 1
            continue
        if added := _added_symbols(root, base, rel):
            files.append({"path": rel, "kind": "symbols", "artifact": art, "blocks": True, "reason": " ".join(added)})
        else:
            files.append({"path": rel, "kind": "planned", "artifact": art, "blocks": False,
                          "reason": f"{rel} is in the plan ({art}) and matches its declared layout."})
    counts = {k: sum(f["kind"] == k for f in files)
              for k in ("planned", "unplanned", "stale", "symbols", "deleted", "side_file")}
    block = any(f["blocks"] for f in files)
    if block:
        summary = "Held: " + " ".join(f["reason"] for f in files if f["blocks"])
    else:
        summary = (f"Lockstep: {counts['planned']} planned file{'s' if counts['planned'] != 1 else ''} checked, "
                   "none stale, no unplanned file in a governed folder."
                   + (f" {SIDE_FILE} changed; judged by its version at {base}." if counts["side_file"] else ""))
    return {"decision": "block" if block else "allow", "adopted": True, "base": base, "files": files,
            "ignored": ignored, "counts": counts, "summary": summary}


def main(argv: list[str] | None = None) -> int:
    from lockstep.plumbing.checks_config import ConfigError, load

    ap = argparse.ArgumentParser(prog="lockstep check", description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--base", default="HEAD", help="compare against this git ref (default HEAD)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        layout_mode = load(a.repo).mode("layout")
    except ConfigError as exc:
        if a.json:
            print(json.dumps({"decision": "error", "error": f"ConfigError: {exc}"}))
        else:
            print(f"OUTCOME error ConfigError: {exc}")
        return 2
    if layout_mode == "off":
        if a.json:
            print(json.dumps({"decision": "allow", "skipped": "off", "adopted": True, "base": a.base,
                              "files": [], "ignored": 0, "counts": {}, "summary": "layout check skipped (checks.layout: off)"}))
        else:
            print("OUTCOME decision=allow skipped=off")
        return 0
    try:
        result = check(a.repo, a.base)
    except Exception as exc:  # noqa: BLE001  # the caller must see that no judgment was made
        if a.json:
            print(json.dumps({"decision": "error", "error": f"{type(exc).__name__}: {exc}"}))
        else:
            print(f"OUTCOME error {type(exc).__name__}: {exc}")
        return 2
    warn_only = layout_mode == "warn" and result["decision"] == "block"
    if a.json:
        print(json.dumps({**result, "decision": "warn"} if warn_only else result))
    else:
        for f in result["files"]:
            print(f"{'BLOCK' if f['blocks'] else 'OK'} {f['path']}: {f['reason']}")
        c = result.get("counts") or {}
        decision = "warn" if warn_only else result["decision"]
        print(f"OUTCOME decision={decision} files={len(result['files'])} unplanned={c.get('unplanned', 0)} "
              f"stale={c.get('stale', 0)} symbols={c.get('symbols', 0)} deleted={c.get('deleted', 0)} "
              f"ignored={result['ignored']}")
        if warn_only:
            print("warning: layout failed (mode warn in lockstep.yaml); not blocking")
    return 0 if warn_only else (1 if result["decision"] == "block" else 0)


from lockstep.cli import _CLI_USAGE, _SUBCOMMANDS, cli  # noqa: F401, E402  # re-exported for existing callers importing lockstep.checks_domain.check_layout.cli

# --- Unplanned governed-file checks (formerly unplanned_files.py) ---

from pathlib import Path, PurePosixPath

from lockstep.plumbing.layout_io import _governed_at, artifact_for_path, convention_capability, has_layout, is_generated_wiki_exempt, is_governed, target, under_governed
from lockstep.plumbing.side_file import SIDE_FILE, load_side_file


def governing_folder(root: Path, rel: str, base: str | None = None) -> str:
    """The governed root `rel` sits under, or an empty string."""
    return next((g for g in _governed_at(root, base) if under_governed(rel, g)), "")


def unplanned_reason(root: Path, rel: str, base: str | None = None) -> str | None:
    """Why `rel` is a file the plan does not declare, with how to declare it; or None.


    None when the layout plan declares the file, when it matches a 1-behavior OpenSpec capability
    in a layout-free governed folder, when it is a generated wiki page, or when it is outside every
    governed folder. While the side file cannot be read, every path except `lockstep.yaml` itself is
    refused so a broken side file cannot let an edit through.
    """
    try:
        load_side_file(root, base)
    except ValueError as exc:
        if rel == SIDE_FILE:
            return None
        return f"{rel} cannot be checked against the side file: {exc}. Fix {SIDE_FILE} first."
    if artifact_for_path(root, rel) is not None:
        return None
    if is_generated_wiki_exempt(rel):
        return None  # generator output of `lockstep check project` (lockstep.checks_domain.project_wiki), not a planned file
    if not is_governed(root, rel, base):
        return None
    if has_layout(root):
        return (f"{rel} is not in the plan: it is under the governed folder {governing_folder(root, rel, base)}, "
                f"and no `layout:` row in {SIDE_FILE} names it. Add a row for it (path, purpose, the OpenSpec "
                "requirements it implements, its tests) and have the plan approved first.")
    if convention_capability(root, rel) is not None:
        return None
    kebab = PurePosixPath(rel).stem.replace("_", "-")
    return (f"{rel} is not in the plan: it is under the governed folder {governing_folder(root, rel, base)} "
            f"in {SIDE_FILE}, and no OpenSpec capability `openspec/specs/{kebab}/spec.md` matches it. "
            "Add the OpenSpec capability first so each behavior has one spec and one file.")


def allowed_listing(root: Path, rel: str, cap: int = 15) -> str:
    """Plain text listing the files the plan does allow, for a refusal of `rel`; the same governed folder first.

    Reads the planned artifacts from `lockstep.yaml` `layout:` rows. At most `cap` paths are shown,
    then "and N more". An empty string when the plan names no file.
    """
    paths = sorted({(a.get("locator") or {}).get("exact_path") or "" for a in target(root).get("planned_artifacts") or []} - {""})
    folder = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
    paths.sort(key=lambda p: (not p.startswith(folder), p))  # stable: same folder first, each group alphabetical
    if not paths:
        return ""
    lines = ["The plan does allow these files:", *[f"  {p}" for p in paths[:cap]]]
    if len(paths) > cap:
        lines.append(f"  and {len(paths) - cap} more")
    return "\n".join(lines)

if __name__ == "__main__":
    raise SystemExit(main())
