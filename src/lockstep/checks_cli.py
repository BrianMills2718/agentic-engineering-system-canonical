"""`lockstep check <name> [options]`: run one commit check and apply its mode from `lockstep.yaml`.


Names: `trace`, `arch [gen|check]`, `test-first [--base REV]`, `sources [--json]`, `docmeta`, `docs`, `project [--check]`,
`instructions [--chain FILE]`, `changed [--base REV] [--json]`, `suppressions`, `prior-art`, `layout`, `seams`, `maintainability [--base REV]`, `core-model`;
each takes `--repo PATH` (default the current folder) and honors `profile: lean | full` and `checks:` in `lockstep.yaml`.
Exit: the check's own status when its mode is `block` (the default); 0 with a `warning:` line when
it fails and its mode is `warn`; 0 with `skipped (off)` and nothing run when `off`; 2 when
`lockstep.yaml` or the options cannot be read.
"""

import argparse, contextlib, io, json, subprocess, sys, time
from pathlib import Path

import yaml

from aes_addons.full_checks import (
    check_changed as changed, check_core_model as core_model, check_docmeta as docmeta,
    check_instructions as instructions, check_suppressions as suppressions, check_test_first as test_first,
)
from aes_addons.seams import check_seams as seams
from aes_addons.semantic_spectrum.plan_workflow import refresh_addon_projections
from lockstep.checks_domain import (
    check_arch as arch, check_docs as docs_check, check_maintainability as maintainability,
    check_show as show, check_sources as sources, check_trace as trace,
    project_docstrings as project, status_report as status,
)
from lockstep.plumbing.checks_config import CHECK_NAMES, Config, ConfigError, PRE_PUSH_CHECKS, load
from lockstep.plumbing.git_io import default_merge_base
from lockstep.plumbing.hook_io import log_check_run
from lockstep.plumbing.markdown_io import agents_specs_warnings
from lockstep.ship_domain.prior_art import ENFORCED_FROM


def _trace(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print trace findings (honoring `trace.specs` and `trace.untraced_modules`) and return the exit status."""
    findings = trace.check(root)
    untraced = trace.untraced_modules(root, cfg.trace_exclude_modules) if cfg.trace_untraced_modules != "off" else []
    if cfg.trace_untraced_modules == "block":
        findings += untraced
    if cfg.trace_specs:
        blocking, warns = trace.split_by_spec_mode(findings, cfg.mode("trace"), cfg.trace_specs)
        for f in blocking: print(f"{f.kind:15} {f.id}  ({f.where})")
        for f in warns: print(f"{f.kind:15} {f.id}  ({f.where})  (warning; trace.specs/warn)")
        findings = blocking
    else:
        for f in findings: print(f"{f.kind:15} {f.id}  ({f.where})")
    if cfg.trace_untraced_modules == "warn":
        for f in untraced: print(f"{f.kind:15} {f.id}  ({f.where})  (warning; trace.untraced_modules: warn)")
    extra = f" untraced_warnings={len(untraced)}" if cfg.trace_untraced_modules == "warn" and untraced else ""
    print(f"RESULT trace findings={len(findings)}{extra} exit={int(bool(findings))}")
    return int(bool(findings))


def _arch(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Write or compare the import contracts (and optional arc42 Mermaid block) and return the exit status."""
    return arch.run_arch_action(root, args.action, cfg.likec4)


def _test_first(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print tests that passed on base and return the exit status."""
    try:
        result = test_first.check(root, args.base)
    except test_first.PytestUnavailable as err:
        print(err)
        print("RESULT test-first pytest_unavailable=1 exit=1")
        return 1
    if result.skipped:
        print(f"RESULT test-first skipped=\"{result.skipped}\" exit=0")
        return 0
    for node in result.passed_before:
        print(f"passed-before {node}  (it does not prove the new behavior)")
    for node in result.existing:
        print(f"existing      {node}  (marked existing=True; not run on the base)")
    for ident in result.no_failing_test:
        print(f"no-failing-test {ident}  (its text changed and no test marked for it fails on the base source; "
              "change a test, or add `Wording-only: <id>` to the plan)")
    print(f"RESULT test-first checked={len(result.checked)} existing={len(result.existing)} "
          f"passed_before={len(result.passed_before)} changed={len(result.changed)} "
          f"no_failing_test={len(result.no_failing_test)} exit={int(not result.ok)}")
    return int(not result.ok)


def _changed(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print each requirement changed since the base (or JSON), its findings and the count line; return the exit status."""
    result = changed.check(root, args.base)
    if result.skipped:
        print(f"RESULT changed skipped=\"{result.skipped}\" exit=0")
        return 0
    if args.json:
        print(json.dumps(result.as_dict(), indent=1))
    else:
        for item in result.requirements:
            tests = ", ".join(f"{t['node']} ({t['label']})" for t in item.tests)
            print(f"{item.kind:13} {item.id}  ({item.where})")
            print(f"  {'differs':11} {'; '.join(item.differs)}")
            print(f"  {'code':11} {', '.join(item.implementers) or '-'}")
            print(f"  {'tests':11} {tests or '-'}")
            documents = ", ".join(f"{d['where']} ({d['label']})" for d in item.documents)
            print(f"  {'documents':11} {documents or '-'}")
            print(f"  {'plan':11} {', '.join(item.plans) or 'none'}")
            print(f"  {'size':11} {item.size or '-'}")
    out = sys.stderr if args.json else sys.stdout
    for item in result.requirements:
        named = ", ".join(item.missing_packages)
        why = f"the planning package it names is not a file: {named}" if named else "no plan naming it has a `Planning package: <path>` line"
        msgs = {
            "unplanned": f"unplanned     {item.id}  (no change or plan page added or edited since {args.base} names it)",
            "no-scenario-changed": f"no-scenario-changed  {item.id}  (the statement changed and no scenario under it is new or different; change a scenario and its test, or add `Wording-only: {item.id}` to the plan)",
            "no-plan-size": f"no-plan-size  {item.id}  (no plan naming it states its size; add the line `Plan size: small` or `Plan size: full` to {', '.join(item.size_files)})",
            "no-planning-package": f"no-planning-package  {item.id}  (its plan size is full and {why}; add the line `Planning package: <path>` naming the package file, or state `Plan size: small`)",
        }
        for key, msg in msgs.items():
            if key in item.findings:
                print(msg, file=out)
    for item in result.requirements:
        if item.wording_only:
            print(f"wording-only  {item.id}  ({item.wording_only})", file=out)
    print("RESULT changed " + " ".join(f"{k}={v}" for k, v in result.counts().items()) + f" exit={int(not result.ok)}")
    return int(not result.ok)


def _suppressions(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print each added suppression with no reason and the count line; return the exit status."""
    result = suppressions.check(root, args.base)
    if result.skipped:
        print(f"RESULT suppressions skipped=\"{result.skipped}\" exit=0")
        return 0
    for finding in result.unreasoned:
        print(f"unreasoned {finding}  (add a further `#` comment of three or more words saying why; for an "
              "import-linter ignore in .importlinter or setup.cfg, a comment line directly above it)")
    print(f"RESULT suppressions added={result.added} reasoned={result.added - len(result.unreasoned)} "
          f"unreasoned={len(result.unreasoned)} exit={int(not result.ok)}")
    return int(not result.ok)


def _sources(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print items without a source (or all items as JSON) and return the exit status."""
    items = sources.check(root, cfg.human_pattern)
    missing = [i for i in items if i.source == "missing"]
    if args.json:
        print(json.dumps(sources.as_dicts(items), indent=1))
    for i in missing:
        print(f"no-source     {i.id}  ({i.where}); add a line: Source: Brian, <date>: \"<quote>\" or "
              "Source: inferred by agent (<basis>)", file=sys.stderr if args.json else sys.stdout)
    first = [i for i in items if i.source_first]
    for i in first:
        print(f"source-first  {i.id}  ({i.where}); put the statement first and the Source: line after it",
              file=sys.stderr if args.json else sys.stdout)
    failed = bool(missing or first)
    counts = {k: sum(i.source == k for i in items) for k in ("brian", "inferred", "other", "missing")}
    print("RESULT sources " + " ".join(f"{k}={v}" for k, v in counts.items()) + f" source_first={len(first)} exit={int(failed)}")
    return int(failed)


def _docmeta(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print the docmeta count line and one line per finding; return 1 on any finding."""
    result = docmeta.check(root, folders=cfg.docmeta_folders, exclude=cfg.docmeta_exclude)
    print(result.count_line())
    for f in result.findings:
        print(f"{f.kind:28} {f.where}  ({f.reason})")
    return int(bool(result.findings))


def _docs(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Check standard docs layout, clean docs/architecture/, software wiki/ ban, relative links, and governed Status:."""
    result = docs_check.check(root, cfg.docs)
    for f in result.findings:
        print(f"{f.kind:24} {f.where}  ({f.reason})")
    failed = int(not result.ok)
    print(f"RESULT docs findings={len(result.findings)} exit={failed}")
    return failed


def _instructions(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print the instructions count line and one line per finding; return 1 on any finding."""
    chain = None if args.chain is None else [Path(p).expanduser() for p in args.chain if p != "none"]
    result = instructions.check(root, chain)
    print(result.count_line())
    for f in result.findings:
        print(f"{f.kind:20} {f.where}  ({f.reason})")
    return int(bool(result.findings))


def _print_stale_hint(changed: list[str]) -> None:
    """Explain which kind of generated block is stale."""
    if not changed:
        return
    py_stale = [p for p in changed if p.endswith(".py")]
    other_stale = [p for p in changed if not p.endswith(".py")]
    opt_out = " (or set project: {docstring_text: false} in lockstep.yaml to opt out)"
    if py_stale and other_stale:
        print(f"generated blocks are out of date ({len(py_stale)} Python requirement docstring file(s), {len(other_stale)} generated index/projection file(s)); run: lockstep check project{opt_out}")
    elif py_stale:
        print(f"generated requirement docstrings are out of date ({len(py_stale)} Python file(s)); run: lockstep check project{opt_out}")
    else:
        print("generated blocks are out of date; run: lockstep check project")


def _project(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Rewrite generated blocks (or with --check, list stale ones) and return the exit status."""
    skipped_ext: list[str] = []
    addon_changed, addon_errors = ([], []) if args.check else refresh_addon_projections(root)
    if addon_errors:
        raise ValueError("; ".join(addon_errors))
    changed = addon_changed + project.project(root, check=args.check, skipped_external=skipped_ext)
    for path in changed:
        print(f"stale         {path}" if args.check else f"rewrote {path}")
    for note in skipped_ext:
        print(f"warning: external projection skipped (repo not present locally): {note}")
    for note in agents_specs_warnings(root):
        print(f"warning: {note}")
    missing = project.missing_copies(root)
    for path in missing:
        print(f"no-copy       {path}")
    if missing:
        print("a planned file under a fixed: glob has no plan copy; add an `Implements:` docstring pointer"
              " then run: lockstep check project")
    refusals = [f"generated wiki: {line}" for line in project.wiki_problems(root)]
    for line in refusals:
        print(f"refused: {line}")
    ext_tag = f" skipped_external={len(skipped_ext)}" if skipped_ext else ""
    if args.check:
        _print_stale_hint(changed)
        failed = bool(changed or missing or refusals)
        print(f"RESULT project stale={len(changed)} no_copy={len(missing)}{ext_tag} exit={int(failed)}")
        return int(failed)
    failed = bool(missing or refusals)
    print(f"RESULT project rewrote={len(changed)} no_copy={len(missing)}{ext_tag} exit={int(failed)}")
    return int(failed)


def run_status(argv: list[str]) -> int:
    """`lockstep status [--json|--md] [--repo PATH]`: print the status table, JSON or Markdown page; exit 0."""
    ap = argparse.ArgumentParser(prog="lockstep status", description="each requirement's code, tests and result")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--md", action="store_true", help="print the report as the Markdown status page")
    ap.add_argument("--parts", action="store_true", help="each part's mode and last planning-gate result instead")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0) if isinstance(exit_.code, int) else 2
    if args.parts:
        return _run_parts(args.repo, as_json=args.json, md=args.md)
    result = status.report(args.repo)
    if args.md:
        print(status.markdown(result))
        return 0
    if args.json:
        print(json.dumps(result.as_dict(), indent=1))
    else:
        print(f"results: {result.results_note}")
        for ident, req in result.requirements.items():
            print(f"{req.state:24} {ident}  {', '.join(req.links) or '-'}")
            for sid, sc in result.scenarios.items():
                if sc.requirement == ident:
                    print(f"  {sc.state:22} {sid}  {', '.join(sc.links) or '-'}")
        for plan in result.plans:
            shown = ", ".join(f"{i} ({s})" for i, s in plan.open.items()) or "none"
            print(f"plan {plan.path}: {len(plan.closes)} closes, open: {shown}")
    print("RESULT status " + " ".join(f"{k}={v}" for k, v in result.counts().items()) + " exit=0")
    return 0


def _run_parts(repo: Path, *, as_json: bool, md: bool) -> int:
    """`lockstep status --parts [--json]`: print each part's mode and last result; 2 for --md or unreadable settings."""
    from lockstep.checks_domain import check_show as parts
    if md:
        print("lockstep status: --parts has no Markdown page; use --json or the table", file=sys.stderr)
        return 2
    try:
        rows = parts.parts(repo)
    except ConfigError as exc:
        print(f"lockstep status: {exc}", file=sys.stderr)
        return 2
    print(parts.as_json(rows) if as_json else parts.table(rows))
    return 0


def run_show(argv: list[str]) -> int:
    """`lockstep show FILE [--repo PATH]`: print the requirements a file implements; exit 0 (or 2 on bad options)."""
    ap = argparse.ArgumentParser(prog="lockstep show", description="the requirements a file implements")
    ap.add_argument("file")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    try:
        args = ap.parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0) if isinstance(exit_.code, int) else 2
    text = show.show(args.repo, args.file)
    print(text or f"{args.file} implements no requirement", end="" if text else "\n")
    print(f"RESULT show requirements={sum(1 for line in text.splitlines()[1:] if not line.startswith(' '))} exit=0")
    return 0


def _maintainability(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """New maintainability findings since the base; see `lockstep.checks_domain.check_maintainability`."""
    return maintainability.run(root, args.base, tuple(args.folders.split(",")), args.max_lines, cfg.max_prod_lines, cfg.addons,
                               cfg.total_mode, cfg.addons_mode, cfg.banned_imports)


def _prior_art(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Run the OpenSpec prior-art check under its configured mode."""
    from lockstep.ship_domain.prior_art import main as prior_art_main
    argv = ["--repo", str(root), "--since", args.since]
    if args.files is not None:
        argv += ["--files", *args.files]
    return prior_art_main(argv)


def _layout(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Run the whole-tree layout/document_homes check under its configured mode."""
    from lockstep.checks_domain.check_layout import check as whole_tree_check
    result = whole_tree_check(root, args.base)
    if args.json:
        print(json.dumps(result))
    else:
        for f in result["files"]:
            print(f"{'BLOCK' if f['blocks'] else 'OK'} {f['path']}: {f['reason']}")
        c = result.get("counts") or {}
        print(f"OUTCOME decision={result['decision']} files={len(result['files'])} unplanned={c.get('unplanned', 0)} "
              f"stale={c.get('stale', 0)} symbols={c.get('symbols', 0)} ignored={result['ignored']}")
    failed = int(result["decision"] == "block")
    if not args.json:
        print(f"RESULT layout decision={result['decision']} files={len(result['files'])} exit={failed}")
    return failed


def _seams(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Check Python-native component seams (`__all__`, types, and no external internal imports)."""
    result = seams.check(root)
    for f in result.findings:
        print(f"{f.kind:19} {f.target}  ({f.where}: {f.reason})")
    failed = int(not result.ok)
    print(f"RESULT seams seams={len(result.seams)} findings={len(result.findings)} exit={failed}")
    return failed


def _core_model(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Adopt-when-changed check requiring `## Core Model` in `AGENTS.md` when OpenSpec specs change."""
    result = core_model.check(root, args.base, prototype_exempt=cfg.prototype_exempt)
    if result.skipped:
        print(f'RESULT core-model skipped="{result.skipped}" exit=0')
        return 0
    if not result.ok:
        print(f"missing-core-model AGENTS.md  ({len(result.specs_changed)} spec(s) changed: {', '.join(result.specs_changed)}; "
              "add a `## Core Model` section to AGENTS.md stating core primitives, boundaries, and `openspec/specs/` links, "
              "or set `prototype_exempt: true` / `checks: {core-model: off}` in lockstep.yaml)")
    failed = int(not result.ok)
    print(f"RESULT core-model specs_changed={len(result.specs_changed)} has_core_model={int(result.has_core_model)} exit={failed}")
    return failed


_BASE = (("--base",), {"default": "origin/main"})
_FOLDERS = (("--folders",), {"default": "src,scripts", "help": "comma-separated folders to read"})
# check name -> the options it takes beyond `--repo`, as (flags, add_argument keywords)
_OPTIONS: dict[str, list[tuple[tuple[str, ...], dict]]] = {
    "arch": [(("action",), {"nargs": "?", "choices": ["gen", "check"], "default": "check"})],
    "test-first": [_BASE],
    "changed": [_BASE, (("--json",), {"action": "store_true", "help": "print every listed requirement as JSON"})],
    "suppressions": [_BASE],
    "instructions": [(("--chain",), {"action": "append", "help": "file loaded before the repository's own (repeatable; "
                      "`none` for no chain); default: INSTRUCTION_CHAIN, else the workspace core.md and AGENTS.md"})],
    "project": [(("--check",), {"action": "store_true", "help": "fail when a generated block is stale, writing nothing"})],
    "sources": [(("--json",), {"action": "store_true", "help": "print every item with its source"})],
    "prior-art": [(("--since",), {"default": ENFORCED_FROM, "help": "first creation date that needs a record"}),
                  (("--files",), {"nargs": "*", "default": None, "help": "check only the changes these paths belong to"})],
    "layout": [(("--base",), {"default": "HEAD", "help": "compare against this git ref (default HEAD)"}),
               (("--json",), {"action": "store_true", "help": "print the layout check result as JSON"})],
    "maintainability": [_BASE, _FOLDERS, (("--max-lines",), {"type": int, "default": 500,
                                                             "help": "a file over this that grew is a finding"})],
    "core-model": [_BASE],
}


class _Tee:
    def __init__(self, real) -> None: self._real, self.buf = real, io.StringIO()
    def write(self, s: str) -> int: self.buf.write(s); return int(self._real.write(s))
    def flush(self) -> None: self._real.flush()
    def __getattr__(self, name: str): return getattr(self._real, name)


def _detail_from_output(text: str) -> str | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    parts = [p for p in (next((ln for ln in reversed(lines) if ln.startswith("RESULT ")), ""),
                         next((ln for ln in lines if not ln.startswith("RESULT ")), "")) if p]
    return " | ".join(parts)[:200] if parts else None


def run(argv: list[str]) -> int:
    """Run the named check, `argv[0]`, with its options and apply its mode."""
    ap = argparse.ArgumentParser(prog="lockstep check", description="run one commit check")
    sub = ap.add_subparsers(dest="name", required=True)
    for name in CHECK_NAMES:
        p = sub.add_parser(name)
        p.add_argument("--repo", type=Path, default=Path.cwd())
        for flags, kwargs in _OPTIONS.get(name, []):
            p.add_argument(*flags, **kwargs)
    try:
        args = ap.parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0) if isinstance(exit_.code, int) else 2
    root = args.repo
    try:
        cfg = load(root)
    except ConfigError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    mode = cfg.mode(args.name)
    if args.name == "trace" and cfg.trace_specs:
        mode = "block" if "block" in cfg.trace_specs.values() else ("warn" if "warn" in cfg.trace_specs.values() else mode)
    if mode == "off":
        print(f"{args.name}: skipped (off)")
        return 0
    runner = {"trace": _trace, "arch": _arch, "test-first": _test_first, "sources": _sources, "docmeta": _docmeta,
              "docs": _docs, "instructions": _instructions, "project": _project, "changed": _changed,
              "suppressions": _suppressions, "prior-art": _prior_art, "layout": _layout, "seams": _seams,
              "maintainability": _maintainability,
              "core-model": _core_model}
    started, tee = time.monotonic(), _Tee(sys.stdout)
    try:
        with contextlib.redirect_stdout(tee):  # type: ignore[arg-type]
            status = runner[args.name](root, args, cfg)
    except (ValueError, TypeError, OSError, SyntaxError, yaml.YAMLError) as err:
        print(f"error: {err}", file=sys.stderr)
        log_check_run(root, args.name, mode, 2, 2, round((time.monotonic() - started) * 1000), detail=str(err))
        return 2
    effective = 0 if status == 1 and mode == "warn" else status
    detail = _detail_from_output(tee.buf.getvalue()) if status != 0 else None
    log_check_run(root, args.name, mode, status, effective, round((time.monotonic() - started) * 1000), detail=detail)
    if status == 1 and mode == "warn":
        print(f"warning: {args.name} failed (mode warn in lockstep.yaml); not blocking")
        return 0
    return status


def _git_ok(root: Path, ref: str) -> bool:
    return subprocess.run(["git", "-C", str(root), "rev-parse", "-q", "--verify", ref],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").returncode == 0


def run_pre_push(argv: list[str]) -> int:
    """Run the default cross-platform pre-push Lockstep check suite (whole-tree layout + arch + fast checks)."""
    ap = argparse.ArgumentParser(prog="lockstep pre-push", description="run the default pre-push check suite")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    try:
        args = ap.parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0) if isinstance(exit_.code, int) else 2
    root = args.repo
    if _git_ok(root, "HEAD"):
        from lockstep.checks_domain.check_layout import main as whole_tree_main
        from lockstep.ship_domain.contract_lock import main as contract_lock_main
        base = default_merge_base(root, "HEAD") or "HEAD"
        if (rc := whole_tree_main(["--repo", str(root), "--base", base])) != 0: return rc
        if (rc := contract_lock_main(["--repo", str(root), "--base", base])) != 0: return rc
        from aes_addons.plan_fidelity.plan_fidelity import pre_push_check as plan_fidelity_pre_push
        from aes_addons.semantic_spectrum.boundary_guard import pre_push_check as boundary_pre_push
        from aes_addons.semantic_spectrum.concept_page import pre_push_check as concept_pre_push
        from aes_addons.semantic_spectrum.plan_review import pre_push_check as plan_review_pre_push
        from aes_addons.semantic_spectrum.semantic_spectrum import pre_push_check as spectrum_pre_push
        if (rc := plan_fidelity_pre_push(root, base)) or (rc := spectrum_pre_push(root)) or (rc := plan_review_pre_push(root, base)) or (rc := concept_pre_push(root)) or (rc := boundary_pre_push(root)): return rc
    if (root / ".importlinter").is_file() or any((root / "docs/architecture").glob("*.c4")):
        if (rc := run(["arch", "check", "--repo", str(root)])) != 0: return rc
    for name in PRE_PUSH_CHECKS:
        if (rc := run([name, "--repo", str(root)])) != 0: return rc
    return 0
