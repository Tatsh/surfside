"""Utilities."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
import logging
import logging.config
import re

from requests.adapters import HTTPAdapter
from urllib3 import Retry
import requests

from .constants import (
    DOCS_EXCEPTIONS,
    FORK_EXCEPTIONS,
    GITHUB_PAGES_BADGE_TEMPLATE,
    MAN_EXCEPTIONS,
    OTHER_EXCEPTIONS,
    PYTHON_EXCEPTIONS,
    REQUESTS_TIMEOUT,
    RTD_MAPPING,
    TAGS_EXCEPTIONS,
    TESTS_EXCEPTIONS,
)

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Iterator, Sequence

    from .typing import ReadTheDocsInfo, Repo

log = logging.getLogger(__name__)


def setup_logging(*,
                  debug: bool = False,
                  force_color: bool = False,
                  no_color: bool = False) -> None:  # pragma: no cover
    """Set up logging configuration."""
    logging.config.dictConfig({
        'disable_existing_loggers': True,
        'root': {
            'level': 'DEBUG' if debug else 'INFO',
            'handlers': ['console'],
        },
        'formatters': {
            'default': {
                '()': 'colorlog.ColoredFormatter',
                'force_color': force_color,
                'format': (
                    '%(light_cyan)s%(asctime)s%(reset)s | %(log_color)s%(levelname)-8s%(reset)s | '
                    '%(light_green)s%(name)s%(reset)s:%(light_red)s%(funcName)s%(reset)s:'
                    '%(blue)s%(lineno)d%(reset)s - %(message)s'),
                'no_color': no_color,
            }
        },
        'handlers': {
            'console': {
                'class': 'colorlog.StreamHandler',
                'formatter': 'default',
            }
        },
        'loggers': {
            'urllib3': {
                'level': 'DEBUG' if debug else 'INFO',
                'handlers': ['console'],
                'propagate': False
            },
            'ultra_todo': {
                'level': 'DEBUG' if debug else 'INFO',
                'handlers': ['console'],
                'propagate': False,
            },
        },
        'version': 1
    })


def mount_retry(session: requests.Session) -> requests.Session:
    """Mount retry for a session."""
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


def check_or_x(
        value: bool,  # noqa: FBT001
        repo_name: str = '',
        na_exceptions: Container[str] | None = None) -> str:
    """Return a check, n/a, or x mark based on the value."""
    if na_exceptions and repo_name and repo_name in na_exceptions:
        return 'n/a'
    return ':white_check_mark:' if value else ':x:'


def markdown_or_x(x: str, v: Any) -> str:
    """Return a markdown string or x mark based on the value."""
    return x if v else ':x:'


@cache
def project_is_stubs_only(repo_name: str) -> bool:
    """Check if a repository is stubs only."""
    return repo_name.endswith(('-types', '-stubs'))


def generate_markdown_table(rows: Sequence[Iterable[str]]) -> str:
    """Generate a markdown table from a list of rows."""
    return '\n'.join((f'|{"|".join(rows[0])}|', '|' + '|'.join('---' for _ in rows[0]) + '|',
                      *(f'|{"|".join(x)}|' for x in rows[1:])))


class RowDisplayedValues(NamedTuple):
    """Values to display in a row of the table. All values are Markdown strings."""
    project_name: str
    qa_badge: str
    has_tags: str
    tests_badge: str
    coverage_badge: str
    has_man_page: str
    published_docs: str
    license: str
    open_issues: str
    last_updated: str
    forks: str
    stars_watchers: str
    score: str


def common_to_cells(project: Project) -> RowDisplayedValues:
    """Return tuple of cell values."""
    return RowDisplayedValues(
        coverage_badge=('n/a' if project_is_stubs_only(project.name)
                        or project.name in TESTS_EXCEPTIONS else markdown_or_x(
                            project.coverage_badge_markdown, project.coverage_badge_markdown)),
        forks=str(project.forks),
        has_man_page=('n/a' if project_is_stubs_only(project.name) or project.name in MAN_EXCEPTIONS
                      else check_or_x(project.has_man_page)),
        has_tags='n/a' if project.name in TAGS_EXCEPTIONS else check_or_x(project.has_tags),
        last_updated=project.last_updated,
        license=project.license,
        open_issues=str(project.open_issues) if project.has_issues else 'n/a',
        project_name=f'[{project.name}]({project.html_url})',
        published_docs=('n/a' if project.name in DOCS_EXCEPTIONS else
                        github_pages_status_markdown(project) if not project.is_python else
                        markdown_or_x(project.rtd_badge_markdown, project.rtd_badge_markdown)),
        qa_badge=markdown_or_x(project.qa_badge_markdown, project.qa_badge_markdown),
        score=str(round(project.score)),
        stars_watchers=str(project.watchers),
        tests_badge=('n/a' if project_is_stubs_only(project.name)
                     or project.name in TESTS_EXCEPTIONS else markdown_or_x(
                         project.tests_badge_markdown, project.tests_badge_markdown)))


def github_pages_status_markdown(project: Project) -> str:
    """Generate a markdown badge for deployed documentation."""
    if project.legacy_pages:
        return GITHUB_PAGES_BADGE_TEMPLATE % {
            'github_username': 'Tatsh',
            'lower_github_username': 'tatsh',
            'project_name': project.name
        }
    if project.pages_in_ci:
        return (f'[![GitHub Pages](https://github.com/Tatsh/{project.name}/actions/workflows/'
                f'pages.yml/badge.svg)](https://tatsh.github.io/{project.name}/)')
    return ':x:'


@dataclass  # noqa: PLR0904
class Project:
    """Project data class."""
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
        """Get the number of open issues."""
        return self.repo['open_issues_count'] if self.repo['has_issues'] else 0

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
    def covered_percent(self) -> int | None:
        """Get the covered percent from coveralls data."""
        if self.coveralls:
            return self.coveralls.get('covered_percent')
        return None

    @property
    def qa_badge_uri(self) -> str:
        """Get the QA badge URI."""
        if not self.has_qa_yml:
            return ''
        return f'https://github.com/Tatsh/{self.name}/actions/workflows/qa.yml/badge.svg'

    @property
    def qa_badge_markdown(self) -> str:
        """Get the QA badge markdown."""
        if not self.has_qa_yml:
            return ''
        return (f'[![QA]({self.qa_badge_uri})](https://github.com/Tatsh/{self.name}/'
                f'actions/workflows/qa.yml)')

    @property
    def tests_badge_uri(self) -> str:
        """Get the tests badge URI."""
        if self.name in TESTS_EXCEPTIONS or project_is_stubs_only(self.name):
            return ''
        return f'https://github.com/Tatsh/{self.name}/actions/workflows/tests.yml/badge.svg'

    @property
    def tests_badge_markdown(self) -> str:
        """Get the tests badge markdown."""
        if not self.tests_in_ci:
            return ''
        if self.name in TESTS_EXCEPTIONS or project_is_stubs_only(self.name):
            return 'n/a'
        return (f'[![Tests]({self.tests_badge_uri})](https://github.com/Tatsh/{self.name}/'
                f'actions/workflows/tests.yml)')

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
        if self.name in TESTS_EXCEPTIONS or project_is_stubs_only(self.name):
            return 'n/a'
        return ('[![Coverage Status](https://coveralls.io/repos/github/Tatsh/'
                f'{self.name}/badge.svg?branch=master)](https://coveralls.io/github/Tatsh/'
                f'{self.name}?branch={self.default_branch})')

    @property
    def rtd_badge_markdown(self) -> str:
        """Get the ReadTheDocs badge markdown."""
        if not self.is_python or project_is_stubs_only(self.name):
            return GITHUB_PAGES_BADGE_TEMPLATE % {
                'github_username': 'Tatsh',
                'lower_github_username': 'tatsh',
                'project_name': self.name
            }
        name = RTD_MAPPING.get(self.name, self.name)
        return (f'[![Documentation Status](https://readthedocs.org/projects/{name}/'
                f'badge/?version=latest)](https://{name}.readthedocs.org/'
                '?badge=latest)')


class UltraTodo:
    """Gather data for the ultra todo table."""
    def __init__(self, gh_token: str, rtd_token: str) -> None:
        self.gh_session = mount_retry(requests.Session())
        self.gh_session.headers.update({
            'Accept': 'application/vnd.github.object+json',
            'Authorization': f'token {gh_token}',
            'X-GitHub-Api-Version': '2022-11-28'
        })
        self.rtd_session = mount_retry(requests.Session())
        self.rtd_session.headers.update({'Authorization': f'token {rtd_token}'})
        self._coveralls_data: dict[str, dict[str, Any]] = {}
        self._data: dict[str, Project] = {}
        self._gh_repos: list[Repo] = []
        self._python_data: dict[str, Project] = {}
        self._rtd_data: dict[str, Any] = {}
        self._rtd_urls: set[str] = set()

    def should_skip_repo(self, repo: Repo) -> bool:
        """Check if a repository should be skipped."""
        if repo['owner']['login'] != 'Tatsh':
            log.debug('Skipping %s: not owned by Tatsh.', repo['name'])
            return True
        if repo['archived']:
            log.debug('Skipping %s: archived.', repo['name'])
            return True
        if repo['fork'] and repo['name'] not in FORK_EXCEPTIONS:
            log.debug('Skipping %s: fork but not in exceptions.', repo['name'])
            return True
        if repo['name'] in OTHER_EXCEPTIONS:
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
        """Check that the request to ``tags_url`` is possible and not blocked by a 451 error."""
        r = self.gh_session.get(tags_url, timeout=REQUESTS_TIMEOUT)
        return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS

    def _gather_data(self) -> Iterator[Project]:
        rtd_data = self._gather_rtd_data()
        for repo in self._gather_github_data():
            contents_url = repo['contents_url'].replace('/{+path}', '')
            is_python = (
                repo['name'] not in PYTHON_EXCEPTIONS and
                (self.gh_session.get(f'{contents_url}/pyproject.toml', timeout=REQUESTS_TIMEOUT).ok
                 or self.gh_session.get(f'{contents_url}/setup.py', timeout=REQUESTS_TIMEOUT).ok))
            cov_r = self.gh_session.get(f'https://coveralls.io/github/Tatsh/{repo["name"]}.json',
                                        timeout=REQUESTS_TIMEOUT)
            legacy_pages = False
            if not is_python and repo['has_pages']:
                pages_info_r = self.gh_session.get(
                    f'https://api.github.com/repos/Tatsh/{repo["name"]}/pages')
                pages_info_r.raise_for_status()
                pages_info = pages_info_r.json()
                legacy_pages = pages_info['build_type'] == 'legacy'
            yield Project(
                coveralls=cov_r.json() if cov_r.ok else None,
                has_man_page=(repo['name'] not in MAN_EXCEPTIONS
                              and self.gh_session.get(f'{contents_url}/man',
                                                      timeout=REQUESTS_TIMEOUT).ok),
                has_qa_yml=self.gh_session.get(f'{contents_url}/.github/workflows/qa.yml',
                                               timeout=REQUESTS_TIMEOUT).ok,
                has_tags=self._project_has_tags(repo['tags_url'], repo['name']),
                is_python=is_python,
                legacy_pages=legacy_pages,
                name=repo['name'],
                pages_in_ci=(repo['name'] not in DOCS_EXCEPTIONS
                             and self.gh_session.get(f'{contents_url}/.github/workflows/pages.yml',
                                                     timeout=REQUESTS_TIMEOUT).ok),
                repo=repo,
                rtd=rtd_data.get(repo['name']),
                stubs_only=repo['name'].endswith(('-types', '-stubs')),
                tests_in_ci=(repo['name'] not in TESTS_EXCEPTIONS
                             and self.gh_session.get(f'{contents_url}/.github/workflows/tests.yml',
                                                     timeout=REQUESTS_TIMEOUT).ok))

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
                                    timeout=REQUESTS_TIMEOUT)
            r.raise_for_status()
            has_next_page = 'link' in r.headers and 'rel="next"' in r.headers['link']
            page_number += 1
            yield from (x for x in r.json() if not self.should_skip_repo(x))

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
                r = self.rtd_session.get(val['_links']['builds'], timeout=REQUESTS_TIMEOUT)
                r.raise_for_status()
                try:
                    last_build = r.json()['results'][0]
                except IndexError:
                    last_build = None
                rtd_data[name] = {**val, 'last_build': last_build}
            rtd_uri = rtd_data_orig.get('next')
        return rtd_data

    def _project_has_tags(self, tags_url: str, repo_name: str) -> bool:
        if repo_name in TAGS_EXCEPTIONS:
            return False
        r = self.gh_session.get(tags_url, timeout=REQUESTS_TIMEOUT)
        r.raise_for_status()
        return any(re.match(r'^v[0-9]', x['name']) for x in r.json())
