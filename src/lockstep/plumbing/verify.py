"""Cross-platform repository check runner (`python -m lockstep.plumbing.verify`).

Replaces the POSIX shell check sequence in `Makefile` so `ship` and local checks run identically
on Windows and Linux without GNU `make` or `bash`.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

DOCS_ONLY_RE = re.compile(
    r"^(openspec/changes/archive/|generated/|docs/generated/|docs/INDEX\.md$|wiki/|docs/retired/|docs/architecture/|\.project-brain/|AGENTS\.md$|CLAUDE\.md$)"
)
TRACE_PAREN_RE = re.compile(r"  \(.*")
MULTI_SPACE_RE = re.compile(r"  +")
COPY_BAD_RE = re.compile(r"^(stale|no-copy) ")
COPY_IGNORED_RE = re.compile(r" docs/(status\.md|links\.json)$")


def _env_with_src(repo: Path) -> dict[str, str]:
    src = str((repo / "src").resolve())
    existing = os.environ.get("PYTHONPATH", "")
    parts = [p for p in existing.split(os.pathsep) if p]
    if src not in parts:
        parts.insert(0, src)
    return {**os.environ, "PYTHONPATH": os.pathsep.join(parts)}


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def _merge_base(repo: Path, base_ref: str) -> str:
    res = _git(repo, "merge-base", "HEAD", base_ref)
    return res.stdout.strip() if res.returncode == 0 else ""


def _run_py(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args], cwd=repo, env=_env_with_src(repo),
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )


def _run_lockstep(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return _run_py(repo, ["-m", "lockstep.cli", *args])


def _print_tail(out: str, lines: int = 20) -> None:
    tail = "\n".join(out.rstrip().splitlines()[-lines:])
    if tail:
        print(tail)


def _emit_res(res: subprocess.CompletedProcess[str]) -> int:
    if res.stdout: print(res.stdout, end="")
    if res.stderr: print(res.stderr, end="", file=sys.stderr)
    return res.returncode


def _check_doc_facts(repo: Path) -> int:
    code = ("import sys; from pathlib import Path; from lockstep.checks_domain.project_facts import project_facts; "
            "stale = project_facts(Path(sys.argv[1]), check=True); print(f'Declared fact projections stale: {len(stale)}'); "
            "print('\\n'.join(stale)) if stale else None; sys.exit(1 if stale else 0)")
    return _emit_res(_run_py(repo, ["-c", code, str(repo)]))


def _check_instructions(repo: Path) -> int:
    return _emit_res(_run_py(repo, ["-c", 'import sys; from lockstep.checks_cli import run; sys.exit(run(["instructions"]))']))


def _check_trace(repo: Path, accepted_path: Path, now_path: Path, trace_repo: Path) -> int:
    res = _run_py(
        repo,
        ["-c", "import sys; from lockstep.checks_cli import run; sys.exit(run(sys.argv[1:]))",
         "trace", "--repo", str(trace_repo)],
    )
    out = res.stdout + res.stderr
    if not any(line.startswith(("RESULT trace ", "trace: skipped (off)")) for line in out.splitlines()):
        _print_tail(out)
        print("check-trace: the trace check did not run")
        return 1
    findings = sorted({
        MULTI_SPACE_RE.sub(" ", TRACE_PAREN_RE.sub("", line))
        for line in res.stdout.splitlines()
        if not line.startswith("RESULT")
    })
    now_text = "".join(f"{line}\n" for line in findings)
    now_path.write_text(now_text, encoding="utf-8")
    accepted_lines = accepted_path.read_text(encoding="utf-8").splitlines(keepends=True) if accepted_path.is_file() else []
    now_lines = now_text.splitlines(keepends=True)
    diff = list(difflib.unified_diff(accepted_lines, now_lines, fromfile=str(accepted_path), tofile=str(now_path)))
    if diff:
        print("".join(diff), end="")
        print(f"check-trace: findings differ from {accepted_path} (+ a new finding to fix; - a fixed finding to delete from the list)")
        return 1
    print(f"RESULT check-trace accepted={len(accepted_lines)} exit=0")
    return 0


def _check_copies(repo: Path) -> int:
    res = _run_py(repo, ["-c", 'import sys; from lockstep.checks_cli import run; sys.exit(run(["project", "--check"]))'])
    out = res.stdout + res.stderr
    if not any(line.startswith("RESULT project ") for line in out.splitlines()):
        _print_tail(out)
        print("check-copies: the project check did not run")
        return 1
    bad = [line for line in out.splitlines() if COPY_BAD_RE.search(line) and not COPY_IGNORED_RE.search(line)]
    if bad:
        print("\n".join(bad))
        print("check-copies: run: lockstep check project (and add a plan copy to each no-copy file)")
        return 1
    print("RESULT check-copies exit=0")
    return 0


def _check_source_order(repo: Path) -> int:
    res = _run_py(repo, ["-c", 'import sys; from lockstep.checks_cli import run; sys.exit(run(["sources"]))'])
    out = res.stdout + res.stderr
    lines = out.splitlines()
    if any(line.startswith("sources: skipped (off)") for line in lines):
        print("sources: skipped (off)")
        return 0
    if not any(line.startswith("RESULT sources ") for line in lines):
        _print_tail(out)
        print("check-source-order: the sources check did not run")
        return 1
    bad = [line for line in lines if line.startswith("source-first ")]
    if bad:
        print("\n".join(bad))
        return 1
    print("RESULT check-source-order exit=0")
    return 0


def _format_gate(repo: Path, prefixes: tuple[str, ...], check_args: list[str], label: str, tail_lines: int = 20) -> int:
    res = _run_lockstep(repo, check_args)
    out = res.stdout + res.stderr
    matched = [line for line in out.splitlines() if line.startswith(prefixes)]
    if res.returncode != 0 or not matched:
        _print_tail(out, tail_lines)
        print(f"{label}: failed (exit {res.returncode})")
        return 1
    print("\n".join(matched))
    return 0


def _check_prior_art(repo: Path, base: str) -> int:
    prior_art = repo / "src" / "lockstep" / "ship_domain" / "prior_art.py"
    if base:
        diff = _git(repo, "diff", "--name-only", "--diff-filter=d", base, "HEAD", "--", "openspec/changes")
        files = [f for f in diff.stdout.splitlines() if f]
        if not files:
            print("check-prior-art: no OpenSpec change added or changed")
            return 0
        cmd = [str(prior_art), "--repo", ".", "--files", *files]
    else:
        cmd = [str(prior_art), "--repo", "."]
    res = _run_py(repo, cmd)
    if res.stdout:
        print(res.stdout, end="")
    if res.stderr:
        print(res.stderr, end="", file=sys.stderr)
    if res.returncode != 0:
        print(f"check-prior-art: failed (exit {res.returncode})")
        return 1
    return 0


def _check_md_cap(repo: Path) -> int:
    env_script = os.environ.get("MD_FILE_CAP")
    candidates = [
        Path(env_script) if env_script else None,
        # Optional legacy POSIX workspace script (uses signal.SIGHUP and ~/code2); skip unless explicitly installed there.
        Path.home() / "code2" / "workspace" / "scripts" / "md_file_cap.py",
    ]
    script = next((c for c in candidates if c is not None and c.is_file()), None)
    if script is None:
        print("md-file-cap: skipped (optional external workspace script not installed)")
        return 0
    res = _run_py(repo, [str(script), "--repo", ".", "--ref", "HEAD"])
    out = res.stdout + res.stderr
    matched = [line for line in out.splitlines() if line.startswith("md-file-cap: ")]
    if res.returncode != 0 or not matched:
        _print_tail(out)
        print(f"check-md-cap: failed (exit {res.returncode})")
        return 1
    print("\n".join(matched))
    return 0


def _check_format(repo: Path, base_ref: str) -> int:
    gates = (
        (("RESULT arch-check ", "arch: skipped (off)"), ["check", "arch", "check"], "check-format: lockstep check arch check", 20),
        (("RESULT sources ", "sources: skipped (off)"), ["check", "sources"], "check-format: lockstep check sources", 20),
        (("docmeta: ", "docmeta: skipped (off)"), ["check", "docmeta"], "check-format: lockstep check docmeta", 20),
        (("RESULT docs ", "docs: skipped (off)"), ["check", "docs"], "check-format: lockstep check docs", 20),
        (("RESULT test-first ", "test-first: skipped (off)"), ["check", "test-first", "--base", base_ref], "check-format: lockstep check test-first", 20),
        (("RESULT changed ", "changed: skipped (off)"), ["check", "changed", "--base", base_ref], "check-format: lockstep check changed", 20),
        (("RESULT suppressions ", "suppressions: skipped (off)"), ["check", "suppressions", "--base", base_ref], "check-format: lockstep check suppressions", 20),
        (("RESULT core-model ", "core-model: skipped (off)"), ["check", "core-model", "--base", base_ref], "check-format: lockstep check core-model", 20),
    )
    for prefixes, args, label, tail_lines in gates:
        if _format_gate(repo, prefixes, args, label, tail_lines) != 0:
            return 1
    base = _merge_base(repo, base_ref)
    if not base:
        print(f"check-format: no merge base with {base_ref}")
        return 1
    if _format_gate(repo, ("OUTCOME ",), ["check", "--repo", ".", "--base", base], "check-format: the whole-tree check") != 0:
        return 1
    if _check_prior_art(repo, base) != 0 or _check_md_cap(repo) != 0:
        return 1
    if _format_gate(repo, ("RESULT maintainability ", "maintainability: skipped (off)"),
                    ["check", "maintainability", "--repo", ".", "--base", base_ref], "check-maintainability", 30) != 0:
        return 1
    if _format_gate(repo, ("RESULT seams ", "seams: skipped (off)"),
                    ["check", "seams", "--repo", "."], "check-seams", 30) != 0:
        return 1
    print("RESULT check-format exit=0")
    return 0


def _is_docs_only(repo: Path, base_ref: str) -> bool:
    if os.environ.get("FORCE_FULL_CHECK"):
        return False
    base = _merge_base(repo, base_ref)
    if not base:
        return False
    diff = _git(repo, "diff", "--name-only", base).stdout.splitlines()
    untracked = _git(repo, "ls-files", "--others", "--exclude-standard").stdout.splitlines()
    changed = sorted({p for p in [*diff, *untracked] if p})
    return bool(changed) and all(DOCS_ONLY_RE.search(p) for p in changed)


def _convention_test_targets(repo: Path, path: str) -> list[str]:
    """Map `src/lockstep/<domain>_domain/<behavior>.py` or `src/aes_addons/<addon>/*.py` to matching tests."""
    parts = Path(path).parts
    if len(parts) == 4 and parts[0] == "src" and parts[1] == "aes_addons" and path.endswith(".py"):
        tfile = f"tests/aes_addons/test_{parts[2]}.py"
        return [tfile] if (repo / tfile).is_file() else []
    if len(parts) == 4 and parts[0] == "src" and parts[1] == "lockstep" and parts[2].endswith("_domain") and path.endswith(".py"):
        domain = parts[2].removesuffix("_domain")
        stem = Path(path).stem
        if stem == "__init__":
            return []
        tdir = repo / "tests" / domain
        if tdir.is_dir():
            return sorted(p.relative_to(repo).as_posix() for p in tdir.glob(f"test_{stem}*.py"))
    return []


def _classify_changed_path(repo: Path, path: str, rows: dict[str, list[str]], selected: set[str]) -> bool:
    """Add mapped test targets for `path`; return False when an unmapped code change forces the full suite."""
    if path.startswith("tests/") and Path(path).name.startswith("test_") and path.endswith(".py"):
        selected.add(path)
        return True
    if path in rows and rows[path]:
        selected.update(rows[path])
        return True
    if conv := _convention_test_targets(repo, path):
        selected.update(conv)
        return True
    return path.endswith((".md", ".yaml", ".yml", ".txt", ".json")) or path.startswith(("openspec/", "generated/", "docs/", "wiki/"))


def _changed_test_targets(repo: Path, base_ref: str) -> list[str]:
    base = _merge_base(repo, base_ref)
    if not base:
        return []
    changed = [f for f in _git(repo, "diff", "--name-only", base).stdout.splitlines() if f]
    if not changed:
        return []
    raw = yaml.safe_load((repo / "lockstep.yaml").read_text(encoding="utf-8")) or {}
    rows = {r["path"]: r.get("tests", []) for r in raw.get("layout", []) if isinstance(r, dict) and "path" in r}
    selected = {"tests/lockstep/test_aes_plans_every_file.py", "tests/test_check_trace_gate.py"}
    if not all(_classify_changed_path(repo, path, rows, selected) for path in changed):
        return []
    return sorted(t for t in selected if (repo / t).exists())


def _run_streamed(repo: Path, args: list[str]) -> int:
    return subprocess.run([sys.executable, *args], cwd=repo, env=_env_with_src(repo), check=False).returncode


def _run_tests_and_status(repo: Path, base_ref: str, scope: str) -> int:
    if _is_docs_only(repo, base_ref):
        print("Skipping mypy (docs/archive-only diff).")
        print(f"\nRunning fast doc-invariant tests (docs/archive-only diff since {base_ref}; set FORCE_FULL_CHECK=1 for full suite)...")
        return _run_streamed(repo, ["-m", "pytest", "tests/lockstep/test_aes_plans_every_file.py", "tests/test_check_trace_gate.py", "-q", "--tb=short"])
    print("\nRunning mypy...")
    if _run_streamed(repo, ["-m", "mypy", "src/", "--ignore-missing-imports"]) != 0:
        return 1
    eff_scope = "full" if os.environ.get("FORCE_FULL_CHECK") else scope
    targets = _changed_test_targets(repo, base_ref) if eff_scope == "changed" else []
    check_dir = repo / ".code2check"
    check_dir.mkdir(exist_ok=True)
    junit = check_dir / "junit.xml"
    junit.unlink(missing_ok=True)
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    clean = not bool(_git(repo, "status", "--porcelain").stdout.strip())
    (check_dir / "run.json").write_text(json.dumps({"commit": head, "clean": clean}) + "\n", encoding="utf-8")
    print()
    if targets:
        print(f"Running targeted tests (CHECK_TEST_SCOPE=changed; set FORCE_FULL_CHECK=1 for full suite): {' '.join(targets)}")
        status = _run_streamed(repo, ["-m", "pytest", *targets, "-q", "--tb=short", "-m", "not slow", "--junitxml=.code2check/junit.xml"])
    else:
        workers = os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", "2")
        print(f"Running full test suite (scope={eff_scope})...")
        status = _run_streamed(repo, ["-m", "pytest", "tests/", "-q", "--tb=short", "-n", workers, "-m", "not slow", "--junitxml=.code2check/junit.xml"])
    code = (
        "import sys; from pathlib import Path; "
        "from lockstep.checks_domain.status_report import record_tree_cli, report; "
        "from lockstep.checks_domain.project_wiki import results_page; "
        "from lockstep.plumbing.layout_io import generated_paths; "
        "r = Path(sys.argv[1]); p = r / generated_paths(r).results_page; p.parent.mkdir(parents=True, exist_ok=True); "
        "p.write_text(results_page(report(r)), encoding='utf-8'); "
        "sys.exit(record_tree_cli([]))"
    )
    if _run_streamed(repo, ["-c", code, str(repo)]) != 0:
        return 1
    return status


def _run_all(repo: Path, base_ref: str, scope: str, accepted: Path, now_path: Path, trace_repo: Path) -> int:
    steps = (
        ("", lambda: _check_doc_facts(repo)),
        ("\nRunning the instruction-file check...", lambda: _check_instructions(repo)),
        ("\nRunning the trace check against its accepted list...", lambda: _check_trace(repo, accepted, now_path, trace_repo)),
        ("\nRunning the plan-copy check...", lambda: _check_copies(repo)),
        ("\nRunning the requirement-order check...", lambda: _check_source_order(repo)),
        ("\nRunning the code2 format checks...", lambda: _check_format(repo, base_ref)),
    )
    for banner, fn in steps:
        if banner:
            print(banner)
        if fn() != 0:
            return 1
    if _run_tests_and_status(repo, base_ref, scope) != 0:
        return 1
    print("\nAll checks passed!")
    return 0


def _run_full(repo: Path, base_ref: str, accepted: Path, now_path: Path, trace_repo: Path) -> int:
    os.environ["FORCE_FULL_CHECK"] = "1"
    rc = _run_all(repo, base_ref, "full", accepted, now_path, trace_repo)
    if rc != 0:
        return rc
    workers = os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", "2")
    return _run_streamed(repo, ["-m", "pytest", "tests/", "-q", "--tb=short", "-n", workers, "-m", "slow"])


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `python -m lockstep.plumbing.verify`."""
    parser = argparse.ArgumentParser(description="Run AES canonical verification checks cross-platform.")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--base", default=os.environ.get("FORMAT_BASE", "origin/main"))
    parser.add_argument("--step", choices=("all", "full", "doc-facts", "instructions", "trace", "copies", "source-order", "format"), default="all")
    parser.add_argument("--scope", choices=("changed", "full"), default=os.environ.get("CHECK_TEST_SCOPE", "changed"))
    parser.add_argument("--trace-accepted", type=Path, default=None)
    parser.add_argument("--trace-now", type=Path, default=None)
    parser.add_argument("--trace-repo", type=Path, default=None)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    accepted = args.trace_accepted or (repo / "docs" / "planning" / "trace-accepted.txt")
    now_path = args.trace_now or (repo / ".trace-now.txt")
    trace_repo = args.trace_repo or repo
    steps = {
        "doc-facts": lambda: _check_doc_facts(repo),
        "instructions": lambda: _check_instructions(repo),
        "trace": lambda: _check_trace(repo, accepted, now_path, trace_repo),
        "copies": lambda: _check_copies(repo),
        "source-order": lambda: _check_source_order(repo),
        "format": lambda: _check_format(repo, args.base),
        "full": lambda: _run_full(repo, args.base, accepted, now_path, trace_repo),
        "all": lambda: _run_all(repo, args.base, args.scope, accepted, now_path, trace_repo),
    }
    return steps[args.step]()


if __name__ == "__main__":
    raise SystemExit(main())
