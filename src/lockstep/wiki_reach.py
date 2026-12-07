"""Check every page of a generated wiki is within two links of its front page, each link with a summary.

Implements: lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages

Requirement text (generated):
    lockstep-checks/project-check-fails-on-stale-or-unreachable-wiki-pages: `lockstep check project
        --check` SHALL name each `generated/wiki/` page that differs from what would be written, and
        SHALL exit 1. It SHALL also report each generated page that is more than two links from the
        index or whose link has no summary beside it, and exit 1.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

LINK = re.compile(r"\[([^\]\n]*)\]\(([^)\s]+)\)")  # Markdown link syntax, not prose
NOT_SUMMARY = " \t-*|:;,.()—–0123456789"


def _links(pages: dict[str, str]) -> list[tuple[str, str, bool]]:
    """(page, linked page, has a summary) for every link from one wiki page to another."""
    out = []
    for src, text in pages.items():
        for line in text.splitlines():
            for m in LINK.finditer(line):
                href = m.group(2).split("#", 1)[0]
                if not href or "://" in href or href.startswith("mailto:") or not href.endswith(".md"):
                    continue
                dest = posixpath.normpath(posixpath.join(posixpath.dirname(src), href))
                if dest.startswith("../"):
                    continue
                rest = LINK.sub("", line).strip(NOT_SUMMARY)
                out.append((src, dest, bool(rest)))
    return out


def reach_problems(pages: dict[str, str], front: str = "index.md") -> list[str]:
    """One plain-words problem per page too deep or unreached, broken link, and link with no summary."""
    links = _links(pages)
    problems = [f"{src} links to {dest}, which the wiki does not have." for src, dest, _ in links if dest not in pages]
    problems += [f"{src} links to {dest} with no summary beside the link: say what the page holds on the "
                 "link's own line." for src, dest, summary in links if not summary and dest in pages]
    depth = {front: 0} if front in pages else {}
    parent: dict[str, str] = {}
    frontier = list(depth)
    while frontier:
        nxt = []
        for page in frontier:
            for src, dest, _ in links:
                if src == page and dest in pages and dest not in depth:
                    depth[dest] = depth[page] + 1
                    parent[dest] = page
                    nxt.append(dest)
        frontier = nxt
    for page in sorted(pages):
        if page not in depth:
            problems.append(f"{page} is not reached from {front} by any chain of links. No chain of links exists.")
        elif depth[page] > 2:
            chain = [page]
            while chain[-1] != front:
                chain.append(parent[chain[-1]])
            problems.append(f"{page} is {depth[page]} links from {front}; every page must be within two. "
                            f"Shortest chain: {' -> '.join(reversed(chain))}.")
    return problems


def main(argv: list[str] | None = None) -> int:
    """`python -m lockstep.wiki_reach [--root DIR]`: check generated wiki reachability; exit 1 if any problems."""
    from lockstep.layout_plan import has_layout
    from lockstep.layout_wiki import enabled as wiki_enabled

    ap = argparse.ArgumentParser(prog="lockstep.wiki_reach", description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--package", default="src", help="retained for CLI compatibility")
    args = ap.parse_args(argv)
    if has_layout(args.root) or wiki_enabled(args.root):
        from lockstep.checks.project import wiki_problems

        problems = wiki_problems(args.root)
        for p in problems:
            print(p)
        print(f"wiki_reach: layout problems={len(problems)}")
        return 1 if problems else 0
    print(f"no layout or generated_wiki in lockstep.yaml at {args.root}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
