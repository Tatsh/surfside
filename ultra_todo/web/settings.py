"""Web application settings."""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Self, cast, get_args
import getpass
import os
import tomllib

import keyring
import platformdirs
import yaml

from ultra_todo.typing import ChatEffort

__all__ = ('Settings', 'default_config_file', 'read_config_table', 'read_gh_hosts_token')


def default_config_file() -> Path:
    """
    Get the default path of ``config.toml``.

    Returns
    -------
    ~pathlib.Path
        ``config.toml`` in the user configuration directory.
    """
    return platformdirs.user_config_path(appauthor='', appname='ultra-todo') / 'config.toml'


def read_config_table(path: Path) -> dict[str, Any]:
    """
    Read the ``tool.ultra-todo`` table of a ``config.toml`` file.

    Parameters
    ----------
    path : ~pathlib.Path
        Configuration file.

    Returns
    -------
    dict[str, Any]
        Keys and values of the table, or an empty dictionary when *path* or the table does not
        exist.
    """
    if not path.is_file():
        return {}
    return dict(
        tomllib.loads(path.read_text(encoding='utf-8')).get('tool', {}).get('ultra-todo', {}))


def read_gh_hosts_token(hosts_file: Path, host: str = 'github.com') -> tuple[str, str]:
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
    if not hosts_file.is_file():
        return '', ''
    entry = (yaml.safe_load(hosts_file.read_text(encoding='utf-8')) or {}).get(host) or {}
    user = str(entry.get('user', ''))
    token = entry.get('oauth_token') or (entry.get('users') or {}).get(user, {}).get(
        'oauth_token', '')
    return str(token or ''), user


def _default_database_url() -> str:
    data_dir = platformdirs.user_data_path('ultra-todo', appauthor=False, ensure_exists=True)
    return f'sqlite+aiosqlite:///{data_dir / "web.sqlite"}'


def _chat_effort(value: str) -> ChatEffort:
    if value not in get_args(ChatEffort):
        msg = f'Invalid chat effort `{value}`.'
        raise ValueError(msg)
    return cast('ChatEffort', value)


@dataclass(frozen=True)
class Settings:
    """Settings for the web application."""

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
    config_file: Path = field(default_factory=default_config_file)
    """Path to the ultra-todo ``config.toml``."""
    database_url: str = field(default_factory=_default_database_url)
    """SQLAlchemy database URL. Use ``postgresql+asyncpg://...`` for PostgreSQL."""
    debug: bool = False
    """Whether to log debug messages, SQL statements, migrations, and GitHub requests."""
    events_interval: int = 60
    """Seconds between polls of the GitHub user events API."""
    github_client_id: str = ''
    """Client ID of the GitHub OAuth app used for signing in with GitHub."""
    github_client_secret: str = ''
    """Client secret of the GitHub OAuth app."""
    ignore_dependabot_failures: bool = True
    """Whether failed workflow runs started by Dependabot are excluded from CI status."""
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
    def load(cls, config_file: Path | None = None, **overrides: Any) -> Self:
        """
        Build settings from ``config.toml``.

        Keys of the ``tool.ultra-todo`` table are the field names of :py:class:`Settings`.
        ``config_file`` and other keys are ignored. Without ``github_token``, the token is read
        from the GitHub CLI ``hosts.yml`` file, then from the ``tmu-github-api`` keyring entry.
        Without ``github_username``, the user in ``hosts.yml`` is used.

        Parameters
        ----------
        config_file : ~pathlib.Path | None
            Configuration file. When ``None``, :py:func:`default_config_file` is used.
        **overrides : Any
            Values that take precedence over the file.

        Returns
        -------
        Settings
            The settings.
        """
        path = config_file or default_config_file()
        names = {f.name for f in fields(cls)} - {'config_file'}
        values = {k: v for k, v in read_config_table(path).items() if k in names} | overrides
        hosts_token, hosts_user = read_gh_hosts_token(
            Path(os.environ.get('GH_CONFIG_DIR', '~/.config/gh')).expanduser() / 'hosts.yml')
        values['github_token'] = (values.get('github_token') or hosts_token
                                  or keyring.get_password('tmu-github-api', getpass.getuser())
                                  or '')
        values.setdefault('github_username', hosts_user)
        if 'chat_effort' in values:
            values['chat_effort'] = _chat_effort(values['chat_effort'])
        if 'origins' in values:
            values['origins'] = tuple(o.strip().rstrip('/')
                                      for o in values['origins'] if o.strip()) or cls.origins
        if 'public_url' in values:
            values['public_url'] = values['public_url'].rstrip('/')
        if 'static_dir' in values:
            values['static_dir'] = (Path(values['static_dir']).expanduser()
                                    if values['static_dir'] else None)
        return cls(**values, config_file=path)
