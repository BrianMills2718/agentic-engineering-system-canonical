"""Where ship finds the project graph: `$PROJECT_GRAPH`, else `planning.project_graph` on the default branch, else the
old default (src/lockstep/checks/project_graph.py)."""

import subprocess
from pathlib import Path

import pytest

import lockstep.checks_domain.project_graph as pg
from lockstep.plumbing.checks_config import ConfigError, planning_modes
from lockstep.plumbing.side_file import side_file_problems


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A clone whose origin's main holds no lockstep.yaml yet; PROJECT_GRAPH unset; the default is a test path."""
    monkeypatch.delenv("PROJECT_GRAPH", raising=False)
    monkeypatch.setattr(pg, "DEFAULT", tmp_path / "default" / "PROJECT_GRAPH.json")
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "remote", "add", "origin", str(remote))
    _git(work, "push", "-q", "origin", "main")
    _git(work, "fetch", "-q", "origin")
    return work


def _on_main(work: Path, text: str) -> None:
    (work / "lockstep.yaml").write_text(text)
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "settings")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "fetch", "-q", "origin")


@pytest.mark.req("project-graph/planning-project-graph-on-the-default-branch-names-the-graph", existing=True)
def test_the_default_branch_setting_names_the_graph(repo, tmp_path):
    _on_main(repo, "planning:\n  project_graph: ~/settings/PROJECT_GRAPH.json\n")
    assert pg.project_graph(repo) == (Path.home() / "settings" / "PROJECT_GRAPH.json", "lockstep.yaml planning.project_graph")


@pytest.mark.req("project-graph/planning-project-graph-on-the-default-branch-names-the-graph", existing=True)
def test_a_branch_cannot_name_its_own_graph(repo):
    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / "lockstep.yaml").write_text("planning:\n  project_graph: /elsewhere/PROJECT_GRAPH.json\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "branch setting")
    assert pg.project_graph(repo) == (pg.DEFAULT, "default")


@pytest.mark.req("project-graph/the-environment-wins-over-lockstep-yaml", existing=True)
def test_the_environment_wins_over_lockstep_yaml(repo, tmp_path, monkeypatch):
    _on_main(repo, "planning:\n  project_graph: ~/settings/PROJECT_GRAPH.json\n")
    monkeypatch.setenv("PROJECT_GRAPH", str(tmp_path / "env" / "PROJECT_GRAPH.json"))
    assert pg.project_graph(repo) == (tmp_path / "env" / "PROJECT_GRAPH.json", "$PROJECT_GRAPH")


@pytest.mark.req("project-graph/with-neither-the-old-default-is-used", existing=True)
def test_with_neither_the_old_default_is_used(repo):
    assert pg.project_graph(repo) == (pg.DEFAULT, "default")
    _on_main(repo, "planning:\n  gate: warn\n")
    assert pg.project_graph(repo) == (pg.DEFAULT, "default")


@pytest.mark.req("project-graph/an-unusable-planning-project-graph-is-refused", existing=True)
@pytest.mark.parametrize("value, phrase", [
    ("git@github.com:o/settings.git", "git address"),
    ("https://example.com/PROJECT_GRAPH.json", "git address"),
    ("settings/PROJECT_GRAPH.json", "relative path"),
    ("~/settings", ".json file"),
    ("''", "must be a path"),
    ("[a, b]", "must be a path"),
])
def test_an_unusable_value_is_refused(repo, value, phrase):
    _on_main(repo, f"planning:\n  project_graph: {value}\n")
    with pytest.raises(ConfigError, match="planning.project_graph") as raised:
        pg.project_graph(repo)
    assert phrase in str(raised.value)


@pytest.mark.req("project-graph/an-unusable-planning-project-graph-is-refused", existing=True)
def test_the_side_file_check_names_an_unusable_value(tmp_path):
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nplanning:\n  project_graph: settings/PROJECT_GRAPH.json\n")
    problems = side_file_problems(tmp_path, {})
    assert any("planning.project_graph" in p and "relative path" in p for p in problems)
    (tmp_path / "lockstep.yaml").write_text(
        "schema: lockstep.side.v1\nplanning:\n  project_graph: ~/settings/PROJECT_GRAPH.json\n")
    assert not any("project_graph" in p for p in side_file_problems(tmp_path, {}))


@pytest.mark.req("project-graph/planning-project-graph-on-the-default-branch-names-the-graph", existing=True)
def test_the_planning_modes_accept_the_key():
    assert planning_modes({"planning": {"project_graph": "~/s/PROJECT_GRAPH.json"}}) == planning_modes({})
