"""Provider implementations for different Git hosting platforms."""
from __future__ import annotations

__all__ = ('GitHubProvider', 'GitLabProvider', 'Provider', 'ProviderConfig')

from abc import ABC, abstractmethod
from base64 import b64decode
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import quote as url_quote
import asyncio
import logging
import re

from typing_extensions import override

from .typing import FailingWorkflow
from .utils.session import build_github_session, build_session

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from niquests_cache import AsyncCachedSession

    from .typing import ProjectType, ProviderType, Repo

log = logging.getLogger(__name__)

_SUCCESSFUL_CONCLUSIONS = frozenset({'cancelled', 'neutral', 'skipped', 'success'})
"""Workflow run conclusions treated as non-failing.

:meta hide-value:
"""


@dataclass
class ProviderConfig:
    """Configuration for a single provider instance."""
    type: ProviderType
    """Provider type."""
    username: str
    """Username or group whose repositories are tracked."""
    token: str
    """Authentication token."""
    base_url: str = ''
    """Base URL for the API. Auto-set for public instances if empty."""
    extra: dict[str, Any] = field(default_factory=dict)
    """Extra provider-specific configuration."""


class Provider(ABC):
    """Abstract base for Git hosting providers."""
    def __init__(self,
                 config: ProviderConfig,
                 *,
                 timeout: int = 10,
                 semaphore: asyncio.Semaphore | None = None) -> None:
        """
        Initialise the provider.

        Parameters
        ----------
        config : ProviderConfig
            Provider configuration.
        timeout : int
            HTTP request timeout in seconds.
        semaphore : asyncio.Semaphore | None
            Shared semaphore bounding concurrent HTTP requests. When ``None``, a local semaphore
            with a limit of ``3`` is created.
        """
        self._config = config
        self._timeout = timeout
        self._semaphore = semaphore or asyncio.Semaphore(3)
        self._session = self._build_session()
        self._setup_session()

    def _build_session(self) -> AsyncCachedSession:
        return build_session(self._semaphore)

    @abstractmethod
    def _setup_session(self) -> None:
        ...

    @property
    def session(self) -> AsyncCachedSession:
        """The authenticated async session."""
        return self._session

    @property
    def semaphore(self) -> asyncio.Semaphore:
        """The shared concurrency semaphore."""
        return self._semaphore

    @property
    def username(self) -> str:
        """The configured username."""
        return self._config.username

    @property
    @abstractmethod
    def provider_type(self) -> ProviderType:
        """The provider type identifier."""

    @property
    @abstractmethod
    def web_base_url(self) -> str:
        """The base URL for human-facing links."""

    @property
    @abstractmethod
    def api_base_url(self) -> str:
        """The base URL for API calls."""

    @abstractmethod
    def iter_repos(self) -> AsyncIterator[Repo]:
        """Yield normalised ``Repo`` dicts for the configured user.

        Repos are already filtered by owner. Callers handle archived/fork/exclusion filtering.
        """

    @abstractmethod
    async def file_exists(self, repo: Repo, path: str) -> bool:
        """
        Check whether *path* exists in the repository.

        Parameters
        ----------
        repo : Repo
            Repository data.
        path : str
            File path to check.

        Returns
        -------
        bool
            ``True`` if the file exists.
        """

    @abstractmethod
    async def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        """
        Return raw file content, or ``None`` if not found.

        Parameters
        ----------
        repo : Repo
            Repository data.
        path : str
            File path to retrieve.

        Returns
        -------
        bytes | None
            File content, or ``None`` if not found.
        """

    @abstractmethod
    async def can_get_tags(self, repo: Repo) -> bool:
        """
        Return ``False`` if the tags endpoint is legally blocked (HTTP 451).

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        bool
            ``True`` if tags can be fetched.
        """

    @abstractmethod
    async def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        """
        Return the list of tags.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        list[dict[str, str]]
            List of tag dictionaries.
        """

    @abstractmethod
    async def commits_since(self, repo: Repo, tag: str) -> int | None:
        """
        Return the number of commits on the default branch since *tag*.

        Parameters
        ----------
        repo : Repo
            Repository data.
        tag : str
            Tag (or release) name to compare against.

        Returns
        -------
        int | None
            Number of commits ahead, or ``None`` if the comparison is unavailable.
        """

    @abstractmethod
    async def release_exists(self, repo: Repo, tag: str) -> bool:
        """
        Return ``True`` when a published release is associated with *tag*.

        Parameters
        ----------
        repo : Repo
            Repository data.
        tag : str
            Tag name to check.

        Returns
        -------
        bool
            ``True`` if a release object exists for the tag.
        """

    @abstractmethod
    async def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return pages/deployment info, or ``None`` if not applicable.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        dict[str, Any] | None
            Pages information, or ``None`` if unavailable.
        """

    @abstractmethod
    async def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return Coveralls JSON data, or ``None`` if unavailable.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        dict[str, Any] | None
            Coveralls data, or ``None`` if unavailable.
        """

    @abstractmethod
    async def open_pull_requests_count(self, repo: Repo) -> int:
        """
        Return the number of open pull (or merge) requests.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        int
            Number of open pull requests, or ``0`` if unavailable.
        """

    @abstractmethod
    async def all_workflows_successful(self, repo: Repo) -> tuple[FailingWorkflow, ...]:
        """
        Return failing workflows with links to their most recent completed runs.

        Runs that are still in progress, queued, or otherwise not completed are ignored;
        the most recent **completed** run is the one classified.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        tuple[FailingWorkflow, ...]
            An empty tuple when every workflow's most recent completed run concluded with
            ``'success'``, ``'cancelled'``, ``'skipped'``, or ``'neutral'``. Otherwise, a
            tuple of :py:class:`~ultra_todo.typing.FailingWorkflow` entries pairing the
            workflow name with a URL that points to the failed run (or to the workflow page
            when the run is unavailable).
        """

    async def ci_workflow_exists(self, repo: Repo, name: str) -> bool:
        """
        Check if a CI workflow with the given *name* exists.

        Parameters
        ----------
        repo : Repo
            Repository data.
        name : str
            Workflow name.

        Returns
        -------
        bool
            ``True`` if the workflow file exists.
        """
        return await self.file_exists(repo, f'.github/workflows/{name}.yml')

    async def detect_project_type(self, repo: Repo) -> ProjectType:
        """
        Detect the project type from ``.wiswa.jsonnet``.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        ProjectType
            The detected project type.
        """
        content = await self.get_file_content(repo, '.wiswa.jsonnet')
        if content is not None:
            text = content.decode()
            m = re.search(r"project_type: '(?P<type>python|c\+\+|c|lua|typescript|swift|other)',?$",
                          text,
                          flags=re.MULTILINE)
            return cast('ProjectType', m.group('type')) if m else 'python'
        return 'other'


class GitHubProvider(Provider):
    """Provider for GitHub.com and GitHub Enterprise."""
    @property
    @override
    def provider_type(self) -> ProviderType:
        """``'github'`` or ``'github-enterprise'``."""
        return 'github-enterprise' if self._config.base_url else 'github'

    @property
    @override
    def web_base_url(self) -> str:
        """The web base URL for this GitHub instance."""
        if self._config.base_url:
            return self._config.base_url.removesuffix('/api/v3').rstrip('/')
        return 'https://github.com'

    @property
    @override
    def api_base_url(self) -> str:
        """The API base URL for this GitHub instance."""
        if self._config.base_url:
            url = self._config.base_url.rstrip('/')
            return url if url.endswith('/api/v3') else f'{url}/api/v3'
        return 'https://api.github.com'

    @override
    def _build_session(self) -> AsyncCachedSession:
        return build_github_session(self._semaphore)

    @override
    def _setup_session(self) -> None:
        self._session.headers.update({
            'Accept': 'application/vnd.github.object+json',
            'Authorization': f'token {self._config.token}',
            'User-Agent': f'ultra-todo (+https://github.com/{self._config.username})',
            'X-GitHub-Api-Version': '2022-11-28'
        })

    @override
    async def iter_repos(self) -> AsyncIterator[Repo]:
        """
        Yield repos from the GitHub API, filtered by owner.

        Yields
        ------
        Repo
            Normalised repository data.
        """
        has_next_page = True
        page_number = 1
        while has_next_page:
            r = await self._session.get(f'{self.api_base_url}/user/repos',
                                        params={
                                            'direction': 'desc',
                                            'page': str(page_number),
                                            'per_page': '100',
                                            'sort': 'pushed',
                                            'type': 'public'
                                        },
                                        timeout=self._timeout)
            r.raise_for_status()
            has_next_page = 'link' in r.headers and 'rel="next"' in str(r.headers['link'])
            page_number += 1
            for repo_data in r.json():
                if repo_data['owner']['login'] != self._config.username:
                    log.debug('Skipping %s: not owned by %s.', repo_data['name'],
                              self._config.username)
                    continue
                yield await self.normalise_repo(repo_data)

    async def get_repo(self, name: str) -> Repo | None:
        """
        Fetch a repository owned by the configured user.

        Parameters
        ----------
        name : str
            Repository name.

        Returns
        -------
        Repo | None
            Normalised repository data, or ``None`` when the repository cannot be fetched.
        """
        r = await self._session.get(f'{self.api_base_url}/repos/{self._config.username}/{name}',
                                    timeout=self._timeout)
        if not r.ok:
            return None
        return await self.normalise_repo(r.json())

    async def normalise_repo(self, repo_data: dict[str, Any]) -> Repo:
        """
        Convert a GitHub repository API object to a :py:class:`~ultra_todo.typing.Repo` dictionary.

        Parameters
        ----------
        repo_data : dict[str, Any]
            Repository object returned by the GitHub API.

        Returns
        -------
        Repo
            Normalised repository data, including the detected project type.
        """
        repo: Repo = {
            'archived': repo_data['archived'],
            'contents_url': repo_data['contents_url'],
            'default_branch': repo_data['default_branch'],
            'fork': repo_data['fork'],
            'forks_count': repo_data['forks_count'],
            'has_issues': repo_data['has_issues'],
            'has_pages': repo_data['has_pages'],
            'html_url': repo_data['html_url'],
            'license': repo_data.get('license'),
            'name': repo_data['name'],
            'open_issues_count': repo_data['open_issues_count'],
            'owner': repo_data['owner'],
            'project_id': f'{repo_data["owner"]["login"]}/{repo_data["name"]}',
            'project_type': 'other',
            'provider_type': self.provider_type,
            'pushed_at': repo_data['pushed_at'],
            'size': repo_data['size'],
            'stargazers_count': repo_data['stargazers_count'],
            'tags_url': repo_data['tags_url'],
            'watchers_count': repo_data['watchers_count']
        }
        repo['project_type'] = await self.detect_project_type(repo)
        log.info('Repo %s/%s is of type "%s".', repo['owner']['login'], repo['name'],
                 repo['project_type'])
        return repo

    @staticmethod
    def _contents_url(repo: Repo) -> str:
        return repo['contents_url'].replace('/{+path}', '')

    @override
    async def file_exists(self, repo: Repo, path: str) -> bool:
        """
        Check whether *path* exists via the GitHub contents API.

        Returns
        -------
        bool
            ``True`` if the file exists.
        """
        r = await self._session.get(f'{self._contents_url(repo)}/{path}', timeout=self._timeout)
        return r.ok

    @override
    async def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        """
        Return decoded file content from the GitHub contents API.

        Returns
        -------
        bytes | None
            File content, or ``None`` if not found.
        """
        r = await self._session.get(f'{self._contents_url(repo)}/{path}', timeout=self._timeout)
        if not r.ok:
            return None
        data = r.json()
        if data.get('encoding') == 'base64':
            return b64decode(data['content'])
        return str(data.get('content', '')).encode()

    @override
    async def can_get_tags(self, repo: Repo) -> bool:
        """
        Return ``False`` when the tags URL returns HTTP 451.

        Returns
        -------
        bool
            ``True`` if tags can be fetched.
        """
        r = await self._session.get(repo['tags_url'], timeout=self._timeout)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    @override
    async def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        """
        Return the list of tags from the GitHub API.

        Returns
        -------
        list[dict[str, str]]
            List of tag dictionaries.
        """
        r = await self._session.get(repo['tags_url'], timeout=self._timeout)
        r.raise_for_status()
        result: list[dict[str, str]] = r.json()
        return result

    @override
    async def commits_since(self, repo: Repo, tag: str) -> int | None:
        """
        Return the number of commits ahead of *tag* on the default branch.

        Returns
        -------
        int | None
            Number of commits ahead, or ``None`` if the compare API call fails.
        """
        u = self._config.username
        branch = repo['default_branch']
        r = await self._session.get(
            f'{self.api_base_url}/repos/{u}/{repo["name"]}/compare/{tag}...{branch}',
            timeout=self._timeout)
        if not r.ok:
            return None
        ahead_by = r.json().get('ahead_by')
        return int(ahead_by) if ahead_by is not None else None

    @override
    async def release_exists(self, repo: Repo, tag: str) -> bool:
        """
        Return ``True`` when a GitHub release is associated with *tag*.

        Returns
        -------
        bool
            ``True`` if the release-by-tag endpoint returns a release.
        """
        u = self._config.username
        r = await self._session.get(
            f'{self.api_base_url}/repos/{u}/{repo["name"]}/releases/tags/{tag}',
            timeout=self._timeout)
        return r.ok

    @override
    async def open_pull_requests_count(self, repo: Repo) -> int:
        """
        Return the count of open pull requests via the GitHub search API.

        Returns
        -------
        int
            Number of open pull requests, or ``0`` if the search call fails.
        """
        u = self._config.username
        r = await self._session.get(f'{self.api_base_url}/search/issues',
                                    params={
                                        'q': f'repo:{u}/{repo["name"]} is:pr is:open',
                                        'per_page': '1'
                                    },
                                    timeout=self._timeout)
        if not r.ok:
            return 0
        total = r.json().get('total_count', 0)
        return int(total)

    @override
    async def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return GitHub Pages info, or ``None`` if pages are not enabled.

        Returns
        -------
        dict[str, Any] | None
            Pages information, or ``None`` if unavailable.
        """
        if not repo['has_pages']:
            return None
        u = self._config.username
        r = await self._session.get(f'{self.api_base_url}/repos/{u}/{repo["name"]}/pages',
                                    timeout=self._timeout)
        if not r.ok:
            return None
        result: dict[str, Any] = r.json()
        return result

    @override
    async def all_workflows_successful(self, repo: Repo) -> tuple[FailingWorkflow, ...]:
        """
        Return failing workflows with links to their most recent completed runs.

        The runs endpoint is queried with ``status=completed`` so that workflows currently
        running, queued, or waiting are not classified; the most recent **completed** run is
        what determines success or failure.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        tuple[FailingWorkflow, ...]
            An empty tuple when all workflows' most recent completed runs have non-failing
            conclusions, otherwise the failing workflows paired with a URL pointing to the
            failed run (or to the workflow page when the run is unavailable).
        """
        u = self._config.username
        r = await self._session.get(
            f'{self.api_base_url}/repos/{u}/{repo["name"]}/actions/workflows',
            params={'per_page': '100'},
            timeout=self._timeout)
        if not r.ok:
            return (FailingWorkflow(name=repo['name'], url=f'{repo["html_url"]}/actions'),)
        failing: list[FailingWorkflow] = []
        for wf in r.json().get('workflows', []):
            path = wf.get('path', '')
            if not (path.startswith('.github/workflows/') and path.endswith('.yml')):
                continue
            workflow_url = f'{repo["html_url"]}/actions/workflows/{path.rsplit("/", 1)[-1]}'
            rr = await self._session.get(
                f'{self.api_base_url}/repos/{u}/{repo["name"]}/actions/workflows/'
                f'{wf["id"]}/runs',
                params={
                    'per_page': '1',
                    'status': 'completed'
                },
                timeout=self._timeout)
            if not rr.ok:
                failing.append(FailingWorkflow(name=wf.get('name', path), url=workflow_url))
                continue
            runs = rr.json().get('workflow_runs', [])
            if runs and runs[0].get('conclusion') not in _SUCCESSFUL_CONCLUSIONS:
                run_url = runs[0].get('html_url') or workflow_url
                failing.append(FailingWorkflow(name=wf.get('name', path), url=run_url))
        return tuple(failing)

    @override
    async def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return Coveralls data for a GitHub-hosted repo.

        Returns
        -------
        dict[str, Any] | None
            Coveralls data, or ``None`` if unavailable.
        """
        u = self._config.username
        r = await self._session.get(f'https://coveralls.io/github/{u}/{repo["name"]}.json',
                                    timeout=self._timeout)
        if not r.ok:
            return None
        result: dict[str, Any] = r.json()
        return result


class GitLabProvider(Provider):
    """Provider for GitLab.com and self-hosted GitLab instances."""
    @property
    @override
    def provider_type(self) -> ProviderType:
        """``'gitlab'``."""
        return 'gitlab'

    @property
    @override
    def web_base_url(self) -> str:
        """The web base URL for this GitLab instance."""
        return (self._config.base_url or 'https://gitlab.com').rstrip('/')

    @property
    @override
    def api_base_url(self) -> str:
        """The v4 API base URL for this GitLab instance."""
        return f'{self.web_base_url}/api/v4'

    @override
    def _setup_session(self) -> None:
        self._session.headers.update({'Private-Token': self._config.token})

    @override
    async def iter_repos(self) -> AsyncIterator[Repo]:
        """
        Yield repos from the GitLab API, normalised to the ``Repo`` shape.

        Yields
        ------
        Repo
            Normalised repository data.
        """
        page = 1
        while True:
            r = await self._session.get(f'{self.api_base_url}/projects',
                                        params={
                                            'owned': 'true',
                                            'visibility': 'public',
                                            'order_by': 'updated_at',
                                            'sort': 'desc',
                                            'per_page': '100',
                                            'page': str(page)
                                        },
                                        timeout=self._timeout)
            r.raise_for_status()
            projects = r.json()
            if not projects:
                break
            for proj in projects:
                pid = str(proj['id'])
                ns = proj.get('namespace', {})
                owner_login = ns.get('path', ns.get('name', self._config.username))
                repo: Repo = {
                    'archived':
                        proj.get('archived', False),
                    'contents_url':
                        f'{self.api_base_url}/projects/{pid}/repository/files/{{+path}}',
                    'default_branch':
                        proj.get('default_branch', 'main'),
                    'fork':
                        'forked_from_project' in proj,
                    'forks_count':
                        proj.get('forks_count', 0),
                    'has_issues':
                        proj.get('issues_enabled', True),
                    'has_pages':
                        proj.get('pages_access_level', 'disabled') != 'disabled',
                    'html_url':
                        proj['web_url'],
                    'license':
                        None,
                    'name':
                        proj['path'],
                    'open_issues_count':
                        proj.get('open_issues_count', 0),
                    'owner': {
                        'login': owner_login
                    },
                    'project_id':
                        pid,
                    'project_type':
                        'other',
                    'provider_type':
                        'gitlab',
                    'pushed_at':
                        proj.get('last_activity_at', ''),
                    'size':
                        proj.get('statistics', {}).get('repository_size', 0)
                        if 'statistics' in proj else 0,
                    'stargazers_count':
                        proj.get('star_count', 0),
                    'tags_url':
                        f'{self.api_base_url}/projects/{pid}/repository/tags',
                    'watchers_count':
                        proj.get('star_count', 0)
                }
                if lic := proj.get('license'):
                    repo['license'] = {'spdx_id': lic.get('key', 'unknown')}
                repo['project_type'] = await self.detect_project_type(repo)
                log.info('Repo %s/%s is of type "%s".', owner_login, repo['name'],
                         repo['project_type'])
                yield repo
            page += 1

    def _file_url(self, repo: Repo, path: str) -> str:
        encoded = url_quote(path, safe='')
        pid = repo['project_id']
        return (f'{self.api_base_url}/projects/{pid}/repository/files/{encoded}'
                f'?ref={repo["default_branch"]}')

    @override
    async def file_exists(self, repo: Repo, path: str) -> bool:
        """
        Check whether *path* exists via the GitLab repository files API.

        Returns
        -------
        bool
            ``True`` if the file exists.
        """
        r = await self._session.head(self._file_url(repo, path), timeout=self._timeout)
        return r.ok

    @override
    async def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        """
        Return decoded file content from the GitLab repository files API.

        Returns
        -------
        bytes | None
            File content, or ``None`` if not found.
        """
        r = await self._session.get(self._file_url(repo, path), timeout=self._timeout)
        if not r.ok:
            return None
        data = r.json()
        if data.get('encoding') == 'base64':
            return b64decode(data['content'])
        return str(data.get('content', '')).encode()

    @override
    async def can_get_tags(self, repo: Repo) -> bool:
        """
        Return ``False`` when the tags URL returns HTTP 451.

        Returns
        -------
        bool
            ``True`` if tags can be fetched.
        """
        r = await self._session.get(repo['tags_url'], timeout=self._timeout)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    @override
    async def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        """
        Return the list of tags from the GitLab API.

        Returns
        -------
        list[dict[str, str]]
            List of tag dictionaries.
        """
        r = await self._session.get(repo['tags_url'], timeout=self._timeout)
        r.raise_for_status()
        result: list[dict[str, str]] = r.json()
        return result

    @override
    async def commits_since(self, repo: Repo, tag: str) -> int | None:
        """
        Return the number of commits ahead of *tag* on the default branch.

        Returns
        -------
        int | None
            Number of commits ahead, or ``None`` if the compare API call fails.
        """
        pid = repo['project_id']
        branch = repo['default_branch']
        r = await self._session.get(f'{self.api_base_url}/projects/{pid}/repository/compare',
                                    params={
                                        'from': tag,
                                        'to': branch
                                    },
                                    timeout=self._timeout)
        if not r.ok:
            return None
        commits = r.json().get('commits', [])
        return len(commits)

    @override
    async def release_exists(self, repo: Repo, tag: str) -> bool:
        """
        Return ``True`` when a GitLab release is associated with *tag*.

        Returns
        -------
        bool
            ``True`` if the release-by-tag endpoint returns a release.
        """
        pid = repo['project_id']
        r = await self._session.get(f'{self.api_base_url}/projects/{pid}/releases/{tag}',
                                    timeout=self._timeout)
        return r.ok

    @override
    async def open_pull_requests_count(self, repo: Repo) -> int:
        """
        Return the count of open merge requests via the GitLab ``merge_requests`` API.

        Returns
        -------
        int
            Number of open merge requests, or ``0`` if the API call fails.
        """
        pid = repo['project_id']
        r = await self._session.get(f'{self.api_base_url}/projects/{pid}/merge_requests',
                                    params={
                                        'state': 'opened',
                                        'per_page': '1'
                                    },
                                    timeout=self._timeout)
        if not r.ok:
            return 0
        if (total := r.headers.get('X-Total')) is not None:
            return int(total)
        return len(r.json())

    @override
    async def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return GitLab Pages info, or ``None`` if unavailable.

        Returns
        -------
        dict[str, Any] | None
            Pages information, or ``None`` if unavailable.
        """
        pid = repo['project_id']
        r = await self._session.get(f'{self.api_base_url}/projects/{pid}/pages',
                                    timeout=self._timeout)
        if not r.ok:
            return None
        result: dict[str, Any] = r.json()
        return result

    @override
    async def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return ``None`` --- Coveralls is not supported for GitLab repos.

        Returns
        -------
        dict[str, Any] | None
            Always ``None``.
        """
        return None

    @override
    async def all_workflows_successful(self, repo: Repo) -> tuple[FailingWorkflow, ...]:
        """
        Return an empty tuple --- workflow status is not queried for GitLab repos.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        tuple[FailingWorkflow, ...]
            Always an empty tuple.
        """
        return ()

    @override
    async def ci_workflow_exists(self, repo: Repo, name: str) -> bool:
        """
        For GitLab, check if ``.gitlab-ci.yml`` exists (ignores workflow name).

        Returns
        -------
        bool
            ``True`` if the CI configuration file exists.
        """
        return await self.file_exists(repo, '.gitlab-ci.yml')
