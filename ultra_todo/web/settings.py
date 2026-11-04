"""Web application settings."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Self, cast, get_args
import getpass
import os

import anyio
import anyio.to_thread
import keyring
import platformdirs
import yaml

from ultra_todo.typing import ChatEffort

__all__ = ('Settings', 'read_gh_hosts_token')


async def read_gh_hosts_token(hosts_file: Path, host: str = 'github.com') -> tuple[str, str]:
    """
    Read the token and user name that the GitHub CLI stores in ``hosts.yml``.

    Parameters
    ----------
    hosts_file : ~pathlib.Path
        Path to the GitHub CLI ``hosts.yml`` file.
    host : str
        Host entry to read.

    Returns
    -------
    tuple[str, str]
        The token and the user name. Either is empty when absent.
    """
    path = anyio.Path(hosts_file)
    if not await path.is_file():
        return '', ''
    entry = (yaml.safe_load(await path.read_text(encoding='utf-8')) or {}).get(host) or {}
    user = str(entry.get('user', ''))
    token = entry.get('oauth_token') or (entry.get('users') or {}).get(user, {}).get(
        'oauth_token', '')
    return str(token or ''), user


def _default_database_url() -> str:
    data_dir = platformdirs.user_data_path('ultra-todo', appauthor=False, ensure_exists=True)
    return f'sqlite+aiosqlite:///{data_dir / "web.sqlite"}'


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _chat_effort(value: str) -> ChatEffort:
    if value not in get_args(ChatEffort):
        msg = f'Invalid chat effort `{value}`.'
        raise ValueError(msg)
    return cast('ChatEffort', value)


@dataclass(frozen=True)
class Settings:
    """Settings for the web application, read from ``ULTRA_TODO_*`` environment variables."""

    github_token: str
    """GitHub API token."""
    github_username: str
    """GitHub user whose repositories are tracked."""
    chat_effort: ChatEffort = 'medium'
    """Effort level for chat responses."""
    chat_enabled: bool = True
    """Whether the chat endpoint is available."""
    chat_model: str = 'claude-opus-5-5'
    """Claude model used by the chat endpoint."""
    config_file: Path = field(default_factory=lambda: platformdirs.user_config_path(
        appauthor='', appname='ultra-todo') / 'config.toml')
    """Path to the ultra-todo ``config.toml`` with exception lists."""
    database_url: str = field(default_factory=_default_database_url)
    """SQLAlchemy database URL. Use ``postgresql+asyncpg://...`` for PostgreSQL."""
    events_interval: int = 60
    """Seconds between polls of the GitHub user events API."""
    github_client_id: str = ''
    """Client ID of the GitHub OAuth app used for signing in with GitHub."""
    github_client_secret: str = ''
    """Client secret of the GitHub OAuth app."""
    max_concurrent_requests: int = 6
    """Maximum number of in-flight HTTP requests."""
    origins: tuple[str, ...] = ('http://localhost:3000', 'http://localhost:8000')
    """Origins the browser may use. Passkey ceremonies from other origins are rejected."""
    public_url: str = ''
    """Public base URL of the server, such as ``https://status.example.com``. Required for
    installing webhooks."""
    refresh_interval: int = 1800
    """Seconds between full refreshes of every project."""
    registration_token: str = ''
    """Token allowing a new user to register once a user exists. When empty, only the first user
    can register."""
    rp_id: str = 'localhost'
    """WebAuthn relying party ID. That is, the host name of the site without scheme or port."""
    rtd_token: str = ''
    """Read the Docs token. When empty, documentation status is not gathered."""
    run_backfill_pages: int = 3
    """Pages of 100 workflow runs fetched for a project with no stored runs."""
    secret_key: str = ''
    """Fernet key encrypting stored GitHub tokens. Generate one with
    ``python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'``.
    """
    session_days: int = 30
    """Lifetime of a sign-in session in days."""
    static_dir: Path | None = None
    """Directory with the exported frontend. When set, it is served at ``/``."""
    webhook_secret: str = ''
    """Secret used to verify GitHub webhook signatures. When empty, webhooks are rejected."""
    @property
    def github_oauth(self) -> bool:
        """Whether signing in with GitHub is configured."""
        return bool(self.github_client_id and self.github_client_secret and self.secret_key)

    @property
    def github_redirect_url(self) -> str:
        """Callback URL to register in the GitHub OAuth app."""
        return f'{self.public_url or self.origins[0]}/api/auth/github/callback'

    @property
    def manage_webhooks(self) -> bool:
        """Whether webhooks are installed on every project during a full refresh."""
        return bool(self.public_url and self.webhook_secret)

    @property
    def secure_cookies(self) -> bool:
        """Whether the session cookie requires HTTPS."""
        return all(origin.startswith('https://') for origin in self.origins)

    @classmethod
    async def from_env(cls) -> Self:
        """
        Build settings from the environment.

        The GitHub token is read from ``ULTRA_TODO_GITHUB_TOKEN``, then from the GitHub CLI
        ``hosts.yml`` file, then from the ``tmu-github-api`` keyring entry.

        Returns
        -------
        Settings
            The settings.
        """
        env = os.environ
        config_dir = await anyio.Path(env.get('GH_CONFIG_DIR', '~/.config/gh')).expanduser()
        hosts_token, hosts_user = await read_gh_hosts_token(Path(config_dir / 'hosts.yml'))
        token = env.get('ULTRA_TODO_GITHUB_TOKEN') or hosts_token or await anyio.to_thread.run_sync(
            keyring.get_password, 'tmu-github-api', getpass.getuser()) or ''
        static_dir = env.get('ULTRA_TODO_STATIC_DIR')
        defaults = cls(github_token='', github_username='')
        origins = tuple(o.strip().rstrip('/') for o in env.get('ULTRA_TODO_ORIGINS', '').split(',')
                        if o.strip())
        return cls(
            chat_effort=_chat_effort(env.get('ULTRA_TODO_CHAT_EFFORT', defaults.chat_effort)),
            chat_enabled=env.get('ULTRA_TODO_CHAT_ENABLED', '1') not in {'', '0', 'false', 'no'},
            chat_model=env.get('ULTRA_TODO_CHAT_MODEL', defaults.chat_model),
            config_file=Path(env['ULTRA_TODO_CONFIG_FILE'])
            if 'ULTRA_TODO_CONFIG_FILE' in env else defaults.config_file,
            database_url=env.get('ULTRA_TODO_DATABASE_URL', defaults.database_url),
            events_interval=_env_int('ULTRA_TODO_EVENTS_INTERVAL', defaults.events_interval),
            github_client_id=env.get('ULTRA_TODO_GITHUB_CLIENT_ID', ''),
            github_client_secret=env.get('ULTRA_TODO_GITHUB_CLIENT_SECRET', ''),
            github_token=token,
            github_username=env.get('ULTRA_TODO_GITHUB_USERNAME', hosts_user),
            max_concurrent_requests=_env_int('ULTRA_TODO_MAX_CONCURRENT_REQUESTS',
                                             defaults.max_concurrent_requests),
            origins=origins or defaults.origins,
            public_url=env.get('ULTRA_TODO_PUBLIC_URL', '').rstrip('/'),
            refresh_interval=_env_int('ULTRA_TODO_REFRESH_INTERVAL', defaults.refresh_interval),
            registration_token=env.get('ULTRA_TODO_REGISTRATION_TOKEN', ''),
            rp_id=env.get('ULTRA_TODO_RP_ID', defaults.rp_id),
            rtd_token=env.get('ULTRA_TODO_RTD_TOKEN', ''),
            run_backfill_pages=_env_int('ULTRA_TODO_RUN_BACKFILL_PAGES',
                                        defaults.run_backfill_pages),
            secret_key=env.get('ULTRA_TODO_SECRET_KEY', ''),
            session_days=_env_int('ULTRA_TODO_SESSION_DAYS', defaults.session_days),
            static_dir=Path(static_dir) if static_dir else None,
            webhook_secret=env.get('ULTRA_TODO_WEBHOOK_SECRET', ''),
        )
