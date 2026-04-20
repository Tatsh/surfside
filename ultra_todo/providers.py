"""Provider implementations for different Git hosting platforms."""
from __future__ import annotations

__all__ = ('GitHubProvider', 'GitLabProvider', 'Provider', 'ProviderConfig')

from abc import ABC, abstractmethod
from base64 import b64decode
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import quote as url_quote
import logging
import re

from typing_extensions import override
import requests

from .utils_session import mount_retry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .typing import ProjectType, ProviderType, Repo

log = logging.getLogger(__name__)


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
    def __init__(self, config: ProviderConfig, *, timeout: int = 10) -> None:
        """
        Initialise the provider.

        Parameters
        ----------
        config : ProviderConfig
            Provider configuration.
        timeout : int
            HTTP request timeout in seconds.
        """
        self._config = config
        self._timeout = timeout
        self._session = mount_retry(requests.Session())
        self._setup_session()

    @abstractmethod
    def _setup_session(self) -> None:
        ...

    @property
    def session(self) -> requests.Session:
        """The authenticated session."""
        return self._session

    @property
    def username(self) -> str:
        """The configured username."""
        return self._config.username

    @property
    @abstractmethod
    def provider_type(self) -> ProviderType:
        """Return the provider type identifier."""

    @property
    @abstractmethod
    def web_base_url(self) -> str:
        """Return the base URL for human-facing links."""

    @property
    @abstractmethod
    def api_base_url(self) -> str:
        """Return the base URL for API calls."""

    @abstractmethod
    def iter_repos(self) -> Iterator[Repo]:
        """Yield normalised ``Repo`` dicts for the configured user.

        Repos are already filtered by owner. Callers handle archived/fork/exclusion filtering.
        """

    @abstractmethod
    def file_exists(self, repo: Repo, path: str) -> bool:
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
    def get_file_content(self, repo: Repo, path: str) -> bytes | None:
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
    def can_get_tags(self, repo: Repo) -> bool:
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
    def get_tags(self, repo: Repo) -> list[dict[str, str]]:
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
    def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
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
    def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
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
    def all_workflows_successful(self, repo: Repo) -> bool:
        """
        Check if every CI workflow's last run completed successfully.

        Only workflow definitions located at ``.github/workflows/*.yml`` (or the provider
        equivalent) are considered. Workflows with no recorded runs are treated as successful.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        bool
            ``True`` if every workflow's most recent run succeeded (or has no runs).
        """

    def ci_workflow_exists(self, repo: Repo, name: str) -> bool:
        """
        Check if a CI workflow with the given *name* exists.

        For GitHub this checks ``.github/workflows/{name}.yml``.
        For GitLab this checks whether ``.gitlab-ci.yml`` exists (any name).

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
        return self.file_exists(repo, f'.github/workflows/{name}.yml')

    def detect_project_type(self, repo: Repo) -> ProjectType:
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
        content = self.get_file_content(repo, '.wiswa.jsonnet')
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
        """Return ``'github'`` or ``'github-enterprise'``."""
        return 'github-enterprise' if self._config.base_url else 'github'

    @property
    @override
    def web_base_url(self) -> str:
        """Return the web base URL for this GitHub instance."""
        if self._config.base_url:
            return self._config.base_url.removesuffix('/api/v3').rstrip('/')
        return 'https://github.com'

    @property
    @override
    def api_base_url(self) -> str:
        """Return the API base URL for this GitHub instance."""
        if self._config.base_url:
            url = self._config.base_url.rstrip('/')
            return url if url.endswith('/api/v3') else f'{url}/api/v3'
        return 'https://api.github.com'

    @override
    def _setup_session(self) -> None:
        self._session.headers.update({
            'Accept': 'application/vnd.github.object+json',
            'Authorization': f'token {self._config.token}',
            'X-GitHub-Api-Version': '2022-11-28',
        })

    @override
    def iter_repos(self) -> Iterator[Repo]:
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
            r = self._session.get(f'{self.api_base_url}/user/repos',
                                  params={
                                      'direction': 'desc',
                                      'page': str(page_number),
                                      'per_page': '10',
                                      'sort': 'pushed',
                                      'type': 'public',
                                  },
                                  timeout=self._timeout)
            r.raise_for_status()
            has_next_page = 'link' in r.headers and 'rel="next"' in r.headers['link']
            page_number += 1
            for repo_data in r.json():
                if repo_data['owner']['login'] != self._config.username:
                    log.debug('Skipping %s: not owned by %s.', repo_data['name'],
                              self._config.username)
                    continue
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
                    'watchers_count': repo_data['watchers_count'],
                }
                repo['project_type'] = self.detect_project_type(repo)
                log.info('Repo %s/%s is of type "%s".', repo['owner']['login'], repo['name'],
                         repo['project_type'])
                yield repo

    @staticmethod
    def _contents_url(repo: Repo) -> str:
        return repo['contents_url'].replace('/{+path}', '')

    @override
    def file_exists(self, repo: Repo, path: str) -> bool:
        """
        Check whether *path* exists via the GitHub contents API.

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
        r = self._session.get(f'{self._contents_url(repo)}/{path}', timeout=self._timeout)
        return r.ok

    @override
    def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        """
        Return decoded file content from the GitHub contents API.

        Parameters
        ----------
        repo : Repo
            Repository data.
        path : str
            File path to retrieve.

        Returns
        -------
        bytes | None
            Decoded file content, or ``None`` if not found.
        """
        r = self._session.get(f'{self._contents_url(repo)}/{path}', timeout=self._timeout)
        if not r.ok:
            return None
        data = r.json()
        if data.get('encoding') == 'base64':
            return b64decode(data['content'])
        return str(data.get('content', '')).encode()

    @override
    def can_get_tags(self, repo: Repo) -> bool:
        """
        Return ``False`` when the tags URL returns HTTP 451.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        bool
            ``True`` if tags can be fetched.
        """
        r = self._session.get(repo['tags_url'], timeout=self._timeout)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    @override
    def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        """
        Return the list of tags from the GitHub API.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        list[dict[str, str]]
            List of tag dictionaries.
        """
        r = self._session.get(repo['tags_url'], timeout=self._timeout)
        r.raise_for_status()
        result: list[dict[str, str]] = r.json()
        return result

    @override
    def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return GitHub Pages info, or ``None`` if pages are not enabled.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        dict[str, Any] | None
            Pages information, or ``None`` if unavailable.
        """
        if not repo['has_pages']:
            return None
        u = self._config.username
        r = self._session.get(f'{self.api_base_url}/repos/{u}/{repo["name"]}/pages',
                              timeout=self._timeout)
        if not r.ok:
            return None
        result: dict[str, Any] = r.json()
        return result

    @override
    def all_workflows_successful(self, repo: Repo) -> bool:
        """
        Return ``True`` when every ``.github/workflows/*.yml`` workflow's last run succeeded.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        bool
            ``True`` if every workflow's most recent run succeeded (or has no runs).
        """
        u = self._config.username
        r = self._session.get(f'{self.api_base_url}/repos/{u}/{repo["name"]}/actions/workflows',
                              params={'per_page': '100'},
                              timeout=self._timeout)
        if not r.ok:
            return False
        for wf in r.json().get('workflows', []):
            path = wf.get('path', '')
            if not (path.startswith('.github/workflows/') and path.endswith('.yml')):
                continue
            rr = self._session.get(
                f'{self.api_base_url}/repos/{u}/{repo["name"]}/actions/workflows/'
                f'{wf["id"]}/runs',
                params={'per_page': '1'},
                timeout=self._timeout)
            if not rr.ok:
                return False
            runs = rr.json().get('workflow_runs', [])
            if not runs:
                continue
            conclusion = runs[0].get('conclusion')
            if conclusion is None:
                continue
            if conclusion != 'success':
                return False
        return True

    @override
    def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return Coveralls data for a GitHub-hosted repo.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        dict[str, Any] | None
            Coveralls data, or ``None`` if unavailable.
        """
        u = self._config.username
        r = self._session.get(f'https://coveralls.io/github/{u}/{repo["name"]}.json',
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
        """Return ``'gitlab'``."""
        return 'gitlab'

    @property
    @override
    def web_base_url(self) -> str:
        """Return the web base URL for this GitLab instance."""
        return (self._config.base_url or 'https://gitlab.com').rstrip('/')

    @property
    @override
    def api_base_url(self) -> str:
        """Return the v4 API base URL for this GitLab instance."""
        return f'{self.web_base_url}/api/v4'

    @override
    def _setup_session(self) -> None:
        self._session.headers.update({'Private-Token': self._config.token})

    @override
    def iter_repos(self) -> Iterator[Repo]:
        """
        Yield repos from the GitLab API, normalised to the ``Repo`` shape.

        Yields
        ------
        Repo
            Normalised repository data.
        """
        page = 1
        while True:
            r = self._session.get(f'{self.api_base_url}/projects',
                                  params={
                                      'owned': 'true',
                                      'visibility': 'public',
                                      'order_by': 'updated_at',
                                      'sort': 'desc',
                                      'per_page': '20',
                                      'page': str(page),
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
                        proj.get('star_count', 0),
                }
                if lic := proj.get('license'):
                    repo['license'] = {'spdx_id': lic.get('key', 'unknown')}
                repo['project_type'] = self.detect_project_type(repo)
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
    def file_exists(self, repo: Repo, path: str) -> bool:
        """
        Check whether *path* exists via the GitLab repository files API.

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
        r = self._session.head(self._file_url(repo, path), timeout=self._timeout)
        return r.ok

    @override
    def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        """
        Return decoded file content from the GitLab repository files API.

        Parameters
        ----------
        repo : Repo
            Repository data.
        path : str
            File path to retrieve.

        Returns
        -------
        bytes | None
            Decoded file content, or ``None`` if not found.
        """
        r = self._session.get(self._file_url(repo, path), timeout=self._timeout)
        if not r.ok:
            return None
        data = r.json()
        if data.get('encoding') == 'base64':
            return b64decode(data['content'])
        return str(data.get('content', '')).encode()

    @override
    def can_get_tags(self, repo: Repo) -> bool:
        """
        Return ``False`` when the tags URL returns HTTP 451.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        bool
            ``True`` if tags can be fetched.
        """
        r = self._session.get(repo['tags_url'], timeout=self._timeout)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    @override
    def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        """
        Return the list of tags from the GitLab API.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        list[dict[str, str]]
            List of tag dictionaries.
        """
        r = self._session.get(repo['tags_url'], timeout=self._timeout)
        r.raise_for_status()
        result: list[dict[str, str]] = r.json()
        return result

    @override
    def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return GitLab Pages info, or ``None`` if unavailable.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        dict[str, Any] | None
            Pages information, or ``None`` if unavailable.
        """
        pid = repo['project_id']
        r = self._session.get(f'{self.api_base_url}/projects/{pid}/pages', timeout=self._timeout)
        if not r.ok:
            return None
        result: dict[str, Any] = r.json()
        return result

    @override
    def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        """
        Return ``None`` --- Coveralls is not supported for GitLab repos.

        Parameters
        ----------
        repo : Repo
            Repository data (unused).

        Returns
        -------
        dict[str, Any] | None
            Always ``None``.
        """
        return None

    @override
    def all_workflows_successful(self, repo: Repo) -> bool:
        """
        Return ``True`` --- workflow status is not queried for GitLab repos.

        Parameters
        ----------
        repo : Repo
            Repository data (unused).

        Returns
        -------
        bool
            Always ``True``.
        """
        return True

    @override
    def ci_workflow_exists(self, repo: Repo, name: str) -> bool:
        """
        For GitLab, check if ``.gitlab-ci.yml`` exists (ignores workflow name).

        Parameters
        ----------
        repo : Repo
            Repository data.
        name : str
            Workflow name (ignored for GitLab).

        Returns
        -------
        bool
            ``True`` if ``.gitlab-ci.yml`` exists.
        """
        return self.file_exists(repo, '.gitlab-ci.yml')
