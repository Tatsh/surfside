"""Data classes for ultra-todo."""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ('Project', 'UltraTodoConfig', 'project_is_stubs_only')

from typing import TYPE_CHECKING, Any
import re

from typing_extensions import override

if TYPE_CHECKING:
    from .providers import ProviderConfig
    from .typing import FailingWorkflow, ReadTheDocsInfo, Repo

_VERSION_TAG_RE = re.compile(r'^v[0-9]')


def project_is_stubs_only(repo: Repo, name: str) -> bool:
    """
    Check if a repository is stubs only.

    Parameters
    ----------
    repo : Repo
        Repository data.
    name : str
        Project name.

    Returns
    -------
    bool
        ``True`` if the project is a Python stubs-only project.
    """
    return repo['project_type'] == 'python' and name.endswith(('-types', '-stubs'))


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
    github_pages_badge_template: str = (
        '[![pages-build-deployment](https://github.com/%(github_username)s/%(project_name)s/actions/'
        'workflows/pages/pages-build-deployment/badge.svg)](https://%(lower_github_username)s.github.io/'
        '/%(project_name)s/)')
    """
    Markdown badge template for GitHub Pages deployment.

    Must have references to ``github_username``, ``project_name``, and ``lower_github_username``.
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
    legacy_pages: bool = False
    """If the project has legacy GitHub Pages (used for non-Python projects only)."""
    pages_in_ci: bool = False
    """If the project has documentation built in CI (GitHub Pages)."""
    rtd: ReadTheDocsInfo | None = None
    """ReadTheDocs data, if available."""
    stubs_only: bool = False
    """If the project is a stubs-only project."""
    tests_in_ci: bool = False
    """If the project has tests in CI."""
    failing_workflows: tuple[FailingWorkflow, ...] = ()
    """Workflows whose last run did not complete successfully, paired with run URLs."""
    tags: list[dict[str, str]] = field(default_factory=list)
    """Tag dictionaries as returned by the provider, in API-default order (newest first)."""
    commits_since_count: int | None = None
    """Number of commits on the default branch since the latest version tag.

    ``None`` when the count is unknown (no tag, tags excluded, or the comparison API failed).
    """
    latest_release_has_release: bool = False
    """Whether the latest version-style tag has a published release object."""
    open_pull_requests_count: int = 0
    """Number of open pull (or merge) requests."""
    @property
    def last_updated(self) -> str:
        """Get the last updated date."""
        return self.repo['pushed_at']

    @property
    def default_branch(self) -> str:
        """Get the default branch."""
        return self.repo['default_branch']

    @property
    def open_issues(self) -> int:
        """
        Get the number of open issues, excluding pull requests.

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
        """Get the size of the repository."""
        return self.repo['size']

    @property
    def stars(self) -> int:
        """Get the number of stars."""
        return self.repo['stargazers_count']

    @property
    def forks(self) -> int:
        """Get the number of forks."""
        return self.repo['forks_count']

    @property
    def watchers(self) -> int:
        """Get the number of watchers."""
        return self.repo['watchers_count']

    @property
    def license(self) -> str:
        """Get the license."""
        return (self.repo['license'] or {}).get('spdx_id', 'unknown')

    @property
    def tags_url(self) -> str:
        """Get the tags URL."""
        return self.repo['tags_url']

    @property
    def contents_url(self) -> str:
        """Get the contents URL."""
        return self.repo['contents_url'].replace('/{+path}', '')

    @property
    def html_url(self) -> str:
        """Get the HTML URL."""
        return self.repo['html_url']

    @property
    def owner_login(self) -> str:
        """Get the owner name."""
        return self.repo['owner']['login']

    @property
    def provider_type(self) -> str:
        """Get the provider type."""
        return self.repo['provider_type']

    @property
    def covered_percent(self) -> int | None:
        """Get the covered percent from coveralls data."""
        if self.coveralls:
            return self.coveralls.get('covered_percent')
        return None

    @property
    def _badge_username(self) -> str:
        return self.repo['owner']['login']

    @property
    def qa_badge_uri(self) -> str:
        """Get the QA badge URI."""
        if not self.has_qa_yml:
            return ''
        if self.repo['provider_type'] == 'gitlab':
            return f'{self.html_url}/badges/{self.default_branch}/pipeline.svg'
        return f'{self.html_url}/actions/workflows/qa.yml/badge.svg'

    @property
    def qa_badge_markdown(self) -> str:
        """Get the QA badge markdown."""
        if not self.has_qa_yml:
            return ''
        if self.repo['provider_type'] == 'gitlab':
            return f'[![Pipeline]({self.qa_badge_uri})]({self.html_url}/-/pipelines)'
        return f'[![QA]({self.qa_badge_uri})]({self.html_url}/actions/workflows/qa.yml)'

    @property
    def tests_badge_uri(self) -> str:
        """Get the tests badge URI."""
        if self.name in self.config.tests_exceptions or project_is_stubs_only(self.repo, self.name):
            return ''
        if self.repo['provider_type'] == 'gitlab':
            return f'{self.html_url}/badges/{self.default_branch}/pipeline.svg'
        return f'{self.html_url}/actions/workflows/tests.yml/badge.svg'

    @property
    def tests_badge_markdown(self) -> str:
        """Get the tests badge markdown."""
        if not self.tests_in_ci:
            return ''
        if self.name in self.config.tests_exceptions or project_is_stubs_only(self.repo, self.name):
            return 'n/a'
        if self.repo['provider_type'] == 'gitlab':
            return f'[![Pipeline]({self.tests_badge_uri})]({self.html_url}/-/pipelines)'
        return f'[![Tests]({self.tests_badge_uri})]({self.html_url}/actions/workflows/tests.yml)'

    @property
    def score(self) -> int:
        """Calculate the score based on the project data."""
        total = 7 if self.has_qa_yml else 0
        total += 6 if self.has_tags else 0
        total += 5 if self.tests_in_ci else 0
        total += 4 + (self.covered_percent or 0)
        total += 3 if self.has_man_page else 0
        total += 2 if self.is_python and self.rtd else 0
        total += 1 if self.license != 'unknown' else 0
        return total

    @property
    def coverage_badge_markdown(self) -> str:
        """Get the coverage badge markdown."""
        if not self.coveralls:
            return ''
        if (self.name in self.config.tests_exceptions
                or self.name in self.config.coverage_exceptions
                or project_is_stubs_only(self.repo, self.name)):
            return 'n/a'
        if self.repo['provider_type'] == 'gitlab':
            return (f'[![Coverage]({self.html_url}/badges/{self.default_branch}/coverage.svg)]'
                    f'({self.html_url}/-/pipelines)')
        u = self._badge_username
        return (f'[![Coverage Status](https://coveralls.io/repos/github/{u}/'
                f'{self.name}/badge.svg?branch=master)](https://coveralls.io/github/{u}/'
                f'{self.name}?branch={self.default_branch})')

    @property
    def rtd_badge_markdown(self) -> str:
        """Get the ReadTheDocs badge markdown."""
        if not self.is_python or project_is_stubs_only(self.repo, self.name):
            u = self._badge_username
            return self.config.github_pages_badge_template % {
                'github_username': u,
                'lower_github_username': u.lower(),
                'project_name': self.name,
            }
        name = self.config.rtd_mapping.get(self.name, self.name)
        return (f'[![Documentation Status](https://readthedocs.org/projects/{name}/'
                f'badge/?version=latest)](https://{name}.readthedocs.org/'
                '?badge=latest)')

    @property
    def type(self) -> str:
        """Project type."""
        return self.repo['project_type']

    @property
    def latest_release_tag(self) -> str | None:
        """Get the latest version-style tag (matching ``^v[0-9]``) or ``None``."""
        for t in self.tags:
            if _VERSION_TAG_RE.match(t.get('name', '')):
                return t['name']
        return None

    @property
    def latest_release_display(self) -> str:
        """
        Get the latest version-style tag as a Markdown link, or ``n/a``.

        The link points to the provider release page when a release exists for the tag, or to
        the tag page otherwise.

        Returns
        -------
        str
            Markdown of the form ``[tag](url)`` or ``n/a``.
        """
        if self.name in self.config.tags_exceptions:
            return 'n/a'
        tag = self.latest_release_tag
        if tag is None:
            return 'n/a'
        is_gitlab = self.repo['provider_type'] == 'gitlab'
        if self.latest_release_has_release:
            segment = '/-/releases/' if is_gitlab else '/releases/tag/'
        else:
            segment = '/-/tags/' if is_gitlab else '/tree/'
        return f'[{tag}]({self.html_url}{segment}{tag})'

    @property
    def open_issues_display(self) -> str:
        """
        Get the open-issue count as a Markdown link to the issues page.

        Returns ``n/a`` when issues are disabled on the repository, ``0`` when issues are
        enabled but none are open, and a Markdown link otherwise.

        Returns
        -------
        str
            ``n/a``, ``0``, or Markdown of the form ``[count](url)`` linking to the provider
            issues page.
        """
        if not self.has_issues:
            return 'n/a'
        if self.open_issues == 0:
            return '0'
        segment = '/-/issues' if self.repo['provider_type'] == 'gitlab' else '/issues'
        return f'[{self.open_issues}]({self.html_url}{segment})'

    @property
    def open_pull_requests_display(self) -> str:
        """
        Get the open pull request count as a Markdown link to the pulls/merge requests page.

        Returns
        -------
        str
            ``0`` when there are no open pull requests, otherwise Markdown of the form
            ``[count](url)`` linking to the provider pulls (``/-/merge_requests`` on GitLab)
            page.
        """
        if self.open_pull_requests_count == 0:
            return '0'
        segment = ('/-/merge_requests' if self.repo['provider_type'] == 'gitlab' else '/pulls')
        return f'[{self.open_pull_requests_count}]({self.html_url}{segment})'

    @property
    def forks_display(self) -> str:
        """
        Get the fork count as a Markdown link to the forks page.

        The count is rendered as a plain string when the fork count is zero, since the forks
        page is uninformative without any forks.

        Returns
        -------
        str
            Markdown of the form ``[count](url)`` linking to the provider forks page, or the
            plain count when zero.
        """
        if self.forks == 0:
            return '0'
        segment = '/-/forks' if self.repo['provider_type'] == 'gitlab' else '/forks'
        return f'[{self.forks}]({self.html_url}{segment})'

    @property
    def stars_watchers_display(self) -> str:
        """
        Get the watchers count as a Markdown link to the stargazers page.

        The count is rendered as a plain string when the watcher count is zero, since the
        stargazers page is uninformative without any stargazers. GitLab calls the equivalent
        page "starrers".

        Returns
        -------
        str
            Markdown of the form ``[count](url)`` linking to the provider stargazers
            (``/-/starrers`` on GitLab) page, or the plain count when zero.
        """
        if self.watchers == 0:
            return '0'
        segment = '/-/starrers' if self.repo['provider_type'] == 'gitlab' else '/stargazers'
        return f'[{self.watchers}]({self.html_url}{segment})'

    @property
    def commits_since_display(self) -> str:
        """
        Get the commits-since count as a Markdown link to the provider compare page.

        Returns
        -------
        str
            Markdown of the form ``[N](url)`` where ``url`` points to the compare page from the
            latest version-style tag to ``HEAD``, or ``n/a`` when there is no applicable tag or
            count.
        """
        if self.name in self.config.tags_exceptions or self.latest_release_tag is None:
            return 'n/a'
        if self.commits_since_count is None:
            return 'n/a'
        if self.commits_since_count == 0:
            return '0'
        compare = '/-/compare/' if self.repo['provider_type'] == 'gitlab' else '/compare/'
        return (f'[{self.commits_since_count}]'
                f'({self.html_url}{compare}{self.latest_release_tag}...HEAD)')

    @override
    def __hash__(self) -> int:
        return hash(self.repo['html_url'])
