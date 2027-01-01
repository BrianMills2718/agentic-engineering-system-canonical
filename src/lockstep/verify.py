"""Cross-platform repository check runner (`python -m lockstep.verify`; shim at `lockstep.plumbing.verify`)."""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from lockstep.checks_domain.project_facts import project_facts
from lockstep.checks_domain.project_wiki import results_page
from lockstep.checks_domain.status_report import record_tree_cli, report
from lockstep.plumbing.checks_config import CHECK_SPECS
from lockstep.plumbing.config_io import load_lockstep_yaml
from lockstep.plumbing.git_io import git_read
from lockstep.plumbing.layout_io import generated_paths

DOCS_ONLY_RE = re.compile(
    r"^(openspec/changes/archive/|generated/|docs/generated/|docs/INDEX\.md$|wiki/|docs/retired/|docs/architecture/|\.project-brain/|AGENTS\.md$|CLAUDE\.md$)"
)
TRACE_PAREN_RE = re.compile(r"  \(.*")
MULTI_SPACE_RE = re.compile(r"  +")
COPY_BAD_RE = re.compile(r"^(stale|no-copy) ")
COPY_IGNORED_RE = re.compile(r" docs/(status\.md|links\.json)$")


def _env_with_src(repo: Path) -> dict[str, str]:
    src = str((repo / "src").resolve())
    parts = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    return {**os.environ, "PYTHONPATH": os.pathsep.join([src, *parts] if src not in parts else parts)}


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def _merge_base(repo: Path, base_ref: str) -> str:
    return (git_read(repo, "merge-base", "HEAD", base_ref) or "").strip()


def _run_py(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *args], cwd=repo, env=_env_with_src(repo), capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def _run_lockstep(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return _run_py(repo, ["-m", "lockstep.cli", *args])


def _print_tail(out: str, lines: int = 20) -> None:
    if tail := "\n".join(out.rstrip().splitlines()[-lines:]): print(tail)


def _emit_res(res: subprocess.CompletedProcess[str]) -> int:
    if res.stdout: print(res.stdout, end="")
    if res.stderr: print(res.stderr, end="", file=sys.stderr)
    return res.returncode


def _check_doc_facts(repo: Path) -> int:
    stale = project_facts(repo, check=True)
    print(f"Declared fact projections stale: {len(stale)}")
    if stale: print("\n".join(stale))
    return int(bool(stale))


def _check_instructions(repo: Path) -> int:
    return _emit_res(_run_lockstep(repo, ["check", "instructions", "--repo", str(repo)]))


def _check_trace(repo: Path, accepted_path: Path, now_path: Path, trace_repo: Path) -> int:
    res = _run_lockstep(repo, ["check", "trace", "--repo", str(trace_repo)])
    out = res.stdout + res.stderr
    if not any(line.startswith(("RESULT trace ", "trace: skipped (off)")) for line in out.splitlines()):
        _print_tail(out); print("check-trace: the trace check did not run"); return 1
    findings = sorted({MULTI_SPACE_RE.sub(" ", TRACE_PAREN_RE.sub("", ln)) for ln in res.stdout.splitlines() if not ln.startswith("RESULT")})
    now_text = "".join(f"{line}\n" for line in findings)
    now_path.write_text(now_text, encoding="utf-8")
    accepted_lines = accepted_path.read_text(encoding="utf-8").splitlines(keepends=True) if accepted_path.is_file() else []
    diff = list(difflib.unified_diff(accepted_lines, now_text.splitlines(keepends=True), fromfile=str(accepted_path), tofile=str(now_path)))
    if diff:
        print("".join(diff), end="")
        print(f"check-trace: findings differ from {accepted_path} (+ a new finding to fix; - a fixed finding to delete from the list)")
        return 1
    print(f"RESULT check-trace accepted={len(accepted_lines)} exit=0")
    return 0


def _check_copies(repo: Path) -> int:
    res = _run_lockstep(repo, ["check", "project", "--check", "--repo", str(repo)])
    out = res.stdout + res.stderr
    if not any(line.startswith("RESULT project ") for line in out.splitlines()):
        _print_tail(out); print("check-copies: the project check did not run"); return 1
    if bad := [ln for ln in out.splitlines() if COPY_BAD_RE.search(ln) and not COPY_IGNORED_RE.search(ln)]:
        print("\n".join(bad)); print("check-copies: run: lockstep check project (and add a plan copy to each no-copy file)"); return 1
    print("RESULT check-copies exit=0")
    return 0


def _check_source_order(repo: Path) -> int:
    res = _run_lockstep(repo, ["check", "sources", "--repo", str(repo)])
    lines = (res.stdout + res.stderr).splitlines()
    if any(ln.startswith("sources: skipped (off)") for ln in lines):
        print("sources: skipped (off)"); return 0
    if not any(ln.startswith("RESULT sources ") for ln in lines):
        _print_tail(res.stdout + res.stderr); print("check-source-order: the sources check did not run"); return 1
    if bad := [ln for ln in lines if ln.startswith("source-first ")]:
        print("\n".join(bad)); return 1
    print("RESULT check-source-order exit=0")
    return 0


def _format_gate(repo: Path, prefixes: tuple[str, ...], check_args: list[str], label: str, tail_lines: int = 20) -> int:
    res = _run_lockstep(repo, check_args)
    out = res.stdout + res.stderr
    matched = [line for line in out.splitlines() if line.startswith(prefixes)]
    if res.returncode != 0 or not matched:
        _print_tail(out, tail_lines); print(f"{label}: failed (exit {res.returncode})"); return 1
    print("\n".join(matched))
    return 0


def _check_prior_art(repo: Path, base: str) -> int:
    prior_art = repo / "src" / "lockstep" / "ship_domain" / "prior_art.py"
    if base:
        files = [f for f in _git(repo, "diff", "--name-only", "--diff-filter=d", base, "HEAD", "--", "openspec/changes").stdout.splitlines() if f]
        if not files:
            print("check-prior-art: no OpenSpec change added or changed"); return 0
        cmd = [str(prior_art), "--repo", ".", "--files", *files]
    else:
        cmd = [str(prior_art), "--repo", "."]
    if _emit_res(_run_py(repo, cmd)) != 0:
        print("check-prior-art: failed (exit 1)"); return 1
    return 0


def _check_format(repo: Path, base_ref: str) -> int:
    """Run all CheckSpec-registered format gates, whole-tree layout, prior-art, maintainability, and seams."""
    post_layout = {"maintainability", "seams"}
    for spec in CHECK_SPECS:
        if not spec.verify_prefixes or spec.name in post_layout: continue
        args = ["check", "arch", "check"] if spec.name == "arch" else ["check", spec.name, *(["--base", base_ref] if spec.verify_base else [])]
        if _format_gate(repo, spec.verify_prefixes, args, f"check-format: lockstep {' '.join(args[:3])}", spec.verify_tail) != 0: return 1
    base = _merge_base(repo, base_ref)
    if not base:
        print(f"check-format: no merge base with {base_ref}"); return 1
    if _format_gate(repo, ("OUTCOME ",), ["check", "--repo", ".", "--base", base], "check-format: the whole-tree check") != 0: return 1
    from aes_addons.system_map.system_map import gate
    if _check_prior_art(repo, base) or gate(repo, base):
        return 1
    for spec in (s for s in CHECK_SPECS if s.name in post_layout):
        args = ["check", spec.name, "--repo", ".", *(["--base", base_ref] if spec.verify_base else [])]
        if _format_gate(repo, spec.verify_prefixes, args, f"check-{spec.name}", spec.verify_tail) != 0: return 1
    if _format_gate(repo, ("RESULT planning-check ",), ["planning", "check", "--repo", ".", "--base", base_ref], "check-planning") != 0: return 1
    print("RESULT check-format exit=0")
    return 0


def _is_docs_only(repo: Path, base_ref: str) -> bool:
    if os.environ.get("FORCE_FULL_CHECK") or not (base := _merge_base(repo, base_ref)): return False
    changed = sorted({p for p in [*_git(repo, "diff", "--name-only", base).stdout.splitlines(), *_git(repo, "ls-files", "--others", "--exclude-standard").stdout.splitlines()] if p})
    return bool(changed) and all(DOCS_ONLY_RE.search(p) for p in changed)


def _py_mod_name(rel: str) -> str:
    parts = list(Path(rel).with_suffix("").parts[1:])
    return ".".join(parts[:-1] if parts and parts[-1] == "__init__" else parts)


def _file_imports(path: Path, mod: str = "") -> set[str]:
    try: tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError): return set()
    pkg = mod.split(".") if path.name == "__init__.py" else mod.split(".")[:-1]
    out: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import): out.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            base = ".".join(pkg[: len(pkg) - (n.level - 1)]) if n.level else ""
            full = f"{base}.{n.module}" if base and n.module else (n.module or base)
            if full: out.add(full); out.update(f"{full}.{a.name}" for a in n.names if a.name != "*")
    return out


def _reverse_dep_tests(repo: Path, changed_src: list[str], rows: dict[str, list[str]]) -> set[str] | None:
    """BFS reverse import closure from changed `src/**/*.py` files to downstream `tests/**/test_*.py`; None if any file has no targets."""
    src_dir, tests_dir = repo / "src", repo / "tests"
    if not src_dir.is_dir() or not tests_dir.is_dir(): return None
    rev: dict[str, set[str]] = {}
    for fp in src_dir.rglob("*.py"):
        mod = _py_mod_name(fp.relative_to(repo).as_posix())
        for imp in _file_imports(fp, mod): rev.setdefault(imp, set()).add(mod)
    test_imps = {tf.relative_to(repo).as_posix(): _file_imports(tf) for tf in tests_dir.rglob("test_*.py")}
    found: set[str] = set()
    for p in changed_src:
        aff = {_py_mod_name(p)}
        q = list(aff)
        while q:
            for dep in rev.get(q.pop(), ()):
                if dep not in aff: aff.add(dep); q.append(dep)
        hits = {t for t, imps in test_imps.items() if imps & aff}
        if not hits and not rows.get(p): return None
        found.update(hits)
    return found


def _changed_test_targets(repo: Path, base_ref: str) -> list[str]:
    base = _merge_base(repo, base_ref)
    if not base: return []
    changed = [f for f in _git(repo, "diff", "--name-only", base).stdout.splitlines() if f]
    if not changed: return []
    rows = {r["path"]: r.get("tests", []) for r in (load_lockstep_yaml(repo) or {}).get("layout", []) if isinstance(r, dict) and "path" in r}
    selected = {"tests/lockstep/test_aes_plans_every_file.py", "tests/test_check_trace_gate.py"}
    src_changed: list[str] = []
    for path in changed:
        if path.startswith("tests/") and Path(path).name.startswith("test_") and path.endswith(".py"): selected.add(path)
        elif path.startswith("src/") and path.endswith(".py"): src_changed.append(path); selected.update(rows.get(path, ()))
        elif path in rows and rows[path]: selected.update(rows[path])
        elif not (path.endswith((".md", ".yaml", ".yml", ".txt", ".json")) or path.startswith(("openspec/", "generated/", "docs/", "wiki/"))): return []
    if src_changed:
        dep_tests = _reverse_dep_tests(repo, src_changed, rows)
        if dep_tests is None: return []
        selected.update(dep_tests)
    return sorted(t for t in selected if (repo / t).exists())


def _run_streamed(repo: Path, args: list[str]) -> int:
    return subprocess.run([sys.executable, *args], cwd=repo, env=_env_with_src(repo), check=False).returncode


def _pytest_workers() -> str:
    return os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS") or str(min(6, max(2, (os.cpu_count() or 2) // 2)))


def _run_tests_and_status(repo: Path, base_ref: str, scope: str) -> int:
    if _is_docs_only(repo, base_ref):
        print(f"Skipping mypy (docs/archive-only diff).\n\nRunning fast doc-invariant tests (docs/archive-only diff since {base_ref}; set FORCE_FULL_CHECK=1 for full suite)...")
        return _run_streamed(repo, ["-m", "pytest", "tests/lockstep/test_aes_plans_every_file.py", "tests/test_check_trace_gate.py", "-q", "--tb=short"])
    print("\nRunning mypy...")
    if _run_streamed(repo, ["-m", "mypy", "src/", "--ignore-missing-imports"]) != 0: return 1
    eff_scope = "full" if os.environ.get("FORCE_FULL_CHECK") else scope
    targets = _changed_test_targets(repo, base_ref) if eff_scope == "changed" else []
    check_dir = repo / ".code2check"; check_dir.mkdir(exist_ok=True); (check_dir / "junit.xml").unlink(missing_ok=True)
    head, clean = _git(repo, "rev-parse", "HEAD").stdout.strip(), not bool(_git(repo, "status", "--porcelain").stdout.strip())
    (check_dir / "run.json").write_text(json.dumps({"commit": head, "clean": clean}) + "\n", encoding="utf-8")
    print()
    if targets:
        print(f"Running targeted tests (CHECK_TEST_SCOPE=changed; set FORCE_FULL_CHECK=1 for full suite): {' '.join(targets)}")
        status = _run_streamed(repo, ["-m", "pytest", *targets, "-q", "--tb=short", "-m", "not slow", "--junitxml=.code2check/junit.xml"])
    else:
        print(f"Running full test suite (scope={eff_scope})...")
        status = _run_streamed(repo, ["-m", "pytest", "tests/", "-q", "--tb=short", "-n", _pytest_workers(), "-m", "not slow", "--junitxml=.code2check/junit.xml"])
    results_path = repo / generated_paths(repo).results_page; results_path.parent.mkdir(parents=True, exist_ok=True)
    results_path.write_text(results_page(report(repo)), encoding="utf-8")
    return 1 if record_tree_cli(["--repo", str(repo)]) != 0 else status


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
        if banner: print(banner)
        if fn() != 0: return 1
    if _run_tests_and_status(repo, base_ref, scope) != 0: return 1
    print("\nAll checks passed!")
    return 0


def _run_full(repo: Path, base_ref: str, accepted: Path, now_path: Path, trace_repo: Path) -> int:
    os.environ["FORCE_FULL_CHECK"] = "1"
    if _run_all(repo, base_ref, "full", accepted, now_path, trace_repo) != 0:
        return 1
    return _run_streamed(repo, ["-m", "pytest", "tests/", "-q", "--tb=short", "-n", _pytest_workers(), "-m", "slow"])


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `python -m lockstep.verify`."""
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
