"""`lockstep check <name> [options]`: run one commit check and apply its mode from `lockstep.yaml`.

Implements: lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml,
    lockstep-checks/changed-count-line-and-exit-status,
    lockstep-checks/project-status-and-show-are-lockstep-commands,
    lockstep-checks/status-lists-each-part-with-its-mode-and-last-gate-result,
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes,
    lockstep-checks/seams-component-public-interfaces-are-declared-in-python-and-enforced-at-check-time,
    lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers,
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md

Names: `trace`, `arch [gen|check]`, `test-first [--base REV]`, `sources [--json]`, `docmeta`, `project [--check]`,
`instructions [--chain FILE]`, `changed [--base REV] [--json]`, `maintainability [--base REV]`,
`mutation [--timeout S] [--issue]` (opt-in checks default off); each takes
`--repo PATH` (default the current folder). The output is code2check's, ending in a `RESULT` line.
Exit: the check's own status when its mode is `block` (the default); 0 with a `warning:` line when
it fails and its mode is `warn`; 0 with `skipped (off)` and nothing run when `off`; 2 when
`lockstep.yaml` or the options cannot be read.

Implements: lockstep-checks/changed-count-line-and-exit-status

Requirement text (generated):
    lockstep-checks/each-check-can-be-set-to-block-warn-or-off-in-lockstep-yaml: `lockstep check
        <name>` (`trace`, `arch`, `test-first`, `sources`, `docmeta` and the others) SHALL read
        `checks:` in `lockstep.yaml` at the repository root, where each check is `block` (the
        default when absent or when there is no file), `warn` or `off`; `seams` and `mutation` SHALL
        instead be `off` when absent (`layout` is `block` when a layout/`document_homes:` plan
        exists and `off` otherwise), `core-model` SHALL be `warn` when absent, and a bare YAML `on`
        SHALL mean `block`. A failing `block` check SHALL exit 1; a failing `warn` check SHALL print
        a `warning:` line and exit 0; an `off` check SHALL not run, SHALL print `skipped (off)` and
        exit 0. A retired check name (such as `helper-reuse`) set to `off` SHALL be silently ignored
        for backward compatibility, while setting a retired check name to `warn`, `block`, or any
        other value, or setting an invalid mode or any unknown check name, SHALL exit 2 naming it.
        The file's `sources.human_pattern` (default `brian`), `owner` (no default) and `likec4`
        (default `1.60.0`) settings SHALL be read from the same file. `lockstep check` with no name,
        or only `--repo`, `--base` and `--json`, SHALL keep running the whole-tree plan check.
    lockstep-checks/changed-count-line-and-exit-status: The changed check SHALL end with the line
        `RESULT changed requirements=<n> unplanned=<n> no_scenario=<n> wording_only=<n> small=<n>
        full=<n> no_plan_size=<n> no_planning_package=<n> exit=<0|1>`, exiting 1 when `unplanned`,
        `no_scenario` or `no_planning_package` is above zero; `no_plan_size` counts warnings and
        SHALL NOT change the exit status. `small` and `full` SHALL count the listed requirements of
        each size. When `<rev>` does not name a commit it SHALL check nothing, print `RESULT changed
        skipped="base <rev> not found" exit=0` and exit 0. `changed` SHALL be a check name in
        `lockstep.yaml` with the same `block`, `warn` and `off` modes as the other checks.
    lockstep-checks/project-status-and-show-are-lockstep-commands: `lockstep check project`,
        `lockstep status` and `lockstep show` SHALL be commands of the one `lockstep` tool;
        `project` SHALL take its mode (block, warn or off) from `lockstep.yaml` like the other
        checks, and SHALL read source and test folders from `[tool.lockstep]` in `pyproject.toml`,
        else from `[tool.code2check]`.
    lockstep-checks/status-lists-each-part-with-its-mode-and-last-gate-result: `lockstep status
        --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`'
        check list with its mode (`block`, `warn` or `off`, defaults as the commit checks apply
        them), `planning.gate`, `planning.one_page_plans`, and `planning.intent_check` (default
        `warn`), `planning.validator` only when `lockstep.yaml` sets it, `guard.mode` (`warn
        (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and `feedback`
        as `per-repository control unavailable`. Modes SHALL be read from `lockstep.yaml` in the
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
    lockstep-checks/prior-art-and-layout-checks-obey-lockstep-yaml-modes: `lockstep check prior-art`
        and `lockstep check layout` MUST read their mode (`block`, `warn`, or `off`) from `checks:`
        in `lockstep.yaml` (`prior-art` defaults to `block`; `layout` defaults to `block` when the
        repository has a `layout:`/`governed:`/`document_homes:` plan and `off` otherwise), and
        `lockstep check --repo` (whole-tree check) and `lockstep status --parts` MUST use that same
        effective `layout` mode (`off` skips, `warn` reports without exiting non-zero). Malformed
        `lockstep.yaml` YAML MUST exit 2 rather than crashing with a traceback.
    lockstep-checks/seams-component-public-interfaces-are-declared-in-python-and-enforced-at-check-time:
        `lockstep check seams` (default `off`, configurable `block`, `warn`, or `off` in
        `checks.seams`) MUST verify each module or package named in `seams:` in `lockstep.yaml` (or
        mapped from `.importlinter` when `seams: arch`) statically via Python AST without executing
        repository code: each seam MUST exist, define a static `__all__` (supporting `=`, `+=`, and
        `.extend`), define or import every name in `__all__`, type-annotate every exported function
        (including multi-hop internal re-exports), every exported class's `__init__` parameters and
        public methods, and every field on exported data-shape classes (`dataclass`, `BaseModel`,
        `TypedDict`, `NamedTuple`, `Protocol`), and no production source module outside a seam
        package may import internal submodules, private names not in `__all__`, wildcard imports, or
        access non-`__all__` attributes on an imported seam alias. Any unparseable production Python
        file MUST be reported as a `syntax-error` finding (fail closed). Internal modules within the
        same seam package MUST remain unconstrained. `lockstep seams scaffold` MUST create typed
        stub `__init__.py` files for missing declared seams without overwriting existing files.
    lockstep-checks/project-syncs-openspec-capability-index-into-agents-md-markers: When a
        repository has `openspec/specs/*/spec.md` and `AGENTS.md` contains one ordered standalone
        pair of `<!-- lockstep:specs:start -->` and `<!-- lockstep:specs:end -->` markers outside
        fenced code blocks, `lockstep check project` (and `PostToolUse` `lockstep refresh`) SHALL
        write the sorted list of capabilities as `-
        [<capability>](openspec/specs/<capability>/spec.md)` links with each capability's 1-line `##
        Purpose` first sentence (skipping placeholder `TBD` text cleanly) between those markers
        while preserving all surrounding prose; `lockstep check project --check` SHALL report `stale
        AGENTS.md` and exit 1 without writing when out of date, and malformed, unmatched, or
        duplicate markers SHALL exit 2 without writing. When `AGENTS.md` exists with
        `openspec/specs/*/spec.md` present, has no `lockstep:specs` markers, and contains no
        `openspec/specs` reference anywhere in the file, `lockstep check project` (apply and
        `--check`) SHALL emit a non-breaking `warning:` line guiding the author to add `<!--
        lockstep:specs:start -->...<!-- lockstep:specs:end -->` or link `openspec/specs/`.
    lockstep-checks/core-model-spec-changes-check-for-core-model-in-agents-md: `lockstep check
        core-model [--base <rev>]` (default `--base origin/main`, default mode `warn` in `checks:`
        so existing consumer repositories receive a non-breaking adopt-when-changed warning until
        they add `## Core Model` or opt into `block`/`off`) SHALL inspect whether any
        `openspec/specs/*/spec.md` file was added or modified since the merge base with `<rev>`
        (including untracked spec files). When no `AGENTS.md` exists at the repository root, or
        `lockstep.yaml` sets `prototype_exempt: true`, or `<rev>` names no commit, or no
        `openspec/specs/*/spec.md` file changed, it SHALL pass with `RESULT core-model ... exit=0`
        and exit 0. When one or more `openspec/specs/*/spec.md` files changed in a non-exempt
        repository with `AGENTS.md`, it SHALL check for a level-2 `## Core Model` or `## Current
        Working Baseline` heading outside fenced code blocks in `AGENTS.md`: passing with
        `has_core_model=1 exit=0` when present, and reporting `missing-core-model AGENTS.md` with
        `has_core_model=0 exit=1` (converted to a non-blocking warning under default `warn` mode, or
        failing with exit 1 under `checks.core-model: block`) when absent. A non-boolean
        `prototype_exempt` value in `lockstep.yaml` SHALL exit 2 as a configuration error.
"""

import argparse
import json
from pathlib import Path
import sys

import yaml

from lockstep.checks import (arch, changed, core_model, docmeta, instructions, maintainability, mutation, project,
                             seams, show, sources, status, suppressions, test_first, trace)
from lockstep.checks.config import CHECK_NAMES, Config, ConfigError, load
from lockstep.prior_art import ENFORCED_FROM


def _trace(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Print trace findings (plus opt-in untraced public modules) and return the exit status."""
    findings = trace.check(root)
    untraced = trace.untraced_modules(root, cfg.trace_exclude_modules) if cfg.trace_untraced_modules != "off" else []
    if cfg.trace_untraced_modules == "block":
        findings += untraced
    for f in findings:
        print(f"{f.kind:15} {f.id}  ({f.where})")
    if cfg.trace_untraced_modules == "warn":
        for f in untraced:
            print(f"{f.kind:15} {f.id}  ({f.where})  (warning; trace.untraced_modules: warn)")
    extra = f" untraced_warnings={len(untraced)}" if cfg.trace_untraced_modules == "warn" and untraced else ""
    print(f"RESULT trace findings={len(findings)}{extra} exit={int(bool(findings))}")
    return int(bool(findings))


def _arch(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Write or compare the import contracts and return the exit status."""
    action = args.action
    try:
        text = arch.generate(root, cfg.likec4)
    except arch.DiagramToolUnavailable as err:
        print(err)
        print(f"RESULT arch-{action} tool_unavailable=1 exit=1")
        return 1
    except arch.DiagramInvalid as err:
        print(err)
        print(f"RESULT arch-{action} invalid_diagram=1 exit=1")
        return 1
    path = root / arch.CONTRACTS
    if action == "gen":
        path.write_text(text)
        if "[importlinter:contract:" not in text:
            print("hint: no import-linter contracts generated; add `metadata { python '<pkg.module>' }` to each LikeC4 component in docs/architecture/*.c4")
        print(f"RESULT arch-gen wrote={path.name} exit=0")
        return 0
    current = path.read_text() if path.exists() else ""
    stale = current != text
    if stale:
        print(f"{path.name} does not match the diagram; run: lockstep check arch gen")
        print("RESULT arch-check stale=1 exit=1")
        return 1
    try:
        broken, report = arch.lint_imports(root)
    except arch.ImportLinterMissing as err:
        print(err)
        print("RESULT arch-check stale=0 import_linter_missing=1 exit=1")
        return 1
    if broken:
        print(report)
    print(f"RESULT arch-check stale=0 broken_contracts={broken} exit={int(bool(broken))}")
    return int(bool(broken))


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
    """Print each requirement changed since the base (or JSON), its findings and the count line; return the exit status.

    With `--json` the JSON goes to stdout, the finding lines to stderr and the RESULT line last on stdout,
    as `sources --json` does.
    """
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
            "no-plan-size": f"no-plan-size  {item.id}  (warning, does not fail: no plan naming it states its size; add the line `Plan size: small` or `Plan size: full` to {', '.join(item.size_files)})",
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
    if changed:
        py_stale = [p for p in changed if p.endswith(".py")]
        other_stale = [p for p in changed if not p.endswith(".py")]
        if py_stale and other_stale:
            print(
                f"generated blocks are out of date ({len(py_stale)} Python requirement docstring file(s), "
                f"{len(other_stale)} generated wiki/projection file(s)); run: lockstep check project "
                "(or set project: {docstring_text: false} in lockstep.yaml to opt out of docstring text)"
            )
        elif py_stale:
            print(
                f"generated requirement docstrings are out of date ({len(py_stale)} Python file(s)); "
                "run: lockstep check project (or set project: {docstring_text: false} in lockstep.yaml to opt out)"
            )
        else:
            print("generated blocks are out of date; run: lockstep check project")


def _project(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Rewrite generated blocks (or with --check, list stale ones) and return the exit status.

    Implements: lockstep-checks/project-status-and-show-are-lockstep-commands

    Requirement text (generated):
        lockstep-checks/project-status-and-show-are-lockstep-commands: `lockstep check project`,
            `lockstep status` and `lockstep show` SHALL be commands of the one `lockstep` tool;
            `project` SHALL take its mode (block, warn or off) from `lockstep.yaml` like the other
            checks, and SHALL read source and test folders from `[tool.lockstep]` in
            `pyproject.toml`, else from `[tool.code2check]`.
    """
    skipped_ext: list[str] = []
    changed = project.project(root, check=args.check, skipped_external=skipped_ext)
    for path in changed:
        print(f"stale         {path}" if args.check else f"rewrote {path}")
    for note in skipped_ext:
        print(f"warning: external projection skipped (repo not present locally): {note}")
    for note in core_model.agents_specs_warnings(root):
        print(f"warning: {note}")
    missing = project.missing_copies(root)
    for path in missing:
        print(f"no-copy       {path}")
    if missing:
        print("a planned file under a fixed: glob has no plan copy; add one (lockstep layout writes the form)"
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
    """`lockstep status [--json|--md] [--repo PATH]`: print the status table, JSON or Markdown page; exit 0.

    Implements: lockstep-checks/project-status-and-show-are-lockstep-commands

    Requirement text (generated):
        lockstep-checks/project-status-and-show-are-lockstep-commands: `lockstep check project`,
            `lockstep status` and `lockstep show` SHALL be commands of the one `lockstep` tool;
            `project` SHALL take its mode (block, warn or off) from `lockstep.yaml` like the other
            checks, and SHALL read source and test folders from `[tool.lockstep]` in
            `pyproject.toml`, else from `[tool.code2check]`.

    Args:
        argv: The options after `status`.

    Returns:
        0, or 2 when the options cannot be read.
    """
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
    """`lockstep status --parts [--json]`: print each part's mode and last result; 2 for --md or unreadable settings.

    Implements: lockstep-checks/status-lists-each-part-with-its-mode-and-last-gate-result

    Requirement text (generated):
        lockstep-checks/status-lists-each-part-with-its-mode-and-last-gate-result: `lockstep status
            --parts` SHALL print one row per AES part: each commit check named in `lockstep-checks`'
            check list with its mode (`block`, `warn` or `off`, defaults as the commit checks apply
            them), `planning.gate`, `planning.one_page_plans`, and `planning.intent_check` (default
            `warn`), `planning.validator` only when `lockstep.yaml` sets it, `guard.mode` (`warn
            (default)` when unset) and any explicit `guard.*` feature modes, and `rules` and
            `feedback` as `per-repository control unavailable`. Modes SHALL be read from
            `lockstep.yaml` in the working tree with the same mode normalization as the hook, and
            the output SHALL say that ship reads the planning and `prior-art` settings from the
            default branch at origin. For `planning.gate`, `planning.one_page_plans`,
            `planning.intent_check`, and `prior-art` the last result SHALL be the outcome, time and
            short head of the newest record (by its `time`) among `planning-verdicts/*.jsonl` in
            ship's log folder (`$SHIP_LOG_DIR`, else `~/code2/.ship-logs` where `~/code2` exists,
            else the XDG state folder) whose `repo` is this repository's owner/name from origin,
            gate `planning gate`, `one-page plans`, `intent check`, or `prior-art`; every other row,
            and a gate with no matching record, SHALL say `no record`. A record line that is not
            JSON SHALL be skipped. `--json` SHALL print the rows as a JSON list. The command SHALL
            exit 0, and 2 when `lockstep.yaml` cannot be read or holds a value the commit checks
            reject.
    """
    from lockstep.checks import parts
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
    """`lockstep show FILE [--repo PATH]`: print the requirements a file implements; exit 0.

    Implements: lockstep-checks/project-status-and-show-are-lockstep-commands

    Requirement text (generated):
        lockstep-checks/project-status-and-show-are-lockstep-commands: `lockstep check project`,
            `lockstep status` and `lockstep show` SHALL be commands of the one `lockstep` tool;
            `project` SHALL take its mode (block, warn or off) from `lockstep.yaml` like the other
            checks, and SHALL read source and test folders from `[tool.lockstep]` in
            `pyproject.toml`, else from `[tool.code2check]`.

    Args:
        argv: The file, then options.

    Returns:
        0, or 2 when the options cannot be read.
    """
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
    """New maintainability findings since the base; see `lockstep.checks.maintainability`."""
    return maintainability.run(root, args.base, tuple(args.folders.split(",")), args.max_lines, cfg.max_prod_lines, cfg.addons)


def _mutation(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Surviving mutants; see `lockstep.checks.mutation`."""
    return mutation.run(root, args.timeout, args.issue, cfg.mutation_issue_repo, cfg.mutation_name)


def _prior_art(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Run the OpenSpec prior-art check under its configured mode."""
    from lockstep.prior_art import main as prior_art_main
    argv = ["--repo", str(root), "--since", args.since]
    if args.files is not None:
        argv += ["--files", *args.files]
    return prior_art_main(argv)


def _layout(root: Path, args: argparse.Namespace, cfg: Config) -> int:
    """Run the whole-tree layout/document_homes check under its configured mode."""
    from lockstep.check import check as whole_tree_check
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
        changed_list = ", ".join(result.specs_changed)
        print(
            f"missing-core-model AGENTS.md  ({len(result.specs_changed)} spec(s) changed: {changed_list}; "
            "add a `## Core Model` section to AGENTS.md stating core primitives, boundaries, and `openspec/specs/` links, "
            "or set `prototype_exempt: true` / `checks: {core-model: off}` in lockstep.yaml)"
        )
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
    "mutation": [(("--timeout",), {"type": int, "default": mutation.TIMEOUT, "help": "seconds before mutmut is stopped"}),
                 (("--issue",), {"action": "store_true", "help": "keep one owner:agent issue listing the survivors"})],
    "core-model": [_BASE],
}


def run(argv: list[str]) -> int:
    """Run the named check, `argv[0]`, with its options and apply its mode.

    Args:
        argv: The check name, then its options.

    Returns:
        The exit status described in the module docstring.
    """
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
    if mode == "off":
        print(f"{args.name}: skipped (off)")
        return 0
    runner = {"trace": _trace, "arch": _arch, "test-first": _test_first, "sources": _sources, "docmeta": _docmeta,
              "instructions": _instructions, "project": _project, "changed": _changed,
              "suppressions": _suppressions, "prior-art": _prior_art, "layout": _layout, "seams": _seams,
              "maintainability": _maintainability,
              "mutation": _mutation, "core-model": _core_model}
    try:
        status = runner[args.name](root, args, cfg)
    except (ValueError, TypeError, OSError, SyntaxError, yaml.YAMLError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if status == 1 and mode == "warn":
        print(f"warning: {args.name} failed (mode warn in lockstep.yaml); not blocking")
        return 0
    return status
