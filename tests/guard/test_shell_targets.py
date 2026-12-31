"""Behavior 5.1 (lockstep-guard): the hook judges a shell command by the paths it writes, found the way
code2check's guard finds them (ported from code2-template `src/code2check/guard.py` at 6ce00a9).

The four cases of BrianMills2718/lockstep#111, on the greeter project (planned `src/greeter/__init__.py`,
governed root `src/`), under `guard: {mode: block}` in lockstep.yaml.
"""

from pathlib import Path

import pytest

from lockstep_support import set_guard_mode

from lockstep.guard_domain.edit_guard import decide
from lockstep.guard_domain.shell_targets import written_paths

_CWD = Path("/repo")


def shell_write_words(command: str) -> list[str]:
    """Written paths of `command`, relative to the folder it runs in (`shell_targets.shell_write_words` was removed)."""
    return [p.relative_to(_CWD).as_posix() for p in written_paths(command, _CWD)]

NEW = "src/greeter/newfile.py"


def verdict(proj, command: str) -> str:
    out = decide({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(proj)})
    return out["hookSpecificOutput"]["permissionDecision"] if out else "none"


@pytest.fixture
def block(proj):
    set_guard_mode(proj, "block")


@pytest.mark.req("shell-targets/a-heredoc-creating-an-unplanned-file-is-refused", existing=True)
def test_heredoc_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"cat > {NEW} <<'EOF'\nx = 1\nif a > b:\n    pass\nEOF") == "deny"


@pytest.mark.req("shell-targets/an-echo-redirect-creating-an-unplanned-file-is-refused", existing=True)
def test_echo_redirect_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"echo 'x = 1' > {NEW}") == "deny"


@pytest.mark.req("shell-targets/a-python-one-liner-creating-an-unplanned-file-is-refused", existing=True)
def test_python_one_liner_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"python -c \"open('{NEW}','w').write('x')\"") == "deny"


@pytest.mark.req("shell-targets/copying-a-planned-file-out-is-allowed", existing=True)
def test_copying_a_planned_file_out_is_allowed(proj, block):
    assert verdict(proj, "cp src/greeter/__init__.py /tmp/x") in ("allow", "none")


@pytest.mark.parametrize("command", [
    "install src/greeter/__init__.py /tmp/y", "rsync -a src/greeter/__init__.py /tmp/y/",
    "python -c \"print(open('src/greeter/__init__.py').read())\"",
    "python -c \"open('src/greeter/__init__.py','r').read()\"",
    "python - <<'E'\nprint(open('src/greeter/__init__.py').read())\nE",
    "sudo cp src/greeter/__init__.py /tmp/y", "xargs -I{} cp {} /tmp/y < /dev/null",
    "cat src/greeter/__init__.py",
])
def test_reads_of_a_planned_file_are_not_refused(proj, block, command):
    assert verdict(proj, command) in ("allow", "none"), command


@pytest.mark.parametrize("command", [
    "cp /tmp/x src/greeter/__init__.py", "mv src/greeter/__init__.py /tmp/y", "mv /tmp/y src/greeter/__init__.py",
    "install /tmp/x src/greeter/__init__.py", "rsync /tmp/x src/greeter/__init__.py",
    "sed -i s/a/b/ src/greeter/__init__.py",
    "sudo cp /tmp/x src/greeter/__init__.py", "bash -c 'cp /tmp/x src/greeter/__init__.py'",
    "find src -name '*.py' -exec touch src/greeter/__init__.py \\;",
    "python -c \"import shutil; shutil.copy('/tmp/x','src/greeter/__init__.py')\"",
    "python - <<'E'\nopen('src/greeter/__init__.py', 'w').write('x')\nE",
    "dd if=/tmp/x of=src/greeter/__init__.py",
])
def test_writes_of_a_planned_file_are_refused(proj, block, command):
    assert verdict(proj, command) == "deny", command


def test_a_copy_writes_only_its_destination_and_a_move_both():
    cwd = _CWD
    assert written_paths("cp a b", cwd) == [cwd / "b"]
    assert written_paths("mv a b", cwd) == [cwd / "a", cwd / "b"]
    assert written_paths("python -c \"open('a').read()\"", cwd) == []


def test_segments_keep_quoted_separators_and_heredoc_bodies():
    from lockstep.guard_domain.shell_targets import segments
    assert segments("python -c \"a; b\" && ls") == ["python -c \"a; b\" ", " ls"]
    assert segments("cat > f <<E\nx > y\nE\nls") == ["cat > f <<E\nx > y", "ls"]


def test_code_that_writes_names_only_its_paths_not_its_keywords():
    assert shell_write_words("python -c \"import os; open('src/a.py','w').write(os.path.join('a','b'))\"") == ["src/a.py"]
    assert shell_write_words("python -c \"open('new.py','w').write('x')\"") == ["new.py"]


def test_quoted_or_commented_heredoc_sed_script_and_shell_vars(tmp_path):
    """Issue #1121 quick wins: ignore `<<` in quotes/comments, drop inline `sed -i` script, skip `$VAR` paths."""
    from lockstep.guard_domain.shell_targets import segments
    assert len(segments('echo "a <<EOF"\necho x > src/new.py')) == 2
    assert len(segments("echo hi # <<EOF\necho x > src/new.py")) == 2
    assert written_paths('echo "a <<EOF"\necho x > src/new.py', tmp_path) == [tmp_path / "src/new.py"]
    assert written_paths("echo hi # <<EOF\necho x > src/new.py", tmp_path) == [tmp_path / "src/new.py"]
    assert shell_write_words("sed -i 's/a/b/' src/a.py") == ["src/a.py"]
    assert shell_write_words("sed -ni 's/a/b/' src/a.py") == ["src/a.py"]
    assert shell_write_words("sed -i -e 's/a/b/' src/a.py") == ["src/a.py"]
    assert shell_write_words("sed -i --expression 's/a/b/' src/a.py") == ["src/a.py"]
    assert written_paths('echo x > "$S/note.md"', tmp_path) == []
    assert written_paths('echo x > $OUT && echo y > src/real.py', tmp_path) == [tmp_path / "src/real.py"]


def test_data_sink_heredoc_body_does_not_flag_mentioned_paths(tmp_path):
    """Issue #986 safe subset: `cat > script.py <<EOF` writing code text does not treat body paths as write targets."""
    from lockstep.guard_domain.shell_targets import written_paths
    cmd = "cat > scripts/gen.py <<'EOF'\n# See src/core/model.py\nPath('out.txt').write_text('hi')\nEOF"
    assert written_paths(cmd, tmp_path) == [tmp_path / "scripts/gen.py"]
    # Python heredoc still conservatively scans body (per #1120 fail-closed rule).
    py_cmd = "python3 - <<'EOF'\nopen('src/core/model.py', 'w').write('x')\nEOF"
    assert tmp_path / "src/core/model.py" in written_paths(py_cmd, tmp_path)


def test_process_substitution_and_env_var_write_paths(tmp_path):
    """Issue #1121: detect writes inside `<(...)` / `>(...)` process substitutions and `os.environ` bindings."""
    from lockstep.guard_domain.shell_targets import is_readonly_shell, written_paths

    proc_cmd = "python3 - <<'E' <(cp /tmp/x gov/new.md)\nprint('ok')\nE"
    assert tmp_path / "gov/new.md" in written_paths(proc_cmd, tmp_path)
    assert not is_readonly_shell("cat <(cp /tmp/x gov/new.md)")
    assert tmp_path / "gov/out.txt" in written_paths("echo hi >(tee gov/out.txt)", tmp_path)

    env_cmd = "export TARGET=gov/env_written.py; python3 -c \"import os; open(os.environ['TARGET'], 'w').write('x')\""
    assert tmp_path / "gov/env_written.py" in written_paths(env_cmd, tmp_path)
    read_env = "export TARGET=gov/read_only.py; python3 -c \"import os; print(open(os.environ['TARGET']).read())\""
    assert written_paths(read_env, tmp_path) == []

    # Compound process substitutions (`;`, `&&`, `cd`, newline, trailing arg after heredoc opener, nested export)
    assert written_paths("cat <(echo hi; cp /tmp/x gov/out.txt)", tmp_path) == [tmp_path / "gov/out.txt"]
    assert written_paths("cat <(true && cp /tmp/x gov/out.txt)", tmp_path) == [tmp_path / "gov/out.txt"]
    assert written_paths("cat <(cd sub && cp /tmp/x gov/out.txt)", tmp_path) == [tmp_path / "sub/gov/out.txt"]
    assert written_paths("cat <(echo hi\ncp /tmp/x gov/out.txt)", tmp_path) == [tmp_path / "gov/out.txt"]
    assert written_paths("cat <(echo \")\"; cp /tmp/x gov/out.txt)", tmp_path) == [tmp_path / "gov/out.txt"]
    heredoc_compound = "python3 - <<'E' <(echo hi; cp /tmp/x gov/new.md) arg\nprint('ok')\nE"
    assert written_paths(heredoc_compound, tmp_path) == [tmp_path / "gov/new.md"]
    procsub_env = "cat <(export TARGET=gov/out.txt; python3 -c \"import os; open(os.environ['TARGET'], 'w').write('x')\")"
    assert written_paths(procsub_env, tmp_path) == [tmp_path / "gov/out.txt"]
    assert written_paths("cp a >(cat > gov/dest.txt)", tmp_path) == [tmp_path / "gov/dest.txt"]

    # `env VAR=val`, `declare -x VAR=val`, and shell `$VAR` / `${VAR}` target expansion
    assert written_paths('export TARGET=gov/out.txt; echo x > "$TARGET"', tmp_path) == [tmp_path / "gov/out.txt"]
    assert written_paths('export TARGET=gov/out.txt; cp /tmp/x "${TARGET}"', tmp_path) == [tmp_path / "gov/out.txt"]
    env_wrap = "env TARGET=out.py python3 -c \"import os; open(os.environ['TARGET'], 'w').write('x')\""
    assert written_paths(env_wrap, tmp_path) == [tmp_path / "out.py"]
    decl_cmd = "declare -x TARGET=gov/out.py; python3 -c \"import os; open(os.environ['TARGET'], 'w').write('x')\""
    assert written_paths(decl_cmd, tmp_path) == [tmp_path / "gov/out.py"]


def test_shell_c_redirects_copy_into_dir_and_mutating_readonly_commands(tmp_path):
    from lockstep.guard_domain.shell_targets import is_readonly_shell

    # 1. `bash -c` redirections are detected, not stripped.
    assert written_paths("bash -c 'echo x > generated/x.md'", tmp_path) == [tmp_path / "generated/x.md"]

    # 2. Copying into a directory resolves to the destination file path inside that directory.
    dest_dir = tmp_path / "src/greeter"
    dest_dir.mkdir(parents=True)
    assert written_paths("cp /tmp/evil.py src/greeter/", tmp_path) == [tmp_path / "src/greeter/evil.py"]
    assert written_paths("cp /tmp/evil.py src/greeter", tmp_path) == [tmp_path / "src/greeter/evil.py"]
    assert written_paths("cp -t src/greeter /tmp/evil.py", tmp_path) == [tmp_path / "src/greeter/evil.py"]
    assert written_paths("install -t src/greeter /tmp/evil.py", tmp_path) == [tmp_path / "src/greeter/evil.py"]

    # 3. Mutating flags on sort / git branch / git tag are not treated as read-only.
    assert is_readonly_shell("sort -o out.txt in.txt") is False
    assert is_readonly_shell("git branch -D old") is False
    assert is_readonly_shell("git tag -d v1") is False
    assert is_readonly_shell("git branch --show-current") is True
    assert is_readonly_shell("git tag --list") is True

    # 4. Inline `python -c` with statically resolved write target ignores unrelated path strings in literals.
    cmd_ok = 'python -c \'from pathlib import Path; Path("notes/out.md").write_text("mentions docs/generated/files.md")\''
    assert written_paths(cmd_ok, tmp_path) == [tmp_path / "notes/out.md"]
    # Dynamic write target fails closed (falls back to scanning path words).
    cmd_dyn = 'python -c \'import sys; open(sys.argv[1], "w").write("docs/generated/files.md")\''
    assert (tmp_path / "docs/generated/files.md") in written_paths(cmd_dyn, tmp_path)


def test_powershell_and_external_python_writes_do_not_false_alarm(tmp_path):
    """Telemetry regressions: PowerShell Set-Location/$var, Path.with_name, TemporaryDirectory, external loops, and globs."""
    # 1. PowerShell Set-Location updates cwd so writes outside the repo resolve there, not inside cwd.
    other = tmp_path / "other"
    other.mkdir()
    assert written_paths(f"Set-Location {other}\necho hi > docs/INDEX.md", tmp_path) == [other / "docs/INDEX.md"]

    # 2. PowerShell `& "python.exe" -c` with Path.with_name resolves external target without flagging repo root.
    ext = (tmp_path / "ext_scratch").resolve()
    cmd_with_name = (
        f'& "python.exe" -c "from pathlib import Path; p = Path(r\'{ext}/in.md\'); '
        'out = p.with_name(\'out.md\'); out.write_text(\'ok\')"'
    )
    assert [p.resolve() for p in written_paths(cmd_with_name, tmp_path / "repo")] == [(ext / "out.md").resolve()]

    # 3. tempfile.TemporaryDirectory writes resolve outside repo.
    cmd_tmp = 'python -c "import tempfile; from pathlib import Path\nwith tempfile.TemporaryDirectory() as td:\n    (Path(td) / \'proposal.md\').write_text(\'x\')"'
    assert all(tmp_path not in p.parents for p in written_paths(cmd_tmp, tmp_path))

    # 4. External absolute base with dynamic loop filename stays outside repo without scraping read-only strings.
    cmd_loop = (
        f'python -c "from pathlib import Path; out = Path(r\'{ext}\');\n'
        'for fn in [\'a/b.md\']:\n    (out / fn).write_text(\'docs/generated/files.md\')"'
    )
    assert all((tmp_path / "repo") not in p.parents for p in written_paths(cmd_loop, tmp_path / "repo"))

    # 5. PowerShell `$base = "..."` expands inside double-quoted `python -c` and globs like `*/proposal.md` are ignored.
    cmd_ps = f'$base = "{ext}"\npython -c "from pathlib import Path; (Path(r\'$base\') / \'note.md\').write_text(\'docs/generated/files.md\')"'
    assert [p.resolve() for p in written_paths(cmd_ps, tmp_path / "repo")] == [(ext / "note.md").resolve()]
    assert written_paths('python -c "open(x, \'w\').write(\'*/proposal.md\')"', tmp_path) == []

    # 6. Repo-internal absolute base with dynamic loop filename fails closed (catches docs/INDEX.md, never bypasses edit_guard).
    repo = (tmp_path / "repo_in").resolve()
    repo.mkdir(exist_ok=True)
    cmd_in = f'python -c "from pathlib import Path\nfor f in [\'docs/INDEX.md\']: (Path(r\'{repo}\') / f).write_text(\'x\')"'
    assert (repo / "docs/INDEX.md") in [p.resolve() for p in written_paths(cmd_in, repo)]

    # 7. PowerShell `@'...'@` inline Python here-strings resolve external targets without false-alarming on basenames,
    #    while still blocking repo-internal writes.
    cmd_ps_ext = f"@'\nfrom pathlib import Path\nPath(r'{ext}/LICENSE.md').write_text('ok')\n'@ | python -"
    assert [p.resolve() for p in written_paths(cmd_ps_ext, repo)] == [(ext / "LICENSE.md").resolve()]
    cmd_ps_in = "@'\nfrom pathlib import Path\nPath('docs/INDEX.md').write_text('x')\n'@ | python -"
    assert (repo / "docs/INDEX.md") in [p.resolve() for p in written_paths(cmd_ps_in, repo)]


def test_shell_targets_and_readonly_catch_awk_find_sed_git_diff_and_heredocs(tmp_path):
    from lockstep.plumbing.hook_io import is_readonly_shell

    assert not is_readonly_shell("git diff --output=docs/INDEX.md")
    assert not is_readonly_shell("awk -i inplace '{print}' docs/INDEX.md")
    assert not is_readonly_shell("find . -fprint docs/INDEX.md")
    assert not is_readonly_shell("sed -n 'w docs/INDEX.md' README.md")
    assert (tmp_path / "docs/INDEX.md") in [p.resolve() for p in written_paths("find . -fprint docs/INDEX.md", tmp_path)]
    assert (tmp_path / "docs/INDEX.md") in [p.resolve() for p in written_paths("sed -n 'w docs/INDEX.md' README.md", tmp_path)]
    assert (tmp_path / "docs/INDEX.md") in [p.resolve() for p in written_paths("python3 <<'PY'\nopen('docs/INDEX.md','w').write('x')\nPY", tmp_path)]

