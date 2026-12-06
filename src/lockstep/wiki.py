"""`python -m lockstep.wiki`: print the generated layout wiki pages as plain text.

Implements: lockstep-checks/python-m-lockstep-wiki-prints-the-layout-wiki
"""

from __future__ import annotations

import sys
from pathlib import Path

from lockstep.layout_plan import has_layout
from lockstep.layout_wiki import enabled as wiki_enabled, print_wiki


def main() -> int:
    """Print the generated wiki pages for a layout or generated_wiki repository."""
    cwd = Path.cwd()
    if has_layout(cwd) or wiki_enabled(cwd):
        return print_wiki(cwd)
    print("no layout or generated_wiki in lockstep.yaml here", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
