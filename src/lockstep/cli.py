"""Thin `lockstep` CLI dispatcher without top-level imports of legacy `agentic_engineering_system`.

Implements: lockstep-checks/lockstep-cli-entrypoint-does-not-import-legacy-agentic-engineering-system
"""

from __future__ import annotations

import importlib
import sys

_CLI_USAGE = (
    "usage: lockstep <command> [args...]\n\n"
    "commands:\n"
    "  init          install Lockstep config and hooks in a repository\n"
    "  check [NAME]  whole-tree plan check, or one commit check (trace, arch, test-first, sources, docmeta, project, ...)\n"
    "  layout        create missing planned files from lockstep.yaml\n"
    "  layout sync   propose or (`--write`) update `exports:` in lockstep.yaml from Python AST\n"
    "  seams scaffold create stub `__init__.py` files for missing declared seams\n"
    "  plan check    run the configured planning validator\n"
    "  accept        write or run hidden acceptance tests (`accept write|check`)\n"
    "  run-plan      run one OpenSpec plan end to end with hidden acceptance tests\n"
    "  status        show requirement coverage, test results, or `--parts`\n"
    "  show FILE     print the requirements and plan context for one file\n"
    "  refresh       refresh declared source-owned fact projections\n"
    "  session-start emit deterministic SessionStart orientation and stale-checkout warning\n"
    "  reads         list session writes with what was read beforehand\n"
    "  record        run a command and record file versions for replay\n"
    "  record-tree   record the tested git tree for `lockstep status`\n"
    "  replay        serve a local session replay viewer"
)

_SUBCOMMANDS = {
    "refresh": ("lockstep.doc_projection", "refresh_cli"),
    "session-start": ("lockstep.session_start", "session_start_cli"),
    "init": ("lockstep.init_repo", "init_cli"),
    "plan": ("lockstep.plan_check", "plan_cli"),
    "reads": ("lockstep.read_before_write", "main"),
    "record": ("lockstep.record", "main"),
    "record-tree": ("lockstep.checks.status", "record_tree_cli"),
    "replay": ("lockstep.replay", "main"),
    "status": ("lockstep.checks.cli", "run_status"),
    "show": ("lockstep.checks.cli", "run_show"),
}


def cli() -> int:
    """Dispatch `lockstep <command>` lazily so lean checks never import legacy `agentic_engineering_system`."""
    args = sys.argv[1:]
    if args and args[0] in _SUBCOMMANDS:
        module, name = _SUBCOMMANDS[args[0]]
        return int(getattr(importlib.import_module(module), name)(args[1:]))
    if args and args[0] == "layout":
        from lockstep.scaffold import layout
        return layout(args[1:])
    if args[:2] == ["seams", "scaffold"]:
        from lockstep.checks.seams import scaffold_cli
        return scaffold_cli(args[2:])
    if args and args[0] == "accept" and len(args) > 1 and args[1] in ("write", "check"):
        from lockstep.plan_run import cli as plan_run_cli
        return plan_run_cli(args[1:])
    if args and args[0] == "run-plan":
        from lockstep.plan_run import cli as plan_run_cli
        return plan_run_cli(args)
    if args and args[0] in ("-h", "--help"):
        print(_CLI_USAGE)
        return 0
    if not args or args[0] != "check":
        print(_CLI_USAGE, file=sys.stderr)
        return 2
    if len(args) > 1 and not args[1].startswith("-"):
        from lockstep.checks.cli import run as check_run
        return check_run(args[1:])
    from lockstep.check import main as whole_tree_main
    return whole_tree_main(args[1:])


if __name__ == "__main__":
    raise SystemExit(cli())
