# ultra-todo

<!-- WISWA-GENERATED-README:START -->

[![GitHub tag (with filter)](https://img.shields.io/github/v/tag/Tatsh/ultra-todo)](https://github.com/Tatsh/ultra-todo/tags)
[![License](https://img.shields.io/github/license/Tatsh/ultra-todo)](https://github.com/Tatsh/ultra-todo/blob/master/LICENSE.txt)
[![GitHub commits since latest release (by SemVer including pre-releases)](https://img.shields.io/github/commits-since/Tatsh/ultra-todo/v0.0.0/master)](https://github.com/Tatsh/ultra-todo/compare/v0.0.0...master)
[![QA](https://github.com/Tatsh/ultra-todo/actions/workflows/qa.yml/badge.svg)](https://github.com/Tatsh/ultra-todo/actions/workflows/qa.yml)
[![Tests](https://github.com/Tatsh/ultra-todo/actions/workflows/tests.yml/badge.svg)](https://github.com/Tatsh/ultra-todo/actions/workflows/tests.yml)
[![Dependabot](https://img.shields.io/badge/Dependabot-enabled-blue?logo=dependabot)](https://github.com/dependabot)
[![mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/)
[![uv](https://img.shields.io/badge/uv-261230?logo=astral)](https://docs.astral.sh/uv/)
[![pytest](https://img.shields.io/badge/pytest-zz?logo=Pytest&labelColor=black&color=black)](https://docs.pytest.org/en/stable/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![Prettier](https://img.shields.io/badge/Prettier-black?logo=prettier)](https://prettier.io/)

[![@Tatsh](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpublic.api.bsky.app%2Fxrpc%2Fapp.bsky.actor.getProfile%2F%3Factor=did%3Aplc%3Auq42idtvuccnmtl57nsucz72&query=%24.followersCount&label=Follow+%40Tatsh&logo=bluesky&style=social)](https://bsky.app/profile/Tatsh.bsky.social)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Tatsh-black?logo=buymeacoffee)](https://buymeacoffee.com/Tatsh)
[![Libera.Chat](https://img.shields.io/badge/Libera.Chat-Tatsh-black?logo=liberadotchat)](irc://irc.libera.chat/Tatsh)
[![Mastodon Follow](https://img.shields.io/mastodon/follow/109370961877277568?domain=hostux.social&style=social)](https://hostux.social/@Tatsh)
[![Patreon](https://img.shields.io/badge/Patreon-Tatsh2-F96854?logo=patreon)](https://www.patreon.com/Tatsh2)

<!-- WISWA-GENERATED-README:STOP -->

No description yet.

## Installation

```shell
pip install ultra-todo
```

## Live web application

`ultra-todo-web` serves a live version of the table as a single-page application. A FastAPI server
gathers project data from GitHub, stores it in a database, and pushes changes to the browser with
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
account exists, new accounts require `ULTRA_TODO_REGISTRATION_TOKEN`. A signed-in user adds and
removes passkeys from the account menu.

Signing in with GitHub requires a GitHub OAuth app whose callback URL is
`<public URL>/api/auth/github/callback`, plus `ULTRA_TODO_SECRET_KEY` to encrypt the stored token.
When the linked GitHub account is the tracked account, the server uses the OAuth token of the
linked account for GitHub API requests instead of the configured token.

### Webhooks

With `ULTRA_TODO_PUBLIC_URL` and `ULTRA_TODO_WEBHOOK_SECRET` set, the server installs a webhook on
every project after each full refresh and on request from the account menu. GitHub then delivers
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

Pass `-d` to `ultra-todo-web` to log debug messages, SQL statements with parameters, migrations,
and GitHub requests.

```shell
uv run --extra postgres ultra-todo-web -d --reload
```

### PostgreSQL

PostgreSQL is the default database for development. Without `ULTRA_TODO_DATABASE_URL`, the server
uses a SQLite file.

Create the role and the database. The role has no password because access comes from
`pg_hba.conf`. The last command is only required before PostgreSQL 15.

```shell
sudo -u postgres psql -c 'CREATE ROLE ultra_todo LOGIN'
```

```shell
sudo -u postgres psql -c 'CREATE DATABASE ultra_todo_dev OWNER ultra_todo'
```

```shell
sudo -u postgres psql -d ultra_todo_dev -c 'ALTER SCHEMA public OWNER TO ultra_todo'
```

Find `pg_hba.conf`.

```shell
sudo -u postgres psql -Atc 'SHOW hba_file'
```

Add these rules above the existing rules. The first matching rule applies.

```text
host  ultra_todo_dev  ultra_todo  127.0.0.1/32  trust
host  ultra_todo_dev  ultra_todo  ::1/128       trust
```

Reload the configuration.

```shell
sudo -u postgres psql -c 'SELECT pg_reload_conf()'
```

Set the database URL in the environment of the server. The server creates the tables at startup.

```shell
ULTRA_TODO_DATABASE_URL=postgresql+asyncpg://ultra_todo@localhost:5432/ultra_todo_dev
```

### Production

Build the static frontend and serve it from the API server on one origin.

```shell
yarn build:web && uv run --extra postgres ultra-todo-web --host 0.0.0.0 --static-dir out
```

### Configuration

The server reads `ULTRA_TODO_*` environment variables.

| Variable                          | Default                                       | Purpose                                                |
| --------------------------------- | --------------------------------------------- | ------------------------------------------------------ |
| `ULTRA_TODO_GITHUB_TOKEN`         | GitHub CLI `hosts.yml`, then keyring          | GitHub API token.                                      |
| `ULTRA_TODO_GITHUB_USERNAME`      | user in GitHub CLI `hosts.yml`                | Owner of the tracked repositories.                     |
| `ULTRA_TODO_DATABASE_URL`         | SQLite file in the user data directory        | Use `postgresql+asyncpg://...` for PostgreSQL.         |
| `ULTRA_TODO_REFRESH_INTERVAL`     | `1800`                                        | Seconds between full refreshes.                        |
| `ULTRA_TODO_EVENTS_INTERVAL`      | `60`                                          | Seconds between polls of the GitHub events API.        |
| `ULTRA_TODO_WEBHOOK_SECRET`       | empty (webhooks rejected)                     | Secret for `POST /api/webhooks/github`.                |
| `ULTRA_TODO_PUBLIC_URL`           | empty (webhooks not installed)                | Public base URL, such as `https://status.example.com`. |
| `ULTRA_TODO_ORIGINS`              | `http://localhost:3000,http://localhost:8000` | Origins allowed to use passkeys.                       |
| `ULTRA_TODO_RP_ID`                | `localhost`                                   | Passkey relying party ID (the site host name).         |
| `ULTRA_TODO_REGISTRATION_TOKEN`   | empty (only the first user registers)         | Token required to create more accounts.                |
| `ULTRA_TODO_SESSION_DAYS`         | `30`                                          | Lifetime of a sign-in session.                         |
| `ULTRA_TODO_GITHUB_CLIENT_ID`     | empty (GitHub sign-in off)                    | GitHub OAuth app client ID.                            |
| `ULTRA_TODO_GITHUB_CLIENT_SECRET` | empty                                         | GitHub OAuth app client secret.                        |
| `ULTRA_TODO_SECRET_KEY`           | empty                                         | Fernet key that encrypts stored GitHub tokens.         |
| `ULTRA_TODO_CHAT_ENABLED`         | `1`                                           | Set to `0` to remove the chat panel.                   |
| `ULTRA_TODO_CHAT_MODEL`           | `claude-opus-5-5`                             | Claude model used by the chat panel.                   |
| `ULTRA_TODO_CHAT_EFFORT`          | `medium`                                      | Effort level (`low` to `max`) for chat replies.        |
| `ULTRA_TODO_RTD_TOKEN`            | empty (documentation status not gathered)     | Read the Docs token.                                   |
| `ULTRA_TODO_STATIC_DIR`           | empty                                         | Exported frontend served at `/`.                       |
| `ULTRA_TODO_CONFIG_FILE`          | `config.toml` in the user config directory    | Exception lists.                                       |
| `ULTRA_TODO_DEBUG`                | `0`                                           | Set to `1` for the same logging as `-d`.               |
| `ULTRA_TODO_RUN_BACKFILL_PAGES`   | `3`                                           | Pages of 100 runs fetched for a new project.           |

The chat panel authenticates with the Anthropic API through `ANTHROPIC_API_KEY` or an
`ant auth login` profile. Install the `postgres` extra (`pip install ultra-todo[postgres]`) for
PostgreSQL support.

### Database migrations

The server applies Alembic migrations at startup. After changing a model, create a migration and
review it before committing.

```shell
ULTRA_TODO_DATABASE_URL=sqlite+aiosqlite:///dev.sqlite uv run alembic revision --autogenerate -m 'describe the change'
```

On SIGINT or SIGTERM the server stops accepting connections, waits up to 10 seconds for open
requests, stops the refresh tasks, and closes the database.
