"""Side-file validation and unplanned governed-file checks."""

import yaml

from lockstep.plumbing.layout_io import target
from lockstep.plumbing.side_file import side_file_problems
from lockstep.checks_domain.check_layout import unplanned_reason


def _side(proj, extra: dict):
    base = yaml.safe_load((proj / "lockstep.yaml").read_text())
    base.update(extra)
    (proj / "lockstep.yaml").write_text(yaml.safe_dump(base, sort_keys=False))


def test_unlisted_note_outside_governed_folder_is_allowed(proj):
    (proj / "NOTES.md").write_text("notes\n")
    assert unplanned_reason(proj, "NOTES.md") is None


def test_governed_code_still_goes_through_the_plan(proj):
    reason = unplanned_reason(proj, "src/greeter/extra.py")
    assert reason and "no `layout:` row in lockstep.yaml names it" in reason


def test_side_file_problems_are_named(proj):
    _side(proj, {"extra": 1, "fixed": [123]})
    problems = side_file_problems(proj, target(proj))
    text = "\n".join(problems)
    assert "unknown key 'extra'" in text
    assert "fixed must be a list" in text


def test_unreadable_side_file_fails_closed(proj):
    (proj / "lockstep.yaml").write_text("guard: [unclosed\n")
    assert "cannot be checked against the side file" in unplanned_reason(proj, "NOTES.md")
    assert unplanned_reason(proj, "lockstep.yaml") is None


def test_side_file_accepts_docmeta_trace_and_session_start_keys(proj):
    """Q70 regression: top-level keys parsed by config/session_start must pass side_file_problems."""
    _side(proj, {
        "docmeta": {"folders": ["wiki", "docs"], "exclude": ["docs/decisions"]},
        "trace": {"untraced_modules": "warn", "exclude_modules": []},
        "session_start": {"mode": "on", "baseline_docs": ["docs/index.md"]},
    })
    assert side_file_problems(proj, target(proj)) == []
