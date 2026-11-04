"""Typing helpers."""
from __future__ import annotations

from typing import Any, Literal, NamedTuple, TypeAlias, TypedDict

__all__ = ('ChatEffort', 'FailingWorkflow', 'ProjectType', 'ProviderType', 'ReadTheDocsInfo',
           'Repo', 'RepoOwner', 'WebhookResult')

WebhookResult: TypeAlias = Literal['created', 'failed', 'updated']
"""Outcome of installing a repository webhook.

:meta hide-value:
"""

ChatEffort: TypeAlias = Literal['high', 'low', 'max', 'medium', 'xhigh']
"""Effort levels accepted by the chat model.

:meta hide-value:
"""


class FailingWorkflow(NamedTuple):
    """A workflow whose most recent run did not succeed, plus a link to the run."""

    name: str
    """Workflow display name (or repository name when listing workflows itself failed)."""
    url: str
    """Markdown link target. That is, the failed run page when known, otherwise the workflow or
    actions page on the provider."""


class RepoOwner(TypedDict):
    """Repository owner."""
    login: str
    """Owner login name."""


ProjectType: TypeAlias = Literal['python', 'c', 'c++', 'lua', 'typescript', 'swift', 'other']
"""Supported project types.

:meta hide-value:
"""
ProviderType: TypeAlias = Literal['github', 'github-enterprise', 'gitlab']
"""Supported provider types.

:meta hide-value:
"""


class Repo(TypedDict):
    """Repository information."""
    archived: bool
    """Indicates if the repository is archived."""
    contents_url: str
    """Contents URL."""
    default_branch: str
    """Default branch name."""
    fork: bool
    """Indicates if the repository is a fork."""
    forks_count: int
    """Fork count."""
    has_pages: bool
    """Indicates if the repository has GitHub Pages enabled."""
    has_issues: bool
    """Indicates if the repository has issues enabled."""
    html_url: str
    """HTML URL of the repository."""
    license: dict[str, str] | None
    """License information, if available."""
    name: str
    """Repository name."""
    open_issues_count: int
    """Open issues count."""
    owner: RepoOwner
    """Repository owner information."""
    project_id: str
    """Provider-specific project identifier (e.g. 'owner/name' for GitHub, numeric ID for GitLab).
    """
    project_type: ProjectType
    """Project type (e.g., 'python', 'typescript')."""
    provider_type: ProviderType
    """Provider type that sourced this repository."""
    pushed_at: str
    """Last pushed date."""
    size: int
    """Size in KiB."""
    stargazers_count: int
    """Star count."""
    tags_url: str
    """Tags URL."""
    watchers_count: int
    """Watcher count."""


class ReadTheDocsInfo(TypedDict):
    """ReadTheDocs information."""
    last_build: dict[str, Any]
    """Last build information."""
