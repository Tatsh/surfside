<!-- markdownlint-configure-file {"MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.1/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-24

### Added

- `anthropic-api-key` setting for the chat panel

### Changed

- **Breaking:** secrets are in `secrets.toml` in the same directory as `config.toml`. When
  `config.toml` includes a secret, the server exits with an error that lists the keys to move

## [0.1.0] - 2026-12-23

### Added

- MySQL and MariaDB support with the `mysql` extra
- `surfside-db` command. `surfside-db copy` copies the data to another database, and
  `surfside-db upgrade` updates the tables without starting the server

### Changed

- **Breaking:** keys in `config.toml` use dashes instead of underscores (`database-url` instead of
  `database_url`). The server exits with an error that lists the keys to change

## [0.0.2] - 2026-12-23

### Added

- npm package `surfside` with the web frontend as a standalone Next.js server, published with
  provenance at the same time as the PyPI package. The `surfside-frontend` command starts the
  frontend on `127.0.0.1:3000` (`SURFSIDE_FRONTEND_HOSTNAME` and `SURFSIDE_FRONTEND_PORT` change
  the address)

### Changed

- The server command is `surfside-backend` instead of `surfside-web`
- `yarn build:web` builds a standalone Next.js server instead of a static export in `out/`

### Fixed

- Snap packaging. The Snap app runs `surfside-backend`, the only command of the Python package

## [0.0.1] - 2026-12-23

### Added

- 'Open PRs' column to the generated table, rendered as a Markdown link to the provider pull
  requests (GitHub) or merge requests (GitLab) page when the count is positive, falling back to
  the plain count when zero
- 'Latest release' and 'Commits since' columns to the generated table. The 'Latest release'
  cell renders the latest version-style tag as a Markdown link to the provider release page
  when a release exists, falling back to the tag page otherwise. The 'Commits since' cell
  renders the count of commits on the default branch since the tag as a Markdown link to the
  provider compare page when the count is positive, or as a plain `0` when there are no commits
  ahead of the tag (each rendered as `n/a` when unavailable)
- The 'Forks', 'Stars/Watchers', and 'Open issues' columns now render their counts as Markdown
  links to the provider forks, stargazers (or starrers on GitLab), and issues pages
  respectively when the count is positive, falling back to the plain count when zero. The
  'Open issues' cell still renders `n/a` when the repository has issues disabled
- `__all__` exports to all modules
- Test suite with 100% coverage (`test_dataclasses`, `test_main`, `test_markdown`,
  `test_project`, `test_providers`, `test_session`, `test_utils`)
- `github_username` required field to `SurfsideConfig` for configuring the GitHub username instead
  of relying on a hardcoded value
- `max_concurrent_requests` field to `SurfsideConfig` for capping in-flight HTTP requests
- Async HTTP layer built on `niquests`, `niquests-cache`, and `anyio`, with a shared concurrency
  semaphore, GitHub rate-limit handling (`retry-after`, `x-ratelimit-*` parking and exponential
  backoff for secondary limits), and a 60/min ceiling helper for Read the Docs
- `niquests-mock` and `pytest-asyncio` test dependencies
- `surfside-web` command serving a live web application (FastAPI backend and a Next.js and MUI
  single-page frontend)
  - Live project table with selectable columns, and a grid view
  - Per-project pages with every workflow (including workflows not shown in the table), run
    history, charts, `.wiswa.jsonnet` settings, and recent activity
  - Stats dashboard and activity feed
  - Live updates through server-sent events
  - GitHub webhook receiver and automatic webhook installation on tracked repositories when
    the `public_url` and `webhook_secret` settings are set
  - Sign-in with passkeys or GitHub OAuth. The OAuth token is used for GitHub API requests when
    the linked GitHub account is the tracked account
  - Chat panel backed by Claude, with an option in the account menu to hide the panel
  - SQLite or PostgreSQL (`postgres` extra) storage, with Alembic migrations applied at startup
  - Graceful shutdown on SIGINT or SIGTERM that closes the database
- `-c`/`--config` option to `surfside-web` to select another configuration file
- `ignore_dependabot_failures` setting (default `true`). Failed workflow runs started by Dependabot
  do not count toward failing workflows, the QA and tests conclusions, or the 30-day success rate
- Date column after the Latest release column in the project table, showing the commit date of the
  latest version tag (stored as `latest_release_date`)

### Changed

- Workflows column in the generated table now lists failing workflow names as Markdown list items
  instead of `<br>`-separated HTML, with each failing workflow name rendered as a Markdown link to
  the failed run page on GitHub (falling back to the workflow page or the `/actions` tab when the
  run URL is unavailable)
- Replaced all hardcoded `Tatsh`/`tatsh` references in `dataclasses.py`, `markdown.py`, and
  `utils` with the configurable `github_username` field from `SurfsideConfig`
- Default config generation in `main.py` now produces an empty string placeholder for `str` fields
- Reorganised `utils.py` and `utils_session.py` into the `surfside.utils` package
  (`utils.session`, `utils.todo`)
- Provider, session, and runner code is now fully asynchronous; `main` drives execution with
  `asyncio.run` and shells out to formatters via `anyio.run_process`
- The first refresh stores a row for every new repository from the repository list before
  gathering per-project details. `Project.gathered_at` is empty until the details arrive
- Open pull requests are counted with the pulls endpoint instead of the search API, removing the
  limit of 30 requests a minute that stalled the first refresh
- Project type detection runs concurrently for each page of repositories
- A project that could not be stored is retried at the end of the full refresh
- Coverage and CI success rates are shown with one decimal place
- The activity feed includes merges, closes, and comments by other users on threads involving the
  tracked user in repositories of other owners. Events link to the comment, pull request, or issue
  instead of the repository, and repositories that are not tracked link to GitHub
- `surfside-web` reads every setting from the `[tool.surfside]` table of `config.toml` in the
  user configuration directory (the file with the exception lists). Each key is the former
  environment variable name in lowercase without the `SURFSIDE_` prefix (for example
  `database_url` and `webhook_secret`)
  - Debug logging comes from the `debug` key or `-d`/`--debug`
  - Alembic takes the database URL from `-x database_url=...`
- Renamed the project from ultra-todo to surfside. The distribution and import package are
  `surfside` (`pip install surfside`), and the web command is `surfside-web` (formerly
  `ultra-todo-web`)
  - Configuration is read from the `[tool.surfside]` table of `config.toml` in the `surfside` user
    configuration directory (`~/.config/surfside/config.toml` on Linux)
  - The default SQLite database and the HTTP cache moved to the `surfside` user data and cache
    directories. Move an existing default SQLite database to the new data directory to retain it
  - The session and OAuth state cookies were renamed, and every user signs in again once
  - The development proxy reads `SURFSIDE_API_ORIGIN` (formerly `ULTRA_TODO_API_ORIGIN`)

### Removed

- `TABLE.md`, the `gen-table` command, the `surfside.main` and `surfside.markdown` modules, and
  the Markdown badge and display properties of `Project`, replaced by the web application
- `Provider.all_workflows_successful` and `Provider.get_pages_info`. The results were only shown
  in the generated table
- `checks` module (badge checking and changelog link checking moved to another project)
- `project` module (`project_is_stubs_only` merged into `dataclasses.py`)
- `get_fixed_badges_markdown` from `markdown` module
- `get_fixed_badges_rest` and `_check_uses_bascom` from `utils` module
- `do_extra_checks` environment variable and all extra check logic from `Surfside`
- `badge_exceptions` from `SurfsideConfig`
- `requests` runtime dependency, `requests-mock` test dependency, and `types-requests` dev
  dependency (superseded by `niquests` and `niquests-mock`)
- Support for Python 3.10. Python 3.11 or later is now required
- Every `SURFSIDE_*` environment variable of `surfside-web`, including the variable for
  `--static-dir`, and `SURFSIDE_DATABASE_URL` for Alembic

### Fixed

- Grid view ignoring custom repository social preview images
- Project score being a fraction with fractional Coveralls coverage instead of an integer
- `surfside-web --reload` not configuring logging in the server process. `-d` now also logs SQL
  statements, migrations, and GitHub requests
- `database is locked` failures that lost project data during a refresh. GitHub requests no longer
  run inside a write transaction, and SQLite uses WAL mode with a 30-second busy timeout
- Default config generation in `main.py` where doubled braces (a set around a dict comprehension)
  were incorrectly used instead of single braces (a dict comprehension)
- 'Open issues' column in the generated table now reflects only open issues. On GitHub
  repositories it previously included open pull requests. The `open_issues_count` field of GitHub
  counts both issues and pull requests
- Read the Docs project matching in `gen-table` truncating repository names ending in `.`, `g`,
  `i`, or `t`. The `.git` suffix was stripped as a set of characters instead of as a suffix
- Runs of workflows that GitHub reports as deleted, or that GitHub no longer lists, counting toward
  failing workflows and the QA and tests conclusions, including after a database reset and for a
  new project. A full refresh records a workflow that GitHub no longer lists as deleted
- Project page cards for deleted workflows (reported as deleted by GitHub or no longer listed), and
  runs of deleted workflows counting toward project stats and the stats dashboard (charts, success
  rates, per-project failures, and run totals). Runs of deleted workflows still appear in the recent
  runs table of the project page
- Workflows listed as failing when the latest run succeeded on a push of the latest version tag.
  GitHub reports the tag as the branch of the run, and only runs on the default branch counted

[unreleased]: https://github.com/Tatsh/surfside/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Tatsh/surfside/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Tatsh/surfside/compare/v0.0.2...v0.1.0
[0.0.2]: https://github.com/Tatsh/surfside/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/Tatsh/surfside/releases/tag/v0.0.1
