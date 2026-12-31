"""Which paths a shell command writes: the parser the edit hook judges shell commands by.

Judges redirects, tee targets, write/copy commands, `cd`/`Set-Location`, and inline Python (`-c`,
heredocs, PowerShell `@'...'@` here-strings) while failing closed on repo-internal dynamic writes.

Status: Active inside PreToolUse/PostToolUse hooks; resolves inline Python (`-c`, heredocs, PowerShell `@'...'@`), catches `find -fprint*` and `sed w/W` writes, fails closed on repo-internal dynamic writes, tracks PowerShell vars/`Set-Location`/`with_name`/`TemporaryDirectory`, and skips refresh on read-only commands.

Implements: shell-targets/shell-commands-are-judged-by-the-paths-they-write
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shlex

from lockstep.plumbing.python_ast import python_write_targets

# A heredoc operator (`<<EOF`, `<<-'EOF'`, not a `<<<` here-string); its body belongs to that command.
_HEREDOC = re.compile(r"(?<!<)<<-?\s*(['\"]?)([A-Za-z_][\w-]*)\1")
_WORD = re.compile(r"[^\s'\"`;&|<>(),=]+")
_REDIRECT = re.compile(r"(?:^|\s)\d?>>?(?!&)\s*['\"]?([^\s;&|'\"]+)")
_TEE = re.compile(r"\btee\s+(?:-a\s+)?['\"]?([^\s;&|'\"]+)")
_REDIRECT_WORDS = {">", ">>", ">|", "&>", "&>>"}
_CD = re.compile(r"^\s*\(?\s*(?:cd|pushd|set-location|sl)\s+(?:(?:--|-literalpath|-path)\s+)?(['\"]?)([^\s'\";&|()]+)\1\s*\)?\s*$", re.IGNORECASE)
# Code in a command writes the paths it names only when it calls something that writes; `open(p)` or
# `open(p, "r")` alone only reads.
_CODE_WRITES = re.compile(
    r"\.write\(|\.writelines\(|write_text|write_bytes|\.touch\(|\.unlink\(|\.rename\(|"
    r"\bos\.(?:remove|unlink|replace|rename|truncate)\b|\bshutil\.|\b(?:json|pickle|yaml|toml|tomli_w)\.dump\(|"
    r"\bfile\s*=|\.open\(\s*['\"][wax]|\bopen\(\s*[^,()]*,(?!\s*(?:['\"]r[bt]?['\"]|mode\s*=\s*['\"]r[bt]?['\"])\s*[,)])"
)
# Words that run the next word as the command (`sudo cp ...`), and redirects, dropped before reading words.
_WRAPPERS = {"sudo", "env", "command", "builtin", "exec", "nohup", "time", "nice", "doas", "&"}
_REDIRECTION = re.compile(r"\d?(?:>>?|<<?<?)&?-?\s*(?:'[^']*'|\"[^\"]*\"|[^\s;&|]+)")
# Commands that write every file they name, and copies that write only their destination.
_WRITE_ALL = {"mv", "touch", "truncate"}
_COPIES = {"cp", "install", "rsync"}
_ENV_PREFIX = re.compile(r"^(?:(?:export|env|declare\s+-[a-zA-Z]*x[a-zA-Z]*|typeset\s+-[a-zA-Z]*x[a-zA-Z]*)\s+)+")
_ENV_ASSIGN = re.compile(r"^([A-Za-z_]\w*)=(?:'([^']*)'|\"([^\"]*)\"|([^\s;&|]+))")
_PS_ASSIGN = re.compile(r"^\$([A-Za-z_]\w*)\s*=\s*(?:'([^']*)'|\"([^\"]*)\"|([^\s;&|]+))")
_ENV_LOOKUP = re.compile(r"\b(?:os\.)?(?:environ\s*\[\s*|environ\.get\(\s*|getenv\(\s*)['\"]([A-Za-z_]\w*)['\"]")
_SHELL_VAR = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")


def _skip_quoted_or_escape(text: str, i: int, quote: str) -> tuple[int, str, bool]:
    """Advance past a quote char, escaped char, or character inside quotes; return `(next_i, quote, consumed)`."""
    c, n = text[i], len(text)
    if quote:
        if c == "\\" and quote == '"' and i + 1 < n:
            return i + 2, quote, True
        return i + 1, "" if c == quote else quote, True
    if c in "'\"":
        return i + 1, c, True
    if c == "\\" and i + 1 < n:
        return i + 2, "", True
    return i, "", False


def _unquoted_positions(text: str) -> list[int]:
    """Return indices of unquoted, unescaped characters in `text` before any `#` shell comment."""
    pos, quote, i, n = [], "", 0, len(text)
    while i < n:
        i, quote, consumed = _skip_quoted_or_escape(text, i, quote)
        if consumed:
            continue
        if text[i] == "#" and (i == 0 or text[i - 1].isspace()):
            break
        pos.append(i)
        i += 1
    return pos


def _balanced_paren(text: str, start: int) -> int | None:
    """Return index right after the matching `)` for an opener before `start`, ignoring quotes/escapes."""
    depth, quote, j, n = 1, "", start, len(text)
    while j < n and depth > 0:
        j, quote, consumed = _skip_quoted_or_escape(text, j, quote)
        if consumed:
            continue
        depth += 1 if text[j] == "(" else -1 if text[j] == ")" else 0
        j += 1
    return j if depth == 0 else None


def _strip_process_substitutions(text: str) -> tuple[str, list[str]]:
    """Return `(text_with_placeholders, inner_commands)` for unquoted `<(...)` and `>(...)` spans."""
    found, parts, cursor, n = list[str](), list[str](), 0, len(text)
    for i in _unquoted_positions(text):
        if i < cursor or text[i] not in "<>" or i + 1 >= n or text[i + 1] != "(":
            continue
        end = _balanced_paren(text, i + 2)
        if end is None:
            break
        parts.extend((text[cursor:i], "''"))
        found.append(text[i + 2 : end - 1])
        cursor = end
    if not found:
        return text, []
    parts.append(text[cursor:])
    return "".join(parts), found


def _collect_env_assigns(head: str, env_vars: dict[str, str]) -> None:
    """Record leading literal `VAR=value`, `export`, `env`, `declare -x`, or PowerShell `$var = val` assignments."""
    rest = _ENV_PREFIX.sub("", head.strip())
    while rest:
        m = _ENV_ASSIGN.match(rest) or _PS_ASSIGN.match(rest)
        if not m:
            break
        val = next(v for v in (m.group(2), m.group(3), m.group(4)) if v is not None)
        if "$" not in val:
            env_vars[m.group(1)] = val
        rest = rest[m.end() :].lstrip()


def _expand_env_word(word: str, env_vars: dict[str, str]) -> str:
    """Substitute known literal `$VAR` / `${VAR}` tokens in `word` from `env_vars`."""
    if "$" not in word or not env_vars:
        return word
    return _SHELL_VAR.sub(lambda m: env_vars.get(m.group(1) or m.group(2), m.group(0)), word)


def _unquoted_heredocs(line: str) -> list[str]:
    """Heredoc delimiters opened outside single/double quotes and `#` comments in one command segment."""
    found, skip_until = [], 0
    for i in _unquoted_positions(line):
        if i < skip_until or line[i] != "<":
            continue
        if m := _HEREDOC.match(line, i):
            found.append(m.group(2))
            skip_until = m.end()
    return found


def _consume_heredoc_bodies(command: str, i: int, out: list[str], opened: list[tuple[int, str]]) -> int:
    """Attach each pending heredoc body starting at `i` to its opening segment and return the next cursor."""
    n = len(command)
    for index, delimiter in opened:
        body = []
        while i < n:
            end = command.find("\n", i)
            end = n if end < 0 else end
            line, i = command[i:end], end + 1
            if line.strip() == delimiter:
                break
            body.append(line)
        out[index] += "\n" + "\n".join(body)
    opened.clear()
    return i


def segments(command: str) -> list[str]:
    """Split a shell command into simple commands, each heredoc body joined to the command that opens it.

    `;`, `|` and newlines inside quotes belong to the word (a `python -c` script); a command that opens a
    heredoc carries its body after a newline.
    """
    out: list[str] = []
    opened: list[tuple[int, str]] = []  # (segment index, delimiter) of heredocs opened on this line
    cur, quote, i, n = "", "", 0, len(command)

    def close() -> None:
        nonlocal cur
        opened.extend((len(out), delim) for delim in _unquoted_heredocs(cur))
        out.append(cur)
        cur = ""

    while i < n:
        nxt, quote, consumed = _skip_quoted_or_escape(command, i, quote)
        if consumed:
            cur, i = cur + command[i:nxt], nxt
            continue
        c = command[i]
        if c in "<>" and command[i + 1 : i + 2] == "(" and (end := _balanced_paren(command, i + 2)) is not None:
            cur, i = cur + command[i:end], end
        elif command.startswith(("&&", "||"), i):
            close()
            i += 2
        elif c in ";|":
            close()
            i += 1
        elif c == "\n":
            close()
            i = _consume_heredoc_bodies(command, i + 1, out, opened)
        else:
            cur, i = cur + c, i + 1
    close()
    return out


def _head(segment: str) -> str:
    """The segment without its heredoc body: the first line when the segment opens a heredoc, else all of it."""
    first = segment.split("\n", 1)[0]
    return first if _HEREDOC.search(first) else segment


def _command_writes(head: str, cwd: Path | None = None) -> list[str]:
    try:
        raw_words = _unwrap_words(shlex.split(head))
    except ValueError:
        raw_words = []
    if raw_words and Path(raw_words[0]).name in ("bash", "sh", "zsh", "dash"):
        return _shell_c_writes(raw_words[1:], cwd=cwd)
    head = _REDIRECTION.sub(" ", head).rstrip().rstrip("\\")  # a `\;` ends find's -exec; `;` split it off
    try:
        words = shlex.split(head)
    except ValueError:
        words = _WORD.findall(head)
    return _named_writes(words, cwd=cwd)


def command_writes(head: str) -> list[str]:
    """The words a simple command writes by what the command is, not by redirects or code.

    The command is the first word after variable assignments and wrappers such as `sudo`. `mv`, `git mv`,
    `touch` and `truncate` write every path they name; `cp`, `install` and `rsync` write only their
    destination (the last path, or the `-t` folder; every path for `install -d`); `dd` writes its `of=`
    file; `sed` and `perl` write their files only with `-i`.
    """
    return _command_writes(head)


def _sed_writes(args: list[str]) -> list[str]:
    """File arguments written by `sed -i` or `sed` `w`/`W` write commands."""
    scripts = [args[k + 1] for k, a in enumerate(args[:-1]) if a in ("-e", "--expression")] + [a.split("=", 1)[1] for a in args if a.startswith("--expression=")]
    inline_w = [m.group(1) for sc in scripts for m in re.finditer(r"(?:^|[;\n])\s*(?:[0-9$,/][^wW;\n]*)?[wW]\s+(\S+)", sc)]
    has_i = any(re.fullmatch(r"-[a-zA-Z]*i.*", a) or a.startswith("--in-place") for a in args)
    files, skip = [], False
    has_script = bool(scripts) or any(a in ("-f", "--file") or a.startswith(("-e", "-f", "--file=")) for a in args)
    for a in args:
        if skip: skip = False
        elif a in ("-e", "-f", "--expression", "--file"): skip = True
        elif not a.startswith("-"): files.append(a)
    if not has_script and files:
        inline_w.extend(m.group(1) for m in re.finditer(r"(?:^|[;\n])\s*(?:[0-9$,/][^wW;\n]*)?[wW]\s+(\S+)", files[0]))
    return (files if has_script else files[1:]) + inline_w if has_i else inline_w


def _unwrap_words(words: list[str]) -> list[str]:
    """Strip leading env assignments and wrapper prefixes (`sudo`, `env`, `timeout`, etc.)."""
    while words and (re.match(r"[A-Za-z_]\w*=", words[0]) or words[0] in _WRAPPERS or words[0] == "timeout"):
        words = words[2:] if words[0] == "timeout" and len(words) > 1 and not words[1].startswith("-") else words[1:]
    if len(words) > 1 and words[0] == "git" and words[1] == "mv":
        words = words[1:]
    return words


def _find_writes(args: list[str]) -> list[str]:
    hits: list[str] = []
    for k, a in enumerate(args):
        if a in ("-fprint", "-fprint0", "-fprintf") and k + 1 < len(args):
            hits.append(args[k + 1])
        elif a in ("-exec", "-execdir", "-ok", "-okdir"):
            end = next((j for j in range(k + 1, len(args)) if args[j] in (";", "+")), len(args))
            hits += _named_writes(args[k + 1:end])
    return hits


def _copy_writes(name: str, args: list[str], paths: list[str], cwd: Path | None = None) -> list[str]:
    if name == "install" and "-d" in args:
        return paths
    target_dir, srcs, skip = None, [], False
    for k, a in enumerate(args):
        if skip: skip = False
        elif a in ("-t", "--target-directory") and k + 1 < len(args): target_dir, skip = args[k + 1], True
        elif a.startswith("--target-directory="): target_dir = a.split("=", 1)[1]
        elif not a.startswith("-"): srcs.append(a)
    if target_dir is not None:
        return [f"{target_dir.rstrip('/')}/{Path(s).name}" for s in srcs] or [target_dir]
    if len(paths) >= 2 and (dest := paths[-1]) and dest != "/" and (dest.endswith("/") or (cwd is not None and _resolve_path(dest, cwd).is_dir())):
        return [f"{dest.rstrip('/')}/{Path(s).name}" for s in paths[:-1]]
    return paths[-1:]


def _shell_c_writes(args: list[str], cwd: Path | None = None) -> list[str]:
    k = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-z]*c[a-z]*", a)), None)
    script = " ".join(args[k + 1:]) if k is not None else ""
    return [w for p in segments(script) for h in (p.split("\n", 1)[0],) for w in _redirect_targets(h) + _command_writes(h, cwd=cwd)]


def _named_writes(words: list[str], cwd: Path | None = None) -> list[str]:
    """`command_writes` for a simple command already split into words."""
    words = _unwrap_words(words)
    if not words:
        return []
    name, args = Path(words[0]).name, words[1:]
    if name in ("bash", "sh", "zsh", "dash"):
        return _shell_c_writes(args, cwd=cwd)
    if name == "xargs":
        while args and args[0].startswith("-"):
            args = args[2:] if args[0] in ("-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a") else args[1:]
        return _named_writes(args, cwd=cwd)
    if name == "find":
        return _find_writes(args)
    paths = [a for a in args if not a.startswith("-")]
    if name in _WRITE_ALL:
        return paths
    if name == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if name == "sed":
        return _sed_writes(args)
    if name == "perl":
        return paths if any(re.fullmatch(r"-[a-zA-Z]*i\S*", a) for a in args) else []
    return _copy_writes(name, args, paths, cwd=cwd) if name in _COPIES else []


def _redirect_targets(head: str) -> list[str]:
    """Redirect and tee targets in a simple command's words; quoted text such as `echo 'a > b'` names none."""
    try:
        lex = shlex.shlex(head, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        words = list(lex)
    except ValueError:  # unbalanced quotes: fall back to the command-text patterns
        return _REDIRECT.findall(head) + _TEE.findall(head)
    sure = [words[k + 1] for k, w in enumerate(words[:-1]) if w in _REDIRECT_WORDS]
    if "tee" in words:
        for w in words[words.index("tee") + 1:]:
            if w and w[0] in "|;&<>()":
                break
            if not w.startswith("-"):
                sure.append(w)
    return sure


def _code_paths(segment: str) -> list[str]:
    """The path-like words in code that writes: a word with a `/`, or a `name.ext` word the code quotes.

    Code is not shell, so `python`, `open`, `.write` and `os.path.join` are not paths; a bare name counts only as a string literal.
    Glob patterns (`*`, `?`, `[`) and URLs (`://`) are ignored.
    """
    return [w for w in _WORD.findall(segment)
            if not any(ch in w for ch in "*?[") and "://" not in w
            and ("/" in w or (re.fullmatch(r"[\w-]+\.[A-Za-z0-9]+", w) and re.search(r"['\"]" + re.escape(w) + r"['\"]", segment)))]


_DATA_HEREDOC_SINKS = frozenset({"cat", "tee", "gh", "git", "echo", "printf"})


def _scans_heredoc_code(head: str, segment: str) -> bool:
    """Whether a segment's heredoc body can execute code (false for pure data sinks like `cat > f <<EOF`)."""
    if head == segment or not _unquoted_heredocs(head):
        return True
    cleaned = _REDIRECTION.sub(" ", head).rstrip().rstrip("\\")
    try:
        words = _unwrap_words(shlex.split(cleaned))
    except ValueError:
        return True
    return not words or Path(words[0]).name not in _DATA_HEREDOC_SINKS


def _env_code_targets(code_text: str, env_vars: dict[str, str]) -> list[str]:
    """Return path-like values from `env_vars` referenced by `os.environ` / `os.getenv` in `code_text`."""
    return [val for var in _ENV_LOOKUP.findall(code_text)
            if (val := env_vars.get(var, "")) and ("/" in val or re.fullmatch(r"[\w-]+\.[A-Za-z0-9]+", val))]


def _extract_python_code(head: str, segment: str, env_vars: dict[str, str] | None = None) -> str | None:
    try: words = _unwrap_words(shlex.split(head))
    except ValueError:
        m = re.search(r"(?:^|[\s&\"'])python(?:3|\d+(?:\.\d+)?)?(?:\.exe)?[\"']?\s+-c\s+(\"([\s\S]*)\"|'([\s\S]*)')\s*$", head, re.IGNORECASE)
        if not m: return None
        return _expand_env_word(m.group(2).replace("`", ""), env_vars or {}) if m.group(2) is not None else m.group(3)
    for idx, w in enumerate(words):
        if Path(w).name.lower().startswith("python"):
            rest = words[idx + 1:]
            for j, a in enumerate(rest):
                if a == "-c" and j + 1 < len(rest): return _expand_env_word(rest[j + 1], env_vars or {})
                if a == "-" and "\n" in segment: return segment.split("\n", 1)[1]
            if "\n" in segment and _unquoted_heredocs(head): return segment.split("\n", 1)[1]
            return None
    return None


def _ps_herestring_code(segment: str, env_vars: dict[str, str] | None) -> str | None:
    m = re.search(r"@(['\"])\r?\n([\s\S]*?)\r?\n\1@", segment)
    return None if not m else (_expand_env_word(m.group(2), env_vars or {}) if m.group(1) == '"' else m.group(2))


def _safe_ast_targets(ast_targets: list[str] | None, here: Path | None) -> list[str] | None:
    if not ast_targets: return ast_targets
    base = here.resolve() if here is not None else None
    for t in ast_targets:
        if t.endswith("/__dynamic__") and (base is None or (p := Path(t).resolve()).is_relative_to(base) or base.is_relative_to(p.parent)):
            return None
    return ast_targets


def _segment_entries(
    command: str, initial_env: dict[str, str] | None = None, cwd: Path | None = None,
) -> list[tuple[str, list[str], list[str], dict[str, str]]]:
    """Return `(segment, write_words, procsubs, env_snapshot)` tuples for `command`."""
    out = []
    env_vars: dict[str, str] = dict(initial_env) if initial_env else {}
    here = cwd
    for segment in segments(command):
        if here is not None and (moved := _step_cd(segment, here)) is not None:
            here = moved
        head = _head(segment)
        _collect_env_assigns(head, env_vars)
        clean_head, procsubs = _strip_process_substitutions(head)
        targets = _redirect_targets(clean_head) + _command_writes(clean_head.split("\n", 1)[0], cwd=here)
        clean_seg = clean_head + segment[len(head):]
        code_text = clean_seg if _scans_heredoc_code(clean_head, clean_seg) else clean_head
        if _CODE_WRITES.search(code_text):
            py_code = _extract_python_code(clean_head, clean_seg, env_vars) or _ps_herestring_code(clean_seg, env_vars)
            ast_targets = _safe_ast_targets(python_write_targets(py_code), here) if py_code is not None else None
            targets += ast_targets if ast_targets is not None else (_code_paths(code_text) + _env_code_targets(code_text, env_vars))
        expanded = [_expand_env_word(w, env_vars) for w in targets]
        words = [w for w in dict.fromkeys(expanded) if w and not w.startswith("-")]
        out.append((segment, words, procsubs, dict(env_vars)))
    return out


def _step_cd(segment: str, here: Path) -> Path | None:
    """If `segment` is a `cd`/`pushd` command, return the new working directory resolved against `here`; else None."""
    cd = _CD.match(segment)
    if not cd:
        return None
    step = Path(os.path.expanduser(cd.group(2)))
    return step if step.is_absolute() else here / step


def _resolve_path(word: str, here: Path) -> Path:
    """Resolve a shell path word against `here`, expanding `~`."""
    path = Path(os.path.expanduser(word))
    return path if path.is_absolute() else here / path


def _add_unique(hits: list[Path], paths: list[Path]) -> None:
    """Append each path in `paths` to `hits` if not already present."""
    for path in paths:
        if path not in hits:
            hits.append(path)


def _written_paths(command: str, cwd: Path, env_vars: dict[str, str] | None = None) -> list[Path]:
    """Resolve written paths against `cwd`, propagating `cwd` and `env_vars` into process substitutions."""
    here, hits = cwd, list[Path]()
    for segment, words, procsubs, env in _segment_entries(command, env_vars, cwd=cwd):
        moved = _step_cd(segment, here)
        if moved is not None:
            here = moved
            continue
        _add_unique(hits, [_resolve_path(w, here) for w in words if "$" not in w])
        for inner in procsubs:
            _add_unique(hits, _written_paths(inner, here, env))
    return hits


def written_paths(command: str, cwd: Path) -> list[Path]:
    """The paths `command` writes, absolute, resolved against `cwd` and following `cd` and `pushd` between commands."""
    return _written_paths(command, cwd)


from lockstep.plumbing.hook_io import (  # noqa: E402  # re-exported from plumbing to keep guard/checks acyclic
    _GIT_MUTATE, _READONLY_CMDS, _READONLY_GIT, _STDERR_REDIR,
    _is_readonly_git, _is_readonly_words, _split_shell_segments, is_readonly_shell,
)
