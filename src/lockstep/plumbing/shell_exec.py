"""Cross-platform command builder (`bash -o pipefail -c` on POSIX; direct argv or Git Bash on Windows)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

_SHELL_META = frozenset("|&;><$`\n\r*?[]~()")
_SHELL_BUILTINS = frozenset({"true", "false", "exit", "cd", "export", "printf", "mkdir", "rm", "cp", "mv", "touch", "test", "echo"})
_QUOTED_RE = re.compile(r"'[^']*'|\"[^\"]*\"")
_WORD_RE = re.compile(r"(?:'[^']*'|\"[^\"]*\"|[^'\"\s]+)+")
_PART_RE = re.compile(r"'([^']*)'|\"([^\"]*)\"|([^'\"\s]+)")


def _unquote_word(word: str) -> str:
    return "".join(next(g for g in m.groups() if g is not None) for m in _PART_RE.finditer(word))


def _split_plain_windows(cmd: str) -> list[str] | None:
    """Split `cmd` into argv preserving Windows backslashes; return None on shell syntax or double-quoted `$`/`` ` ``."""
    unquoted = _QUOTED_RE.sub("", cmd)
    if "'" in unquoted or '"' in unquoted or any(ch in _SHELL_META for ch in unquoted) or any("$" in m or "`" in m for m in re.findall(r'"([^"]*)"', cmd)):
        return None
    return [_unquote_word(word) for word in _WORD_RE.findall(cmd)]


def _find_git_bash() -> str | None:
    """Locate Git for Windows `bash.exe`, never returning WSL's `System32\\bash.exe`."""
    try:
        out = subprocess.run(["git", "--exec-path"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        if out.returncode == 0 and out.stdout.strip():
            root = Path(out.stdout.strip()).resolve()
            for rel in (("usr", "bin", "bash.exe"), ("bin", "bash.exe")):
                candidate = root.parents[2].joinpath(*rel)
                if candidate.is_file():
                    return str(candidate)
    except (OSError, IndexError):
        pass
    for fallback in (Path(r"C:\Program Files\Git\usr\bin\bash.exe"), Path(r"C:\Program Files\Git\bin\bash.exe")):
        if fallback.is_file():
            return str(fallback)
    return None


_WIN_DRIVE_PATH_RE = re.compile(r"([A-Za-z]:)\\([^\s'\"|&;><]+)")


def _posixify_win_paths(cmd: str) -> str:
    """Convert `C:\\dir\\file` tokens to `C:/dir/file` before passing to Git Bash so backslashes are not stripped."""
    return _WIN_DRIVE_PATH_RE.sub(lambda m: m.group(1) + "/" + m.group(2).replace("\\", "/"), cmd)


_WIN_PY_SHIMS = {"lockstep.exe": "lockstep.cli", "lockstep-hook.exe": "lockstep.hook"}


def _prefer_win_python(exe_path: str, args: list[str]) -> list[str]:
    p = Path(exe_path)
    mod = _WIN_PY_SHIMS.get(p.name.lower())
    if mod and (py := p.with_name("python.exe")).is_file():
        return [str(py), "-m", mod, *args]
    return [exe_path, *args]


_SHELL_BINARIES = frozenset({"bash", "bash.exe", "sh", "sh.exe"})


def _is_wsl_bash_stub(path: str) -> bool:
    """True when `path` is Windows's System32/WindowsApps WSL launcher stub (broken when WSL is retired)."""
    norm = path.replace("/", "\\").lower()
    return norm.endswith(("\\system32\\bash.exe", "\\sysnative\\bash.exe", "\\windowsapps\\bash.exe"))


def shell_command(cmd: str) -> list[str]:
    """Return an argv list that executes `cmd` with `pipefail` on POSIX and directly or via Git Bash on Windows."""
    if sys.platform != "win32":
        return ["bash", "-o", "pipefail", "-c", cmd]
    argv = _split_plain_windows(cmd)
    if argv and argv[0] not in _SHELL_BUILTINS and argv[0].lower() not in _SHELL_BINARIES and "=" not in argv[0]:
        exe = argv[0]
        if Path(exe).is_file() and not _is_wsl_bash_stub(exe):
            return _prefer_win_python(exe, argv[1:])
        resolved = shutil.which(exe)
        if resolved and not _is_wsl_bash_stub(resolved):
            return _prefer_win_python(resolved, argv[1:])
    git_bash = _find_git_bash()
    if git_bash:
        return [git_bash, "-o", "pipefail", "-c", f'PATH="/usr/bin:/bin:$PATH"; {_posixify_win_paths(cmd)}']
    return ["cmd", "/c", cmd]
