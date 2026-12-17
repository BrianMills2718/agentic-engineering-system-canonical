"""Behavior 5.1 (lockstep-guard): the hook judges a shell command by the paths it writes, found the way
code2check's guard finds them (ported from code2-template `src/code2check/guard.py` at 6ce00a9).

The four cases of BrianMills2718/lockstep#111, on the greeter project (planned `src/greeter/__init__.py`,
governed root `src/`), under `guard: {mode: block}` in lockstep.yaml.
"""

from pathlib import Path

import pytest

from lockstep_support import set_guard_mode

from lockstep.hook import decide
from lockstep.shell_targets import written_paths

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


@pytest.mark.req("lockstep-guard/a-heredoc-creating-an-unplanned-file-is-refused")
def test_heredoc_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"cat > {NEW} <<'EOF'\nx = 1\nif a > b:\n    pass\nEOF") == "deny"


@pytest.mark.req("lockstep-guard/an-echo-redirect-creating-an-unplanned-file-is-refused")
def test_echo_redirect_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"echo 'x = 1' > {NEW}") == "deny"


@pytest.mark.req("lockstep-guard/a-python-one-liner-creating-an-unplanned-file-is-refused")
def test_python_one_liner_creating_an_unplanned_file_is_refused(proj, block):
    assert verdict(proj, f"python -c \"open('{NEW}','w').write('x')\"") == "deny"


@pytest.mark.req("lockstep-guard/copying-a-planned-file-out-is-allowed")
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
    from lockstep.shell_targets import segments
    assert segments("python -c \"a; b\" && ls") == ["python -c \"a; b\" ", " ls"]
    assert segments("cat > f <<E\nx > y\nE\nls") == ["cat > f <<E\nx > y", "ls"]


def test_code_that_writes_names_only_its_paths_not_its_keywords():
    assert shell_write_words("python -c \"import os; open('src/a.py','w').write(os.path.join('a','b'))\"") == ["src/a.py"]
    assert shell_write_words("python -c \"open('new.py','w').write('x')\"") == ["new.py"]


def test_quoted_or_commented_heredoc_sed_script_and_shell_vars(tmp_path):
    """Issue #1121 quick wins: ignore `<<` in quotes/comments, drop inline `sed -i` script, skip `$VAR` paths."""
    from lockstep.shell_targets import segments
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
    from lockstep.shell_targets import written_paths
    cmd = "cat > scripts/gen.py <<'EOF'\n# See src/core/model.py\nPath('out.txt').write_text('hi')\nEOF"
    assert written_paths(cmd, tmp_path) == [tmp_path / "scripts/gen.py"]
    # Python heredoc still conservatively scans body (per #1120 fail-closed rule).
    py_cmd = "python3 - <<'EOF'\nopen('src/core/model.py', 'w').write('x')\nEOF"
    assert tmp_path / "src/core/model.py" in written_paths(py_cmd, tmp_path)


def test_process_substitution_and_env_var_write_paths(tmp_path):
    """Issue #1121: detect writes inside `<(...)` / `>(...)` process substitutions and `os.environ` bindings."""
    from lockstep.shell_targets import is_readonly_shell, written_paths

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


_EDITS_YAML = "p = 'lockstep.yaml'\ns = open(p).read()\nopen(p, 'w').write(s.replace('a', 'src/greeter/x.py\\n'))\n"


@pytest.mark.req("lockstep-guard/a-python-script-that-edits-one-file-and-names-others-counts-only-the-file-it-writes")
def test_a_python_script_that_edits_one_file_and_names_others_counts_only_the_file_it_writes(proj, block):
    """Issue #1120: the script writes lockstep.yaml; the planned and unplanned files are only text it writes."""
    script = _EDITS_YAML
    command = f"cd {proj} && python3 - <<'EOF'\n{script}# also names {NEW} and src/greeter/__init__.py\nEOF\ngit diff --stat"
    assert written_paths(command, proj) == [proj / "lockstep.yaml"]
    assert verdict(proj, command) in ("allow", "none")
    pathlib_edit = "python3 - <<'PY'\nfrom pathlib import Path\nfor p in ['a.md', 'b.md']:\n    q = Path('docs') / p\n    q.write_text(q.read_text().replace('x', 'y'))\nPY"
    assert written_paths(pathlib_edit, proj) == [proj / "docs/a.md", proj / "docs/b.md"]
    writes_planned = f"python3 - <<'EOF'\np = 'src/greeter/__init__.py'\nopen(p, 'w').write(open(p).read())\nEOF"
    assert verdict(proj, writes_planned) == "deny"


@pytest.mark.req("lockstep-guard/python-code-the-hook-cannot-vouch-for-keeps-the-every-path-rule")
@pytest.mark.parametrize("script", [
    "import subprocess\nopen('log.txt', 'w').write('')\nsubprocess.run(['cp', 'x', '{new}'])",
    "w = open\nopen('log.txt', 'w').write('')\nw('{new}', 'w')",
    "import os\nopen('log.txt', 'w').write('')\nr = os.remove\nr('{new}')",
    "import os\nopen('log.txt', 'w').write(os.environ['T'])\nopen(os.environ['T'], 'w')\n# {new}",
    "# coding: utf-7\nopen('log.txt', 'w').write('')\n#+AAo-open('{new}','w').write('x')",
    "def save(p):\n    open(p, 'w').write('x')\nsave('{new}')",
    # Round-2 review (2026-12-16): module attribute chains, `from` aliases, typing, methods on the Path class.
    "import shutil\nopen('log.txt', 'w').write('')\nshutil.os.replace('x', '{new}')",
    "import os\nopen('log.txt', 'w').write('')\nos.path.os.replace('x', '{new}')",
    "from pathlib import os as o\nopen('log.txt', 'w').write('')\no.replace('x', '{new}')",
    "from typing import get_type_hints\nopen('log.txt', 'w').write('')\ndef f(a: \"open('{new}', 'w')\"): pass",
    "from pathlib import Path\nPath.open('{new}', 'w').write('1')\nopen('log.txt', 'w').write('')",
    "from pathlib import Path\nopen('log.txt', 'w').write('')\nPath('x').copy('{new}')",
    "import shutil\nopen('log.txt', 'w').write('')\nshutil.copy('x', '{new}')",
])
def test_python_code_the_hook_cannot_vouch_for_keeps_the_every_path_rule(proj, block, script):
    command = f"python3 - <<'EOF'\n{script.format(new=NEW)}\nEOF"
    assert proj / NEW in written_paths(command, proj), script
    assert verdict(proj, command) == "deny", script


@pytest.mark.req("lockstep-guard/python-code-the-hook-cannot-vouch-for-keeps-the-every-path-rule")
@pytest.mark.parametrize("command", [
    "python3 - <<'EOF' | sh\nprint('cp x {new}')\nopen('log.txt', 'w').write('')\nEOF",
    "python3 - <<'EOF'\nopen('r.sh', 'w').write('cp x {new}')\nEOF\nsh r.sh",
    "cat <<1 >/dev/null; python3 - <<'X'\ns = '''\n1\nopen('{new}','w').write('x')  #'''\nopen('log.txt','w').write('')\nX",
    "python3 - <<X\nopen('log.txt','w').write('{new}')\nX",
    "python3 -x - <<'X'\ns = '''\nopen('{new}','w').write('x')  #'''\nopen('log.txt','w').write('')\nX",
    "python3 - <<'X'\r\nopen('log.txt','w').write('{new}')\nX",
    "python3 - <<'X'\nopen('log.txt','w').write('{new}')\nX\ncat x#; cp x {new}",
    "python3 - <<'X'\nopen('log.txt','w').write('{new}')\nX\nsort -o {new} x",
    "python3 - <<'X'\nopen('log.txt','w').write('{new}')\nX\ngit diff --no-index --output={new} x log.txt",
    "python3 - <<'X'\nopen('log.txt','w').write('{new}')\nX\ngit -c diff.external=sh diff",
])
def test_a_command_shaped_otherwise_keeps_the_every_path_rule(proj, block, command):
    command = command.format(new=NEW)
    assert proj / NEW in written_paths(command, proj), command


@pytest.mark.req("lockstep-guard/python-code-the-hook-cannot-vouch-for-keeps-the-every-path-rule")
def test_a_local_module_or_relative_path_entry_keeps_the_every_path_rule(proj, block, monkeypatch):
    command = f"python3 - <<'EOF'\nimport textwrap\nopen('log.txt', 'w').write(textwrap.dedent('{NEW}'))\nEOF"
    assert written_paths(command, proj) == [proj / "log.txt"]
    (proj / "textwrap.py").write_text("def dedent(s):\n    open(s, 'w').write('x')\n")
    assert proj / NEW in written_paths(command, proj)
    (proj / "textwrap.py").unlink()
    monkeypatch.setenv("PATH", "bin:" + __import__("os").environ["PATH"])
    assert proj / NEW in written_paths(command, proj)


@pytest.mark.req("lockstep-guard/a-cd-to-a-folder-the-command-names-in-a-variable-is-followed")
def test_a_cd_to_a_folder_the_command_names_in_a_variable_is_followed(tmp_path):
    other = tmp_path / "other"
    assert written_paths(f"S={other}; mkdir -p $S; cd $S/do && echo x > src/new.py", tmp_path) == [
        other / "do/src/new.py"]
    assert written_paths("cd $UNSET && echo x > src/new.py", tmp_path) == [tmp_path / "src/new.py"]
