"""Data classes for ultra-todo."""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ('Project', 'UltraTodoConfig')

from typing import TYPE_CHECKING, Any
import re

from typing_extensions import override

if TYPE_CHECKING:
    from datetime import datetime

    from .providers import ProviderConfig
    from .typing import ReadTheDocsInfo, Repo

_VERSION_TAG_RE = re.compile(r'^v[0-9]')


@dataclass
class UltraTodoConfig:
    """Configuration for ``UltraTodo``."""

    coverage_exceptions: set[str]
    """Projects not required to have coverage."""
    docs_exceptions: set[str]
    """Projects not required to have documentation."""
    exclusions: set[str]
    """Projects to exclude from the table."""
    fork_exceptions: set[str]
    """Forks to still include in the table."""
    man_exceptions: set[str]
    """Projects not required to have a manual page."""
    npm_publish_exceptions: set[str]
    """TypeScript or other Node-based projects not published on npm."""
    python_exceptions: set[str]
    """Projects that may look like Python projects but are not."""
    rtd_mapping: dict[str, str]
    """Mapping of GitHub project names to ReadTheDocs/PyPI names."""
    tags_exceptions: set[str]
    """Projects not required to have tags."""
    tests_exceptions: set[str]
    """Projects not required to have tests."""
    github_username: str = ''
    """GitHub username whose repositories are tracked.

    Deprecated: use ``providers`` instead. Kept for backward compatibility - when set and
    ``providers`` is empty, a single GitHub provider is created automatically.
    """
    providers: list[ProviderConfig] = field(default_factory=list)
    """List of provider configurations. When empty, falls back to ``github_username``."""
    requests_timeout: int = 10
    """Timeout for HTTP requests."""
    max_concurrent_requests: int = 3
    """Maximum number of in-flight HTTP requests at any time."""


@dataclass
class Project:
    """Project data class."""

    config: UltraTodoConfig
    """``UltraTodoConfig`` instance."""
    name: str
    """Project name."""
    repo: Repo
    """Repository data."""
    can_get_tags: bool = True
    """Whether the tags URL can be accessed."""
    coveralls: dict[str, Any] | None = None
    """Coveralls data, if available."""
    has_man_page: bool = False
    """If the project has a man page."""
    has_qa_yml: bool = False
    """If the project has a ``qa.yml`` file."""
    has_tags: bool = False
    """If the project has tags."""
    is_python: bool = False
    """If the project is a Python project."""
    pages_in_ci: bool = False
    """If the project has documentation built in CI (GitHub Pages)."""
    rtd: ReadTheDocsInfo | None = None
    """ReadTheDocs data, if available."""
    stubs_only: bool = False
    """If the project is a stubs-only project."""
    tests_in_ci: bool = False
    """If the project has tests in CI."""
    tags: list[dict[str, str]] = field(default_factory=list)
    """Tag dictionaries as returned by the provider, in API-default order (newest first)."""
    commits_since_count: int | None = None
    """Number of commits on the default branch since the latest version tag.

    ``None`` when the count is unknown (no tag, tags excluded, or the comparison API failed).
    """
    latest_release_date: datetime | None = None
    """Commit date of the latest version-style tag."""
    latest_release_has_release: bool = False
    """Whether the latest version-style tag has a published release object."""
    open_pull_requests_count: int = 0
    """Number of open pull (or merge) requests."""
    @property
    def last_updated(self) -> str:
        """The last updated date."""
        return self.repo['pushed_at']

    @property
    def default_branch(self) -> str:
        """The default branch."""
        return self.repo['default_branch']

    @property
    def open_issues(self) -> int:
        """
        The number of open issues, excluding pull requests.

        Returns
        -------
        int
            Number of open issues. ``0`` when issues are disabled. For GitHub providers, the
            ``open_issues_count`` field returned by the repos API includes pull requests, so
            the open pull request count is subtracted.
        """
        if not self.repo['has_issues']:
            return 0
        total = self.repo['open_issues_count']
        if self.repo['provider_type'] in {'github', 'github-enterprise'}:
            return max(total - self.open_pull_requests_count, 0)
        return total

    @property
    def has_pages(self) -> bool:
        """Check if the repository has GitHub Pages enabled."""
        return self.repo['has_pages']

    @property
    def has_issues(self) -> bool:
        """Check if the repository has issues."""
        return self.repo['has_issues']

    @property
    def size(self) -> int:
        """The size of the repository."""
        return self.repo['size']

    @property
    def stars(self) -> int:
        """The number of stars."""
        return self.repo['stargazers_count']

    @property
    def forks(self) -> int:
        """The number of forks."""
        return self.repo['forks_count']

    @property
    def watchers(self) -> int:
        """The number of watchers."""
        return self.repo['watchers_count']

    @property
    def license(self) -> str:
        """The license."""
        return (self.repo['license'] or {}).get('spdx_id', 'unknown')

    @property
    def tags_url(self) -> str:
        """The tags URL."""
        return self.repo['tags_url']

    @property
    def contents_url(self) -> str:
        """The contents URL."""
        return self.repo['contents_url'].replace('/{+path}', '')

    @property
    def html_url(self) -> str:
        """The HTML URL."""
        return self.repo['html_url']

    @property
    def owner_login(self) -> str:
        """The owner name."""
        return self.repo['owner']['login']

    @property
    def provider_type(self) -> str:
        """The provider type."""
        return self.repo['provider_type']

    @property
    def covered_percent(self) -> float | None:
        """The covered percent from coveralls data."""
        if self.coveralls:
            return self.coveralls.get('covered_percent')
        return None

    @property
    def score(self) -> int:
        """Calculate the score based on the project data."""
        total: float = 7 if self.has_qa_yml else 0
        total += 6 if self.has_tags else 0
        total += 5 if self.tests_in_ci else 0
        total += 4 + (self.covered_percent or 0)
        total += 3 if self.has_man_page else 0
        total += 2 if self.is_python and self.rtd else 0
        total += 1 if self.license != 'unknown' else 0
        return round(total)

    @property
    def type(self) -> str:
        """Project type."""
        return self.repo['project_type']

    @property
    def latest_release_tag(self) -> str | None:
        """The latest version-style tag (matching ``^v[0-9]``) or ``None``."""
        for t in self.tags:
            if _VERSION_TAG_RE.match(t.get('name', '')):
                return t['name']
        return None

    @override
    def __hash__(self) -> int:
        return hash(self.repo['html_url'])
