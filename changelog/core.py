"""Core logic for changelog: git parsing, conventional-commit grouping,
and Markdown rendering. No CLI concerns here, so every function is
directly unit-testable without touching a real repository."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field

# Conventional-commit type -> CHANGELOG section heading, in display order.
TYPE_SECTIONS = {
    "feat": "Features",
    "fix": "Bug Fixes",
    "docs": "Documentation",
    "style": "Styles",
    "refactor": "Refactoring",
    "perf": "Performance",
    "test": "Tests",
    "build": "Build System",
    "ci": "Continuous Integration",
    "chore": "Chores",
    "revert": "Reverts",
}

OTHER_SECTION = "Other Changes"
BREAKING_SECTION = "Breaking Changes"

_CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[a-z]+)"
    r"(?:\((?P<scope>[^)]+)\))?"
    r"(?P<breaking>!)?"
    r":\s(?P<subject>.+)$",
    re.DOTALL,
)

# git log field/record separators unlikely to appear in real messages.
_FIELD_SEP = "\x1f"
_RECORD_SEP = "\x1e"


@dataclass
class Commit:
    """One commit, as parsed from `git log`."""

    sha: str
    author: str
    date: str  # YYYY-MM-DD
    subject: str
    body: str = ""
    type: str = ""  # conventional-commit type, "" when not conventional
    scope: str = ""
    breaking: bool = False

    @property
    def short_sha(self) -> str:
        return self.sha[:7]

    @property
    def display_subject(self) -> str:
        """Subject without the `type(scope):` prefix, for grouped listings."""
        if self.type:
            return self.subject
        return self.subject


def parse_conventional(message: str) -> tuple[str, str, str, bool]:
    """Parse a commit message's first line as a conventional commit.

    Returns (type, scope, subject, breaking). When the message is not a
    conventional commit, type and scope are "" and subject is the raw
    first line. A ``!`` before the colon, or a ``BREAKING CHANGE:`` footer
    in the body, marks the commit as breaking.
    """
    lines = message.strip().splitlines()
    first = lines[0] if lines else ""
    body = "\n".join(lines[1:]) if len(lines) > 1 else ""
    match = _CONVENTIONAL_RE.match(first)
    breaking = "BREAKING CHANGE:" in body or "BREAKING-CHANGE:" in body
    if match:
        return (
            match.group("type"),
            match.group("scope") or "",
            match.group("subject").strip(),
            breaking or bool(match.group("breaking")),
        )
    return "", "", first, breaking


def _run_git(repo: str, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed in {repo}: {result.stderr.strip()}"
        )
    return result.stdout


def collect_commits(repo: str) -> list[Commit]:
    """Return all commits in `repo`, newest first."""
    fmt = _FIELD_SEP.join(["%H", "%an", "%ad", "%s", "%b"]) + _RECORD_SEP
    try:
        raw = _run_git(repo, "log", f"--pretty=format:{fmt}", "--date=short")
    except RuntimeError as exc:
        # A repo with no commits yet makes `git log` fail; that is an
        # empty history, not an error.
        if "does not have any commits yet" in str(exc):
            return []
        raise
    commits: list[Commit] = []
    for record in raw.split(_RECORD_SEP):
        record = record.strip("\n")
        if not record.strip():
            continue
        parts = record.split(_FIELD_SEP)
        if len(parts) != 5:
            continue
        sha, author, date, subject, body = parts
        ctype, scope, clean_subject, breaking = parse_conventional(
            subject + ("\n" + body if body.strip() else "")
        )
        commits.append(
            Commit(
                sha=sha,
                author=author,
                date=date,
                subject=clean_subject,
                body=body.strip(),
                type=ctype,
                scope=scope,
                breaking=breaking,
            )
        )
    return commits


def collect_tags(repo: str) -> dict[str, str]:
    """Map tag name -> commit SHA for every tag in `repo`."""
    raw = _run_git(repo, "tag", "--list", "--format=%(refname:short)%09%(objectname)")
    tags: dict[str, str] = {}
    for line in raw.splitlines():
        if "\t" not in line:
            continue
        name, sha = line.split("\t", 1)
        tags[name.strip()] = sha.strip()
    return tags


def assign_versions(
    commits: list[Commit], tags: dict[str, str]
) -> list[tuple[str, list[Commit]]]:
    """Split newest-first `commits` into version sections by tag.

    Walking newest to oldest, a commit starts the section for the first
    tag whose commit is at or before it in history. Commits newer than
    every tag land in "Unreleased". A tag with no commits of its own
    still gets an empty section only if it is the newest tag; otherwise
    empty sections are dropped so the output stays clean.
    """
    sha_to_tag = {sha: name for name, sha in tags.items()}
    sections: list[tuple[str, list[Commit]]] = []
    current_name: str | None = None
    current: list[Commit] = []

    def flush() -> None:
        nonlocal current, current_name
        if current_name is not None:
            sections.append((current_name, current))
        current = []
        current_name = None

    for commit in commits:
        tag = sha_to_tag.get(commit.sha)
        if tag is not None:
            flush()
            current_name = tag
            current = [commit]
        elif current_name is None:
            current_name = "Unreleased"
            current = [commit]
        else:
            current.append(commit)
    flush()
    return sections


def group_commits(commits: list[Commit]) -> list[tuple[str, list[Commit]]]:
    """Group commits into sections, in TYPE_SECTIONS order.

    Breaking changes are listed first in their own section. Unknown
    conventional types and non-conventional commits go under
    "Other Changes".
    """
    grouped: dict[str, list[Commit]] = {}
    for commit in commits:
        if commit.breaking:
            section = BREAKING_SECTION
        elif commit.type in TYPE_SECTIONS:
            section = TYPE_SECTIONS[commit.type]
        else:
            section = OTHER_SECTION
        grouped.setdefault(section, []).append(commit)

    ordered: list[tuple[str, list[Commit]]] = []
    if BREAKING_SECTION in grouped:
        ordered.append((BREAKING_SECTION, grouped.pop(BREAKING_SECTION)))
    for ctype, section in TYPE_SECTIONS.items():
        if section in grouped:
            ordered.append((section, grouped.pop(section)))
    if OTHER_SECTION in grouped:
        ordered.append((OTHER_SECTION, grouped.pop(OTHER_SECTION)))
    # Any leftover (should not happen) appended in insertion order.
    ordered.extend(grouped.items())
    return ordered


def _format_commit(commit: Commit, include_scope: bool = True) -> str:
    subject = commit.subject
    if include_scope and commit.scope:
        subject = f"**{commit.scope}:** {subject}"
    return f"- {subject} ({commit.short_sha})"


def render_section(name: str, commits: list[Commit], date: str = "") -> str:
    """Render one version section (e.g. `## [1.2.0] - 2026-12-01`)."""
    heading = f"## [{name}]"
    if date:
        heading += f" - {date}"
    lines = [heading, ""]
    for section, group in group_commits(commits):
        lines.append(f"### {section}")
        lines.append("")
        lines.extend(_format_commit(c) for c in group)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_markdown(
    sections: list[tuple[str, list[Commit]]],
    title: str = "Changelog",
    intro: str = "All notable changes to this project will be documented in this file.",
) -> str:
    """Render the full CHANGELOG.md document."""
    lines = [f"# {title}", "", intro, ""]
    for name, commits in sections:
        date = commits[0].date if commits else ""
        lines.append(render_section(name, commits, date=date))
    return "\n".join(lines).rstrip() + "\n"


def build_changelog(repo: str, title: str = "Changelog") -> str:
    """Collect a repo's history and render its CHANGELOG.md text."""
    commits = collect_commits(repo)
    if not commits:
        return f"# {title}\n\nNo commits yet.\n"
    tags = collect_tags(repo)
    sections = assign_versions(commits, tags)
    return render_markdown(sections, title=title)
