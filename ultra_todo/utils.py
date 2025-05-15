"""Utilities."""
from __future__ import annotations

from functools import cache
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any
import getpass
import logging
import logging.config
import re

from requests.adapters import HTTPAdapter
from urllib3 import Retry
import keyring
import requests

from .constants import (
    DOCS_EXCEPTIONS,
    FORK_EXCEPTIONS,
    MAN_EXCEPTIONS,
    OTHER_EXCEPTIONS,
    PYTHON_EXCEPTIONS,
    REQUESTS_TIMEOUT,
    TAGS_EXCEPTIONS,
    TESTS_EXCEPTIONS,
)

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Sequence

_COVERALLS_CACHE: dict[str, dict[str, Any]] = {}
_IS_PYTHON_CACHE: dict[str, bool] = {}
log = logging.getLogger(__name__)


def setup_logging(*,
                  debug: bool = False,
                  force_color: bool = False,
                  no_color: bool = False) -> None:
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


def mount_retry(session: requests.Session) -> None:
    """Mount retry for a session."""
    session.mount(
        'https://',
        HTTPAdapter(
            max_retries=Retry(backoff_factor=2.5, status_forcelist=(403, 429, 500, 502, 503, 504))))


def create_gh_session(token: str) -> requests.Session:
    gh_session = requests.Session()
    gh_session.headers.update({
        'Accept': 'application/vnd.github.object+json',
        'Authorization': f'token {token}',
        'X-GitHub-Api-Version': '2022-11-28'
    })
    mount_retry(gh_session)
    return gh_session


def get_qa_badge_uri(gh_session: requests.Session, repo_name: str) -> str:
    qa_badge_uri = (f'https://github.com/Tatsh/{repo_name}/actions/workflows/qa.yml/'
                    'badge.svg')
    r = gh_session.get(qa_badge_uri, timeout=REQUESTS_TIMEOUT)
    if not r.ok:
        return ''
    return qa_badge_uri


def get_tests_badge_uri(gh_session: requests.Session, repo_name: str) -> str:
    if repo_name in TESTS_EXCEPTIONS:
        return ''
    tests_badge_uri = f'https://github.com/Tatsh/{repo_name}/actions/workflows/tests.yml/badge.svg'
    r = gh_session.get(tests_badge_uri, timeout=REQUESTS_TIMEOUT)
    if not r.ok:
        return ''
    return tests_badge_uri


_RTD_REPOS: dict[str, Any] = {}


@cache
def get_rtd_session() -> requests.Session:
    rtd_session = requests.Session()
    rtd_session.headers.update(
        {'Authorization': f'token {keyring.get_password("readthedocs", getpass.getuser())}'})
    mount_retry(rtd_session)
    return rtd_session


def get_rtd_urls() -> set[str]:
    global _RTD_REPOS  # noqa: PLW0603
    rtd_session = get_rtd_session()
    rtd_uri: str | None = 'https://readthedocs.org/api/v3/projects/'
    urls: list[str] = []
    while rtd_uri:
        r = rtd_session.get(rtd_uri)
        r.raise_for_status()
        rtd_data = r.json()
        _RTD_REPOS |= {
            Path(x['repository']['url'].rstrip('.git')).name: x
            for x in rtd_data['results']
        }
        urls += [x['repository']['url'].rstrip('.git') for x in rtd_data['results']]
        rtd_uri = rtd_data.get('next', None)
    return set(urls)


def is_docs_passing(repo_name: str) -> bool:
    """Check if the documentation is passing."""
    if not _RTD_REPOS or repo_name not in _RTD_REPOS:
        return False
    r = get_rtd_session().get(_RTD_REPOS[repo_name]['_links']['builds'], timeout=REQUESTS_TIMEOUT)
    if not r.ok:
        return False
    try:
        return bool(r.json()[0]['success'])
    except (IndexError, KeyError):
        return False


def get_coveralls_data(gh_session: requests.Session, repo_name: str) -> dict[str, Any] | None:
    """Get the coveralls data for a repository."""
    if repo_name in _COVERALLS_CACHE:
        return _COVERALLS_CACHE[repo_name]
    r = gh_session.get(f'https://coveralls.io/github/Tatsh/{repo_name}.json',
                       timeout=REQUESTS_TIMEOUT)
    if not r.ok:
        return None
    data: dict[str, Any] = r.json()
    _COVERALLS_CACHE[repo_name] = data
    return data


def project_has_any_coverage(gh_session: requests.Session, repo_name: str) -> bool:
    """Check if a repository has any coverage."""
    return bool(get_coveralls_data(gh_session, repo_name))


def project_is_primarily_python(gh_session: requests.Session, repo_name: str,
                                contents_url: str) -> bool:
    """Check if a repository is primarily written in Python."""
    if repo_name in _IS_PYTHON_CACHE:
        return _IS_PYTHON_CACHE[repo_name]
    contents_url = contents_url.replace('/{+path}', '')
    val = (repo_name not in PYTHON_EXCEPTIONS
           and (gh_session.get(f'{contents_url}/pyproject.toml', timeout=REQUESTS_TIMEOUT).ok
                or gh_session.get(f'{contents_url}/setup.py', timeout=REQUESTS_TIMEOUT).ok))
    _IS_PYTHON_CACHE[repo_name] = val
    return val


def project_is_modernized(gh_session: requests.Session, repo_name: str, contents_url: str) -> bool:
    """Check if a repository is modernised."""
    contents_url = contents_url.replace('/{+path}', '')
    return (project_is_primarily_python(gh_session, repo_name, contents_url)
            and gh_session.get(f'{contents_url}/.wiswa.jsonnet', timeout=REQUESTS_TIMEOUT).ok)


def project_has_man_page(gh_session: requests.Session, repo_name: str, contents_url: str) -> bool:
    """Check if a repository has a manual page."""
    contents_url = contents_url.replace('/{+path}', '')
    return (repo_name not in MAN_EXCEPTIONS
            and gh_session.get(f'{contents_url}/man', timeout=REQUESTS_TIMEOUT).ok)


def project_tests_run_in_ci(gh_session: requests.Session, repo_name: str,
                            contents_url: str) -> bool:
    """Check if a repository has tests that run in CI."""
    contents_url = contents_url.replace('/{+path}', '')
    return (repo_name not in TESTS_EXCEPTIONS
            and gh_session.get(f'{contents_url}/.github/workflows/tests.yml',
                               timeout=REQUESTS_TIMEOUT).ok)


def project_has_tags(gh_session: requests.Session, tags_url: str, repo_name: str) -> bool:
    """Check if a repository has tags."""
    if repo_name in TAGS_EXCEPTIONS:
        return False
    r = gh_session.get(tags_url, timeout=REQUESTS_TIMEOUT)
    r.raise_for_status()
    return any(re.match(r'^v[0-9]', x['name']) for x in r.json())


def can_get_tags_url(gh_session: requests.Session, tags_url: str) -> bool:
    """Check that the request to ``tags_url`` is possible and not blocked by a 451 error."""
    r = gh_session.get(tags_url, timeout=REQUESTS_TIMEOUT)
    return r.status_code != HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS


def get_coverage_badge_markdown(gh_session: requests.Session, repo_name: str, contents_url: str,
                                branch: str) -> str:
    """Get the coverage badge markdown."""
    if repo_name in TESTS_EXCEPTIONS or project_is_stubs_only(gh_session, repo_name, contents_url):
        return 'n/a'
    if not project_has_any_coverage(gh_session, repo_name):
        return ':x:'
    return ('[![Coverage Status](https://coveralls.io/repos/github/Tatsh/'
            f'{repo_name}/badge.svg?branch=master)](https://coveralls.io/github/Tatsh/'
            f'{repo_name}?branch={branch})')


def get_qa_badge_markdown(gh_session: requests.Session, repo_name: str) -> str:
    """Get the QA badge markdown."""
    if not (qa_badge_uri := get_qa_badge_uri(gh_session, repo_name)):
        return ':x:'
    return (f'[![QA]({qa_badge_uri})](https://github.com/Tatsh/{repo_name}/'
            f'actions/workflows/qa.yml)')


def project_is_stubs_only(gh_session: requests.Session, repo_name: str, contents_url: str) -> bool:
    """Check if a repository is stubs only."""
    return project_is_primarily_python(gh_session, repo_name, contents_url) and repo_name.endswith(
        ('-types', '-stubs'))


def check_or_x(
        v: bool,  # noqa: FBT001
        repo_name: str = '',
        na_exceptions: Container[str] | None = None) -> str:
    """Return a check, n/a, or x mark based on the value."""
    if na_exceptions and repo_name and repo_name in na_exceptions:
        return 'n/a'
    return ':white_check_mark:' if v else ':x:'


def markdown_or_x(md: str, v: Any) -> str:
    """Return a markdown string or x mark based on the value."""
    return md if v else ':x:'


def get_tests_badge_markdown(gh_session: requests.Session, repo_name: str,
                             contents_url: str) -> str:
    """Get the tests badge markdown."""
    if repo_name in TESTS_EXCEPTIONS or project_is_stubs_only(gh_session, repo_name, contents_url):
        return 'n/a'
    if not (tests_badge_uri := get_tests_badge_uri(gh_session, repo_name)):
        return ':x:'
    return (f'[![Tests]({tests_badge_uri})](https://github.com/Tatsh/{repo_name}/'
            f'actions/workflows/tests.yml)')


def get_rtd_badge_markdown(gh_session: requests.Session, repo_name: str, contents_url: str,
                           rtd_urls: Container[str], html_url: str) -> str:
    """Get the Readthedocs badge markdown."""
    if repo_name in DOCS_EXCEPTIONS or project_is_stubs_only(gh_session, repo_name, contents_url):
        return 'n/a'
    if html_url not in rtd_urls:
        return ':x:'
    return (f'[![Documentation Status](https://readthedocs.org/projects/{repo_name}/badge/'
            f'?version=latest)](https://{repo_name}.readthedocs.org/?badge=latest)')


def generate_markdown_table(rows: Sequence[Iterable[str]]) -> str:
    """Generate a markdown table from a list of rows."""
    return '\n'.join((f'|{"|".join(rows[0])}|', '|' + '|'.join('---' for _ in rows[0]) + '|',
                      *(f'|{"|".join(x)}|' for x in rows[1:])))


def should_skip_repo(gh_session: requests.Session, repo: Any) -> bool:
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
    if not can_get_tags_url(gh_session, repo['tags_url']):
        log.debug('Skipping %s: cannot GET tags URL.', repo['name'])
        return True
    return False
