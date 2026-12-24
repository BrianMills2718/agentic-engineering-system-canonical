"""Turn the LikeC4 diagram into import-linter contracts, and check the committed ones are current.

Status: Active; builds `.importlinter` rules and optional `arc42.md` Mermaid diagrams from `model.c4`, blocking forbidden imports.

Implements: check-arch/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure
Implements: check-arch/arch-a-likec4-run-ends-without-its-caller
Implements: check-arch/arch-code-imports-match-the-diagram
Implements: check-arch/arch-committed-contracts-match-the-diagram
Implements: check-arch/arch-diagram-becomes-import-contracts
Implements: check-arch/arch-mermaid-diagram-block-projects-from-model-c4-into-arc42-md

Requirement text (generated):
    check-arch/arch-a-diagram-check-that-cannot-run-fails-as-a-tool-failure: `lockstep check arch`
        SHALL report that LikeC4 could not be run, and SHALL NOT report the diagram invalid, when
        `npx` is absent or cannot be started, when `npx likec4 validate` exits non-zero without
        LikeC4 having run, or when the JSON export of an already-validated diagram fails. Whether
        LikeC4 ran SHALL be decided by running it against no diagram, not by matching words in its
        output. Each of these SHALL print `RESULT arch-<action> tool_unavailable=1 exit=1` and exit
        1: a check that did not run must fail, not pass. A diagram LikeC4 read and rejected SHALL
        still be reported `invalid_diagram=1`.
    check-arch/arch-a-likec4-run-ends-without-its-caller: `lockstep check arch` SHALL send LikeC4's
        output to a file, not a pipe, and SHALL limit each LikeC4 run to 600 seconds. A run past the
        limit SHALL be reported as a tool failure, not as an invalid diagram. Where GNU `timeout` is
        installed, the limit SHALL stop LikeC4 and the processes it started even after Lockstep has
        been killed.
    check-arch/arch-code-imports-match-the-diagram: `lockstep check arch check`, when the committed
        contracts file matches the diagram, SHALL run the contracts against the code with
        import-linter and exit 1 when any contract is broken, printing the broken contract and the
        importing module. When import-linter is not installed it SHALL print that and exit 1; it
        SHALL NOT pass. When the diagram maps no Python packages there is nothing to check, and it
        SHALL pass without running import-linter.
    check-arch/arch-committed-contracts-match-the-diagram: `lockstep check arch check` SHALL exit 1
        when the committed contracts file differs from what the current diagram generates.
    check-arch/arch-diagram-becomes-import-contracts: `lockstep check arch gen` SHALL write one
        import-linter forbidden contract per diagram element that has `python` metadata, forbidding
        direct imports of every other mapped element it has no relation to. When LikeC4 reports the
        diagram invalid, it SHALL stop with LikeC4's errors and write no contracts.
    check-arch/arch-mermaid-diagram-block-projects-from-model-c4-into-arc42-md: When
        `docs/architecture/arc42.md` contains an ordered `<!-- lockstep arch-diagram -->` and `<!--
        /lockstep arch-diagram -->` marker pair, `lockstep check arch gen` SHALL project a
        deterministic Mermaid flowchart rendered from the validated LikeC4 JSON model (showing each
        component, its Python module when mapped, and each allowed relation, with a visible
        `*Generated from ...; edit ..., not this block.*` caption) into that marked block alongside
        `.importlinter`, and `lockstep check arch check` SHALL fail with exit 1 when that block is
        out of date with `docs/architecture/*.c4`. When `arc42.md` has no `<!-- lockstep
        arch-diagram -->` markers, `arch gen` and `arch check` SHALL leave `arc42.md` untouched.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import ast
import configparser
import time

from lockstep.plumbing.openspec_io import source_dirs

LIKEC4 = "likec4@1.60.0"
NPX_TIMEOUT_SECONDS = 600
CONTRACTS = ".importlinter"
DIAGRAM_DOC = Path("docs/architecture/arc42.md")
DIAGRAM_START = "<!-- lockstep arch-diagram -->"
DIAGRAM_END = "<!-- /lockstep arch-diagram -->"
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
    npx_bin = shutil.which("npx") or "npx"
    command = [npx_bin, "--yes", likec4, *args]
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
        return json.loads(Path(out, "model.json").read_text(encoding="utf-8"))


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


def render_mermaid(model: dict) -> str:
    """Render a deterministic Mermaid flowchart from a validated LikeC4 JSON export."""
    elements = model.get("elements") or {}
    relations = model.get("relations") or {}
    lines = ["flowchart TD"]
    for eid in sorted(elements):
        el = elements[eid]
        safe_id = re.sub(r"[^A-Za-z0-9_]", "_", eid)
        title = str(el.get("title") or eid).strip()
        meta = el.get("metadata") if isinstance(el.get("metadata"), dict) else {}
        py_mod = str(meta.get("python") or "").strip()
        label = f"{title} ({py_mod})" if py_mod else title
        lines.append(f'    {safe_id}["{label.replace(chr(34), chr(39))}"]')
    edges: list[tuple[str, str, str]] = []
    for rel in relations.values():
        src = str((rel.get("source") or {}).get("model") or "")
        tgt = str((rel.get("target") or {}).get("model") or "")
        if not src or not tgt:
            continue
        title = " ".join(str(rel.get("title") or "").split())
        if len(title) > 48:
            title = title[:45].rstrip() + "..."
        edges.append((src, tgt, title))
    for src, tgt, title in sorted(set(edges)):
        src_id = re.sub(r"[^A-Za-z0-9_]", "_", src)
        tgt_id = re.sub(r"[^A-Za-z0-9_]", "_", tgt)
        if title:
            lines.append(f'    {src_id} -->|"{title.replace(chr(34), chr(39))}"| {tgt_id}')
        else:
            lines.append(f"    {src_id} --> {tgt_id}")
    return "\n".join(lines)


def has_arch_diagram_markers(root: Path) -> bool:
    """True when `docs/architecture/arc42.md` holds an ordered `<!-- lockstep arch-diagram -->` marker pair."""
    doc = root / DIAGRAM_DOC
    if not doc.is_file():
        return False
    text = doc.read_text(encoding="utf-8")
    return DIAGRAM_START in text and DIAGRAM_END in text and text.index(DIAGRAM_START) < text.index(DIAGRAM_END)


def sync_arch_diagram(root: Path, model: dict, *, check: bool = False) -> bool:
    """Update or check the `<!-- lockstep arch-diagram -->` Mermaid block in `docs/architecture/arc42.md`.

    Returns True when the block differs from what `model` renders (writing the updated file only when `not check`).
    """
    if not has_arch_diagram_markers(root):
        return False
    doc = root / DIAGRAM_DOC
    text = doc.read_text(encoding="utf-8")
    c4_files = sorted((root / "docs/architecture").glob("*.c4")) if (root / "docs/architecture").is_dir() else []
    src_name = c4_files[0].name if c4_files else "model.c4"
    block = (
        f"{DIAGRAM_START}\n\n"
        f"*Generated from [{src_name}]({src_name}) by `lockstep check arch gen`; edit `{src_name}`, not this block.*\n\n"
        f"```mermaid\n{render_mermaid(model)}\n```\n\n"
        f"{DIAGRAM_END}"
    )
    updated = text[: text.index(DIAGRAM_START)] + block + text[text.index(DIAGRAM_END) + len(DIAGRAM_END) :]
    if updated == text:
        return False
    if not check:
        doc.write_text(updated, encoding="utf-8")
    return True


def run_arch_action(root: Path, action: str, likec4: str = LIKEC4) -> int:
    """Run `arch gen` or `arch check`, updating/verifying `.importlinter` and optional `arc42.md` Mermaid block."""
    has_diagram = has_arch_diagram_markers(root)
    model: dict | None = None
    try:
        if has_diagram:
            model = export_model(root, likec4)
            text = render(contracts_from_model(model))
        else:
            text = generate(root, likec4)
    except DiagramToolUnavailable as err:
        print(err)
        print(f"RESULT arch-{action} tool_unavailable=1 exit=1")
        return 1
    except DiagramInvalid as err:
        print(err)
        print(f"RESULT arch-{action} invalid_diagram=1 exit=1")
        return 1
    path = root / CONTRACTS
    if action == "gen":
        path.write_text(text, encoding="utf-8")
        if model is not None:
            sync_arch_diagram(root, model, check=False)
        if "[importlinter:contract:" not in text:
            print("hint: no import-linter contracts generated; add `metadata { python '<pkg.module>' }` to each LikeC4 component in docs/architecture/*.c4")
        print(f"RESULT arch-gen wrote={path.name} exit=0")
        return 0
    return _finish_arch_check(root, path, text, model)


def _finish_arch_check(root: Path, path: Path, text: str, model: dict | None) -> int:
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    stale_contracts = current != text
    stale_diagram = sync_arch_diagram(root, model, check=True) if model is not None else False
    if stale_contracts or stale_diagram:
        if stale_contracts:
            print(f"{path.name} does not match the diagram; run: lockstep check arch gen")
        if stale_diagram:
            print(f"{DIAGRAM_DOC.as_posix()} does not match the diagram; run: lockstep check arch gen")
        print("RESULT arch-check stale=1 exit=1")
        return 1
    try:
        broken, report = lint_imports(root)
    except ImportLinterMissing as err:
        print(err)
        print("RESULT arch-check stale=0 import_linter_missing=1 exit=1")
        return 1
    if broken:
        print(report)
    print(f"RESULT arch-check stale=0 broken_contracts={broken} exit={int(bool(broken))}")
    return int(bool(broken))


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
    found = shutil.which("lint-imports", path=str(Path(sys.executable).parent)) or shutil.which("lint-imports")
    return [found] if found else None


def _has_contracts(path: Path) -> bool:
    """Whether the contracts file names at least one root package and one contract.

    A diagram that maps no Python packages generates `root_packages =` with nothing under it, which
    import-linter cannot even load; there is nothing to check, so the caller skips running it.
    """
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    has_contract = re.search(r"^\[importlinter:contract:", text, re.MULTILINE) is not None
    roots = re.search(r"^root_packages\s*=\s*\n((?:[ \t]+\S.*\n?)+)", text, re.MULTILINE)
    return has_contract and roots is not None


def _module_matches(mod: str, prefix: str) -> bool:
    return mod == prefix or mod.startswith(prefix + ".")


def _resolve_relative(cur_mod: str, is_pkg: bool, level: int, target: str | None) -> str:
    parts = cur_mod.split(".")
    base = parts if is_pkg else parts[:-1]
    keep = len(base) - (level - 1)
    prefix = base[:max(0, keep)]
    return ".".join([*prefix, *([target] if target else [])])


def _file_imports(path: Path, cur_mod: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
    is_pkg = path.name == "__init__.py"
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_relative(cur_mod, is_pkg, node.level, node.module) if node.level else (node.module or "")
            if base:
                found.add(base)
                found.update(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")
    return found


def _iter_module_files(root: Path, root_pkgs: list[str]) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for base in [*source_dirs(root), root]:
        for pkg in root_pkgs:
            pkg_dir = base / pkg
            if not pkg_dir.is_dir():
                continue
            for py in sorted(pkg_dir.rglob("*.py")):
                rel = py.relative_to(base).with_suffix("")
                parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
                found.append((".".join(parts), py))
    return found


def _check_forbidden_contracts_ast(root: Path) -> tuple[int, str]:
    """Pure-Python AST verifier for `.importlinter` forbidden contracts when `_rustgrimp` DLL is blocked on Windows."""
    cfg = configparser.ConfigParser()
    cfg.read(root / CONTRACTS, encoding="utf-8")
    root_pkgs = [p.strip() for p in cfg.get("importlinter", "root_packages", fallback="").splitlines() if p.strip()]
    modules = _iter_module_files(root, root_pkgs)
    lines: list[str] = []
    broken = 0
    for sec in cfg.sections():
        if not sec.startswith("importlinter:contract:"):
            continue
        name = cfg.get(sec, "name", fallback=sec)
        sources = [s.strip() for s in cfg.get(sec, "source_modules", fallback="").splitlines() if s.strip()]
        forbidden = [f.strip() for f in cfg.get(sec, "forbidden_modules", fallback="").splitlines() if f.strip()]
        hits = [
            f"  {mod} imports {imp}"
            for mod, path in modules if any(_module_matches(mod, s) for s in sources)
            for imp in sorted(_file_imports(path, mod)) if any(_module_matches(imp, f) for f in forbidden)
        ]
        if hits:
            broken += 1
            lines.extend([f"{name} BROKEN", *hits])
        else:
            lines.append(f"{name} KEPT")
    return broken, "\n".join(lines)


def _is_win_dll_policy_block(report: str) -> bool:
    return sys.platform == "win32" and ("_rustgrimp" in report or "Application Control policy" in report or "WinError 4551" in report)


def lint_imports(root: Path) -> tuple[int, str]:
    """Run the committed import contracts against the code's real imports.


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
    try:
        ran = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as exc:
        if _is_win_dll_policy_block(str(exc)):
            return _check_forbidden_contracts_ast(root)
        raise
    report = ran.stdout + ran.stderr
    if ran.returncode != 0 and _is_win_dll_policy_block(report):
        return _check_forbidden_contracts_ast(root)
    broken = len(re.findall(r"^\S.* BROKEN$", report, re.MULTILINE))
    if ran.returncode != 0 and not broken:  # import-linter itself failed (bad config, unimportable package)
        broken = 1
        report = f"lint-imports failed (exit {ran.returncode}):\n{report}"
    return broken, report.strip()
