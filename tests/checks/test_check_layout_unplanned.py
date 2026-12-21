"""A file the plan does not declare is reported under governed folders."""

from lockstep.checks_domain.check_layout import unplanned_reason


def test_undeclared_governed_file_is_reported(planned):
    reason = unplanned_reason(planned, "src/greeter/extra.py")
    assert reason and "is not in the plan" in reason and "governed folder src/" in reason


def test_declared_and_ungoverned_files_are_not(proj):
    assert unplanned_reason(proj, "src/greeter/__init__.py") is None
    assert unplanned_reason(proj, "NOTES.md") is None
