"""Which paths a shell command writes: the parser the edit hook judges shell commands by (behavior 5.1).

Ported from code2check's guard (code2-template `src/code2check/guard.py` at revision 6ce00a9, pull
requests 25 and 26): `segments`, `command_writes` and the code-writes rule are its code, with two
changes Lockstep needs. Redirect and tee targets are read from shell words (so `echo 'a > b.py'` names no
file), and `written_paths` follows `cd`. This reads command text (code), never prose.

A simple command writes a word when the word is its redirect or tee target, when the command is one that
writes what it names (`mv`, `touch`, `truncate`, `sed -i`, `perl -i`, `dd of=`; a copy (`cp`, `install`,
`rsync`) writes only its destination), or when code in it (a `python -c`, a heredoc script) calls
something that writes, in which case every path it names counts; for Python code that parses, only the
paths its writing calls target count (`lockstep.python_writes`). A command that only reads a file
(`cp planned /tmp/x`, `python -c "open(p).read()"`) writes nothing.

Implements: lockstep-guard/shell-commands-are-judged-by-the-paths-they-write

Requirement text (generated):
    lockstep-guard/shell-commands-are-judged-by-the-paths-they-write: The edit hook SHALL find the
        files a shell command writes the way code2check's guard does: redirect and tee targets read
        as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination
        of a copy (`cp`, `install`, `rsync`), and, when code in the command (a `python -c`, a
        heredoc script) calls something that writes, every path that code names; a `cd` in the
        command SHALL be followed. As the one exception, Python code SHALL count only the paths its
        writing calls target when the hook can vouch for all of it: Python reads it as its program
        (`-c`, or a heredoc on standard input with no script argument), no `$` or backtick appears
        on the command line or in an unquoted heredoc body (the shell would run it first), the
        heredoc's delimiter is a plain name and its body ends, as bash ends it, at a line exactly
        equal to that name (after leading tabs, for `<<-`), no backslash-newline appears in the
        command, it parses, every import, name, call and keyword in it is on the hook's known lists,
        and every write target is worked out from string literals, simple assignments and `Path`
        joins. Anything else SHALL keep the every-path rule, including code that runs other programs
        (`subprocess`, `os.system`, `exec`, `__import__` and the like), an alias, a binding the hook
        does not follow, a program, path or count of steps past the hook's limits, and a crash or a
        slow answer while reading the code. Path-like words on the command line outside the code
        still count. In block mode it SHALL refuse a command that writes a file under a governed
        folder that the plan does not declare, and it SHALL NOT refuse a command that only reads a
        planned file.

[[[cog import lockstep.cogtext as c; c.docstring("src:lockstep:shell_targets.py", indent=0)]]]
Plan (generated from lockstep.yaml layout and OpenSpec; edit the spec or the layout row, not this text):

Implements: lockstep-guard/shell-commands-are-judged-by-the-paths-they-write

### Requirement: Shell commands are judged by the paths they write

The edit hook SHALL find the files a shell command writes the way code2check's guard does: redirect and tee
targets read as shell words, the files `mv`, `touch`, `sed -i` and the like write, only the destination of a
copy (`cp`, `install`, `rsync`), and, when code in the command (a `python -c`, a heredoc script) calls something
that writes, every path that code names; a `cd` in the command SHALL be followed. As the one exception, Python
code SHALL count only the paths its writing calls target when the hook can vouch for all of it: Python reads it
as its program (`-c`, or a heredoc on standard input with no script argument), no `$` or backtick appears on
the command line or in an unquoted heredoc body (the shell would run it first), the heredoc's delimiter is a plain name and its body ends, as bash ends it, at a line
exactly equal to that name (after leading tabs, for `<<-`), no backslash-newline appears in the command, it parses, every import, name, call and keyword in it is on the hook's known lists, and every write target is
worked out from string literals, simple assignments and `Path` joins. Anything else SHALL keep the every-path
rule, including code that runs other programs (`subprocess`, `os.system`, `exec`, `__import__` and the like), an
alias, a binding the hook does not follow, a program, path or count of steps past the hook's limits, and a
crash or a slow answer while reading the code. Path-like words on the command line outside the code still count. In block mode it
SHALL refuse a command that writes a file under a governed folder that the plan does not declare, and it SHALL
NOT refuse a command that only reads a planned file.

Source: Brian, 2026-11-11, "i approve single tool desing re d4" (proposals/one-planning-tool/DESIGN.md, slice 3: "Port code2check's shell-target parsing. Done when lifelike replays the four cases from lockstep#111").
The Python exception, and its fallback to the every-path rule for anything the hook cannot vouch for, are
inferred by agent from the 2026-11-28 Sonnet end-to-end run (a script writing only an OpenSpec proposal was
refused because the proposal text named two planned files) and the independent review of the first fix
(42 of 70 probes missed a write the every-path rule caught).

#### Scenario: A heredoc creating an unplanned file is refused

- **GIVEN** a governed root whose plan does not declare `newfile.py` and PCW_MODE=block
- **WHEN** a shell command is `cat > <governed>/newfile.py <<'EOF' ... EOF`
- **THEN** the hook denies it

#### Scenario: An echo redirect creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `echo 'x = 1' > <governed>/newfile.py`
- **THEN** the hook denies it

#### Scenario: A python one-liner creating an unplanned file is refused

- **GIVEN** the same project
- **WHEN** a shell command is `python -c "open('<governed>/newfile.py','w').write('x')"`
- **THEN** the hook denies it

#### Scenario: Copying a planned file out is allowed

- **GIVEN** the same project, with a planned file `<governed>/rule.py`
- **WHEN** a shell command is `cp <governed>/rule.py /tmp/x`
- **THEN** the hook allows it and hands over the plan text

#### Scenario: A Python script whose written text names a planned file is not refused

- **GIVEN** the same project, with a planned file `<governed>/rule.py`
- **WHEN** a shell command is `python3 - <<'EOF'` with a script that writes `openspec/changes/x/proposal.md`
  through `pathlib.Path` and whose written text names `<governed>/rule.py` and `<governed>/newfile.py`
- **THEN** the hook does not deny it

#### Scenario: Python code the parser cannot vouch for keeps the every-path rule

- **GIVEN** the same project
- **WHEN** a Python heredoc writes `log.txt` and also writes `<governed>/b.py` by a call the hook does not know
  (`os.posix_spawnp`, `gzip.open`, `from shutil import copy`, a function parameter)
- **THEN** the hook counts every path the code names, and denies it

#### Scenario: An aliased writer keeps the every-path rule

- **GIVEN** the same project
- **WHEN** a Python heredoc runs `import os as o; o.remove('<governed>/newfile.py')`
- **THEN** the hook denies it

#### Scenario: A keyword argument target is counted

- **GIVEN** the same project
- **WHEN** a Python heredoc runs `shutil.copy('/tmp/x', dst='<governed>/newfile.py')`
- **THEN** the hook denies it

#### Scenario: Shell expansion in Python text keeps the every-path rule

- **GIVEN** the same project
- **WHEN** an unquoted heredoc, a `python -c` argument, or the command line around a quoted heredoc holds
  `$(cp /tmp/x <governed>/newfile.py)` or the same in backticks
- **THEN** the hook denies it

#### Scenario: A costly script keeps the every-path rule

- **GIVEN** a Python heredoc that doubles a string forty times, loops 400 times over 60 paths, or holds a
  200,000-item list
- **WHEN** the hook reads it
- **THEN** it falls back to the every-path rule within half a second

#### Scenario: A heredoc or line bash reads differently keeps the every-path rule

- **GIVEN** the same project
- **WHEN** a Python heredoc's end line has a trailing space, a carriage return or leading spaces, its delimiter
  word is not a plain name (`<<E"OF"`, `<<pass.`), or the command holds a backslash-newline
- **THEN** the hook counts every path the code names, and a write to `<governed>/newfile.py` is denied

#### Scenario: A parser crash keeps the every-path rule

- **GIVEN** a Python heredoc too deeply nested for Python's parser that names `<governed>/b.py`
- **WHEN** the hook reads it
- **THEN** it counts every path the code names

Tested by: tests/lockstep/test_lockstep_shell_targets.py
[[[end]]]
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shlex

from lockstep.python_writes import SHELL_WORD as _WORD
from lockstep.python_writes import heredocs, python_write_paths
_REDIRECT = re.compile(r"(?:^|\s)\d?>>?(?!&)\s*['\"]?([^\s;&|'\"]+)")
_TEE = re.compile(r"\btee\s+(?:-a\s+)?['\"]?([^\s;&|'\"]+)")
_REDIRECT_WORDS = {">", ">>", ">|", "&>", "&>>"}
_CD = re.compile(r"^\s*\(?\s*(?:cd|pushd)\s+(?:--\s+)?(['\"]?)([^\s'\";&|()]+)\1\s*\)?\s*$")
# Code in a command writes the paths it names only when it calls something that writes; `open(p)` or
# `open(p, "r")` alone only reads.
_CODE_WRITES = re.compile(
    r"\.write\(|\.writelines\(|write_text|write_bytes|\.touch\(|\.unlink\(|\.rename\(|"
    r"\bos\.(?:remove|unlink|replace|rename|truncate)\b|\bshutil\.|\b(?:json|pickle|yaml|toml|tomli_w)\.dump\(|"
    r"\bfile\s*=|\.open\(\s*['\"][wax]|\bopen\(\s*[^,()]*,(?!\s*(?:['\"]r[bt]?['\"]|mode\s*=\s*['\"]r[bt]?['\"])\s*[,)])"
)
# Words that run the next word as the command (`sudo cp ...`), and redirects, dropped before reading words.
_WRAPPERS = {"sudo", "env", "command", "builtin", "exec", "nohup", "time", "nice", "doas"}
_REDIRECTION = re.compile(r"\d?(?:>>?|<<?<?)&?-?\s*(?:'[^']*'|\"[^\"]*\"|[^\s;&|]+)")
# Commands that write every file they name, and copies that write only their destination.
_WRITE_ALL = {"mv", "touch", "truncate"}
_COPIES = {"cp", "install", "rsync"}


def segments(command: str) -> list[str]:
    """Split a shell command into simple commands, each heredoc body joined to the command that opens it.

    `;`, `|` and newlines inside quotes belong to the word (a `python -c` script); a command that opens a
    heredoc carries its body after a newline.
    """
    out: list[str] = []
    opened: list[tuple[int, str, bool]] = []  # (segment index, delimiter, `<<-`) of heredocs opened on this line
    cur, quote, i, n = "", "", 0, len(command)

    def close() -> None:
        nonlocal cur
        opened.extend((len(out), name, tabs) for name, tabs, _ in heredocs(cur))
        out.append(cur)
        cur = ""

    while i < n:
        c = command[i]
        if quote:
            cur += c
            if c == "\\" and quote == '"' and i + 1 < n:
                cur += command[i + 1]
                i += 1
            elif c == quote:
                quote = ""
            i += 1
        elif c in "'\"":
            quote, cur, i = c, cur + c, i + 1
        elif c == "\\" and i + 1 < n:
            cur, i = cur + command[i:i + 2], i + 2
        elif command.startswith(("&&", "||"), i):
            close()
            i += 2
        elif c in ";|":
            close()
            i += 1
        elif c == "\n":
            close()
            i += 1
            for index, delimiter, tabs in opened:
                body = []
                while i < n:  # bash ends the body only at a line exactly the delimiter (`<<-`: after tabs)
                    end = command.find("\n", i)
                    end = n if end < 0 else end
                    line, i = command[i:end], end + 1
                    body.append(line)  # the terminator line stays, so a reader can tell the body ended
                    if (line.lstrip("\t") if tabs else line) == delimiter:
                        break
                out[index] += "\n" + "\n".join(body)
            opened.clear()
        else:
            cur, i = cur + c, i + 1
    close()
    return out


def _head(segment: str) -> str:
    """The segment without its heredoc body: the first line when the segment opens a heredoc, else all of it."""
    first = segment.split("\n", 1)[0]
    return first if heredocs(first) else segment


def command_writes(head: str) -> list[str]:
    """The words a simple command writes by what the command is, not by redirects or code.

    The command is the first word after variable assignments and wrappers such as `sudo`. `mv`, `git mv`,
    `touch` and `truncate` write every path they name; `cp`, `install` and `rsync` write only their
    destination (the last path, or the `-t` folder; every path for `install -d`); `dd` writes its `of=`
    file; `sed` and `perl` write their files only with `-i`.
    """
    head = _REDIRECTION.sub(" ", head).rstrip().rstrip("\\")  # a `\;` ends find's -exec; `;` split it off
    try:
        words = shlex.split(head)
    except ValueError:
        words = _WORD.findall(head)
    return _named_writes(words)


def _named_writes(words: list[str]) -> list[str]:
    """`command_writes` for a simple command already split into words."""
    while words and (re.match(r"[A-Za-z_]\w*=", words[0]) or words[0] in _WRAPPERS or words[0] == "timeout"):
        words = words[2:] if words[0] == "timeout" and len(words) > 1 and not words[1].startswith("-") else words[1:]
    if len(words) > 1 and words[0] == "git" and words[1] == "mv":
        words = words[1:]
    if not words:
        return []
    name, args = Path(words[0]).name, words[1:]
    if name in ("bash", "sh", "zsh", "dash"):
        k = next((k for k, a in enumerate(args) if re.fullmatch(r"-[a-z]*c[a-z]*", a)), None)
        script = " ".join(args[k + 1:]) if k is not None else ""
        return [w for part in segments(script) for w in command_writes(part.split("\n", 1)[0])]
    if name == "xargs":
        while args and args[0].startswith("-"):
            args = args[2:] if args[0] in ("-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a") else args[1:]
        return _named_writes(args)
    if name == "find":
        hits = []
        for k, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                end = next((j for j in range(k + 1, len(args)) if args[j] in (";", "+")), len(args))
                hits += _named_writes(args[k + 1:end])
        return hits
    paths = [a for a in args if not a.startswith("-")]
    if name in _WRITE_ALL:
        return paths
    if name == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if name == "sed":
        return paths if any(a.startswith(("-i", "--in-place")) for a in args) else []
    if name == "perl":
        return paths if any(re.fullmatch(r"-[a-zA-Z]*i\S*", a) for a in args) else []
    if name in _COPIES:
        if name == "install" and "-d" in args:
            return paths
        for k, a in enumerate(args):
            if a in ("-t", "--target-directory") and k + 1 < len(args):
                return [args[k + 1]]
            if a.startswith("--target-directory="):
                return [a.split("=", 1)[1]]
        return paths[-1:]
    return []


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
    """
    quoted = set(re.findall(r"(?<=['\"])([\w-]+\.[A-Za-z0-9]+)(?=['\"])", segment))  # one pass, not one per word
    return [w for w in _WORD.findall(segment) if "/" in w or w in quoted]


def shell_write_words(command: str) -> list[str]:
    """The words, as written, that `command` writes: redirect and tee targets, what a command writes by what
    it is, and every path named by code that calls something that writes. Each once, in order."""
    return [w for _, words in _by_segment(command) for w in words]


def _by_segment(command: str) -> list[tuple[str, list[str]]]:
    out = []
    for segment in segments(command):
        head = _head(segment)
        targets = _redirect_targets(head) + command_writes(segment.split("\n", 1)[0])
        if _CODE_WRITES.search(segment):
            parsed = python_write_paths(segment)
            targets += _code_paths(segment) if parsed is None else parsed
        out.append((segment, [w for w in dict.fromkeys(targets) if w and not w.startswith("-")]))
    return out


def written_paths(command: str, cwd: Path) -> list[Path]:
    """The paths `command` writes, absolute, resolved against `cwd` and following `cd` and `pushd` between commands."""
    here, hits = cwd, []
    for segment, words in _by_segment(command):
        cd = _CD.match(segment)
        if cd:
            step = Path(os.path.expanduser(cd.group(2)))
            here = step if step.is_absolute() else here / step
            continue
        for word in words:
            path = Path(os.path.expanduser(word))
            path = path if path.is_absolute() else here / path
            if path not in hits:
                hits.append(path)
    return hits
