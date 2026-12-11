"""changelog — generate a CHANGELOG.md from git history.

Groups commits by conventional-commit type and under version sections
derived from git tags. Pure Python standard library.
"""

from .core import (
    Commit,
    build_changelog,
    collect_commits,
    collect_tags,
    group_commits,
    parse_conventional,
    render_markdown,
)

__all__ = [
    "Commit",
    "build_changelog",
    "collect_commits",
    "collect_tags",
    "group_commits",
    "parse_conventional",
    "render_markdown",
]

__version__ = "1.0.0"
