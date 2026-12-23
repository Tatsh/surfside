# surfside

<!-- WISWA-GENERATED-README:START -->

[![Python versions](https://img.shields.io/pypi/pyversions/surfside.svg?color=blue&logo=python&logoColor=white)](https://www.python.org/)
[![PyPI - Version](https://img.shields.io/pypi/v/surfside)](https://pypi.org/project/surfside/)
[![GitHub tag (with filter)](https://img.shields.io/github/v/tag/Tatsh/surfside)](https://github.com/Tatsh/surfside/tags)
[![License](https://img.shields.io/github/license/Tatsh/surfside)](https://github.com/Tatsh/surfside/blob/master/LICENSE.txt)
[![GitHub commits since latest release (by SemVer including pre-releases)](https://img.shields.io/github/commits-since/Tatsh/surfside/v0.0.2/master)](https://github.com/Tatsh/surfside/compare/v0.0.2...master)
[![QA](https://github.com/Tatsh/surfside/actions/workflows/qa.yml/badge.svg)](https://github.com/Tatsh/surfside/actions/workflows/qa.yml)
[![Tests](https://github.com/Tatsh/surfside/actions/workflows/tests.yml/badge.svg)](https://github.com/Tatsh/surfside/actions/workflows/tests.yml)
[![Coverage Status](https://coveralls.io/repos/github/Tatsh/surfside/badge.svg?branch=master)](https://coveralls.io/github/Tatsh/surfside?branch=master)
[![Dependabot](https://img.shields.io/badge/Dependabot-enabled-blue?logo=dependabot)](https://github.com/dependabot)
[![Documentation Status](https://readthedocs.org/projects/surfside/badge/?version=latest)](https://surfside.readthedocs.org/?badge=latest)
[![mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/)
[![uv](https://img.shields.io/badge/uv-261230?logo=astral)](https://docs.astral.sh/uv/)
[![pytest](https://img.shields.io/badge/pytest-zz?logo=Pytest&labelColor=black&color=black)](https://docs.pytest.org/en/stable/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/surfside/month)](https://pepy.tech/project/surfside)
[![Stargazers](https://img.shields.io/github/stars/Tatsh/surfside?logo=github&style=flat)](https://github.com/Tatsh/surfside/stargazers)
[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/Tatsh/surfside/master.svg)](https://results.pre-commit.ci/latest/github/Tatsh/surfside/master)
[![Prettier](https://img.shields.io/badge/Prettier-black?logo=prettier)](https://prettier.io/)

[![@Tatsh](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpublic.api.bsky.app%2Fxrpc%2Fapp.bsky.actor.getProfile%2F%3Factor=did%3Aplc%3Auq42idtvuccnmtl57nsucz72&query=%24.followersCount&label=Follow+%40Tatsh&logo=bluesky&style=social)](https://bsky.app/profile/Tatsh.bsky.social)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Tatsh-black?logo=buymeacoffee)](https://buymeacoffee.com/Tatsh)
[![Libera.Chat](https://img.shields.io/badge/Libera.Chat-Tatsh-black?logo=liberadotchat)](irc://irc.libera.chat/Tatsh)
[![Mastodon Follow](https://img.shields.io/mastodon/follow/109370961877277568?domain=hostux.social&style=social)](https://hostux.social/@Tatsh)
[![Patreon](https://img.shields.io/badge/Patreon-Tatsh2-F96854?logo=patreon)](https://www.patreon.com/Tatsh2)

<!-- WISWA-GENERATED-README:STOP -->

Live dashboard that continuously checks the health of GitHub projects: CI status, releases,
coverage, and documentation.

## Installation

The server is published on PyPI and the web frontend on npm. Install both.

```shell
pip install surfside
```

```shell
npm install surfside
```

Start the server and the frontend. `surfside-frontend` listens on `127.0.0.1:3000`
(`SURFSIDE_FRONTEND_HOSTNAME` and `SURFSIDE_FRONTEND_PORT` change the address), and requests to
`/api/` must reach `surfside-backend`.

```shell
surfside-backend
```

```shell
surfside-frontend
```

## Live web application

`surfside-backend` and `surfside-frontend` serve a live version of the table. A FastAPI server gathers
project data from GitHub, stores it in a database, and pushes changes to the browser with
server-sent events. The browser never calls GitHub directly.

On the first refresh, the table fills from the repository list within seconds. CI status, tags,
coverage, and the other per-project details appear as gathering finishes for each project.

The application has these views:

- A project list with a table view (every column can be shown or hidden) and a grid view with
  preview images and a detail card on hover.
- A page for each project with the status of every workflow, including the workflows not shown in
  the table, run history, charts, settings from `.wiswa.jsonnet`, and recent activity.
- A stats dashboard with CI success rates over time, run outcomes, and distributions across
  projects.
- An activity feed.
- A chat panel that responds to questions about the projects using Claude. The panel can be
  hidden completely from the account menu.

### Sign-in

Every page and API route requires a signed-in user. The GitHub webhook receiver is the exception
and verifies the delivery signature instead. Users sign in with a passkey (WebAuthn) or, when
GitHub sign-in is configured, with GitHub.

The first user creates an account with a passkey (or GitHub) on the sign-in page. After the first
account exists, new accounts require `registration_token`. A signed-in user adds and
removes passkeys from the account menu.

Signing in with GitHub requires a GitHub OAuth app whose callback URL is
`<public URL>/api/auth/github/callback`, plus `secret_key` to encrypt the stored token.
When the linked GitHub account is the tracked account, the server uses the OAuth token of the
linked account for GitHub API requests instead of the configured token.

### Webhooks

With `public_url` and `webhook_secret` set, the server installs a webhook on every project
after each full refresh and on request from the account menu. GitHub then delivers
pushes, workflow runs, issues, pull requests, releases, and stars as they happen. The token needs
the `admin:repo_hook` scope. Signing in with GitHub requests it.

### Development

Run the API and the frontend (Next.js with Turbopack) in two terminals. The frontend proxies `/api`
to the API on port 8000.

```shell
yarn dev:api
```

```shell
yarn dev:web
```

Pass `-d` to `surfside-backend` to log debug messages, SQL statements with parameters, migrations,
and GitHub requests.

```shell
uv run --extra postgres surfside-backend -d --reload
```

### PostgreSQL

PostgreSQL is the default database for development. Without `database_url`, the server uses a
SQLite file.

Create the role and the database. The role has no password because access comes from
`pg_hba.conf`. The last command is only required before PostgreSQL 15.

```shell
sudo -u postgres psql -c 'CREATE ROLE surfside LOGIN'
```

```shell
sudo -u postgres psql -c 'CREATE DATABASE surfside_dev OWNER surfside'
```

```shell
sudo -u postgres psql -d surfside_dev -c 'ALTER SCHEMA public OWNER TO surfside'
```

Find `pg_hba.conf`.

```shell
sudo -u postgres psql -Atc 'SHOW hba_file'
```

Add these rules above the existing rules. The first matching rule applies.

```text
host  surfside_dev  surfside  127.0.0.1/32  trust
host  surfside_dev  surfside  ::1/128       trust
```

Reload the configuration.

```shell
sudo -u postgres psql -c 'SELECT pg_reload_conf()'
```

Set `database_url` in `config.toml`. The server creates tables at startup.

```toml
[tool.surfside]
database_url = 'postgresql+asyncpg://surfside@localhost:5432/surfside_dev'
```

### Production

Build the frontend and start it. The API server runs as in development.

```shell
yarn build:web && node bin/surfside-frontend.mjs
```

### Configuration

The server reads the `[tool.surfside]` table of `config.toml` in the user configuration directory
(`~/.config/surfside/config.toml` on Linux). Pass `-c` or `--config` to read another file. The
same table includes the exception lists.

| Key                          | Default                                              | Purpose                                                                       |
| ---------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------------------- |
| `github_token`               | GitHub CLI `hosts.yml`, then keyring                 | GitHub API token.                                                             |
| `github_username`            | user in GitHub CLI `hosts.yml`                       | Owner of the tracked repositories.                                            |
| `database_url`               | SQLite file in the user data directory               | Use `postgresql+asyncpg://...` for PostgreSQL.                                |
| `refresh_interval`           | `1800`                                               | Seconds between full refreshes.                                               |
| `events_interval`            | `60`                                                 | Seconds between polls of the GitHub events API.                               |
| `webhook_secret`             | empty (webhooks rejected)                            | Secret for `POST /api/webhooks/github`.                                       |
| `public_url`                 | empty (webhooks not installed)                       | Public base URL, such as `https://status.example.com`.                        |
| `origins`                    | `['http://localhost:3000', 'http://localhost:8000']` | Origins allowed to use passkeys.                                              |
| `rp_id`                      | `'localhost'`                                        | Passkey relying party ID (the site host name).                                |
| `registration_token`         | empty (only the first user registers)                | Token required to create more accounts.                                       |
| `session_days`               | `30`                                                 | Lifetime of a sign-in session.                                                |
| `github_client_id`           | empty (GitHub sign-in off)                           | GitHub OAuth app client ID.                                                   |
| `github_client_secret`       | empty                                                | GitHub OAuth app client secret.                                               |
| `secret_key`                 | empty                                                | Fernet key that encrypts stored GitHub tokens.                                |
| `chat_enabled`               | `true`                                               | Set to `false` to remove the chat panel.                                      |
| `chat_model`                 | `'claude-opus-5-5'`                                  | Claude model used by the chat panel.                                          |
| `chat_effort`                | `'medium'`                                           | Effort level (`low` to `max`) for chat replies.                               |
| `rtd_token`                  | empty (documentation status not gathered)            | Read the Docs token.                                                          |
| `static_dir`                 | empty                                                | Exported frontend served at `/`. The `--static-dir` option overrides the key. |
| `debug`                      | `false`                                              | Same logging as `-d`.                                                         |
| `run_backfill_pages`         | `3`                                                  | Pages of 100 runs fetched for a new project.                                  |
| `ignore_dependabot_failures` | `true`                                               | Set to `false` to count failed runs started by Dependabot.                    |
| `max_concurrent_requests`    | `6`                                                  | Maximum number of in-flight HTTP requests.                                    |

The chat panel authenticates with the Anthropic API through `ANTHROPIC_API_KEY` or an
`ant auth login` profile. Install the `postgres` extra (`pip install surfside[postgres]`) for
PostgreSQL support.

### Database migrations

The server applies Alembic migrations at startup. After changing a model, create a migration and
review it before committing.

```shell
uv run alembic -x database_url=sqlite+aiosqlite:///dev.sqlite revision --autogenerate -m 'describe the change'
```

On SIGINT or SIGTERM the server stops accepting connections, waits up to 10 seconds for open
requests, stops the refresh tasks, and closes the database.
