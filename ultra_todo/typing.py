"""Typing helpers."""
from __future__ import annotations

from typing import Any, TypedDict


class RepoOwner(TypedDict):
    """Repository owner."""
    login: str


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
    pushed_at: str
    """Last pushed date."""
    size: int
    """Size in bytes."""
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
