"""Tests for changelog.

Run with:  python3 -m unittest discover -s tests -v
"""

import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from changelog.core import (
    Commit,
    assign_versions,
    build_changelog,
    group_commits,
    parse_conventional,
    render_markdown,
)


def make_commit(sha, subject, date="2026-12-10", author="Ujjwal Bhatia", body=""):
    ctype, scope, clean, breaking = parse_conventional(
        subject + ("\n" + body if body else "")
    )
    return Commit(
        sha=sha, author=author, date=date, subject=clean,
        body=body, type=ctype, scope=scope, breaking=breaking,
    )


class TestParseConventional(unittest.TestCase):
    def test_feat_with_scope(self):
        self.assertEqual(
            parse_conventional("feat(parser): add JSON output"),
            ("feat", "parser", "add JSON output", False),
        )

    def test_fix_without_scope(self):
        self.assertEqual(
            parse_conventional("fix: handle empty input"),
            ("fix", "", "handle empty input", False),
        )

    def test_breaking_bang(self):
        self.assertEqual(
            parse_conventional("feat(api)!: drop v1 endpoint"),
            ("feat", "api", "drop v1 endpoint", True),
        )

    def test_breaking_footer(self):
        self.assertEqual(
            parse_conventional(
                "refactor: rename module\n\nBREAKING CHANGE: old import path removed"
            ),
            ("refactor", "", "rename module", True),
        )

    def test_non_conventional(self):
        self.assertEqual(
            parse_conventional("WIP: random checkpoint"),
            ("", "", "WIP: random checkpoint", False),
        )

    def test_plain_message(self):
        self.assertEqual(
            parse_conventional("Initial commit"),
            ("", "", "Initial commit", False),
        )


class TestGroupCommits(unittest.TestCase):
    def test_sections_in_canonical_order(self):
        commits = [
            make_commit("a" * 40, "fix: patch crash"),
            make_commit("b" * 40, "feat: add search"),
            make_commit("c" * 40, "docs: update readme"),
            make_commit("d" * 40, "random note"),
        ]
        sections = [name for name, _ in group_commits(commits)]
        self.assertEqual(
            sections, ["Features", "Bug Fixes", "Documentation", "Other Changes"]
        )

    def test_breaking_goes_first(self):
        commits = [
            make_commit("a" * 40, "feat: new thing"),
            make_commit("b" * 40, "feat(core)!: change API"),
        ]
        sections = [name for name, _ in group_commits(commits)]
        self.assertEqual(sections[0], "Breaking Changes")

    def test_unknown_type_is_other(self):
        commits = [make_commit("a" * 40, "wip: something odd")]
        sections = group_commits(commits)
        self.assertEqual(sections[0][0], "Other Changes")


class TestAssignVersions(unittest.TestCase):
    def test_unreleased_before_first_tag(self):
        commits = [
            make_commit("a" * 40, "feat: post-release work"),
            make_commit("b" * 40, "feat: tagged work"),
            make_commit("c" * 40, "fix: old work"),
        ]
        sections = assign_versions(commits, {"v1.0.0": "b" * 40})
        self.assertEqual([name for name, _ in sections], ["Unreleased", "v1.0.0"])
        self.assertEqual(len(sections[0][1]), 1)
        self.assertEqual(len(sections[1][1]), 2)

    def test_no_tags_means_all_unreleased(self):
        commits = [make_commit("a" * 40, "feat: work")]
        sections = assign_versions(commits, {})
        self.assertEqual([name for name, _ in sections], ["Unreleased"])

    def test_multiple_tags(self):
        commits = [
            make_commit("a" * 40, "feat: newest"),
            make_commit("b" * 40, "feat: in v2"),
            make_commit("c" * 40, "feat: in v1"),
        ]
        sections = assign_versions(
            commits, {"v2.0.0": "b" * 40, "v1.0.0": "c" * 40}
        )
        self.assertEqual(
            [name for name, _ in sections], ["Unreleased", "v2.0.0", "v1.0.0"]
        )


class TestRenderMarkdown(unittest.TestCase):
    def test_full_document_shape(self):
        commits = [
            make_commit("abcdef1234567890", "feat(ui): add dark mode"),
            make_commit("1234567890abcdef", "fix: stop crash on empty file"),
        ]
        text = render_markdown([("Unreleased", commits)])
        self.assertIn("# Changelog", text)
        self.assertIn("## [Unreleased]", text)
        self.assertIn("### Features", text)
        self.assertIn("### Bug Fixes", text)
        self.assertIn("**ui:** add dark mode (abcdef1)", text)
        self.assertIn("stop crash on empty file (1234567)", text)

    def test_empty_repo_message(self):
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(
                ["git", "-C", repo, "init", "-q"], check=True, capture_output=True
            )
            self.assertIn("No commits yet", build_changelog(repo))


class TestGitIntegration(unittest.TestCase):
    """End-to-end: build a real temp git repo and generate its changelog."""

    def _git(self, repo, *args):
        subprocess.run(
            ["git", "-C", repo, *args],
            check=True, capture_output=True, text=True,
        )

    def _commit(self, repo, filename, content, message):
        path = os.path.join(repo, filename)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(content + "\n")
        self._git(repo, "add", filename)
        self._git(repo, "commit", "-m", message)

    def test_real_repo_with_tags(self):
        with tempfile.TemporaryDirectory() as repo:
            self._git(repo, "init", "-q")
            self._git(repo, "config", "user.email", "test@example.com")
            self._git(repo, "config", "user.name", "Test User")
            self._commit(repo, "a.txt", "one", "feat: initial feature")
            self._commit(repo, "a.txt", "two", "fix: fix the bug")
            self._git(repo, "tag", "v0.1.0")
            self._commit(repo, "a.txt", "three", "feat(cli): add --output flag")
            self._commit(repo, "a.txt", "four", "docs: refresh readme")

            text = build_changelog(repo)

            self.assertIn("## [Unreleased]", text)
            self.assertIn("## [v0.1.0]", text)
            self.assertIn("add --output flag", text)
            self.assertIn("refresh readme", text)
            self.assertIn("initial feature", text)
            self.assertIn("fix the bug", text)
            # Unreleased section comes before the tagged release.
            self.assertLess(
                text.index("Unreleased"), text.index("v0.1.0")
            )
            # Grouped under the right headings.
            self.assertIn("### Features", text)
            self.assertIn("### Bug Fixes", text)
            self.assertIn("### Documentation", text)

    def test_cli_writes_file(self):
        with tempfile.TemporaryDirectory() as repo:
            self._git(repo, "init", "-q")
            self._git(repo, "config", "user.email", "test@example.com")
            self._git(repo, "config", "user.name", "Test User")
            self._commit(repo, "a.txt", "one", "feat: hello world")
            out = os.path.join(repo, "CHANGELOG.md")
            result = subprocess.run(
                ["python3", "-m", "changelog", "--repo", repo, "--output", out],
                capture_output=True, text=True,
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("hello world", text)
            self.assertIn("## [Unreleased]", text)


if __name__ == "__main__":
    unittest.main()
