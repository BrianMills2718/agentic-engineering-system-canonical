"""Static AST check for Python-native component seams (`lockstep check seams`).

Implements: lockstep-checks/seams-component-public-interfaces-are-declared-in-python-and-enforced-at-check-time

A repository opts in by setting `checks.seams: block` (or `warn`) and `seams:` in `lockstep.yaml`:

    checks:
      seams: block
    seams:
      - mypkg.billing
      - mypkg.auth
    # or `seams: arch` to read mapped component modules from `.importlinter`.

Every declared seam is checked statically via `ast` without importing or executing repository code:
  1. The seam module or package exists under the repository's source directories.
  2. It declares a static `__all__ = [...]` (or tuple) of string literals naming its public interface.
  3. Every name in `__all__` is defined or imported in the seam file.
  4. Every exported function in `__all__` (defined directly or re-exported from an internal submodule of the
     same package) has type annotations for all parameters and its return type.
  5. No production source module outside a seam package imports internal submodules of that seam, imports
     names not listed in `__all__`, or uses wildcard imports (`from seam import *`).
Internal modules inside the same seam package remain unconstrained so agents can refactor freely inside a component.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
import re

import yaml

from lockstep.checks.arch import CONTRACTS
from lockstep.checks.config import SIDE_FILE
from lockstep.checks.markers import source_dirs

_CONTRACT_RE = re.compile(r"^\[importlinter:contract:([^\]]+)\]\s*$", re.M)


@dataclass(frozen=True)
class Finding:
    """One seam violation."""

    kind: str
    target: str
    where: str
    reason: str


@dataclass(frozen=True)
class Result:
    """The result of checking every declared seam in a repository."""

    seams: tuple[str, ...]
    findings: tuple[Finding, ...]

    @property
    def ok(self) -> bool:
        return not self.findings


def declared_seams(root: Path) -> list[str]:
    """Read `seams:` from `lockstep.yaml` (list of dotted module names, or `"arch"` from `.importlinter`)."""
    path = root / SIDE_FILE
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{SIDE_FILE} must hold a mapping")
    raw = data.get("seams")
    if raw is None:
        return []
    if raw == "arch":
        return _arch_seams(root)
    if isinstance(raw, list) and all(isinstance(s, str) and s.strip() for s in raw):
        return list(dict.fromkeys(s.strip() for s in raw))
    raise ValueError(f"{SIDE_FILE}: seams must be 'arch' or a list of Python module names")


def _arch_seams(root: Path) -> list[str]:
    """Read mapped component module names from `[importlinter:contract:<module>]` headers in `.importlinter`."""
    contracts = root / CONTRACTS
    if not contracts.is_file():
        return []
    found = _CONTRACT_RE.findall(contracts.read_text(encoding="utf-8", errors="replace"))
    return list(dict.fromkeys(m.strip() for m in found if m.strip()))


def _module_map(root: Path) -> dict[str, tuple[Path, bool]]:
    """Map dotted Python module name -> (file path, is_package) across the repository's source directories."""
    modules: dict[str, tuple[Path, bool]] = {}
    for base in source_dirs(root):
        if not base.is_dir():
            continue
        for py in sorted(base.rglob("*.py")):
            if "__pycache__" in py.parts:
                continue
            rel = py.relative_to(base)
            parts = list(rel.with_suffix("").parts)
            is_pkg = parts[-1] == "__init__"
            if is_pkg:
                parts = parts[:-1]
            if not parts:
                continue
            modules.setdefault(".".join(parts), (py, is_pkg))
    return modules


def _parse_module(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
    except (OSError, SyntaxError):
        return None


def _static_all(tree: ast.Module) -> list[str] | None:
    """Return the string literals in a top-level `__all__ = [...]` or `(...)`, or None when absent/non-static."""
    result: list[str] | None = None
    for node in tree.body:
        val = None
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
                val = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "__all__":
                val = node.value
        if val is None:
            continue
        if isinstance(val, (ast.List, ast.Tuple)) and all(
            isinstance(elt, ast.Constant) and isinstance(elt.value, str) for elt in val.elts
        ):
            result = [elt.value for elt in val.elts if isinstance(elt, ast.Constant) and isinstance(elt.value, str)]
        else:
            return None
    return result


def _resolve_import_module(current_mod: str, is_pkg: bool, module: str | None, level: int) -> str | None:
    """Resolve an `ast.ImportFrom` target module name, including relative imports."""
    if level == 0:
        return module
    pkg_parts = current_mod.split(".") if is_pkg else current_mod.split(".")[:-1]
    up = level - 1
    if up > len(pkg_parts):
        return None
    prefix = pkg_parts[:len(pkg_parts) - up] if up else pkg_parts
    return ".".join([*prefix, *([module] if module else [])]) or None


def _bind_import(
    node: ast.Import | ast.ImportFrom,
    mod: str,
    is_pkg: bool,
    names: set[str],
    reexports: dict[str, tuple[str, str]],
) -> None:
    if isinstance(node, ast.Import):
        for alias in node.names:
            names.add(alias.asname or alias.name.split(".")[0])
        return
    resolved = _resolve_import_module(mod, is_pkg, node.module, node.level)
    for alias in node.names:
        if alias.name == "*":
            continue
        local = alias.asname or alias.name
        names.add(local)
        if resolved:
            reexports[local] = (resolved, alias.name)


def _defined_symbols(tree: ast.Module, mod: str, is_pkg: bool) -> tuple[set[str], dict[str, ast.FunctionDef | ast.AsyncFunctionDef], dict[str, tuple[str, str]]]:
    """Return (top-level bound names, direct functions, local re-exports map name -> (target_mod, orig_name))."""
    names: set[str] = set()
    funcs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    reexports: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
            funcs[node.name] = node
        elif isinstance(node, ast.ClassDef):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            _bind_import(node, mod, is_pkg, names, reexports)
    return names, funcs, reexports


def _untyped_parts(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Return parameter names (and 'return') lacking type annotations on `fn`."""
    a = fn.args
    params = [*a.posonlyargs, *a.args, *a.kwonlyargs]
    if a.vararg:
        params.append(a.vararg)
    if a.kwarg:
        params.append(a.kwarg)
    missing = [p.arg for p in params if p.annotation is None]
    if fn.returns is None:
        missing.append("return")
    return missing


def _reexported_func(target_mod: str, orig_name: str, seam: str, modules: dict[str, tuple[Path, bool]]) -> tuple[ast.FunctionDef | ast.AsyncFunctionDef, Path] | None:
    """Locate a function re-exported by a package seam from an internal submodule of that same seam."""
    if not target_mod.startswith(seam + ".") or target_mod not in modules:
        return None
    sub_path, _ = modules[target_mod]
    sub_tree = _parse_module(sub_path)
    if sub_tree is None:
        return None
    for node in sub_tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == orig_name:
            return node, sub_path
    return None


def _check_exported_name(
    root: Path,
    seam: str,
    rel: str,
    name: str,
    names: set[str],
    funcs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef],
    reexports: dict[str, tuple[str, str]],
    modules: dict[str, tuple[Path, bool]],
) -> Finding | None:
    if name not in names:
        return Finding("missing-export", f"{seam}.{name}", rel, f"listed in __all__ but not defined or imported in {rel}")
    fn_target: tuple[ast.FunctionDef | ast.AsyncFunctionDef, str] | None = None
    if name in funcs:
        fn_target = (funcs[name], rel)
    elif name in reexports:
        found = _reexported_func(reexports[name][0], reexports[name][1], seam, modules)
        if found is not None:
            fn_target = (found[0], found[1].relative_to(root).as_posix())
    if fn_target is None:
        return None
    missing = _untyped_parts(fn_target[0])
    if not missing:
        return None
    return Finding("untyped-export", f"{seam}.{name}", fn_target[1],
                   f"exported function lacks type annotations for: {', '.join(missing)}")


def _check_one_seam(root: Path, seam: str, modules: dict[str, tuple[Path, bool]]) -> tuple[tuple[bool, set[str] | None] | None, list[Finding]]:
    """Verify one declared seam's existence, `__all__`, defined symbols, and function type annotations."""
    if seam not in modules:
        return None, [Finding("missing-seam", seam, SIDE_FILE, "no source file or package exists yet for this declared seam")]
    path, is_pkg = modules[seam]
    rel = path.relative_to(root).as_posix()
    tree = _parse_module(path)
    if tree is None:
        return (is_pkg, None), [Finding("syntax-error", seam, rel, "could not parse Python syntax")]
    exports = _static_all(tree)
    if exports is None:
        return (is_pkg, None), [Finding("missing-all", seam, rel, "declare a static `__all__ = [...]` listing this seam's public symbols")]
    names, funcs, reexports = _defined_symbols(tree, seam, is_pkg)
    findings = [
        f for name in exports
        if (f := _check_exported_name(root, seam, rel, name, names, funcs, reexports, modules)) is not None
    ]
    return (is_pkg, set(exports)), findings


def _file_imports(tree: ast.Module, mod: str, is_pkg: bool) -> list[tuple[int, str, list[str]]]:
    """Return (lineno, target_module, imported_names) for every import statement in `tree`."""
    found: list[tuple[int, str, list[str]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name, []))
        elif isinstance(node, ast.ImportFrom):
            target = _resolve_import_module(mod, is_pkg, node.module, node.level)
            if target:
                found.append((node.lineno, target, [alias.name for alias in node.names]))
    return found


def _check_import_against_seam(
    mod: str,
    where: str,
    target: str,
    names: list[str],
    seam: str,
    is_pkg: bool,
    seam_all: set[str] | None,
    modules: dict[str, tuple[Path, bool]],
) -> list[Finding]:
    if is_pkg and target.startswith(seam + "."):
        return [Finding("internal-import", target, where,
                        f"{mod} imports internal module {target}; import from public seam {seam} instead")]
    if target != seam or not names:
        return []
    out: list[Finding] = []
    for name in names:
        if name == "*":
            out.append(Finding("star-import", seam, where, f"{mod} uses wildcard import from seam {seam}"))
        elif seam_all is not None and name not in seam_all:
            kind = "internal-import" if (is_pkg and f"{seam}.{name}" in modules) else "private-seam-import"
            out.append(Finding(kind, f"{seam}.{name}", where,
                               f"{mod} imports {name!r} from seam {seam}, which is not in {seam}.__all__"))
    return out


def _check_caller_imports(
    rel: str,
    mod: str,
    imports: list[tuple[int, str, list[str]]],
    seams_info: dict[str, tuple[bool, set[str] | None]],
    modules: dict[str, tuple[Path, bool]],
) -> list[Finding]:
    """Check one production module's imports against all external seams."""
    findings: list[Finding] = []
    for seam, (is_pkg, seam_all) in seams_info.items():
        if mod == seam or mod.startswith(seam + "."):
            continue
        for lineno, target, names in imports:
            findings.extend(_check_import_against_seam(mod, f"{rel}:{lineno}", target, names, seam, is_pkg, seam_all, modules))
    return findings


def check(root: Path) -> Result:
    """Check every declared seam in `root` and every production import across seam boundaries."""
    seams = declared_seams(root)
    if not seams:
        return Result((), ())
    modules = _module_map(root)
    findings: list[Finding] = []
    seams_info: dict[str, tuple[bool, set[str] | None]] = {}
    for seam in seams:
        info, seam_findings = _check_one_seam(root, seam, modules)
        findings.extend(seam_findings)
        if info is not None:
            seams_info[seam] = info
    for mod, (path, is_pkg) in sorted(modules.items()):
        tree = _parse_module(path)
        if tree is None:
            continue
        rel = path.relative_to(root).as_posix()
        findings.extend(_check_caller_imports(rel, mod, _file_imports(tree, mod, is_pkg), seams_info, modules))
    return Result(tuple(seams), tuple(findings))
