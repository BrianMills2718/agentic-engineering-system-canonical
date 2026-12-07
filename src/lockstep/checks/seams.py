"""Static AST check and stub scaffolder for Python-native component seams (`lockstep check seams`).

Implements: lockstep-checks/seams-component-public-interfaces-are-declared-in-python-and-enforced-at-check-time

Requirement text (generated):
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

A repository opts in by setting `checks.seams: block` (or `warn`) and `seams:` in `lockstep.yaml`:

    checks:
      seams: block
    seams:
      - mypkg.billing
      - mypkg.auth
    # or `seams: arch` to read mapped component modules from `.importlinter`.

Every declared seam is checked statically via `ast` without importing or executing repository code:
  1. The seam module or package exists under the repository's source directories.
  2. It declares a static `__all__` (`=`, `+=`, or `.extend` of string literals) naming its public interface.
  3. Every name in `__all__` is defined or imported in the seam file.
  4. Every exported function (directly or via multi-hop internal re-exports), every exported class's
     `__init__` parameters and public methods, and every field on exported data-shape classes (`dataclass`,
     `BaseModel`, `TypedDict`, `NamedTuple`, `Protocol`) carries type annotations.
  5. No production source module outside a seam package imports internal submodules, imports non-`__all__`
     names, uses wildcard imports, or accesses non-`__all__` attributes on an imported seam alias.
  6. Unparseable production Python files fail closed as `syntax-error` findings.
Internal modules inside the same seam package remain unconstrained so agents can refactor freely inside a component.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path
import re
import sys

import yaml

from lockstep.checks.arch import CONTRACTS
from lockstep.checks.config import SIDE_FILE
from lockstep.checks.markers import source_dirs

_CONTRACT_RE = re.compile(r"^\[importlinter:contract:([^\]]+)\]\s*$", re.M)
_DATA_SHAPE_BASES = {"BaseModel", "TypedDict", "NamedTuple", "Protocol"}
_MODULE_DUNDERS = {"__name__", "__all__", "__file__", "__doc__", "__package__", "__spec__", "__path__"}
_IGNORED_DATA_FIELDS = {"model_config", "Config"}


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
            parts = list(py.relative_to(base).with_suffix("").parts)
            is_pkg = parts[-1] == "__init__"
            if is_pkg:
                parts = parts[:-1]
            if parts:
                modules.setdefault(".".join(parts), (py, is_pkg))
    return modules


def _parse_module(path: Path) -> tuple[ast.Module | None, str | None]:
    try:
        return ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path)), None
    except SyntaxError as exc:
        return None, f"syntax error at line {exc.lineno}: {exc.msg}"
    except OSError as exc:
        return None, str(exc)


def _string_list(expr: ast.expr | None) -> list[str] | None:
    if not isinstance(expr, (ast.List, ast.Tuple)):
        return None
    if not all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in expr.elts):
        return None
    return [e.value for e in expr.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]


def _all_mutation(node: ast.stmt) -> tuple[str, list[str] | None] | None:
    """Return ('set'|'add', names_or_None) if `node` mutates `__all__`, else None."""
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
        return "set", _string_list(node.value)
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
        return ("set", _string_list(node.value)) if node.value is not None else None
    if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
        return "add", _string_list(node.value) if isinstance(node.op, ast.Add) else None
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        fn = node.value.func
        if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id == "__all__" and fn.attr == "extend":
            arg = node.value.args[0] if len(node.value.args) == 1 and not node.value.keywords else None
            return "add", _string_list(arg)
    return None


def static_all(tree: ast.Module) -> list[str] | None:
    """Return string literals declared in top-level `__all__` (`=`, `+=`, `.extend`), or None if absent/non-static."""
    result: list[str] | None = None
    for node in tree.body:
        mut = _all_mutation(node)
        if mut is None:
            continue
        kind, items = mut
        if items is None:
            return None
        result = list(items) if kind == "set" else [*(result or []), *items]
    return list(dict.fromkeys(result)) if result is not None else None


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


_DefNode = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


def _defined_symbols(tree: ast.Module, mod: str, is_pkg: bool) -> tuple[set[str], dict[str, _DefNode], dict[str, tuple[str, str]]]:
    """Return (top-level bound names, direct def/class nodes, local re-exports map name -> (target_mod, orig_name))."""
    names: set[str] = set()
    defs: dict[str, _DefNode] = {}
    reexports: dict[str, tuple[str, str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            defs[node.name] = node
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            _bind_import(node, mod, is_pkg, names, reexports)
    return names, defs, reexports


def _untyped_parts(fn: ast.FunctionDef | ast.AsyncFunctionDef, *, skip_first: bool = False, check_return: bool = True) -> list[str]:
    """Return parameter names (and 'return') lacking type annotations on `fn`."""
    a = fn.args
    params = [*a.posonlyargs, *a.args]
    if skip_first and params:
        params = params[1:]
    params = [*params, *a.kwonlyargs]
    if a.vararg:
        params.append(a.vararg)
    if a.kwarg:
        params.append(a.kwarg)
    missing = [p.arg for p in params if p.annotation is None]
    if check_return and fn.returns is None:
        missing.append("return")
    return missing


def _decorator_name(dec: ast.expr) -> str:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Name):
        return target.id
    if isinstance(target, ast.Attribute):
        return target.attr
    return ""


def _base_name(base: ast.expr) -> str:
    if isinstance(base, ast.Name):
        return base.id
    if isinstance(base, ast.Attribute):
        return base.attr
    if isinstance(base, ast.Subscript):
        return _base_name(base.value)
    return ""


def _is_data_shape_class(
    cls: ast.ClassDef,
    defs: dict[str, _DefNode],
    reexports: dict[str, tuple[str, str]],
    root: Path,
    seam: str,
    is_pkg: bool,
    modules: dict[str, tuple[Path, bool]],
    seen: set[str] | None = None,
) -> bool:
    if any(_decorator_name(d) == "dataclass" for d in cls.decorator_list):
        return True
    if any(_base_name(b) in _DATA_SHAPE_BASES for b in cls.bases):
        return True
    visited = set(seen or ())
    visited.add(cls.name)
    for base in cls.bases:
        bname = _base_name(base)
        if not bname or bname in visited:
            continue
        target = defs.get(bname)
        b_defs, b_reexports = defs, reexports
        if target is None and bname in reexports:
            target, _, _err, b_defs, b_reexports = _resolve_reexport(
                root, reexports[bname][0], reexports[bname][1], seam, is_pkg, modules
            )
        if isinstance(target, ast.ClassDef) and _is_data_shape_class(
            target, b_defs, b_reexports, root, seam, is_pkg, modules, visited
        ):
            return True
    return False


def _check_exported_class(
    seam: str,
    export_name: str,
    cls: ast.ClassDef,
    where_rel: str,
    is_shape: bool,
) -> list[Finding]:
    """Verify public methods, `__init__` parameters, and data-shape fields on an exported class."""
    findings: list[Finding] = []
    for item in cls.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if item.name != "__init__" and item.name.startswith("_"):
                continue
            is_static = any(_decorator_name(d) == "staticmethod" for d in item.decorator_list)
            missing = _untyped_parts(item, skip_first=not is_static, check_return=item.name != "__init__")
            if missing:
                findings.append(Finding("untyped-method", f"{seam}.{export_name}.{item.name}", where_rel,
                                        f"exported class method lacks type annotations for: {', '.join(missing)}"))
        elif is_shape and isinstance(item, ast.Assign):
            for t in item.targets:
                if isinstance(t, ast.Name) and not t.id.startswith("_") and t.id not in _IGNORED_DATA_FIELDS:
                    findings.append(Finding("untyped-field", f"{seam}.{export_name}.{t.id}", where_rel,
                                            f"data-shape class field {t.id!r} lacks a type annotation"))
    return findings


def _resolve_reexport(
    root: Path,
    target_mod: str,
    orig_name: str,
    seam: str,
    is_pkg: bool,
    modules: dict[str, tuple[Path, bool]],
) -> tuple[_DefNode | None, str | None, Finding | None, dict[str, _DefNode], dict[str, tuple[str, str]]]:
    """Follow single- or multi-hop re-exports within `seam` (or sibling modules for a module seam); fail closed."""
    scope = seam + "." if is_pkg else (seam.rsplit(".", 1)[0] + "." if "." in seam else None)
    seen: set[tuple[str, str]] = set()
    cur_mod, cur_name = target_mod, orig_name
    while scope is not None and cur_mod.startswith(scope) and cur_mod in modules and (cur_mod, cur_name) not in seen:
        seen.add((cur_mod, cur_name))
        sub_path, sub_is_pkg = modules[cur_mod]
        sub_rel = sub_path.relative_to(root).as_posix()
        sub_tree, err = _parse_module(sub_path)
        if sub_tree is None:
            return None, None, Finding("syntax-error", cur_mod, sub_rel, err or "could not parse Python syntax"), {}, {}
        _, sub_defs, sub_reexports = _defined_symbols(sub_tree, cur_mod, sub_is_pkg)
        if cur_name in sub_defs:
            return sub_defs[cur_name], sub_rel, None, sub_defs, sub_reexports
        if cur_name not in sub_reexports:
            return None, None, None, {}, {}
        cur_mod, cur_name = sub_reexports[cur_name]
    return None, None, None, {}, {}


def _check_exported_name(
    root: Path,
    seam: str,
    is_pkg: bool,
    rel: str,
    name: str,
    names: set[str],
    defs: dict[str, _DefNode],
    reexports: dict[str, tuple[str, str]],
    modules: dict[str, tuple[Path, bool]],
) -> list[Finding]:
    if name not in names:
        return [Finding("missing-export", f"{seam}.{name}", rel, f"listed in __all__ but not defined or imported in {rel}")]
    node: _DefNode | None = defs.get(name)
    where_rel, node_defs, node_reexports = rel, defs, reexports
    if node is None and name in reexports:
        node, found_rel, syn_err, found_defs, found_reexports = _resolve_reexport(
            root, reexports[name][0], reexports[name][1], seam, is_pkg, modules
        )
        if syn_err is not None:
            return [syn_err]
        if found_rel is not None:
            where_rel, node_defs, node_reexports = found_rel, found_defs, found_reexports
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        missing = _untyped_parts(node)
        if missing:
            return [Finding("untyped-export", f"{seam}.{name}", where_rel,
                            f"exported function lacks type annotations for: {', '.join(missing)}")]
    elif isinstance(node, ast.ClassDef):
        is_shape = _is_data_shape_class(node, node_defs, node_reexports, root, seam, is_pkg, modules)
        return _check_exported_class(seam, name, node, where_rel, is_shape)
    return []


def _check_one_seam(root: Path, seam: str, modules: dict[str, tuple[Path, bool]]) -> tuple[tuple[bool, set[str] | None] | None, list[Finding]]:
    """Verify one declared seam's existence, `__all__`, defined symbols, function/class/data-shape types."""
    if seam not in modules:
        return None, [Finding("missing-seam", seam, SIDE_FILE, "no source file or package exists yet for this declared seam")]
    path, is_pkg = modules[seam]
    rel = path.relative_to(root).as_posix()
    tree, err = _parse_module(path)
    if tree is None:
        return (is_pkg, None), [Finding("syntax-error", seam, rel, err or "could not parse Python syntax")]
    exports = static_all(tree)
    if exports is None:
        return (is_pkg, None), [Finding("missing-all", seam, rel, "declare a static `__all__ = [...]` listing this seam's public symbols")]
    names, defs, reexports = _defined_symbols(tree, seam, is_pkg)
    findings = [f for name in exports for f in _check_exported_name(root, seam, is_pkg, rel, name, names, defs, reexports, modules)]
    return (is_pkg, set(exports)), findings


def _file_imports(tree: ast.Module, mod: str, is_pkg: bool) -> tuple[list[tuple[int, str, list[str]]], dict[str, str]]:
    """Return ((lineno, target_module, imported_names) list, alias_to_module map) for every import in `tree`."""
    found: list[tuple[int, str, list[str]]] = []
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name, []))
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom):
            target = _resolve_import_module(mod, is_pkg, node.module, node.level)
            if not target:
                continue
            found.append((node.lineno, target, [alias.name for alias in node.names]))
            for alias in node.names:
                if alias.name != "*":
                    aliases[alias.asname or alias.name] = f"{target}.{alias.name}"
    return found, aliases


def _dotted_expr(expr: ast.expr) -> str | None:
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        parent = _dotted_expr(expr.value)
        return f"{parent}.{expr.attr}" if parent else None
    return None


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


def _resolve_seam_owner(
    owner: str,
    aliases: dict[str, str],
    seams_info: dict[str, tuple[bool, set[str] | None]],
    mod: str,
) -> str | None:
    """Resolve a dotted attribute owner (direct alias or parent package alias + submodule) to an external seam."""
    for alias, target in aliases.items():
        if owner == alias:
            resolved = target
        elif owner.startswith(alias + "."):
            resolved = target + owner[len(alias):]
        else:
            continue
        if resolved in seams_info and mod != resolved and not mod.startswith(resolved + "."):
            return resolved
    return None


def _check_caller_seam_attrs(
    tree: ast.Module,
    rel: str,
    mod: str,
    aliases: dict[str, str],
    seams_info: dict[str, tuple[bool, set[str] | None]],
) -> list[Finding]:
    """Flag `alias.<attr>` when `alias` (or a parent-package alias chain) refers to an external seam and `<attr>` is not in `__all__`."""
    if not aliases:
        return []
    findings: list[Finding] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute):
            continue
        owner = _dotted_expr(node.value)
        if not owner:
            continue
        seam = _resolve_seam_owner(owner, aliases, seams_info, mod)
        if seam is None:
            continue
        seam_all = seams_info[seam][1]
        if seam_all is not None and node.attr not in seam_all and node.attr not in _MODULE_DUNDERS:
            findings.append(Finding("private-seam-attr", f"{seam}.{node.attr}", f"{rel}:{node.lineno}",
                                    f"{mod} accesses non-__all__ attribute {node.attr!r} on seam {seam}"))
    return findings


def _check_caller_imports(
    tree: ast.Module,
    rel: str,
    mod: str,
    is_pkg: bool,
    seams_info: dict[str, tuple[bool, set[str] | None]],
    modules: dict[str, tuple[Path, bool]],
) -> list[Finding]:
    """Check one production module's imports and seam-alias attribute access against all external seams."""
    imports, aliases = _file_imports(tree, mod, is_pkg)
    findings: list[Finding] = []
    for seam, (seam_is_pkg, seam_all) in seams_info.items():
        if mod == seam or mod.startswith(seam + "."):
            continue
        for lineno, target, names in imports:
            findings.extend(_check_import_against_seam(mod, f"{rel}:{lineno}", target, names, seam, seam_is_pkg, seam_all, modules))
    findings.extend(_check_caller_seam_attrs(tree, rel, mod, aliases, seams_info))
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
    reported_syntax = {f.where for f in findings if f.kind == "syntax-error"}
    for mod, (path, is_pkg) in sorted(modules.items()):
        rel = path.relative_to(root).as_posix()
        tree, err = _parse_module(path)
        if tree is None:
            if rel not in reported_syntax:
                findings.append(Finding("syntax-error", mod, rel, err or "could not parse Python syntax"))
            continue
        findings.extend(_check_caller_imports(tree, rel, mod, is_pkg, seams_info, modules))
    return Result(tuple(seams), tuple(findings))


def scaffold_seams(root: Path) -> list[str]:
    """Create typed stub `__init__.py` packages for missing seams declared in `lockstep.yaml`; never overwrite."""
    seams = declared_seams(root)
    if not seams:
        return []
    existing = _module_map(root)
    dirs = [d for d in source_dirs(root) if d.is_dir()]
    base = dirs[0] if dirs else (root / "src")
    created: list[str] = []
    for seam in seams:
        if seam in existing:
            continue
        target = base.joinpath(*seam.split(".")) / "__init__.py"
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f'"""Public seam for `{seam}`.\n\nDeclare exported typed functions and data shapes here and list them in `__all__`.\n"""\n\n'
            "from __future__ import annotations\n\n"
            "__all__: list[str] = []\n",
            encoding="utf-8",
        )
        created.append(target.relative_to(root).as_posix())
    return created


def scaffold_cli(argv: list[str] | None = None) -> int:
    """`lockstep seams scaffold [--repo PATH]`: create typed stub packages for missing declared seams."""
    ap = argparse.ArgumentParser(prog="lockstep seams scaffold", description="create stub packages for missing declared seams")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    args = ap.parse_args(argv or [])
    try:
        created = scaffold_seams(args.repo.resolve())
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"seams scaffold: {exc}", file=sys.stderr)
        return 2
    for rel in created:
        print(f"created       {rel}")
    print(f"RESULT seams-scaffold created={len(created)} exit=0")
    return 0
