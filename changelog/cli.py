"""Command-line interface for changelog."""

from __future__ import annotations

import argparse
import sys

from .core import build_changelog


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="changelog",
        description="Generate CHANGELOG.md from git history.",
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Path to the git repository (default: current directory).",
    )
    parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Write the changelog to FILE instead of stdout.",
    )
    parser.add_argument(
        "--title",
        default="Changelog",
        help="Heading for the generated document (default: Changelog).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="changelog 1.0.0",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = build_changelog(args.repo, title=args.title)
    except RuntimeError as exc:
        print(f"changelog: error: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError:
        print(f"changelog: error: not a git repository: {args.repo}", file=sys.stderr)
        return 1

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
