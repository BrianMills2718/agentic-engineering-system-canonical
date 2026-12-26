"""`lockstep check maintainability`: only findings this branch adds fail; old ones never do; off unless switched on."""
import json
import subprocess
from pathlib import Path

import pytest

from lockstep.checks_domain import check_maintainability as m
from lockstep.checks_cli import run as run_check


GIT = ["-c", "user.name=t", "-c", "user.email=t@t"]

COMPLEX = """def busy(a):
    if a == 1:
        return 1
    if a == 2:
        return 2
    if a == 3:
        return 3
    if a == 4:
        return 4
    if a == 5:
        return 5
    if a == 6:
        return 6
    if a == 7:
        return 7
    if a == 8:
        return 8
    if a == 9:
        return 9
    if a == 10:
        return 10
    return 0
"""

BLOCK = "".join(f"    total = total + value * {i} - offset_{i}\n" for i in range(10))
DUPLICATED = f"def first(value):\n    total = 0\n{BLOCK}    return total\n"
COPY = f"def second(value):\n    total = 0\n{BLOCK}    return total\n"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *GIT, *args], check=True, capture_output=True)


def repo(tmp_path, files):
    root = tmp_path / "r"
    (root / "src").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for name, text in files.items():
        (root / name).write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "checkout", "-qb", "work")
    return root


def run(root, capsys, **kw):
    code = m.main(["--repo", str(root), "--base", "main", *sum(([f"--{k}", str(v)] for k, v in kw.items()), [])])
    return code, capsys.readouterr().out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_new_blind_except_fails(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": "def f():\n    return 1\n"})
    (root / "src/a.py").write_text("def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n")
    code, out = run(root, capsys)
    assert code == 1 and "BLE001" in out and "RESULT maintainability new=1" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_old_blind_except_moved_by_unrelated_edit_passes(tmp_path, capsys):
    old = "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n"
    root = repo(tmp_path, {"src/a.py": old})
    (root / "src/a.py").write_text("X = 1\n\n\n" + old)
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_body_edit_raising_complexity_fails(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": COMPLEX})
    (root / "src/a.py").write_text(COMPLEX.replace("    return 0\n", "    if a == 11:\n        return 11\n    return 0\n"))
    code, out = run(root, capsys)
    assert code == 1 and "C901" in out and "busy" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_unrelated_edit_in_complex_function_passes(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": COMPLEX})
    (root / "src/a.py").write_text(COMPLEX.replace("return 5\n", "return 5  # five\n"))
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_lowering_complexity_passes(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": COMPLEX.replace("    return 0\n", "    if a == 11:\n        return 11\n    return 0\n")})
    (root / "src/a.py").write_text(COMPLEX)
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_renamed_file_keeps_its_old_findings(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": COMPLEX})
    git(root, "mv", "src/a.py", "src/b.py")
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_new_duplicate_block_fails(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": DUPLICATED, "src/b.py": "def g():\n    return 1\n"})
    (root / "src/b.py").write_text(COPY)
    code, out = run(root, capsys)
    assert code == 1 and "duplicate" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_existing_duplicate_passes(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": DUPLICATED, "src/b.py": COPY})
    (root / "src/b.py").write_text(COPY + "\n\nY = 2\n")
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_large_file_growing_fails_and_shrinking_passes(tmp_path, capsys):
    body = "".join(f"V{i} = {i}\n" for i in range(30))
    root = repo(tmp_path, {"src/big.py": body})
    (root / "src/big.py").write_text(body + "V_NEW = 1\n")
    code, out = run(root, capsys, **{"max-lines": 20})
    assert code == 1 and "file-growth src/big.py" in out
    (root / "src/big.py").write_text(body[: body.index("V29")])
    code, out = run(root, capsys, **{"max-lines": 20})
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_untracked_new_file_is_read(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": "A = 1\n"})
    (root / "src/new.py").write_text("def f():\n    try:\n        pass\n    except Exception:\n        pass\n")
    code, out = run(root, capsys)
    assert code == 1 and "src/new.py" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_missing_base_is_skipped(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": "A = 1\n"})
    code = m.main(["--repo", str(root), "--base", "no-such-branch"])
    out = capsys.readouterr().out
    assert code == 0 and "skipped=base-missing" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_no_python_change_skips_the_tools(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": "A = 1\n", "notes.txt": "x"})
    (root / "notes.txt").write_text("y")
    code, out = run(root, capsys)
    assert code == 0 and "skipped=no-python-change" in out


def _cache_files(root):
    return list((root / ".git" / "maintainability-ratchet").glob("*.json"))


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_ruff_failure_fails_closed_and_caches_nothing(tmp_path, capsys, monkeypatch):
    root = repo(tmp_path, {"src/a.py": "A = 1\n", "src/b.py": "B = 1\n"})
    (root / "src/a.py").write_text("A = 2\n")
    monkeypatch.setattr(m, "RUFF", ["false"])
    code, out = run(root, capsys)
    assert code == 2 and "tool-failed" in out and not _cache_files(root)


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_rename_inside_a_package_keeps_old_duplicates(tmp_path, capsys):
    root = tmp_path / "r"
    (root / "src/pkg").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for name, text in {"src/pkg/__init__.py": "", "src/pkg/one.py": DUPLICATED, "src/pkg/two.py": COPY}.items():
        (root / name).write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "checkout", "-qb", "work")
    git(root, "mv", "src/pkg/two.py", "src/pkg/three.py")
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_old_finding_moved_to_another_file_passes(tmp_path, capsys):
    blind = "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n"
    root = repo(tmp_path, {"src/a.py": blind + "\n\n" + COMPLEX, "src/helpers.py": "H = 1\n"})
    (root / "src/a.py").write_text("A = 1\n")
    (root / "src/helpers.py").write_text("H = 1\n\n\n" + blind + "\n\n" + COMPLEX)
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_damaged_cache_is_recomputed(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": "A = 1\n", "src/b.py": "B = 1\n"})
    (root / "src/a.py").write_text("A = 2\n")
    assert run(root, capsys)[0] == 0
    [cached] = _cache_files(root)
    cached.write_text("{half")
    code, out = run(root, capsys)
    assert code == 0, out
    assert json.loads(cached.read_text())["dup"] == {}


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_third_copy_of_an_existing_duplicate_fails(tmp_path, capsys):
    root = repo(tmp_path, {"src/a.py": DUPLICATED, "src/b.py": COPY})
    (root / "src/c.py").write_text(COPY.replace("def second(", "def third("))
    code, out = run(root, capsys)
    assert code == 1 and "duplicate code" in out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_same_docstring_text_in_a_new_file_is_not_duplicate_code(tmp_path, capsys):
    doc = '"""' + "".join(f"Requirement line {i} copied from the plan.\n" for i in range(12)) + '"""\n'
    root = repo(tmp_path, {"src/a.py": doc + "A = 1\n"})
    (root / "src/b.py").write_text(doc + "B = 2\n")
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-only-findings-the-branch-adds-fail", existing=True)  # moved unchanged from scripts/maintainability_ratchet.py
def test_shared_multi_line_import_is_not_duplicate_code(tmp_path, capsys):
    names = "".join(f"    Name{i},\n" for i in range(8))
    root = repo(tmp_path, {"src/a.py": f"from .records import (\n{names})\n\nA = Name1\n"})
    (root / "src/b.py").write_text(f"from .records import (\n{names})\n\nB = Name2\n")
    code, out = run(root, capsys)
    assert code == 0, out


@pytest.mark.req("check-maintainability/maintainability-blocks-by-default-and-skips-when-set-to-off")
def test_blocks_by_default_with_500_line_cap_and_skips_when_off(tmp_path, capsys):
    base_big = "".join(f"x_{i} = {i}\n" for i in range(501))
    root = repo(tmp_path, {"src/a.py": "def ok():\n    return 1\n", "src/big.py": base_big})
    (root / "src/a.py").write_text("def ok():\n    try:\n        return 1\n    except Exception:\n        pass\n")
    (root / "src/big.py").write_text(base_big + "x_501 = 501\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 1
    out = capsys.readouterr().out
    assert "file-growth src/big.py: 502 lines, over 500" in out and "RESULT maintainability new=" in out
    (root / "lockstep.yaml").write_text("checks:\n  maintainability: off\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 0
    assert "maintainability: skipped (off)" in capsys.readouterr().out


@pytest.mark.req("check-maintainability/max-prod-lines-blocks-growth-over-budget-and-allows-trimming")
def test_max_prod_lines_blocks_growth_over_budget_and_allows_trimming(tmp_path, capsys):
    base_src = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\n"
    root = repo(tmp_path, {
        "src/a.py": base_src,
        "lockstep.yaml": "checks:\n  maintainability: block\nmaintainability:\n  max_prod_lines: 4\n",
    })
    (root / "src/a.py").write_text(base_src + "g = 7\n")
    # Without total_mode the total refuses; `total_mode: report` makes it only report (Brian, 2026-12-10, "Option B").
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 1
    out = capsys.readouterr().out
    assert "budget-exceeded prod-lines: 7 lines, over max_prod_lines 4 (base 6)" in out
    (root / "lockstep.yaml").write_text("checks:\n  maintainability: block\nmaintainability:\n  total_mode: report\n"
                                        "  max_prod_lines: 4\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 0
    assert "report: budget-exceeded prod-lines: 7 lines" in capsys.readouterr().out
    # Trimming lines toward the budget is allowed even while still above max_prod_lines.
    (root / "src/a.py").write_text("a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 0
    assert "RESULT maintainability new=0" in capsys.readouterr().out
    # Invalid max_prod_lines exits 2 as a configuration error.
    (root / "lockstep.yaml").write_text("checks:\n  maintainability: block\nmaintainability:\n  max_prod_lines: 0\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 2
    (root / "lockstep.yaml").write_text("maintainability:\n  total_mode: sometimes\n")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 2
    capsys.readouterr()


@pytest.mark.req("check-maintainability/generated-docstring-requirement-blocks-do-not-consume-line-budgets")
def test_generated_docstring_requirement_blocks_do_not_consume_line_budgets(tmp_path, capsys):
    base_big = '"""Big module.\n\nImplements: core/a\n"""\n' + "".join(f"x_{i} = {i}\n" for i in range(498))
    root = repo(tmp_path, {
        "src/big.py": base_big,
        "lockstep.yaml": "checks:\n  maintainability: block\nmaintainability:\n  max_prod_lines: 502\n",
    })
    generated = (
        '"""Big module.\n\nImplements: core/a\n\n'
        'Requirement text (generated):\n'
        '    core/a: Line one of generated requirement statement.\n'
        '        Line two of generated requirement statement.\n'
        '        Line three of generated requirement statement.\n'
        '        Line four of generated requirement statement.\n'
        '"""\n'
    ) + "".join(f"x_{i} = {i}\n" for i in range(498))
    (root / "src/big.py").write_text(generated)
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 0
    out = capsys.readouterr().out
    assert "RESULT maintainability new=0" in out, out


@pytest.mark.req("check-layout/importing-lockstep-cli-loads-no-legacy-agentic-engineering-system-module")
def test_importing_lockstep_cli_loads_no_legacy_agentic_engineering_system_module():
    import subprocess
    import sys
    proc = subprocess.run(
        [sys.executable, "-c", "import lockstep.cli, sys; assert 'agentic_engineering_system' not in sys.modules"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.req("check-maintainability/add-on-folders-get-their-own-budget")
def test_add_on_folders_get_their_own_budget(tmp_path, capsys):
    config = ("checks:\n  maintainability: block\nmaintainability:\n  total_mode: block\n  max_prod_lines: 4\n"
              "  addons:\n    root: src/addons\n    max_prod_lines: 3\n")
    root = repo(tmp_path, {"src/a.py": "a = 1\nb = 2\nc = 3\nd = 4\n", "lockstep.yaml": config})
    addon = root / "src/addons/one/run.py"
    addon.parent.mkdir(parents=True)
    addon.write_text("x = 1\ny = 2\nz = 3\n")
    args = ["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]
    assert run_check(args) == 0
    capsys.readouterr()
    addon.write_text("x = 1\ny = 2\nz = 3\nw = 4\n")
    assert run_check(args) == 1
    assert "budget-exceeded add-on src/addons/one: 4 lines, over max_prod_lines 3 (base 0)" in capsys.readouterr().out
    # The add-on limit has its own mode: it still refuses when the total only reports, until `addons.mode: report`.
    (root / "lockstep.yaml").write_text(config.replace("total_mode: block", "total_mode: report"))
    assert run_check(args) == 1
    capsys.readouterr()
    (root / "lockstep.yaml").write_text(config.replace("total_mode: block", "total_mode: report") + "    mode: report\n")
    assert run_check(args) == 0
    assert "report: budget-exceeded add-on src/addons/one: 4 lines" in capsys.readouterr().out
    (root / "lockstep.yaml").write_text(config.replace("src/addons", "addons"))  # one level deep: a configuration error
    assert run_check(args) == 2
    capsys.readouterr()

    # Over-budget base with zero growth (`head == base > max_prod_lines`) passes (aligned with ship_sprawl grow=1).
    (root / "lockstep.yaml").write_text("schema: lockstep.side.v1\nmaintainability:\n  max_prod_lines: 1\n  total_mode: block\n")
    (root / "src" / "a.py").write_text("a = 1\nb = 2\n")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "over budget base")
    assert run_check(["maintainability", "--repo", str(root), "--base", "HEAD", "--folders", "src"]) == 0
    capsys.readouterr()


@pytest.mark.req("check-maintainability/banned-imports-blocks-unallowlisted-domain-imports-and-rejects-invalid-config")
def test_banned_imports_blocks_unallowlisted_domain_imports_and_rejects_invalid_config(tmp_path, capsys):
    cfg = (
        "checks:\n  maintainability: block\n"
        "maintainability:\n  banned_imports:\n"
        "    - folders: [src/domain]\n"
        "      modules: [yaml]\n"
        "      allow: [src/domain/legacy.py]\n"
        "      reason: use shared config plumbing\n"
    )
    root = tmp_path / "r"
    (root / "src/domain").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "lockstep.yaml").write_text(cfg, encoding="utf-8")
    (root / "src/domain/legacy.py").write_text("import yaml\nX = yaml\n", encoding="utf-8")
    (root / "src/domain/new_mod.py").write_text("A = 1\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "checkout", "-qb", "work")

    # Allowlisted legacy file passes; unallowlisted import yaml fails with reason.
    (root / "src/domain/new_mod.py").write_text("import yaml\nA = yaml\n", encoding="utf-8")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 1
    out = capsys.readouterr().out
    assert "banned-import src/domain/new_mod.py imports yaml (use shared config plumbing)" in out
    assert "legacy.py" not in out

    # Removing the offending import passes again.
    (root / "src/domain/new_mod.py").write_text("A = 2\n", encoding="utf-8")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 0
    capsys.readouterr()

    # Tightening lockstep.yaml `allow: []` fails even with zero Python changes!
    (root / "src/domain/new_mod.py").write_text("A = 1\n", encoding="utf-8")
    (root / "lockstep.yaml").write_text(cfg.replace("allow: [src/domain/legacy.py]", "allow: []"), encoding="utf-8")
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 1
    assert "banned-import src/domain/legacy.py imports yaml" in capsys.readouterr().out

    # Invalid banned_imports configuration exits 2.
    (root / "lockstep.yaml").write_text(
        "maintainability:\n  banned_imports:\n    - folders: [src/domain]\n      modules: [yaml]\n      bogus: true\n",
        encoding="utf-8",
    )
    assert run_check(["maintainability", "--repo", str(root), "--base", "main", "--folders", "src"]) == 2
    capsys.readouterr()
