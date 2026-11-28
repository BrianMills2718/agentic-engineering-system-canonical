"""Turn the LikeC4 diagram into import-linter contracts, and check the committed ones are current.

Implements: lockstep-checks/arch-diagram-becomes-import-contracts, lockstep-checks/arch-committed-contracts-match-the-diagram,
    lockstep-checks/arch-code-imports-match-the-diagram,
    lockstep-checks/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure

Requirement text (generated):
    lockstep-checks/arch-diagram-becomes-import-contracts: `lockstep check arch gen` SHALL write one
        import-linter forbidden contract per diagram element that has `python` metadata, forbidding
        direct imports of every other mapped element it has no relation to. When LikeC4 reports the
        diagram invalid, it SHALL stop with LikeC4's errors and write no contracts.
    lockstep-checks/arch-committed-contracts-match-the-diagram: `lockstep check arch check` SHALL
        exit 1 when the committed contracts file differs from what the current diagram generates.
    lockstep-checks/arch-code-imports-match-the-diagram: `lockstep check arch check`, when the
        committed contracts file matches the diagram, SHALL run the contracts against the code with
        import-linter and exit 1 when any contract is broken, printing the broken contract and the
        importing module. When import-linter is not installed it SHALL print that and exit 1; it
        SHALL NOT pass. When the diagram maps no Python packages there is nothing to check, and it
        SHALL pass without running import-linter.
    lockstep-checks/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure: `lockstep check
        arch` SHALL report that LikeC4 could not be run, and SHALL NOT report the diagram invalid,
        when `npx` is absent or cannot be started, when `npx likec4 validate` exits non-zero without
        LikeC4 having run, or when the JSON export of an already-validated diagram fails. Whether
        LikeC4 ran SHALL be decided by running it against no diagram, not by matching words in its
        output. Each of these SHALL print `RESULT arch-<action> tool_unavailable=1 exit=1` and exit
        1: a check that did not run must fail, not pass. A diagram LikeC4 read and rejected SHALL
        still be reported `invalid_diagram=1`.

[[[cog import lockstep.cogtext as c; c.docstring("src:lockstep:checks:arch.py", indent=0)]]]
Plan (generated from lockstep.yaml layout and OpenSpec; edit the spec or the layout row, not this text):

Implements: lockstep-checks/arch-diagram-becomes-import-contracts, lockstep-checks/arch-committed-contracts-match-the-diagram, lockstep-checks/arch-code-imports-match-the-diagram, lockstep-checks/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure, lockstep-checks/arch-a-likec4-run-ends-without-its-caller

### Requirement: Arch: Diagram becomes import contracts

`lockstep check arch gen` SHALL write one import-linter forbidden contract per diagram element that has
`python` metadata, forbidding direct imports of every other mapped element it has no relation to. When
LikeC4 reports the diagram invalid, it SHALL stop with LikeC4's errors and write no contracts.

Source: Brian, 2026-10-15: "we plan out with models and diagrams and then those are linked to tests presumablhy in a tdd way" Ported from code2-template `openspec/specs/arch/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Arch: Missing arrow forbids the import

- **GIVEN** elements cli, detect and apply mapped to Python modules, and only cli -> detect and cli -> apply
- **WHEN** contracts are generated
- **THEN** detect is forbidden to import cli and apply, apply is forbidden to import cli and detect, and cli is forbidden nothing

#### Scenario: Arch: Invalid diagram stops generation

- **GIVEN** a diagram that names a component `views`, which LikeC4 cannot parse
- **WHEN** the model is exported for contract generation
- **THEN** export raises an error carrying LikeC4's "Invalid" report, and no partial model is returned

### Requirement: Arch: Committed contracts match the diagram

`lockstep check arch check` SHALL exit 1 when the committed contracts file differs from what the current
diagram generates.

Source: inferred by agent (a stale contracts file would let the diagram drift) Ported from code2-template `openspec/specs/arch/spec.md` at 6ce00a9; approved for Lockstep by Brian, 2026-11-11: "i approve single tool desing re d4" (`proposals/one-planning-tool/DESIGN.md`, slice 4).

#### Scenario: Arch: Diagram changed without regenerating

- **GIVEN** a committed contracts file generated from an older diagram
- **WHEN** the diagram gains a relation and the check runs
- **THEN** the check reports the file as out of date and exits 1

### Requirement: Arch: Code imports match the diagram

`lockstep check arch check`, when the committed contracts file matches the diagram, SHALL run the contracts against the code with import-linter and exit 1 when any contract is broken, printing the broken contract and the importing module. When import-linter is not installed it SHALL print that and exit 1; it SHALL NOT pass. When the diagram maps no Python packages there is nothing to check, and it SHALL pass without running import-linter.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md); acceptance entries A2 and A3 in docs/planning/acceptance-criteria.json

#### Scenario: Arch: An import the diagram forbids is refused

- **GIVEN** a current contracts file forbidding `app.detect` to import `app.cli`
- **WHEN** `app.detect` imports `app.cli` and the check runs
- **THEN** the check exits 1 and its output names the broken contract and `app.detect`

#### Scenario: Arch: Missing import-linter fails loudly

- **GIVEN** a current contracts file and no `lint-imports` command
- **WHEN** the check runs
- **THEN** it prints that import-linter is not installed and exits 1

#### Scenario: Arch: A diagram that maps no packages passes

- **GIVEN** a diagram whose elements map no Python packages
- **WHEN** the check runs
- **THEN** it passes without running import-linter

### Requirement: Arch: A diagram check that cannot run fails as a tool failure

`lockstep check arch` SHALL report that LikeC4 could not be run, and SHALL NOT report the diagram
invalid, when `npx` is absent or cannot be started, when `npx likec4 validate` exits non-zero without
LikeC4 having run, or when the JSON export of an already-validated diagram fails. Whether LikeC4 ran
SHALL be decided by running it against no diagram, not by matching words in its output. Each of these
SHALL print `RESULT arch-<action> tool_unavailable=1 exit=1` and exit 1: a check that did not run must
fail, not pass. A diagram LikeC4 read and rejected SHALL still be reported `invalid_diagram=1`.

Source: inferred by agent from the 2026-11-18 nightly failure in `BrianMills2718/enforced-planning`: a valid diagram was reported `invalid_diagram=1` because npm could not write a shared cache containing root-owned directories, which made the run look like a repository defect. Same distinction the module already makes with `ImportLinterMissing`.

#### Scenario: Arch: A missing npx is a tool failure

- **GIVEN** no `npx` on PATH
- **WHEN** `lockstep check arch check` runs
- **THEN** it says npx is not installed, prints `tool_unavailable=1`, does not print `invalid_diagram`, exits 1, and runs no npx

#### Scenario: Arch: A LikeC4 that cannot start is a tool failure

- **GIVEN** an npx whose `validate` and `--version` both exit non-zero, reporting an unwritable npm cache
- **WHEN** `lockstep check arch check` runs
- **THEN** it carries npm's own report, prints `tool_unavailable=1`, does not print `invalid_diagram`, and exits 1

#### Scenario: Arch: A failing diagram export is a tool failure

- **GIVEN** a diagram LikeC4 validates and a JSON export that exits non-zero
- **WHEN** `lockstep check arch check` runs
- **THEN** it prints `tool_unavailable=1`, does not print `invalid_diagram`, and exits 1

### Requirement: Arch: A LikeC4 run ends without its caller

`lockstep check arch` SHALL send LikeC4's output to a file, not a pipe, and SHALL limit each LikeC4 run to 600
seconds. A run past the limit SHALL be reported as a tool failure, not as an invalid diagram. Where GNU `timeout`
is installed, the limit SHALL stop LikeC4 and the processes it started even after Lockstep has been killed.

Source: inferred by agent from BrianMills2718/personal-file-infra#383: a `likec4 export` whose test run had been
stopped was still using a CPU core more than four hours later. The 600 second figure is inferred by agent: an export
took 5 seconds on 2026-11-28, and the same machine had run test suites about 70 times slower than usual that night.

#### Scenario: Arch: A LikeC4 run past the limit is a tool failure

- **GIVEN** an npx whose LikeC4 process does not finish
- **WHEN** the model is exported and the limit passes
- **THEN** a tool failure is raised, not an invalid diagram, and the process npx started is gone

#### Scenario: Arch: A killed Lockstep leaves no LikeC4 past the limit

- **GIVEN** GNU `timeout`, and an npx whose LikeC4 process does not finish
- **WHEN** the process running the check is killed and the limit passes
- **THEN** the process npx started is gone

#### Scenario: Arch: LikeC4 output does not depend on a living reader

- **GIVEN** an npx whose LikeC4 writes output after the process running the check has been killed
- **WHEN** it writes
- **THEN** the write succeeds and it runs to its end

Tested by: tests/lockstep/checks/test_lockstep_check_arch.py
[[[end]]]
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from lockstep.checks.markers import source_dirs

LIKEC4 = "likec4@1.60.0"
NPX_TIMEOUT_SECONDS = 600
CONTRACTS = ".importlinter"
HEADER = "# Generated from docs/architecture/*.c4 by `lockstep check arch gen`. Do not edit by hand.\n"


class ImportLinterMissing(RuntimeError):
    """import-linter is not installed, so the code's imports were not checked; the check must fail, not pass."""


class DiagramInvalid(RuntimeError):
    """LikeC4 could not parse the diagram; its report is the message."""


class DiagramToolUnavailable(RuntimeError):
    """LikeC4 could not be run, so the diagram was not checked; the check must fail, not pass, and the
    diagram must not be reported invalid."""


def _npx(args: list[str], likec4: str) -> subprocess.CompletedProcess:
    """Run the pinned LikeC4 package through npx, within a time limit, and return the completed process.

    Output goes to temporary files: LikeC4 spins for ever on an output pipe whose reader has gone. GNU
    `timeout`, where installed, holds the limit from its own process, so it still applies after this one
    is killed; without it the limit holds only while this process lives. Ctrl-C kills `timeout` itself,
    leaving the run to finish on its own.

    Args:
        args: The LikeC4 arguments after the package name.
        likec4: The pinned `likec4@<version>` package.

    Returns:
        The completed process; its exit status is the caller's to interpret.

    Raises:
        DiagramToolUnavailable: `npx` is not on PATH, could not be started, or ran past the time limit.
    """
    if shutil.which("npx") is None:
        raise DiagramToolUnavailable(
            "npx is not installed in Lockstep's environment, so LikeC4 did not check the diagram; the "
            "diagram is not reported invalid. Install Node.js, which provides npx.")
    command = ["npx", "--yes", likec4, *args]
    limit = NPX_TIMEOUT_SECONDS
    bounded = shutil.which("timeout") is not None and os.name == "posix"
    late = (f"LikeC4 did not finish within {limit} seconds, so it did not check the diagram; the diagram is "
            "not reported invalid.")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        started = time.monotonic()
        try:
            done = subprocess.run(
                ["timeout", "--kill-after=10", str(limit), *command] if bounded else command,
                stdout=out, stderr=err, timeout=None if bounded else limit)
        except subprocess.TimeoutExpired as expired:
            raise DiagramToolUnavailable(late) from expired
        except OSError as problem:
            raise DiagramToolUnavailable(
                f"npx could not be started, so LikeC4 did not check the diagram: {problem}") from problem
        if done.returncode != 0 and time.monotonic() - started >= limit:
            raise DiagramToolUnavailable(late)
        printed = []
        for stream in (out, err):
            stream.seek(0)
            printed.append(stream.read().decode("utf-8", errors="replace"))
    return subprocess.CompletedProcess(command, done.returncode, done.stdout or printed[0], done.stderr or printed[1])


def _likec4_ran(likec4: str) -> bool:
    """Whether npx can start LikeC4 at all, asked by running `--version`, which reads no diagram.

    A non-zero `validate` is only a verdict on the diagram when LikeC4 itself ran. The failures that
    stop it before that — no network, an unwritable npm cache, a yanked version — also exit non-zero,
    and their output is npm's rather than a LikeC4 diagnostic. `--version` touches no diagram, so its
    exit status separates the two without depending on either tool's wording.

    Args:
        likec4: The pinned `likec4@<version>` package.

    Returns:
        True when `--version` exits 0.
    """
    return _npx(["--version"], likec4).returncode == 0


def export_model(root: Path, likec4: str = LIKEC4) -> dict:
    """Export the LikeC4 model under docs/architecture as JSON.

    `likec4 export` exits 0 on a diagram it cannot parse and writes only what it parsed before the
    error, so the diagram is validated first.

    Args:
        root: Repository root.
        likec4: The pinned `likec4@<version>` package run through npx.

    Returns:
        The parsed LikeC4 JSON export.

    Raises:
        DiagramInvalid: LikeC4 ran and reports the diagram invalid.
        DiagramToolUnavailable: LikeC4 could not be run, so the diagram was not checked.
    """
    arch = str(root / "docs/architecture")
    checked = _npx(["validate", arch], likec4)
    if checked.returncode != 0:
        report = f"{checked.stdout}{checked.stderr}"
        if not _likec4_ran(likec4):
            raise DiagramToolUnavailable(
                f"LikeC4 could not be run, so {arch} was not checked; it is not reported invalid:\n{report}")
        raise DiagramInvalid(f"LikeC4 reports {arch} Invalid:\n{report}")
    with tempfile.TemporaryDirectory() as out:
        exported = _npx(["export", "json", "-o", f"{out}/model.json", arch], likec4)
        if exported.returncode != 0:
            raise DiagramToolUnavailable(
                f"LikeC4 found {arch} valid but its JSON export failed, so no contracts were "
                f"generated:\n{exported.stdout}{exported.stderr}")
        return json.loads(Path(out, "model.json").read_text())


def contracts_from_model(model: dict) -> dict[str, list[str]]:
    """Map each Python-mapped element's module to the modules it may not import.

    An element may import another mapped element only when the diagram has a relation from it to that
    element. Elements without `python` metadata are ignored.

    Args:
        model: A LikeC4 JSON export.

    Returns:
        Module name to the sorted modules it is forbidden to import.
    """
    module = {
        eid: el["metadata"]["python"]
        for eid, el in model["elements"].items()
        if isinstance(el.get("metadata"), dict) and "python" in el["metadata"]
    }
    allowed = {(r["source"]["model"], r["target"]["model"]) for r in model["relations"].values()}
    return {
        module[a]: sorted(module[b] for b in module if b != a and (a, b) not in allowed)
        for a in sorted(module, key=lambda eid: module[eid])
    }


def render(forbidden: dict[str, list[str]], root: str | None = None) -> str:
    """Write the contracts as an import-linter INI file.

    Args:
        forbidden: Output of `contracts_from_model`.
        root: Root package; defaults to the first segment of every mapped module.

    Returns:
        The file text.
    """
    roots = [root] if root else sorted({m.split(".")[0] for m in forbidden})
    lines = [HEADER, "[importlinter]", "root_packages =", *[f"    {r}" for r in roots], ""]
    for source, targets in forbidden.items():
        if not targets:
            continue
        lines += [
            f"[importlinter:contract:{source}]",
            f"name = {source} imports only what the diagram allows",
            "type = forbidden",
            f"source_modules = {source}",
            "forbidden_modules =",
            *[f"    {t}" for t in targets],
            "allow_indirect_imports = True",
            "",
        ]
    return "\n".join(lines)


def generate(root: Path, likec4: str = LIKEC4) -> str:
    """Build the contracts file text from the repository's current diagram.

    Args:
        root: Repository root.
        likec4: The pinned `likec4@<version>` package.

    Returns:
        The file text `arch gen` writes.
    """
    return render(contracts_from_model(export_model(root, likec4)))


def lint_imports_command() -> list[str] | None:
    """The `lint-imports` command in Lockstep's own environment, or None when import-linter is not installed."""
    beside = Path(sys.executable).parent / "lint-imports"
    found = str(beside) if beside.exists() else shutil.which("lint-imports")
    return [found] if found else None


def _has_contracts(path: Path) -> bool:
    """Whether the contracts file names at least one root package and one contract.

    A diagram that maps no Python packages generates `root_packages =` with nothing under it, which
    import-linter cannot even load; there is nothing to check, so the caller skips running it.
    """
    if not path.exists():
        return False
    text = path.read_text()
    has_contract = re.search(r"^\[importlinter:contract:", text, re.MULTILINE) is not None
    roots = re.search(r"^root_packages\s*=\s*\n((?:[ \t]+\S.*\n?)+)", text, re.MULTILINE)
    return has_contract and roots is not None


def lint_imports(root: Path) -> tuple[int, str]:
    """Run the committed import contracts against the code's real imports.

    Implements: lockstep-checks/arch-code-imports-match-the-diagram

    Requirement text (generated):
        lockstep-checks/arch-code-imports-match-the-diagram: `lockstep check arch check`, when the
            committed contracts file matches the diagram, SHALL run the contracts against the code
            with import-linter and exit 1 when any contract is broken, printing the broken contract
            and the importing module. When import-linter is not installed it SHALL print that and
            exit 1; it SHALL NOT pass. When the diagram maps no Python packages there is nothing to
            check, and it SHALL pass without running import-linter.

    Args:
        root: Repository root holding `.importlinter` and the source folders.

    Returns:
        The number of broken contracts, and import-linter's report (each broken contract, with the
        importing module and what it imported).

    Raises:
        ImportLinterMissing: `lint-imports` is not installed.
    """
    if not _has_contracts(root / CONTRACTS):
        return 0, "no contracts: the diagram maps no Python packages, so there are no imports to check"
    command = lint_imports_command()
    if command is None:
        raise ImportLinterMissing("import-linter is not installed in Lockstep's environment, so the code's imports "
                                  "were not checked against the diagram. Install it: pip install import-linter")
    paths = [str(p) for p in [*source_dirs(root), root]]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([*paths, os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}
    ran = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True)
    report = ran.stdout + ran.stderr
    broken = len(re.findall(r"^\S.* BROKEN$", report, re.MULTILINE))
    if ran.returncode != 0 and not broken:  # import-linter itself failed (bad config, unimportable package)
        broken = 1
        report = f"lint-imports failed (exit {ran.returncode}):\n{report}"
    return broken, report.strip()
