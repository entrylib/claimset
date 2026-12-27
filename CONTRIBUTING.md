# Contributing

The rules for changing this repository, for people and agents alike, are in [`AGENTS.md`](AGENTS.md): the specifications first, published entries readable for good (the baseline is v0.60; earlier files are read by `claimset.legacy`), and a test for every validator rule.

## Changing the format or the lab

Changes to the format and the lab are collected in [`spec/NEXT.md`](spec/NEXT.md), each with the study that prompted it, and released in batches; the rule is in [`AGENTS.md`](AGENTS.md), *Changing the format or the lab*. Bugs are fixed at once.

## What is where

| Path | Contents |
|---|---|
| `spec/` | The claimset, lab record and revision specifications, and the extensions (normative) |
| `src/claimset/` | The `claimset` Python package and command-line tool |
| `skills/` | The agent skills: their texts, which use the installed package and bundle no copy of it |
| `for-agents/` | What `claimset guide` prints and `claimset init` writes for coding agents: one template for all of them |
| `.claude-plugin/`, `gemini-extension.json` | The repository as a Claude Code plugin and a Gemini CLI extension; written by `tools/sync_skills.py` from `claimset.agents.plugins` |
| `docs/` | How to use the tools |
| `examples/` | Valid example claimsets |
| `tests/` | The test suite; `tests/files/` holds valid files of the current version, `tests/legacy/` a file of every earlier version with its reading view |
| `tools/` | Maintenance scripts |

## Working on it

- The specifications in `spec/` are the source of truth; the validator implements them and the tests check both.
- After changing the validator, a specification, an example or a template in `for-agents/`, run `python3 tools/sync_skills.py` to update the copies in the skills and the package.
- Run the tests with `python3 -m unittest discover -s tests`.

## Releasing

In two stages:

1. Set the version in `pyproject.toml` and `src/claimset/__init__.py` and merge. Then run the `build` workflow by hand on `main` (Actions > build > Run workflow): it runs the tests, builds the sdist and wheel, tries the wheel in a clean environment and drafts the GitHub release `v<version>` for that commit, with both files attached. Run again while it is a draft, it replaces the draft; a published version is never rebuilt.
2. Review the draft and publish it. Publishing creates the tag `v<version>` on the commit that was built, and the `release` workflow checks that the files are the ones `build` made from that commit and uploads them to PyPI by trusted publishing (no token; set up once on PyPI and as a `pypi` environment on GitHub, see `.github/workflows/release.yml`).

## Planned work

Planned work is tracked in [issues labelled `roadmap`](https://github.com/entrylib/claimset/issues?q=is%3Aissue+label%3Aroadmap).
