"""Utilities."""
from __future__ import annotations

__all__ = ('RowDisplayedValues', 'UltraTodo', 'common_to_cells', 'mount_retry',
           'project_is_stubs_only')

from base64 import b64decode
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
import logging
import re

from requests.adapters import HTTPAdapter
from urllib3 import Retry
import requests

from .dataclasses import Project, UltraTodoConfig, project_is_stubs_only
from .markdown import check_or_x, github_pages_status_markdown, markdown_or_x

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .typing import Repo

log = logging.getLogger(__name__)


def mount_retry(session: requests.Session) -> requests.Session:
    """
    Mount a retry adapter on a :py:class:`~requests.Session`.

    Parameters
    ----------
    session : requests.Session
        The session to mount the retry adapter on.

    Returns
    -------
    requests.Session
        The same session with the retry adapter mounted.
    """
    session.mount(
        'https://',
        HTTPAdapter(max_retries=Retry(backoff_factor=2.5,
                                      status_forcelist=(HTTPStatus.FORBIDDEN,
                                                        HTTPStatus.TOO_MANY_REQUESTS,
                                                        HTTPStatus.INTERNAL_SERVER_ERROR,
                                                        HTTPStatus.BAD_GATEWAY,
                                                        HTTPStatus.SERVICE_UNAVAILABLE,
                                                        HTTPStatus.GATEWAY_TIMEOUT))))
    return session


class RowDisplayedValues(NamedTuple):
    """Values to display in a row of the table. All values are Markdown strings."""
    project_name: str
    """Project name with a link to the repository."""
    qa_badge: str
    """QA badge Markdown."""
    has_tags: str
    """Tags status Markdown."""
    tests_badge: str
    """Tests badge Markdown."""
    coverage_badge: str
    """Coverage badge Markdown."""
    has_man_page: str
    """Man page status Markdown."""
    published_docs: str
    """Published documentation badge Markdown."""
    type: str
    """Project type."""
    license: str
    """License identifier."""
    open_issues: str
    """Open issues count."""
    last_updated: str
    """Last updated date."""
    forks: str
    """Fork count."""
    stars_watchers: str
    """Stars and watchers count."""
    score: str
    """Computed project score."""


def common_to_cells(project: Project) -> RowDisplayedValues:
    """
    Return a tuple of cell values for a project row.

    Parameters
    ----------
    project : Project
        The project to generate cell values for.

    Returns
    -------
    RowDisplayedValues
        A named tuple of Markdown-formatted cell values.
    """
    return RowDisplayedValues(
        coverage_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                        or project.name in project.config.tests_exceptions
                        or project.name in project.config.coverage_exceptions else markdown_or_x(
                            project.coverage_badge_markdown, project.coverage_badge_markdown)),
        forks=str(project.forks),
        has_man_page=('n/a' if project_is_stubs_only(project.repo, project.name) or project.name
                      in project.config.man_exceptions else check_or_x(project.has_man_page)),
        has_tags='n/a'
        if project.name in project.config.tags_exceptions else check_or_x(project.has_tags),
        last_updated=project.last_updated,
        license=project.license,
        open_issues=str(project.open_issues) if project.has_issues else 'n/a',
        project_name=f'[{project.name}]({project.html_url})',
        published_docs=('n/a' if project.name in project.config.docs_exceptions else
                        github_pages_status_markdown(project) if not project.is_python else
                        markdown_or_x(project.rtd_badge_markdown, project.rtd_badge_markdown)),
        qa_badge=markdown_or_x(project.qa_badge_markdown, project.qa_badge_markdown),
        score=str(round(project.score)),
        stars_watchers=str(project.watchers),
        tests_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                     or project.name in project.config.tests_exceptions else markdown_or_x(
                         project.tests_badge_markdown, project.tests_badge_markdown)),
        type=project.type)


class UltraTodo:
    """Gather data for the ultra todo table."""
    def __init__(self, gh_token: str, rtd_token: str, config: UltraTodoConfig) -> None:
        """Initialise the UltraTodo class.

        Parameters
        ----------
        gh_token : str
            GitHub token.
        rtd_token : str
            ReadTheDocs.org token.
        config : UltraTodoConfig
            Configuration.
        """
        self.gh_session = mount_retry(requests.Session())
        self.gh_session.headers.update({
            'Accept': 'application/vnd.github.object+json',
            'Authorization': f'token {gh_token}',
            'X-GitHub-Api-Version': '2022-11-28'
        })
        self._config = config
        self.rtd_session = mount_retry(requests.Session())
        self.rtd_session.headers.update({'Authorization': f'token {rtd_token}'})
        self._coveralls_data: dict[str, dict[str, Any]] = {}
        self._data: dict[str, Project] = {}
        self._gh_repos: list[Repo] = []
        self._python_data: dict[str, Project] = {}
        self._rtd_data: dict[str, Any] = {}
        self._rtd_urls: set[str] = set()

    def should_skip_repo(self, repo: Repo) -> bool:
        """
        Check if a repository should be skipped.

        Parameters
        ----------
        repo : Repo
            Repository data to evaluate.

        Returns
        -------
        bool
            ``True`` if the repository should be excluded from the table.
        """
        if repo['owner']['login'] != self._config.github_username:
            log.debug('Skipping %s: not owned by %s.', repo['name'], self._config.github_username)
            return True
        if repo['archived']:
            log.debug('Skipping %s: archived.', repo['name'])
            return True
        if repo['fork'] and repo['name'] not in self._config.fork_exceptions:
            log.debug('Skipping %s: fork but not in exceptions.', repo['name'])
            return True
        if repo['name'] in self._config.exclusions:
            log.debug('Skipping %s: in other exceptions.', repo['name'])
            return True
        if not self._can_get_tags_url(repo['tags_url']):
            log.debug('Skipping %s: cannot GET tags URL.', repo['name'])
            return True
        return False

    def __iter__(self) -> Iterator[Project]:
        """
        Iterate over the gathered project data.

        Yields
        ------
        Project
            The project data sorted by score in descending order.
        """
        yield from sorted(self._gather_data(), key=lambda x: x.score, reverse=True)

    def _can_get_tags_url(self, tags_url: str) -> bool:
        r = self.gh_session.get(tags_url, timeout=self._config.requests_timeout)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    def _gather_data(self) -> Iterator[Project]:
        rtd_data = self._gather_rtd_data()
        for repo in self._gather_github_data():
            contents_url = repo['contents_url'].replace('/{+path}', '')
            is_python = (repo['name'] not in self._config.python_exceptions
                         and (self.gh_session.get(f'{contents_url}/pyproject.toml',
                                                  timeout=self._config.requests_timeout).ok
                              or self.gh_session.get(f'{contents_url}/setup.py',
                                                     timeout=self._config.requests_timeout).ok))
            u = self._config.github_username
            cov_r = self.gh_session.get(f'https://coveralls.io/github/{u}/{repo["name"]}.json',
                                        timeout=self._config.requests_timeout)
            legacy_pages = False
            if not is_python and repo['has_pages']:
                pages_info_r = self.gh_session.get(
                    f'https://api.github.com/repos/{u}/{repo["name"]}/pages')
                pages_info_r.raise_for_status()
                pages_info = pages_info_r.json()
                legacy_pages = pages_info['build_type'] == 'legacy'
            yield Project(
                config=self._config,
                coveralls=cov_r.json() if cov_r.ok else None,
                has_man_page=(repo['name'] not in self._config.man_exceptions
                              and self.gh_session.get(f'{contents_url}/man',
                                                      timeout=self._config.requests_timeout).ok),
                has_qa_yml=self.gh_session.get(f'{contents_url}/.github/workflows/qa.yml',
                                               timeout=self._config.requests_timeout).ok,
                has_tags=self._project_has_tags(repo['tags_url'], repo['name']),
                is_python=is_python,
                legacy_pages=legacy_pages,
                name=repo['name'],
                pages_in_ci=(repo['name'] not in self._config.docs_exceptions
                             and self.gh_session.get(f'{contents_url}/.github/workflows/pages.yml',
                                                     timeout=self._config.requests_timeout).ok),
                repo=repo,
                rtd=rtd_data.get(repo['name']),
                stubs_only=repo['name'].endswith(('-types', '-stubs')),
                tests_in_ci=(repo['name'] not in self._config.tests_exceptions
                             and self.gh_session.get(f'{contents_url}/.github/workflows/tests.yml',
                                                     timeout=self._config.requests_timeout).ok))

    def _gather_github_data(self) -> Iterator[Repo]:
        has_next_page = True
        page_number = 1
        while has_next_page:
            r = self.gh_session.get('https://api.github.com/user/repos',
                                    params={
                                        'direction': 'desc',
                                        'page': str(page_number),
                                        'per_page': '10',
                                        'sort': 'pushed',
                                        'type': 'public'
                                    },
                                    timeout=self._config.requests_timeout)
            r.raise_for_status()
            has_next_page = 'link' in r.headers and 'rel="next"' in r.headers['link']
            page_number += 1
            repos_data = r.json()
            for repo in repos_data:
                if self.should_skip_repo(repo):
                    continue
                contents_url = repo['contents_url'].replace('/{+path}', '')
                r = self.gh_session.get(f'{contents_url}/.wiswa.jsonnet',
                                        timeout=self._config.requests_timeout)
                if r.ok:
                    wiswa_json = r.json()
                    assert wiswa_json['encoding'] == 'base64'
                    wiswa_data = b64decode(wiswa_json['content']).decode()
                    if (m := re.search((r"project_type: '(?P<type>python|c\+\+|c|lua|typescript|"
                                        r"swift|other)',?$"),
                                       wiswa_data,
                                       flags=re.MULTILINE)):
                        repo['project_type'] = m.group('type')
                    else:
                        repo['project_type'] = 'python'
                else:
                    repo['project_type'] = 'other'
                log.info('Repo %s/%s is of type "%s".', repo['owner']['login'], repo['name'],
                         repo['project_type'])
                yield repo

    def _gather_rtd_data(self) -> dict[str, Any]:
        rtd_data: dict[str, Any] = {}
        rtd_uri: str | None = 'https://readthedocs.org/api/v3/projects/'
        while rtd_uri:
            r = self.rtd_session.get(rtd_uri)
            r.raise_for_status()
            rtd_data_orig = r.json()
            for val in rtd_data_orig['results']:
                url = val['repository']['url'].rstrip('.git')
                name = Path(url).name
                r = self.rtd_session.get(val['_links']['builds'],
                                         timeout=self._config.requests_timeout)
                r.raise_for_status()
                try:
                    last_build = r.json()['results'][0]
                except IndexError:
                    last_build = None
                rtd_data[name] = {**val, 'last_build': last_build}
            rtd_uri = rtd_data_orig.get('next')
        return rtd_data

    def _project_has_tags(self, tags_url: str, repo_name: str) -> bool:
        if repo_name in self._config.tags_exceptions:
            return False
        r = self.gh_session.get(tags_url, timeout=self._config.requests_timeout)
        r.raise_for_status()
        return any(re.match(r'^v[0-9]', x['name']) for x in r.json())
