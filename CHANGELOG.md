<!-- markdownlint-configure-file {"MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.1/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- "Open PRs" column to the generated table, rendered as a Markdown link to the provider pull
  requests (GitHub) or merge requests (GitLab) page when the count is positive, falling back to
  the plain count when zero
- "Latest release" and "Commits since" columns to the generated table. The "Latest release"
  cell renders the latest version-style tag as a Markdown link to the provider release page
  when a release exists, falling back to the tag page otherwise. The "Commits since" cell
  renders the count of commits on the default branch since that tag as a Markdown link to the
  provider compare page when the count is positive, or as a plain `0` when there are no commits
  ahead of the tag (each rendered as `n/a` when unavailable)
- The "Forks", "Stars/Watchers", and "Open issues" columns now render their counts as Markdown
  links to the provider forks, stargazers (or starrers on GitLab), and issues pages
  respectively when the count is positive, falling back to the plain count when zero. The
  "Open issues" cell still renders `n/a` when the repository has issues disabled
- `__all__` exports to all modules
- Comprehensive test suite with 100% coverage (`test_dataclasses`, `test_main`, `test_markdown`,
  `test_project`, `test_providers`, `test_session`, `test_utils`)
- `github_username` required field to `UltraTodoConfig` for configuring the GitHub username instead
  of relying on a hardcoded value
- `max_concurrent_requests` field to `UltraTodoConfig` for capping in-flight HTTP requests
- Async HTTP layer built on `niquests`, `niquests-cache`, and `anyio`, with shared concurrency
  semaphore, GitHub rate-limit handling (`retry-after`, `x-ratelimit-*` parking and exponential
  backoff for secondary limits), and a 60/min ceiling helper for ReadTheDocs
- `niquests-mock` and `pytest-asyncio` test dependencies

### Changed

- Workflows column in the generated table now lists failing workflow names as markdown list items
  instead of `<br>`-separated HTML, with each failing workflow name rendered as a Markdown link to
  the failed run page on GitHub (falling back to the workflow page or the `/actions` tab when the
  run URL is unavailable)
- Replaced all hardcoded `Tatsh`/`tatsh` references in `dataclasses.py`, `markdown.py`, and
  `utils` with the configurable `github_username` field from `UltraTodoConfig`
- Default config generation in `main.py` now produces an empty string placeholder for `str` fields
- Reorganised `utils.py` and `utils_session.py` into the `ultra_todo.utils` package
  (`utils.session`, `utils.todo`)
- Provider, session, and runner code is now fully asynchronous; `main` drives execution with
  `asyncio.run` and shells out to formatters via `anyio.run_process`

### Removed

- `checks` module (badge checking and changelog link checking moved to another project)
- `project` module (`project_is_stubs_only` merged into `dataclasses.py`)
- `get_fixed_badges_markdown` from `markdown` module
- `get_fixed_badges_rest` and `_check_uses_bascom` from `utils` module
- `do_extra_checks` environment variable and all extra check logic from `UltraTodo`
- `badge_exceptions` from `UltraTodoConfig`
- `requests` runtime dependency, `requests-mock` test dependency, and `types-requests` dev
  dependency (superseded by `niquests` + `niquests-mock`)
- Support for Python 3.10. Python 3.11 or later is now required.

### Fixed

- Default config generation in `main.py` where `{{...}}` (set containing a dict comprehension) was
  incorrectly used instead of `{...}` (dict comprehension)
- "Open issues" column in the generated table now reflects only open issues. On GitHub
  repositories it previously included open pull requests, since GitHub's `open_issues_count`
  field counts both issues and pull requests

## [0.0.1] - 2025-00-00

First version.

[unreleased]: https://github.com/Tatsh/ultra-todo/-/compare/v0.0.1...HEAD
