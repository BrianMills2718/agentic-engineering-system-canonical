"""Behavior 3.1: cog copies the plan's text into the docstring, word for word (7.1 is tests/test_parent_text.py)."""


def test_docstring_holds_the_plan_text_word_for_word(planned):
    text = (planned / "src/greeter/__init__.py").read_text()
    for piece in ['NI-001: greet(name) returns "Hello, <name>!".', "SC-001: greet greets the name it is given.",
                  'Disproved if: greet("Ada") returns anything other than "Hello, Ada!".',
                  "Proven by: VS-GREET (tests/test_greet.py)"]:
        assert piece in text, piece


def test_render_leaves_blank_line_after_signature_ending_in_bracket():
    """Issue #1134: keep a blank line before `[[[end]]]` when a signature ends in `]` so Markdown does not parse a link."""
    from lockstep.cogtext import render

    layout_ctx = {
        "source": "lockstep.yaml",
        "implements": ["core/thing"],
        "requirements": [("core/thing", "The system SHALL do a thing.")],
        "tests": ["tests/test_core.py"],
        "subject": {"id": "src/a.py", "exports": ["refs(path: Path) -> set[str]"]},
    }
    layout_lines = render(layout_ctx)
    assert layout_lines[-2:] == ["  refs(path: Path) -> set[str]", ""]

    legacy_ctx = {
        "subject": {"id": "ART-X", "exports": ["refs(path: Path) -> set[str]"]},
        "normative_items": [],
        "success_criteria": [],
        "verification_subjects": [],
    }
    legacy_lines = render(legacy_ctx)
    assert legacy_lines[-2:] == ["  refs(path: Path) -> set[str]", ""]
