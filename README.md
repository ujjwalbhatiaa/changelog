# changelog

Generate a clean `CHANGELOG.md` from your git history — no manual editing, no
missed releases.

`changelog` reads `git log`, groups commits by
[conventional-commit](https://www.conventionalcommits.org/) type
(`feat`, `fix`, `docs`, …), and splits them into version sections using your
git tags. Commits newer than the latest tag land under **Unreleased**.

Pure Python standard library — no dependencies, no install step needed to try
it.

## Example output

```markdown
# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased] - 2026-12-10

### Features

- **cli:** add --output flag (a1b2c3d)

### Documentation

- refresh readme (e4f5a6b)

## [v0.1.0] - 2026-12-09

### Features

- initial feature (c7d8e9f)

### Bug Fixes

- fix the bug (b2c3d4e)
```

## Installation

```bash
pip install .
```

This installs the `changelog` command. Or run it straight from a checkout
with no install step:

```bash
python3 -m changelog --repo /path/to/repo
```

## Usage

```bash
# Print the changelog for the current repo
changelog

# Changelog for another repo
changelog --repo ~/projects/my-app

# Write it to a file
changelog --repo ~/projects/my-app --output CHANGELOG.md

# Custom document title
changelog --title "My App — Changelog"
```

### Options

| Flag | Description |
| --- | --- |
| `--repo PATH` | Path to the git repository (default: current directory) |
| `--output, -o FILE` | Write to FILE instead of stdout |
| `--title TEXT` | Heading for the document (default: `Changelog`) |
| `--version` | Print the version and exit |

## How commits are grouped

| Commit type | Changelog section |
| --- | --- |
| `feat` | Features |
| `fix` | Bug Fixes |
| `docs` | Documentation |
| `style` | Styles |
| `refactor` | Refactoring |
| `perf` | Performance |
| `test` | Tests |
| `build` | Build System |
| `ci` | Continuous Integration |
| `chore` | Chores |
| `revert` | Reverts |

Commits that are not conventional commits, and types outside the table,
go under **Other Changes**. A commit marked breaking — `feat(api)!: …` or a
`BREAKING CHANGE:` footer — is listed first, under **Breaking Changes**.

Scopes are kept: `feat(parser): add JSON output` renders as
**parser:** add JSON output under Features.

## Version sections

A commit belongs to the newest tag at or before it in history; anything
newer than every tag is **Unreleased**. Tag early and often — `git tag v0.2.0`
is all it takes to close out a release section.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers conventional-commit parsing, section ordering, version
assignment, Markdown rendering, and end-to-end generation against a real
temporary git repository (created under the system temp directory during
the run).

## License

MIT — see [LICENSE](LICENSE).
