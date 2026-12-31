"""Thin `lockstep` CLI dispatcher without top-level imports of legacy `agentic_engineering_system`.
"""

from __future__ import annotations

import importlib
import sys

_CLI_USAGE = (
    "usage: lockstep <command> [args...]\n\n"
    "commands:\n"
    "  init          install Lockstep config and hooks in a repository\n"
    "  doctor        diagnose Lockstep config, active git/editor hooks, pin alignment, and host tools\n"
    "  upgrade       update pinned canonical Lockstep refs across hooks, lockstep.yaml, and pyproject.toml\n"
    "  check [NAME]  whole-tree plan check, or one commit check (trace, arch, test-first, sources, docmeta, project, ...)\n"
    "  pre-push      run the cross-platform default pre-push Lockstep check suite\n"
    "  seams scaffold create stub `__init__.py` files for missing declared seams\n"
    "  status        show requirement coverage, test results, or `--parts`\n"
    "  map [TARGET]  find editable sources, affected readers and checks (--changes, --json, --check)\n"
    "  show FILE     print the requirements and plan context for one file\n"
    "  refresh       refresh declared source-owned fact projections\n"
    "  session-start emit deterministic SessionStart orientation and stale-checkout warning\n"
    "  telemetry     summarize Lockstep hook lifecycle and ship gate telemetry across repos\n"
    "  feedback      triage non-pass telemetry firings (catch/false-alarm) and provenanced local feedback items\n"
    "  record-tree   record the tested git tree for `lockstep status`\n"
    "  contract-lock refuse deleting or weakening a user-visible contract test (`--base REF`)\n"
    "  criteria-coverage refuse a listed ask with no requirement or dropped without a cut (`--base REF`)\n"
    "  plan-fidelity scaffold/validate an offline branch task plan or OpenSpec proposal (opt-in add-on)\n"
    "  spectrum      validate declared Semantic Spectrum rungs and two-layer glossary (opt-in add-on)\n"
    "  plan-review   render/check the proportional Human-Attention Review Packet and two-tier provenance gate (opt-in add-on)\n"
    "  concept       render/check the plain-English whole-repo Concept & Architecture page (opt-in add-on)\n"
    "  boundaries    check declarative conceptual boundary allowlists in lockstep.yaml (opt-in add-on)\n"
    "  planning      inspect AES planning readiness (`status`) and run all active planning gates (`check [--render]`)"
)

_SUBCOMMANDS = {
    "map": ("aes_addons.system_map.system_map", "main"),
    "refresh": ("lockstep.refresh_cli", "refresh_cli"),
    "session-start": ("lockstep.guard_domain.session_start", "session_start_cli"),
    "telemetry": ("lockstep.guard_domain.hook_telemetry", "telemetry_cli"),
    "feedback": ("aes_addons.feedback_triage.feedback_triage", "main"),
    "init": ("lockstep.guard_domain.init_repo", "init_cli"),
    "doctor": ("lockstep.guard_domain.repo_doctor", "doctor_cli"),
    "upgrade": ("lockstep.guard_domain.repo_doctor", "upgrade_cli"),
    "record-tree": ("lockstep.checks_domain.status_report", "record_tree_cli"),
    "status": ("lockstep.checks_cli", "run_status"),
    "show": ("lockstep.checks_cli", "run_show"),
    "pre-push": ("lockstep.checks_cli", "run_pre_push"),
    "contract-lock": ("lockstep.ship_domain.contract_lock", "main"),
    "criteria-coverage": ("lockstep.ship_domain.criteria_coverage", "main"),
    "plan-fidelity": ("aes_addons.plan_fidelity.plan_contract", "main"),
    "spectrum": ("aes_addons.semantic_spectrum.semantic_spectrum", "main"),
    "plan-review": ("aes_addons.semantic_spectrum.plan_review", "main"),
    "concept": ("aes_addons.semantic_spectrum.concept_page", "main"),
    "boundaries": ("aes_addons.semantic_spectrum.boundary_guard", "main"),
    "planning": ("aes_addons.semantic_spectrum.plan_workflow", "main"),
}


def cli() -> int:
    """Dispatch `lockstep <command>` lazily so lean checks never import legacy `agentic_engineering_system`."""
    args = sys.argv[1:]
    if args and args[0] in _SUBCOMMANDS:
        module, name = _SUBCOMMANDS[args[0]]
        return int(getattr(importlib.import_module(module), name)(args[1:]))
    if args[:2] == ["seams", "scaffold"]:
        from aes_addons.seams.check_seams import scaffold_cli
        return scaffold_cli(args[2:])
    if args and args[0] == "plan":
        print(
            "lockstep plan was retired (work-units at git 786ab0cd6; Company Planning on 2026-12-11). "
            "Use `lockstep check` or `lockstep status --parts` instead.",
            file=sys.stderr,
        )
        return 2
    if args and args[0] in ("layout", "accept", "run-plan"):
        print(
            f"lockstep {args[0]} was retired. Use `lockstep check` or `lockstep status --parts` instead.",
            file=sys.stderr,
        )
        return 2
    if args and args[0] in ("-h", "--help"):
        print(_CLI_USAGE)
        return 0
    if not args or args[0] != "check":
        print(_CLI_USAGE, file=sys.stderr)
        return 2
    if len(args) > 1 and not args[1].startswith("-"):
        from lockstep.checks_cli import run as check_run
        return check_run(args[1:])
    from lockstep.checks_domain.check_layout import main as whole_tree_main
    return whole_tree_main(args[1:])


if __name__ == "__main__":
    raise SystemExit(cli())
