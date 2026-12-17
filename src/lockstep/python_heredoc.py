"""The files a plain `cd ... && python3 - <<'NAME'` command writes, read from the script with `ast`.

The shell rule counts every path a writing script names, so a script that edits `lockstep.yaml` and whose text
mentions `src/x.py` was refused as a write of `src/x.py` (issue #1120). This module narrows that for one exact
command shape and returns None for anything else, so the caller keeps the every-path rule:

- the command is zero or more `cd <absolute or ~ path>` steps, each followed by `&&` or `;`, then
  `python3 - <<'NAME'` (plain words allowed after `-`), the script, and a last line exactly `NAME`; every `cd`
  target is an existing folder, and the command line uses only printable ASCII, spaces and tabs;
- the folder Python starts in holds no file or package named like a standard-library module (`python3 -` puts
  it first on the import path), and `PATH` has no relative entry (a `./python3` could run instead);
- the script parses, imports only modules on `_IMPORTS`, calls nothing that runs code or other programs, and
  every file it writes, renames, removes or opens for writing is worked out from string literals, names bound
  only to such values, `for` loops over literal lists, `Path(...)`, `/`, `+` and `os.path.join`.

Nothing is executed or imported from the script.

Implements: lockstep-guard/shell-commands-are-judged-by-the-paths-they-write

Requirement text (generated):
    lockstep-guard/shell-commands-are-judged-by-the-paths-they-write: The edit hook SHALL find the
        files a shell command writes the way code2check's guard does: redirect and tee targets read
        as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination
        of a copy (`cp`, `install`, `rsync`), and the paths named by code in the command (a `python
        -c`, a heredoc script) only when that code calls something that writes; a `cd` in the
        command SHALL be followed, with a `$VAR` the command itself set expanded, and a `cd` to a
        folder that still holds a `$` SHALL leave the folder unchanged. As the one exception, a
        command made only of `cd <absolute or ~ path>` steps, then `python3 - <<'NAME'`, its script,
        the end line `NAME`, and after it only lines that read, SHALL count only the files the
        script's writing calls target, when the hook can vouch for all of it: every `cd` folder
        exists; the folder Python starts in holds no file or package named like a standard-library
        module; `PATH` has no relative entry and `BASH_ENV` is unset; the script has no coding
        declaration, parses, imports only modules on the hook's list, runs no other code or program,
        passes no writer around as a value, and every write target is worked out from string
        literals, names bound only to such values, loops over literal lists, `Path(...)`, `/`, `+`
        and `os.path.join`. Anything else SHALL keep the every-path rule. In block mode it SHALL
        refuse a command that writes a file under a governed folder that the plan does not declare,
        and it SHALL NOT refuse a command that only reads a planned file.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
import os
from pathlib import Path
import posixpath
import re
import sys

_CD = r"[ \t]*cd[ \t]+(~?/[A-Za-z0-9_./~+@%,:=-]*|~)[ \t]*(?:&&|;)"
_PY = r"[ \t]*python3?[ \t]+-(?:[ \t]+[A-Za-z0-9_./:=@%+,-]+)*[ \t]+<<'(?P<delimiter>[A-Za-z_][A-Za-z0-9_]*)'[ \t]*"
_HEAD = re.compile(rf"(?P<steps>(?:{_CD})*){_PY}")
_CD_TARGET = re.compile(_CD)
_CODING = re.compile(r"^[ \t\f]*#.*?coding[:=]")
_LIMIT = 50  # most paths one name or expression may stand for
_MAX_SCRIPT = 200_000

_IMPORTS = frozenset({"pathlib", "re", "json", "textwrap", "sys", "os", "collections", "itertools", "difflib",
                      "string", "glob", "fnmatch", "shutil", "datetime", "typing"})
# Modules whose names a `from X import Y` may bring in: none of them can write a file.
_FROM_IMPORTS = frozenset({"pathlib", "re", "textwrap", "collections", "itertools", "difflib", "string", "fnmatch",
                           "datetime", "typing"})
_BANNED_NAMES = frozenset({"exec", "eval", "compile", "__import__", "getattr", "setattr", "delattr", "globals",
                           "locals", "vars", "breakpoint", "__builtins__", "memoryview", "input"})
_OS_READS = frozenset({"path", "environ", "getcwd", "listdir", "scandir", "walk", "getenv", "sep", "linesep",
                       "stat", "lstat", "fspath", "curdir", "pardir"})
_OS_WRITES = frozenset({"remove", "unlink", "replace", "rename", "renames", "truncate", "mkdir", "makedirs",
                        "rmdir", "removedirs", "symlink", "link", "chmod", "chown", "utime"})
_SYS_ATTRS = frozenset({"argv", "stdout", "stderr", "exit", "version", "platform", "version_info"})
_SHUTIL_READS = frozenset({"which", "disk_usage", "get_terminal_size"})
# Path methods that write their receiver; the starred ones also write their first argument.
_PATH_WRITES = frozenset({"write_text", "write_bytes", "touch", "unlink", "mkdir", "rmdir", "chmod", "lchmod"})
_PATH_MOVES = frozenset({"rename", "symlink_to", "hardlink_to", "link_to"})
_HANDLE_CALLS = frozenset({"write", "writelines", "flush", "close", "truncate", "seek", "tell", "fileno"})
_PATH_CALLS = frozenset({"Path", "PurePath", "PosixPath", "PurePosixPath"})
_SPECIAL_NAMES = frozenset({"open", "print"}) | _PATH_CALLS
_WRITER_METHODS = _PATH_WRITES | _PATH_MOVES | _HANDLE_CALLS | {"open", "replace"}


class _Unsure(Exception):
    """The hook cannot vouch for the script; the caller keeps the every-path rule."""


def heredoc_write_paths(command: str, cwd: Path, readonly: Callable[[str], bool]) -> list[Path] | None:
    """The files `command` writes when it has the one shape this module vouches for, else None.

    `readonly` judges each line after the script's end line (`git diff --stat`, `grep ...`); every one of them
    must only read.
    """
    parsed = _parse_command(command, cwd, readonly)
    if parsed is None:
        return None
    here, script = parsed
    if _shadowed(here):
        return None
    try:
        written = _Script(script).written()
    except (_Unsure, SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    out: list[Path] = []
    for word in written:
        path = Path(os.path.expanduser(word))
        path = path if path.is_absolute() else here / path
        if path not in out:
            out.append(path)
    return out


def _parse_command(command: str, cwd: Path, readonly: Callable[[str], bool]) -> tuple[Path, str] | None:
    """`(folder Python starts in, script)` for the exact shape, else None."""
    head, _, rest = command.partition("\n")
    head_match = _HEAD.fullmatch(head)
    if head_match is None or len(rest) > _MAX_SCRIPT:
        return None
    lines = rest.split("\n")
    delimiter = head_match.group("delimiter")
    if delimiter not in lines:
        return None
    end = lines.index(delimiter)
    if not all(readonly(line) for line in lines[end + 1:] if line.strip()):
        return None
    here = cwd
    for step in _CD_TARGET.finditer(head_match.group("steps")):
        here = Path(os.path.expanduser(step.group(1)))
        if not here.is_dir():
            return None
    return here, "\n".join(lines[:end])


def _shadowed(here: Path) -> bool:
    """Whether a file in `here` could stand in for a module Python imports, or `PATH` could find a local python."""
    if os.environ.get("BASH_ENV") or any(
            not entry or not os.path.isabs(entry) for entry in os.environ.get("PATH", "").split(os.pathsep)):
        return True
    names = set(sys.stdlib_module_names) | {"sitecustomize", "usercustomize"}
    try:
        entries = list(here.iterdir())
    except OSError:
        return True
    for entry in entries:
        stem = entry.name.split(".", 1)[0]
        if stem not in names:
            continue
        if entry.is_dir() and (entry / "__init__.py").exists():
            return True
        if entry.is_file() and entry.suffix in (".py", ".pyc", ".so", ".pyd"):
            return True
    return False


class _Script:
    """One parsed script: its name bindings, and the files its calls write."""

    def __init__(self, source: str) -> None:
        # Python decodes standard input by a `# coding:` line (PEP 263); `ast.parse` of text ignores it.
        if source.startswith("﻿") or any(_CODING.match(line) for line in source.split("\n")[:2]):
            raise _Unsure("coding declaration")
        self.tree = ast.parse(source)
        self.bindings: dict[str, list[ast.expr | None]] = {}
        self.handles: set[str] = set()
        self.writes: list[str] = []
        self._resolving: set[str] = set()

    def written(self) -> list[str]:
        nodes = list(ast.walk(self.tree))
        for node in nodes:
            self._check_node(node)
            self._bind(node)
        _check_usage(nodes)
        if set(self.bindings) & (_SPECIAL_NAMES | _IMPORTS):
            raise _Unsure("a name the hook relies on is rebound")
        self.handles = {name for name, values in self.bindings.items()
                        if values and all(_is_open_call(value) for value in values)}
        for node in nodes:
            if isinstance(node, ast.Call):
                self._call(node)
        return list(dict.fromkeys(self.writes))

    def _check_node(self, node: ast.AST) -> None:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            _check_import(node)
        elif isinstance(node, ast.Name) and node.id in _BANNED_NAMES:
            raise _Unsure(node.id)
        elif isinstance(node, ast.Attribute):
            _check_attribute(node)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            raise _Unsure("global")

    def _bind(self, node: ast.AST) -> None:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                self._bind_target(target, node.value)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            self._bind_target(node.target, node.value if isinstance(node, ast.AnnAssign) else None)
        elif isinstance(node, ast.For):
            self._bind_loop(node.target, node.iter)
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            self._bind_target(node.optional_vars, node.context_expr)
        elif isinstance(node, (ast.comprehension, ast.NamedExpr)):
            self._bind_target(node.target, None)
        elif isinstance(node, ast.arg):
            self.bindings.setdefault(node.arg, []).append(None)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            self.bindings.setdefault(node.name, []).append(None)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            self.bindings.setdefault(node.name, []).append(None)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            self.bindings.setdefault(node.name, []).append(None)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            self.bindings.setdefault(node.rest, []).append(None)

    def _bind_target(self, target: ast.expr, value: ast.expr | None) -> None:
        if isinstance(target, ast.Name):
            self.bindings.setdefault(target.id, []).append(value)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for element in target.elts:
                self._bind_target(element.value if isinstance(element, ast.Starred) else element, None)

    def _bind_loop(self, target: ast.expr, iterable: ast.expr) -> None:
        if isinstance(target, ast.Name) and isinstance(iterable, (ast.List, ast.Tuple, ast.Set)):
            self.bindings.setdefault(target.id, []).extend(iterable.elts)
        else:
            self._bind_target(target, None)

    def _call(self, call: ast.Call) -> None:
        func = call.func
        if isinstance(func, ast.Name):
            self._name_call(func.id, call)
        elif isinstance(func, ast.Attribute):
            self._attribute_call(func, call)
        else:
            raise _Unsure("computed call")

    def _name_call(self, name: str, call: ast.Call) -> None:
        if name == "open":
            self._open(_arg(call, 0, "file"), _arg(call, 1, "mode"))
        elif name == "print":
            self._need_handle(_keyword(call, "file"))

    def _attribute_call(self, func: ast.Attribute, call: ast.Call) -> None:
        owner, method = _module_of(func.value), func.attr
        if owner == "os":
            if method in _OS_WRITES:
                self._count_all(call)
        elif owner == "shutil":
            if method not in _SHUTIL_READS:
                self._count_all(call)
        elif owner == "json" and method == "dump":
            self._need_handle(_arg(call, 1, "fp"))
        elif owner is None:
            self._method_call(func, method, call)

    def _method_call(self, func: ast.Attribute, method: str, call: ast.Call) -> None:
        if method in _PATH_WRITES:
            self._count(func.value)
        elif method in _PATH_MOVES or (method == "replace" and len(call.args) + len(call.keywords) == 1):
            self._count(func.value)
            self._count(_arg(call, 0, "target"))
        elif method == "open":
            self._open(func.value, _arg(call, 0, "mode"))
        elif method in _HANDLE_CALLS:
            self._need_handle(func.value)

    def _open(self, target: ast.expr | None, mode: ast.expr | None) -> None:
        if mode is None or (isinstance(mode, ast.Constant) and isinstance(mode.value, str)
                            and not set(mode.value) & set("wax+")):
            return
        self._count(target)

    def _need_handle(self, value: ast.expr | None) -> None:
        if value is None or _is_open_call(value) or (isinstance(value, ast.Name) and value.id in self.handles):
            return  # an `open(...)` call is counted where it is called
        if isinstance(value, ast.Attribute) and _module_of(value.value) == "sys" and value.attr in ("stdout", "stderr"):
            return
        raise _Unsure("write to an unknown file object")

    def _count_all(self, call: ast.Call) -> None:
        for value in [*call.args, *(keyword.value for keyword in call.keywords)]:
            self._count(value)

    def _count(self, value: ast.expr | None) -> None:
        paths = self._resolve(value)
        if paths is None:
            raise _Unsure("write target not worked out")
        self.writes.extend(paths)

    def _resolve(self, value: ast.expr | None) -> list[str] | None:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return [value.value]
        if isinstance(value, ast.Name):
            return self._resolve_name(value.id)
        if isinstance(value, ast.BinOp) and isinstance(value.op, (ast.Div, ast.Add)):
            join = posixpath.join if isinstance(value.op, ast.Div) else str.__add__
            return self._combine([value.left, value.right], join)
        if isinstance(value, ast.Call) and not value.keywords and _is_path_join(value.func):
            return self._combine(value.args, posixpath.join) if value.args else None
        return None

    def _resolve_name(self, name: str) -> list[str] | None:
        values = self.bindings.get(name)
        if not values or name in self._resolving or any(v is None for v in values):
            return None
        self._resolving.add(name)
        try:
            parts = [self._resolve(v) for v in values]
        finally:
            self._resolving.discard(name)
        if any(p is None for p in parts):
            return None
        flat = [path for part in parts for path in part or []]
        return flat if len(flat) <= _LIMIT else None

    def _combine(self, values: list[ast.expr], join: object) -> list[str] | None:
        results = [""]
        for k, value in enumerate(values):
            parts = self._resolve(value)
            if parts is None:
                return None
            results = [p if k == 0 else join(r, p) for r in results for p in parts]  # type: ignore[operator]
            if len(results) > _LIMIT:
                return None
        return results


def _check_import(node: ast.Import | ast.ImportFrom) -> None:
    if isinstance(node, ast.ImportFrom):
        if node.level or (node.module or "").split(".")[0] not in _FROM_IMPORTS:
            raise _Unsure(f"from {node.module} import")
        return
    for alias in node.names:
        if alias.asname or alias.name.split(".")[0] not in _IMPORTS:
            raise _Unsure(f"import {alias.name}")


def _check_usage(nodes: list[ast.AST]) -> None:
    """Refuse a writer the hook would not see called by name: `w = open`, `r = os.remove`, `f(os)`, `p.write_text`."""
    called = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
    bases = {id(n.value) for n in nodes if isinstance(n, ast.Attribute)}
    for node in nodes:
        if isinstance(node, ast.Name):
            allowed = called if node.id in ("open", "print") else called | bases
            if node.id in _SPECIAL_NAMES | _IMPORTS and id(node) not in allowed and isinstance(node.ctx, ast.Load):
                raise _Unsure(f"{node.id} used as a value")
        elif isinstance(node, ast.Attribute) and id(node) not in called | bases:
            owner = _module_of(node.value)
            if (owner is not None and node.attr not in _OS_READS | _SYS_ATTRS) or (
                    owner is None and node.attr in _WRITER_METHODS):
                raise _Unsure(f"{node.attr} used as a value")


def _check_attribute(node: ast.Attribute) -> None:
    owner = _module_of(node.value)
    if node.attr.startswith("__") or (owner == "os" and node.attr not in _OS_READS | _OS_WRITES) or (
            owner == "sys" and node.attr not in _SYS_ATTRS):
        raise _Unsure(f"{owner}.{node.attr}")


def _module_of(value: ast.expr) -> str | None:
    """The module a bare module name stands for (`os`, `shutil`, ...), else None."""
    return value.id if isinstance(value, ast.Name) and value.id in _IMPORTS else None


def _is_path_join(func: ast.expr) -> bool:
    if isinstance(func, ast.Name):
        return func.id in _PATH_CALLS
    if isinstance(func, ast.Attribute):
        if func.attr in _PATH_CALLS and _module_of(func.value) == "pathlib":
            return True
        return (func.attr == "join" and isinstance(func.value, ast.Attribute) and func.value.attr == "path"
                and _module_of(func.value.value) == "os")
    return False


def _is_open_call(value: ast.expr | None) -> bool:
    if not isinstance(value, ast.Call):
        return False
    func = value.func
    return (isinstance(func, ast.Name) and func.id == "open") or (
        isinstance(func, ast.Attribute) and func.attr == "open" and _module_of(func.value) is None)


def _arg(call: ast.Call, index: int, keyword: str) -> ast.expr | None:
    if len(call.args) > index:
        if any(isinstance(a, ast.Starred) for a in call.args[: index + 1]):
            raise _Unsure("starred argument")
        return call.args[index]
    return _keyword(call, keyword)


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    for keyword in call.keywords:
        if keyword.arg is None:
            raise _Unsure("**kwargs")
        if keyword.arg == name:
            return keyword.value
    return None
