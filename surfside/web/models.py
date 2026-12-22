"""Database models."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, BigInteger, Column, DateTime, TypeDecorator
from sqlmodel import Field, SQLModel
from typing_extensions import override

if TYPE_CHECKING:
    from sqlalchemy.engine.interfaces import Dialect

__all__ = ('AuthChallenge', 'AuthSession', 'Credential', 'Event', 'Project', 'ProjectSnapshot',
           'User', 'Workflow', 'WorkflowRun', 'utc_now')


def utc_now() -> datetime:
    """
    Get the current time in UTC.

    Returns
    -------
    datetime
        The current time with UTC timezone information.
    """
    return datetime.now(UTC)


class _UTCDateTime(TypeDecorator[datetime]):
    """Time zone aware date and time stored as UTC. SQLite does not preserve the offset."""

    cache_ok = True
    impl = DateTime(timezone=True)

    @override
    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)

    @override
    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None or value.tzinfo:
            return value
        return value.replace(tzinfo=UTC)


def _dt(*, index: bool = False, nullable: bool = False) -> Any:
    return Field(default=None if nullable else ..., sa_type=_UTCDateTime, index=index)


def _json(default_factory: Any = list) -> Any:
    return Field(default_factory=default_factory, sa_column=Column(JSON, nullable=False))


class Project(SQLModel, table=True):
    """A tracked repository with the values shown in the table and grid."""

    archived: bool = False
    """Whether the repository is archived."""
    avatar_url: str = ''
    """Owner avatar URL."""
    commits_since: int | None = None
    """Commits on the default branch since the latest version tag."""
    coverage: float | None = None
    """Coveralls coverage percentage."""
    created_at: datetime | None = _dt(nullable=True)
    """Repository creation time."""
    default_branch: str = 'master'
    """Default branch."""
    description: str = ''
    """Repository description."""
    docs_url: str = ''
    """Published documentation URL."""
    failing_workflows: list[dict[str, str]] = _json()
    """Workflows whose most recent completed run on the default branch failed."""
    forks: int = 0
    """Fork count."""
    full_name: str = Field(index=True, unique=True)
    """``owner/name``."""
    gathered_at: datetime | None = _dt(nullable=True)
    """Time of the last full gathering, or ``None`` when only the repository listing is stored."""
    has_man_page: bool = False
    """Whether the repository has a manual page."""
    has_pages: bool = False
    """Whether GitHub Pages is enabled."""
    has_qa: bool = False
    """Whether a ``qa.yml`` workflow exists."""
    has_tags: bool = False
    """Whether a version tag exists."""
    has_tests: bool = False
    """Whether a ``tests.yml`` workflow exists."""
    homepage: str = ''
    """Homepage URL."""
    html_url: str = ''
    """Repository web URL."""
    id: int | None = Field(default=None, primary_key=True)
    """Primary key."""
    is_python: bool = False
    """Whether the project is a Python project."""
    language: str = ''
    """Primary language detected by GitHub."""
    last_run_at: datetime | None = _dt(nullable=True)
    """Start time of the most recent workflow run."""
    latest_release_date: datetime | None = _dt(nullable=True)
    """Commit date of the latest version tag."""
    latest_release_has_release: bool = False
    """Whether the latest version tag has a release object."""
    latest_tag: str = ''
    """Latest version tag."""
    license: str = ''
    """SPDX license identifier."""
    name: str = Field(index=True)
    """Repository name."""
    open_issues: int = 0
    """Open issues, excluding pull requests."""
    open_pull_requests: int = 0
    """Open pull requests."""
    owner: str = ''
    """Owner login."""
    pages_in_ci: bool = False
    """Whether documentation is built in CI."""
    project_type: str = 'other'
    """Project type from ``.wiswa.jsonnet``."""
    provider_type: str = 'github'
    """Provider type."""
    pushed_at: datetime | None = _dt(index=True, nullable=True)
    """Last push time."""
    qa_conclusion: str = ''
    """Conclusion of the most recent completed QA run on the default branch."""
    refreshed_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime)
    """Time of the last refresh of this row."""
    score: int = 0
    """Computed project score."""
    size: int = 0
    """Repository size in KiB."""
    stars: int = 0
    """Star count."""
    stubs_only: bool = False
    """Whether the project only provides type stubs."""
    success_rate_30d: float | None = None
    """Fraction of completed runs in the last 30 days that succeeded."""
    tests_conclusion: str = ''
    """Conclusion of the most recent completed tests run on the default branch."""
    topics: list[str] = _json()
    """Repository topics."""
    watchers: int = 0
    """Watcher count."""
    wiswa: dict[str, Any] = _json(dict)
    """Top-level settings parsed from ``.wiswa.jsonnet``."""
    wiswa_raw: str = ''
    """Raw ``.wiswa.jsonnet`` content."""


class ProjectSnapshot(SQLModel, table=True):
    """Counters recorded at each full refresh for history charts."""

    captured_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime, index=True)
    """Capture time."""
    commits_since: int | None = None
    """Commits since the latest version tag."""
    coverage: float | None = None
    """Coverage percentage."""
    forks: int = 0
    """Fork count."""
    id: int | None = Field(default=None, primary_key=True)
    """Primary key."""
    open_issues: int = 0
    """Open issues."""
    open_pull_requests: int = 0
    """Open pull requests."""
    project_id: int = Field(foreign_key='project.id', index=True)
    """Project primary key."""
    score: int = 0
    """Score."""
    stars: int = 0
    """Star count."""
    watchers: int = 0
    """Watcher count."""


class Workflow(SQLModel, table=True):
    """A GitHub Actions workflow."""

    html_url: str = ''
    """Workflow web URL."""
    id: int = Field(primary_key=True, sa_type=BigInteger)
    """GitHub workflow identifier."""
    name: str = ''
    """Display name."""
    path: str = ''
    """Path of the workflow file."""
    project_id: int = Field(foreign_key='project.id', index=True)
    """Project primary key."""
    state: str = ''
    """Workflow state, such as ``active`` or ``disabled_manually``."""


class WorkflowRun(SQLModel, table=True):
    """A GitHub Actions workflow run."""

    actor: str = ''
    """Login of the user that triggered the run."""
    branch: str = ''
    """Head branch."""
    commit_message: str = ''
    """First line of the head commit message."""
    conclusion: str = ''
    """Conclusion. Empty while the run is not completed."""
    created_at: datetime = _dt(index=True)
    """Creation time."""
    event: str = ''
    """Triggering event."""
    head_sha: str = ''
    """Head commit SHA."""
    html_url: str = ''
    """Run web URL."""
    id: int = Field(primary_key=True, sa_type=BigInteger)
    """GitHub run identifier."""
    name: str = ''
    """Workflow display name."""
    project_id: int = Field(foreign_key='project.id', index=True)
    """Project primary key."""
    run_attempt: int = 1
    """Attempt number."""
    run_number: int = 0
    """Run number."""
    run_started_at: datetime | None = _dt(nullable=True)
    """Start time."""
    status: str = ''
    """Status, such as ``queued``, ``in_progress``, or ``completed``."""
    updated_at: datetime | None = _dt(nullable=True)
    """Last update time. For completed runs this approximates the end time."""
    workflow_id: int = Field(index=True, sa_type=BigInteger)
    """GitHub workflow identifier."""


class Event(SQLModel, table=True):
    """An activity event from the GitHub events API, a webhook, the search API, or the refresher."""

    actor: str = ''
    """Login of the user that caused the event."""
    created_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime, index=True)
    """Event time."""
    id: str = Field(primary_key=True)
    """Unique identifier (GitHub event ID, webhook delivery ID, comment ID, or thread ID)."""
    repo_full_name: str = Field(default='', index=True)
    """``owner/name`` of the related repository."""
    source: str = ''
    """``events-api``, ``webhook``, ``search``, or ``refresher``."""
    summary: str = ''
    """Human-readable summary."""
    type: str = ''
    """Event type, such as ``PushEvent`` or ``workflow_run``."""
    url: str = ''
    """Link to the related page."""


class User(SQLModel, table=True):
    """A user who signs in with passkeys."""

    created_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime)
    """Creation time."""
    display_name: str = ''
    """Name shown in the interface."""
    github_login: str | None = Field(default=None, index=True, unique=True)
    """Linked GitHub account, or ``None`` when GitHub is not connected."""
    github_scopes: str = ''
    """Scopes granted to the GitHub OAuth token, comma separated."""
    github_token: str = ''
    """GitHub OAuth token, encrypted with the server secret key."""
    handle: str = Field(index=True, unique=True)
    """WebAuthn user handle, base64url encoded."""
    id: int | None = Field(default=None, primary_key=True)
    """Primary key."""
    name: str = Field(index=True, unique=True)
    """Unique user name."""


class Credential(SQLModel, table=True):
    """A passkey registered by a user."""

    backed_up: bool = False
    """Whether the authenticator reported the credential as backed up (synced)."""
    created_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime)
    """Registration time."""
    id: str = Field(primary_key=True)
    """Credential ID, base64url encoded."""
    last_used_at: datetime | None = _dt(nullable=True)
    """Time of the last successful sign-in."""
    public_key: str = ''
    """COSE public key, base64url encoded."""
    sign_count: int = Field(default=0, sa_type=BigInteger)
    """Signature counter reported by the authenticator."""
    transports: list[str] = _json()
    """Transports reported by the browser, such as ``internal`` or ``usb``."""
    user_id: int = Field(foreign_key='user.id', index=True)
    """Owner primary key."""


class AuthChallenge(SQLModel, table=True):
    """A pending WebAuthn ceremony."""

    challenge: str = ''
    """Challenge, base64url encoded."""
    expires_at: datetime = _dt()
    """Expiry time."""
    id: str = Field(primary_key=True)
    """Random identifier returned to the browser."""
    kind: str = ''
    """``authentication``, ``oauth``, or ``registration``."""
    user_display_name: str = ''
    """Display name for a registration."""
    user_handle: str = ''
    """User handle for a registration, base64url encoded."""
    user_id: int | None = None
    """Existing user adding a passkey, or ``None`` for a new user."""
    user_name: str = ''
    """User name for a registration."""


class AuthSession(SQLModel, table=True):
    """A signed-in browser session."""

    created_at: datetime = Field(default_factory=utc_now, sa_type=_UTCDateTime)
    """Creation time."""
    expires_at: datetime = _dt(index=True)
    """Expiry time."""
    token_hash: str = Field(primary_key=True)
    """SHA-256 hex digest of the session token. The token itself is never stored."""
    user_id: int = Field(foreign_key='user.id', index=True)
    """User primary key."""
