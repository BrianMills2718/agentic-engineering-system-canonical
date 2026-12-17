"""`lockstep check --repo PATH [--base REF] [--json]`: is a whole working tree still on its plan?

The edit hook (`lockstep.hook`) judges one edit while an agent works. This judges every
change at once, after the agent stops, before commit or merge.

A change is every file that differs from `--base` (default HEAD), staged or not,
plus every untracked file git does not ignore. For each one:

  - under a governed folder and not named in `lockstep.yaml` `layout:`: block;
  - a planned file deleted: block;
  - a planned Python source file to which the change adds a public function or class the plan does not declare,
    or gives a declared function another signature (`lockstep.symbol_gate`): block;
  - a planned file whose layout and symbols match: allowed;
  - Lockstep's side file (`lockstep.yaml`) changed: allowed and reported, because the check reads the side file
    as it is at `--base`, never from the tree it judges, so a change cannot loosen its own rules;
  - anything else (outside governed folders): ignored, counted.

Nothing from the checked tree is executed. Git runs with hooks, fsmonitor,
external diff drivers and textconv turned off.

Exit 0 allow, 1 block, 2 the check could not run. Text output is one line per checked
file and a final `OUTCOME` line; `--json` prints the same as one object.

Implements: lockstep-checks/the-plan-is-openspec-plus-layout-rows, lockstep-checks/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block, lockstep-checks/every-refusal-in-a-layout-repository-names-a-layout-command, lockstep-checks/lockstep-installs-from-aes-canonical, lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes

Requirement text (generated):
    lockstep-checks/the-plan-is-openspec-plus-layout-rows: In a repository whose `lockstep.yaml` has
        a `layout:` list, Lockstep SHALL take the planned files from the `layout:` rows (path,
        purpose, the OpenSpec requirements it implements, its tests, optionally its typed exports),
        the governed folders from `governed:`, and the requirement text from OpenSpec. `lockstep
        layout` SHALL create missing planned Python files with a concise module docstring holding
        the row's purpose and its `Implements:` pointer line (without `[[[cog` blocks or copied
        requirement prose), plus stubs for any declared exports, leaving existing files untouched. A
        `governed:` entry ending in `/` covers every path under it, `.` covers the whole repository,
        and any other entry covers that one file or a folder of that name.
    lockstep-checks/a-planned-file-without-a-cog-plan-copy-is-judged-by-its-implements-block: In a
        layout repository, a planned file carries `Implements:` pointers (with `Requirement text
        (generated):` synced from accepted `openspec/specs/` by `lockstep check project` and
        `PostToolUse` `lockstep refresh` unless `project.docstring_text: false`); the edit hook and
        whole-tree check SHALL allow editing planned files without injecting OpenSpec prose at edit
        time and without blocking on stale docstring copies during `PreToolUse` edits.
    lockstep-checks/every-refusal-in-a-layout-repository-names-a-layout-command: In a layout
        repository, the whole-tree commit check SHALL judge a planned file's docstring the same way
        the edit hook does (allowing pointer-only files). A refusal for an undeclared, removed or
        retyped public symbol SHALL name the file's layout row `exports:` in lockstep.yaml as where
        to declare it. Every edit-hook refusal SHALL end by pointing to the layout rows in
        `lockstep.yaml` and to `uv run lockstep show <file>`, and SHALL NOT point to `python -m
        lockstep.wiki`.
    lockstep-checks/lockstep-installs-from-aes-canonical: Installing this repository SHALL provide
        the Python package `lockstep` and the commands `lockstep` and `lockstep-hook`, which run
        Lockstep's whole-tree check and its agent edit hook. Running `lockstep --help` or `lockstep
        -h` SHALL print the available subcommands and exit 0; an unknown subcommand or no arguments
        SHALL print the same usage to stderr and exit 2.
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes: `lockstep check prior-art`
        and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:`
        in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the
        repository has a `layout:`/`governed:`/`document_homes:` plan and `off` otherwise), and
        `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same
        effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed
        `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from lockstep.aes_bridge import artifact_for_path, find_root
from lockstep.layout_plan import document_homes, layout_problems, misplaced_documents, research_promotion_problems
from lockstep.side_file import SIDE_FILE, side_file_problems
from lockstep.unplanned_files import unplanned_reason

SAFE_GIT = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", *SAFE_GIT, "-C", str(repo), *args], capture_output=True, text=True)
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
    from lockstep.symbol_gate import added_symbol_problems

    try:
        before: str | None = _git(root, "show", f"{base}:{rel}")
    except Exception:  # noqa: BLE001  # absent at the base: a new file, judged whole
        before = None
    return added_symbol_problems(root, rel, (root / rel).read_text(encoding="utf-8"), before)


def _unadopted_or_document_homes(repo: Path, base: str) -> dict:
    """Whole-tree document_homes and research promotion-wall check for a layout-free repo, or the unadopted allow decision."""
    if not (repo / SIDE_FILE).is_file():
        return {"decision": "allow", "adopted": False, "files": [], "ignored": 0,
                "summary": "Not a Lockstep layout repository (no `layout:` in lockstep.yaml); nothing checked."}
    side_errs = side_file_problems(repo, {})
    if not side_errs and not document_homes(repo) and not (repo / "research").is_dir():
        return {"decision": "allow", "adopted": False, "files": [], "ignored": 0,
                "summary": "Not a Lockstep layout repository (no `layout:` in lockstep.yaml); nothing checked."}
    problems = side_errs + misplaced_documents(repo) + research_promotion_problems(repo)
    files = [{"path": SIDE_FILE, "kind": "layout", "blocks": True, "reason": p} for p in problems]
    counts = {k: 0 for k in ("planned", "unplanned", "stale", "symbols", "deleted", "side_file")}
    summary = ("Held: " + " ".join(problems) if problems else
               "Lockstep: document_homes checked, no misplaced document.")
    return {"decision": "block" if problems else "allow", "adopted": True, "base": base, "files": files,
            "ignored": 0, "counts": counts, "summary": summary}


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
    from lockstep.checks.config import ConfigError, load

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


from lockstep.cli import _CLI_USAGE, _SUBCOMMANDS, cli  # noqa: F401, E402  # re-exported for existing callers importing lockstep.check.cli


if __name__ == "__main__":
    raise SystemExit(main())
