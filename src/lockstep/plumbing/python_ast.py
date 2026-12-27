"""Python AST analysis for Lockstep export declarations and symbol gating.

Reads source text with `ast` only. Consumer code is never imported or executed,
so a module that raises at import time analyzes cleanly.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import re
import tempfile
from typing import Literal

from lockstep.plumbing.openspec_io import source_dirs as _ast_source_dirs

SymbolKind = Literal["function", "class", "variable"]


@dataclass(frozen=True)
class Symbol:
    name: str
    kind: SymbolKind
    signature: str | None = None  # functions only: "(args) -> return"


@dataclass(frozen=True)
class PythonFacts:
    module: str
    symbols: list[Symbol]
    imports: list[str]  # governed paths, sorted
    parse_error: str | None = None


def module_name(path: str) -> str:
    """Dotted module name for a repository path ending in `.py`."""
    if not path.endswith(".py"):
        raise ValueError(f"not a Python path: {path!r}")
    rel = path.removeprefix("src/")[: -len(".py")]
    parts = rel.split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def render_signature(args: ast.arguments, returns: ast.expr | None) -> str:
    sig = f"({ast.unparse(args)})"
    return f"{sig} -> {ast.unparse(returns)}" if returns is not None else sig


def parse_export(entry: str) -> tuple[str, str | None]:
    """Split a symbol commitment into (name, normalized signature or None).

    `name` commits only that the symbol exists. `name(args) -> ret` also commits
    the signature; it is parsed as a function header and re-rendered, so spacing
    and quoting differences do not count as drift. Raises ValueError if the
    entry is neither form.
    """
    if "(" not in entry:
        if not entry.isidentifier():
            raise ValueError(f"export {entry!r} is not a Python identifier")
        return entry, None
    name = entry.split("(", 1)[0].strip()
    if not name.isidentifier():
        raise ValueError(f"export {entry!r} does not start with a Python identifier")
    try:
        node = ast.parse(f"def {entry.strip()}:\n    pass\n").body[0]
    except SyntaxError as exc:
        raise ValueError(f"export {entry!r} is not a function header: {exc.msg}") from exc
    assert isinstance(node, ast.FunctionDef)
    return name, render_signature(node.args, node.returns)


def _public_symbols(tree: ast.Module) -> list[Symbol]:
    found: dict[str, Symbol] = {}  # later bindings win, as at runtime

    def add(name: str, kind: SymbolKind, signature: str | None = None) -> None:
        if not name.startswith("_"):
            found[name] = Symbol(name=name, kind=kind, signature=signature)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add(node.name, "function", render_signature(node.args, node.returns))
        elif isinstance(node, ast.ClassDef):
            add(node.name, "class")
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for n in ([t] if isinstance(t, ast.Name) else getattr(t, "elts", [])):
                    if isinstance(n, ast.Name):
                        add(n.id, "variable")
    return list(found.values())


def _resolve(dotted: str, modules: dict[str, str]) -> list[str]:
    """Governed paths executed by importing `dotted`: the module and its packages."""
    parts = dotted.split(".")
    return [modules[p] for p in (".".join(parts[: i + 1]) for i in range(len(parts))) if p in modules]


def _import_from_edges(node: ast.ImportFrom, package: str, modules: dict[str, str],
                       absolute: Callable[[str], list[str]]) -> list[str]:
    if node.level:
        base_parts = package.split(".") if package else []
        if node.level - 1 > len(base_parts):
            return []
        base = ".".join(base_parts[: len(base_parts) - (node.level - 1)])
        target = f"{base}.{node.module}" if base and node.module else (node.module or base)
        resolve: Callable[[str], list[str]] = lambda d: _resolve(d, modules)
    else:
        target = node.module or ""
        resolve = absolute
    if not target:
        return []
    found = list(resolve(target))
    for alias in node.names:
        sub = f"{target}.{alias.name}"
        if sub in modules:
            found.extend(resolve(sub))
    return found


def _imports(tree: ast.Module, path: str, module: str, modules: dict[str, str]) -> list[str]:
    package = module if path.endswith("/__init__.py") else module.rpartition(".")[0]
    local_dir = module_name(path).rpartition(".")[0]
    if local_dir in modules:
        local_dir = ""

    def absolute(dotted: str) -> list[str]:
        hit = _resolve(dotted, modules)
        return hit if (dotted in modules or not local_dir) else (hit or _resolve(f"{local_dir}.{dotted}", modules))

    edges: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                edges.update(absolute(alias.name))
        elif isinstance(node, ast.ImportFrom):
            edges.update(_import_from_edges(node, package, modules, absolute))
    edges.discard(path)
    return sorted(edges)


def analyze(path: str, source: str, modules: dict[str, str]) -> PythonFacts:
    """Characterize one file. `modules` maps every governed module name to its path."""
    module = module_name(path)
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        return PythonFacts(
            module=module, symbols=[], imports=[],
            parse_error=f"SyntaxError line {exc.lineno}: {exc.msg}",
        )
    return PythonFacts(
        module=module,
        symbols=_public_symbols(tree),
        imports=_imports(tree, path, module, modules),
    )

# --- Pure Python AST module, __all__, import, and annotation helpers (shared with check_seams) ---

def _module_map(root: Path) -> dict[str, tuple[Path, bool]]:
    """Map dotted Python module name -> (file path, is_package) across the repository's source directories."""
    modules: dict[str, tuple[Path, bool]] = {}
    for base in _ast_source_dirs(root):
        if not base.is_dir(): continue
        for py in sorted(base.rglob("*.py")):
            if "__pycache__" in py.parts: continue
            parts = list(py.relative_to(base).with_suffix("").parts)
            is_pkg = parts[-1] == "__init__"
            if is_pkg: parts = parts[:-1]
            if parts: modules.setdefault(".".join(parts), (py, is_pkg))
    return modules


def _parse_module(path: Path) -> tuple[ast.Module | None, str | None]:
    try: return ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path)), None
    except SyntaxError as exc: return None, f"syntax error at line {exc.lineno}: {exc.msg}"
    except OSError as exc: return None, str(exc)


def _string_list(expr: ast.expr | None) -> list[str] | None:
    if not isinstance(expr, (ast.List, ast.Tuple)) or not all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in expr.elts):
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
    t = dec.func if isinstance(dec, ast.Call) else dec
    return t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else ""


def _base_name(base: ast.expr) -> str:
    if isinstance(base, ast.Subscript): return _base_name(base.value)
    return base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else ""


_ABS_WIN_RE = re.compile(r"^[A-Za-z]:[/\\]")


def _ast_path_str(node: ast.AST | None, env: dict[str, str]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str): return node.value
    if isinstance(node, ast.Name): return env.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        l, r = _ast_path_str(node.left, env), _ast_path_str(node.right, env)
        if l is not None and r is not None: return f"{l.rstrip('/')}/{r.lstrip('/')}"
        return f"{l.rstrip('/')}/__dynamic__" if l is not None and (l.startswith("/") or _ABS_WIN_RE.match(l)) else None
    if isinstance(node, ast.Call) and node.args:
        fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        if fn in ("Path", "PurePath", "PurePosixPath", "PureWindowsPath", "join"):
            parts = [_ast_path_str(a, env) for a in node.args]
            return "/".join(p.rstrip("/") for p in parts if p is not None) if all(p is not None for p in parts) else None
        if isinstance(node.func, ast.Attribute) and fn in ("with_name", "with_suffix"):
            base, arg = _ast_path_str(node.func.value, env), _ast_path_str(node.args[0], env)
            if base is None or arg is None: return None
            norm = base.replace("\\", "/")
            if fn == "with_name":
                parent, sep, _ = norm.rpartition("/")
                return f"{parent}/{arg}" if sep else arg
            head, dot, tail = norm.rpartition(".")
            return f"{head}{arg}" if dot and "/" not in tail else f"{norm}{arg}"
    return None


def _wmode(node: ast.Call, pos: int) -> bool | None:
    m = node.args[pos] if len(node.args) > pos else next((k.value for k in node.keywords if k.arg == "mode"), None)
    return False if m is None else (any(c in m.value for c in "wax+") if isinstance(m, ast.Constant) and isinstance(m.value, str) else None)


_ATTR_WRITE_SELF = frozenset({"write_text", "write_bytes", "touch", "unlink"})
_ATTR_WRITE_ARG0 = frozenset({"remove", "truncate", "rmtree"})
_ATTR_WRITE_ARG1 = frozenset({"copy", "copy2", "copyfile", "copytree", "move"})


def _attr_write_exprs(node: ast.Call, fn: ast.Attribute) -> list[ast.AST | None] | None:
    a = fn.attr
    if a in _ATTR_WRITE_SELF: return [fn.value]
    if a == "open":
        w = _wmode(node, 0)
        return None if w is None else ([fn.value] if w else [])
    if a in ("rename", "replace"): return [node.args[0], node.args[1]] if len(node.args) > 1 else [fn.value, node.args[0] if node.args else None]
    if a in _ATTR_WRITE_ARG0: return [node.args[0] if node.args else None]
    if a in _ATTR_WRITE_ARG1: return [node.args[1] if len(node.args) > 1 else None]
    return []


def _call_write_exprs(node: ast.Call) -> list[ast.AST | None] | None:
    if isinstance(node.func, ast.Attribute): return _attr_write_exprs(node, node.func)
    if not isinstance(node.func, ast.Name): return []
    if node.func.id in ("exec", "eval"): return None
    if node.func.id != "open": return []
    w = _wmode(node, 1)
    return None if w is None else ([node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "file"), None)] if w else [])


def _tempdir_env(tree: ast.AST) -> dict[str, str]:
    env: dict[str, str] = {}
    for n in ast.walk(tree):
        for it in (n.items if isinstance(n, ast.With) else ()):
            if isinstance(it.context_expr, ast.Call) and isinstance(it.optional_vars, ast.Name):
                fn = it.context_expr.func
                if (fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")) == "TemporaryDirectory":
                    env[it.optional_vars.id] = f"{tempfile.gettempdir().replace(chr(92), '/')}/__lockstep_tempdir__"
    return env


def python_write_targets(code: str) -> list[str] | None:
    """Statically resolve file-write target paths in inline Python; return None (fail closed) on syntax error or dynamic target."""
    try: tree = ast.parse(code)
    except SyntaxError: return None
    env = _tempdir_env(tree)
    for _ in range(2):
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and (v := _ast_path_str(n.value, env)) is not None:
                env[n.targets[0].id] = v
    hits: list[str] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            if (exprs := _call_write_exprs(n)) is None: return None
            for ex in exprs:
                if (p := _ast_path_str(ex, env)) is None: return None
                hits.append(p)
    return hits
