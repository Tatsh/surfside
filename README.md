# surfside

<!-- WISWA-GENERATED-README:START -->

[![Python versions](https://img.shields.io/pypi/pyversions/surfside.svg?color=blue&logo=python&logoColor=white)](https://www.python.org/)
[![PyPI - Version](https://img.shields.io/pypi/v/surfside)](https://pypi.org/project/surfside/)
[![GitHub tag (with filter)](https://img.shields.io/github/v/tag/Tatsh/surfside)](https://github.com/Tatsh/surfside/tags)
[![License](https://img.shields.io/github/license/Tatsh/surfside)](https://github.com/Tatsh/surfside/blob/master/LICENSE.txt)
[![GitHub commits since latest release (by SemVer including pre-releases)](https://img.shields.io/github/commits-since/Tatsh/surfside/v0.2.0/master)](https://github.com/Tatsh/surfside/compare/v0.2.0...master)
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
account exists, new accounts require `registration-token`. A signed-in user adds and
removes passkeys from the account menu.

Signing in with GitHub requires a GitHub OAuth app whose callback URL is
`<public URL>/api/auth/github/callback`, plus `secret-key` to encrypt the stored token.
When the linked GitHub account is the tracked account, the server uses the OAuth token of the
linked account for GitHub API requests instead of the configured token.

### Webhooks

With `public-url` and `webhook-secret` set, the server installs a webhook on every project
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

### Database

SQLite is the default and does not require configuration. The file is in the user data directory
(`~/.local/share/surfside/web.sqlite` on Linux). PostgreSQL, MySQL, and MariaDB are also supported.

Follow these steps to use another database:

1. Create the database and install its driver.
2. Set `database-url` in `config.toml`, or in `secrets.toml` when the URL includes a password.
3. To retain existing data, stop the server and run `surfside-db copy`.
4. Start the server. It creates missing tables.

#### PostgreSQL

```shell
pip install 'surfside[postgres]'
```

Create the role and the database. The role has no password because access comes from
`pg_hba.conf`. The last command is only required before PostgreSQL 15.

```shell
sudo -u postgres psql -c 'CREATE ROLE surfside LOGIN'
```

```shell
sudo -u postgres psql -c 'CREATE DATABASE surfside OWNER surfside'
```

```shell
sudo -u postgres psql -d surfside -c 'ALTER SCHEMA public OWNER TO surfside'
```

Find `pg_hba.conf`.

```shell
sudo -u postgres psql -Atc 'SHOW hba_file'
```

Add these rules above the existing rules. The first matching rule applies.

```text
host  surfside  surfside  127.0.0.1/32  trust
host  surfside  surfside  ::1/128       trust
```

Reload the configuration.

```shell
sudo -u postgres psql -c 'SELECT pg_reload_conf()'
```

Set the URL in `config.toml`.

```toml
[tool.surfside]
database-url = 'postgresql+asyncpg://surfside@localhost:5432/surfside'
```

#### MySQL and MariaDB

```shell
pip install 'surfside[mysql]'
```

Create the database and the user.

```shell
sudo mysql -e "CREATE DATABASE surfside; CREATE USER surfside@localhost IDENTIFIED BY 'password'; GRANT ALL ON surfside.* TO surfside@localhost"
```

Set the URL in `secrets.toml`. The same URL format applies to MySQL and MariaDB.

```toml
[tool.surfside]
database-url = 'mysql+aiomysql://surfside:password@localhost:3306/surfside'
```

#### Copy and upgrade

`surfside-db copy` copies all data from the default SQLite file to the database set by
`database-url`. The target database must be empty. Pass `--from` to copy from another database.

```shell
surfside-db copy --from postgresql+asyncpg://surfside@localhost:5432/surfside
```

The server updates the tables at startup. To update the tables without starting the server, run
`surfside-db upgrade`.

### Production

Build the frontend and start it. The API server runs as in development.

```shell
yarn build:web && node bin/surfside-frontend.mjs
```

### Configuration

The server reads the `[tool.surfside]` table of `config.toml` in the user configuration directory
(`~/.config/surfside/config.toml` on Linux). Pass `-c` or `--config` to read another file. The
same table includes the exception lists. Keys use dashes, and the server rejects a key with an
underscore.

| Key                          | Default                                              | Purpose                                                                       |
| ---------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------------------- |
| `github-username`            | user in GitHub CLI `hosts.yml`                       | Owner of the tracked repositories.                                            |
| `database-url`               | SQLite file in the user data directory               | URL of a PostgreSQL, MySQL, or MariaDB database.                              |
| `refresh-interval`           | `1800`                                               | Seconds between full refreshes.                                               |
| `events-interval`            | `60`                                                 | Seconds between polls of the GitHub events API.                               |
| `public-url`                 | empty (webhooks not installed)                       | Public base URL, such as `https://status.example.com`.                        |
| `origins`                    | `['http://localhost:3000', 'http://localhost:8000']` | Origins allowed to use passkeys.                                              |
| `rp-id`                      | `'localhost'`                                        | Passkey relying party ID (the site host name).                                |
| `session-days`               | `30`                                                 | Lifetime of a sign-in session.                                                |
| `github-client-id`           | empty (GitHub sign-in off)                           | GitHub OAuth app client ID.                                                   |
| `chat-enabled`               | `true`                                               | Set to `false` to remove the chat panel.                                      |
| `chat-model`                 | `'claude-opus-5-5'`                                  | Claude model used by the chat panel.                                          |
| `chat-effort`                | `'medium'`                                           | Effort level (`low` to `max`) for chat replies.                               |
| `static-dir`                 | empty                                                | Exported frontend served at `/`. The `--static-dir` option overrides the key. |
| `debug`                      | `false`                                              | Same logging as `-d`.                                                         |
| `run-backfill-pages`         | `3`                                                  | Pages of 100 runs fetched for a new project.                                  |
| `ignore-dependabot-failures` | `true`                                               | Set to `false` to count failed runs started by Dependabot.                    |
| `max-concurrent-requests`    | `6`                                                  | Maximum number of in-flight HTTP requests.                                    |

#### Secrets

These keys are only valid in the `[tool.surfside]` table of `secrets.toml`, in the same directory as
`config.toml`. A `database-url` that includes a password can also be in `secrets.toml`, and values
in `secrets.toml` take precedence.

| Key                    | Default                                            | Purpose                                        |
| ---------------------- | -------------------------------------------------- | ---------------------------------------------- |
| `anthropic-api-key`    | `ANTHROPIC_API_KEY`, then `ant auth login` profile | Anthropic API key for the chat panel.          |
| `github-token`         | GitHub CLI `hosts.yml`, then keyring               | GitHub API token.                              |
| `webhook-secret`       | empty (webhooks rejected)                          | Secret for `POST /api/webhooks/github`.        |
| `registration-token`   | empty (only the first user registers)              | Token required to create more accounts.        |
| `github-client-secret` | empty                                              | GitHub OAuth app client secret.                |
| `secret-key`           | empty                                              | Fernet key that encrypts stored GitHub tokens. |
| `rtd-token`            | empty (documentation status not gathered)          | Read the Docs token.                           |

### Database migrations

The server applies Alembic migrations at startup. After changing a model, create a migration and
review it before committing.

```shell
uv run alembic -x database_url=sqlite+aiosqlite:///dev.sqlite revision --autogenerate -m 'describe the change'
```

On SIGINT or SIGTERM the server stops accepting connections, waits up to 10 seconds for open
requests, stops the refresh tasks, and closes the database.
