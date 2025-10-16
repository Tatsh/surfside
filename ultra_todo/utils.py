"""Utilities."""
from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
import logging
import os
import re

from requests.adapters import HTTPAdapter
from typing_extensions import override
from urllib3 import Retry
import requests

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Iterator, Sequence

    from .typing import ProjectType, ReadTheDocsInfo, Repo

log = logging.getLogger(__name__)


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


def project_is_stubs_only(repo: Repo, name: str) -> bool:
    """Check if a repository is stubs only."""
    return repo['project_type'] == 'python' and name.endswith(('-types', '-stubs'))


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
    type: str
    license: str
    open_issues: str
    last_updated: str
    forks: str
    stars_watchers: str
    score: str


def common_to_cells(project: Project) -> RowDisplayedValues:
    """Return tuple of cell values."""
    return RowDisplayedValues(
        coverage_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                        or project.name in project.config.tests_exceptions else markdown_or_x(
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


def github_pages_status_markdown(project: Project) -> str:
    """Generate a markdown badge for deployed documentation."""
    if project.legacy_pages:
        return project.config.github_pages_badge_template % {
            'github_username': 'Tatsh',
            'lower_github_username': 'tatsh',
            'project_name': project.name
        }
    if project.pages_in_ci:
        return (f'[![GitHub Pages](https://github.com/Tatsh/{project.name}/actions/workflows/'
                f'pages.yml/badge.svg)](https://tatsh.github.io/{project.name}/)')
    return ':x:'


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
        if self.name in self.config.tests_exceptions or project_is_stubs_only(self.repo, self.name):
            return ''
        return f'https://github.com/Tatsh/{self.name}/actions/workflows/tests.yml/badge.svg'

    @property
    def tests_badge_markdown(self) -> str:
        """Get the tests badge markdown."""
        if not self.tests_in_ci:
            return ''
        if self.name in self.config.tests_exceptions or project_is_stubs_only(self.repo, self.name):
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
        if self.name in self.config.tests_exceptions or project_is_stubs_only(self.repo, self.name):
            return 'n/a'
        return ('[![Coverage Status](https://coveralls.io/repos/github/Tatsh/'
                f'{self.name}/badge.svg?branch=master)](https://coveralls.io/github/Tatsh/'
                f'{self.name}?branch={self.default_branch})')

    @property
    def rtd_badge_markdown(self) -> str:
        """Get the ReadTheDocs badge markdown."""
        if not self.is_python or project_is_stubs_only(self.repo, self.name):
            return self.config.github_pages_badge_template % {
                'github_username': 'Tatsh',
                'lower_github_username': 'tatsh',
                'project_name': self.name
            }
        name = self.config.rtd_mapping.get(self.name, self.name)
        return (f'[![Documentation Status](https://readthedocs.org/projects/{name}/'
                f'badge/?version=latest)](https://{name}.readthedocs.org/'
                '?badge=latest)')

    @property
    def type(self) -> str:
        """Project type."""
        return self.repo['project_type']

    @override
    def __hash__(self) -> int:
        return hash(self.repo['html_url'])


def get_fixed_badges_markdown(project_type: ProjectType,
                              repo: Repo,
                              latest_tag: str,
                              config: UltraTodoConfig,
                              *,
                              pages_yml: bool = True,
                              uses_django: bool = False) -> str:
    """Get the fixed badges Markdown code."""
    badges = []
    name = repo['name']
    pypi_name = config.rtd_mapping.get(name, name)
    match project_type:
        case 'python':
            badges += [
                (f'[![Python versions](https://img.shields.io/pypi/pyversions/{pypi_name}.svg?'
                 f'color=blue&logo=python&logoColor=white)](https://www.python.org/)'),
                (f'[![PyPI - Version](https://img.shields.io/pypi/v/{pypi_name})]'
                 f'(https://pypi.org/project/{pypi_name}/)'),
            ]
        case 'lua':
            badges.append(f'[![LuaRocks](https://img.shields.io/luarocks/v/Tatsh/{name})]'
                          f'(https://luarocks.org/modules/tatsh/{name})')
        case 'typescript':
            badges.append(f'[![NPM Version](https://img.shields.io/npm/v/{name})]'
                          f'(https://www.npmjs.com/package/{name})')
    if name not in config.tags_exceptions:
        badges.append(
            f'[![GitHub tag (with filter)](https://img.shields.io/github/v/tag/Tatsh/{name})]'
            f'(https://github.com/Tatsh/{name}/tags)')
    badges.append(f'[![License](https://img.shields.io/github/license/Tatsh/{name})]'
                  f'(https://github.com/Tatsh/{name}/blob/master/LICENSE.txt)')
    if name not in config.tags_exceptions:
        badges.append(
            '[![GitHub commits since latest release (by SemVer including pre-releases)](https://'
            f'img.shields.io/github/commits-since/Tatsh/{name}/{latest_tag}/master)]('
            f'https://github.com/Tatsh/{name}/compare/{latest_tag}...master)')
    badges += [
        (f'[![CodeQL](https://github.com/Tatsh/{name}/actions/workflows/codeql.yml/badge.svg)]'
         f'(https://github.com/Tatsh/{name}/actions/workflows/codeql.yml)'),
        (f'[![QA](https://github.com/Tatsh/{name}/actions/workflows/qa.yml/badge.svg)]'
         f'(https://github.com/Tatsh/{name}/actions/workflows/qa.yml)')
    ]
    if name not in config.tests_exceptions and not project_is_stubs_only(repo, name):
        badges += [
            (f'[![Tests](https://github.com/Tatsh/{name}/actions/workflows/tests.yml/badge.svg)]'
             f'(https://github.com/Tatsh/{name}/actions/workflows/tests.yml)'),
            (f'[![Coverage Status](https://coveralls.io/repos/github/Tatsh/{name}/badge.svg'
             f'?branch=master)](https://coveralls.io/github/Tatsh/{name}?branch=master)')
        ]
    if project_type != 'python':
        badges.append((
            f'[![GitHub Pages](https://github.com/Tatsh/{name}/actions/workflows/pages.yml/'
            f'badge.svg)](https://tatsh.github.io/{name}/)'
        ) if pages_yml else (
            f'[![GitHub Pages](https://github.com/Tatsh/{name}/actions/workflows/pages/pages-build'
            f'-deployment/badge.svg)](https://tatsh.github.io/{name}/)'))
    else:
        if not project_is_stubs_only(repo, name):
            badges.append(
                f'[![Documentation Status](https://readthedocs.org/projects/{pypi_name}/'
                f'badge/?version=latest)](https://{pypi_name}.readthedocs.org/?badge=latest)')
        else:
            badges.append(
                f'[![GitHub Pages](https://github.com/Tatsh/{name}/actions/workflows/pages/pages-'
                f'build-deployment/badge.svg)](https://tatsh.github.io/{name}/)')
        if uses_django:
            badges.append('[![Django](https://img.shields.io/badge/Django-092E20?logo=django'
                          '&logoColor=green)](https://www.djangoproject.com/)')
        badges.append(
            '[![mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](http://mypy-lang.org/)')
    badges.append(
        '[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo='
        'pre-commit&logoColor=white)](https://github.com/pre-commit/pre-commit)')
    if project_type == 'python':
        if not project_is_stubs_only(repo, name):
            badges += [
                ('[![pydocstyle](https://img.shields.io/badge/pydocstyle-enabled-AD4CD3)](http://'
                 'www.pydocstyle.org/en/stable/)'),
                ('[![pytest](https://img.shields.io/badge/pytest-zz?logo=Pytest&labelColor=black&'
                 'color=black)](https://docs.pytest.org/en/stable/)')
            ]
        badges += [
            ('[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral'
             '-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)'),
            (f'[![Downloads](https://static.pepy.tech/badge/{name}/month)]'
             f'(https://pepy.tech/project/{name})'),
        ]
    elif project_type == 'typescript':
        badges.append(f'[![NPM Downloads](https://img.shields.io/npm/dm/{name})]'
                      f'(https://www.npmjs.com/package/{name})')
    badges += [
        (f'[![Stargazers](https://img.shields.io/github/stars/Tatsh/{name}?logo=github&style=flat)]'
         f'(https://github.com/Tatsh/{name}/stargazers)\n'),
        # cspell: disable  # noqa: ERA001
        ('[![@Tatsh](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpublic.api.bsky.ap'
         'p%2Fxrpc%2Fapp.bsky.actor.getProfile%2F%3Factor%3Ddid%3Aplc%3Auq42idtvuccnmtl57nsucz72%2'
         '6query%3D%24.followersCount%26style%3Dsocial%26logo%3Dbluesky%26label%3DFollow%2520%40Ta'
         'tsh&query=%24.followersCount&style=social&logo=bluesky&label=Follow%20%40Tatsh)](https:/'
         '/bsky.app/profile/Tatsh.bsky.social)'),
        # cspell: enable  # noqa: ERA001
        ('[![Mastodon Follow](https://img.shields.io/mastodon/follow/109370961877277568?domain=host'
         'ux.social&style=social)](https://hostux.social/@Tatsh)')
    ]
    return '\n'.join(badges)


def get_fixed_badges_rest(project_type: ProjectType,
                          repo: Repo,
                          latest_tag: str,
                          config: UltraTodoConfig,
                          *,
                          uses_django: bool = False) -> str:
    """Get the fixed badges reST code."""
    badges = []
    name = repo['name']
    pypi_name = config.rtd_mapping.get(name, name)
    match project_type:
        case 'python':
            badges += [
                (f'.. image:: https://img.shields.io/pypi/pyversions/{pypi_name}.svg?color=blue&'
                 f'logo=python&logoColor=white\n'
                 '   :target: https://www.python.org/\n'
                 '   :alt: Python versions'),
                (f'.. image:: https://img.shields.io/pypi/v/{pypi_name}\n'
                 f'   :target: https://pypi.org/project/{pypi_name}/\n'
                 '   :alt: PyPI Version'),
            ]
        case 'lua':
            badges.append(f'.. image:: https://img.shields.io/luarocks/v/Tatsh/{name}\n'
                          f'   :target: https://luarocks.org/modules/tatsh/{name}\n'
                          '   :alt: LuaRocks')
        case 'typescript':
            badges.append(f'.. image:: https://img.shields.io/npm/v/{name}\n'
                          f'   :target: https://www.npmjs.com/package/{name}\n'
                          '   :alt: NPM Version')
    if name not in config.tags_exceptions:
        badges.append(f'.. image:: https://img.shields.io/github/v/tag/Tatsh/{name}\n'
                      f'   :target: https://github.com/Tatsh/{name}/tags\n'
                      '   :alt: GitHub tag (with filter)')
    badges.append(f'.. image:: https://img.shields.io/github/license/Tatsh/{name}\n'
                  f'   :target: https://github.com/Tatsh/{name}/blob/master/LICENSE.txt\n'
                  '   :alt: License')
    if name not in config.tags_exceptions:
        badges.append(
            f'.. image:: https://img.shields.io/github/commits-since/Tatsh/{name}/{latest_tag}'
            f'/master\n   :target: https://github.com/Tatsh/{name}/compare/{latest_tag}...master\n'
            '   :alt: GitHub commits since latest release (by SemVer including pre-releases)')
    badges += [
        (f'.. image:: https://github.com/Tatsh/{name}/actions/workflows/codeql.yml/badge.svg\n'
         f'   :target: https://github.com/Tatsh/{name}/actions/workflows/codeql.yml\n'
         '   :alt: CodeQL'),
        (f'.. image:: https://github.com/Tatsh/{name}/actions/workflows/qa.yml/badge.svg\n'
         f'   :target: https://github.com/Tatsh/{name}/actions/workflows/qa.yml\n'
         '   :alt: QA'),
    ]
    if name not in config.tests_exceptions and not project_is_stubs_only(repo, name):
        badges += [
            (f'.. image:: https://github.com/Tatsh/{name}/actions/workflows/tests.yml/badge.svg\n'
             f'   :target: https://github.com/Tatsh/{name}/actions/workflows/tests.yml\n'
             '   :alt: Tests'),
            (f'.. image:: https://coveralls.io/repos/github/Tatsh/{name}/badge.svg?branch=master\n'
             f'   :target: https://coveralls.io/github/Tatsh/{name}?branch=master\n'
             '   :alt: Coverage Status'),
        ]
    if not project_is_stubs_only(repo, name):
        badges.append(
            f'.. image:: https://readthedocs.org/projects/{pypi_name}/badge/?version=latest\n'
            f'   :target: https://{pypi_name}.readthedocs.org/?badge=latest\n'
            '   :alt: Documentation Status')
    else:
        badges.append(
            f'.. image:: https://github.com/Tatsh/{name}/actions/workflows/pages/pages-build'
            f'-deployment/badge.svg\n   :target: https://tatsh.github.io/{name}/\n'
            '   :alt: GitHub Pages')
    if uses_django:
        badges.append(
            '.. image:: https://img.shields.io/badge/Django-092E20?logo=django&logoColor=green'
            '\n   :target: https://www.djangoproject.com/\n'
            '   :alt: Django')
    badges.append('.. image:: https://www.mypy-lang.org/static/mypy_badge.svg\n'
                  '   :target: http://mypy-lang.org/\n'
                  '   :alt: mypy')
    badges.append(
        '.. image:: https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit'
        '&logoColor=white\n   :target: https://github.com/pre-commit/pre-commit\n'
        '   :alt: pre-commit')
    if not project_is_stubs_only(repo, name):
        badges += [
            ('.. image:: https://img.shields.io/badge/pydocstyle-enabled-AD4CD3\n'
             '   :target: http://www.pydocstyle.org/en/stable/\n'
             '   :alt: pydocstyle'),
            ('.. image:: https://img.shields.io/badge/pytest-zz?logo=Pytest&labelColor=black&'
             'color=black\n   :target: https://docs.pytest.org/en/stable/\n'
             '   :alt: pytest'),
        ]
    badges += [
        ('.. image:: https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/'
         'astral-sh/ruff/main/assets/badge/v2.json\n'
         '   :target: https://github.com/astral-sh/ruff\n'
         '   :alt: Ruff'),
        (f'.. image:: https://static.pepy.tech/badge/{name}/month\n'
         f'   :target: https://pepy.tech/project/{name}\n'
         '   :alt: Downloads'),
    ]
    badges += [
        (f'.. image:: https://img.shields.io/github/stars/Tatsh/{name}?logo=github&style=flat\n'
         f'   :target: https://github.com/Tatsh/{name}/stargazers\n'
         '   :alt: Stargazers'),
        # cspell: disable  # noqa: ERA001
        ('.. image:: https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpublic.api.bsky.'
         'app%2Fxrpc%2Fapp.bsky.actor.getProfile%2F%3Factor%3Ddid%3Aplc%3Auq42idtvuccnmtl57nsucz72%'
         '26query%3D%24.followersCount%26style%3Dsocial%26logo%3Dbluesky%26label%3DFollow%2520%40Ta'
         'tsh&query=%24.followersCount&style=social&logo=bluesky&label=Follow%20%40Tatsh\n'
         '   :target: https://bsky.app/profile/Tatsh.bsky.social\n'
         '   :alt: Follow @Tatsh'),
        # cspell: enable  # noqa: ERA001
        ('.. image:: https://img.shields.io/mastodon/follow/109370961877277568?domain=hostux.'
         'social&style=social\n   :target: https://hostux.social/@Tatsh\n'
         '   :alt: Mastodon Follow'),
    ]
    return '.. only:: html\n\n' + '\n\n'.join('   ' + x.replace('\n', '\n   ') for x in badges)


def check_correct_readme_badges(readme_data: str,
                                project_type: ProjectType,
                                repo: Repo,
                                config: UltraTodoConfig,
                                latest_tag: str,
                                *,
                                pages_yml: bool = True,
                                uses_django: bool = False) -> bool:
    """Check if the README.md has the correct badges."""
    lines = [x for x in readme_data.splitlines()[2:] if x.strip()]
    required_badges: list[str] = []
    name = repo['name']
    is_python_stubs = project_is_stubs_only(repo, name)
    pypi_name = config.rtd_mapping.get(name, name)
    match project_type:
        case 'python':
            required_badges += [
                r'\[!\[Python versions\]\(https://img\.shields\.io/pypi/pyversions/' +
                re.escape(pypi_name) + r'\.svg[^)]+\)\]\(https://www\.python\.org/\)',
                r'\[!\[PyPI - Version\]\(https://img\.shields\.io/pypi/v/[^)]+\)\]',
            ]
        case 'lua':
            required_badges.append(
                r'\[!\[LuaRocks\]\(https://img\.shields\.io/luarocks/v/[^)]+\)\]')
        case 'typescript':
            if name not in config.npm_publish_exceptions:
                required_badges.append(
                    r'\[!\[NPM Version\]\(https://img\.shields\.io/npm/v/[^)]+\)\]')
    if name not in config.tags_exceptions:
        required_badges.append(
            r'\[!\[GitHub tag \(with filter\)\]\(https://img\.shields\.io/github/v/tag/[^)]+\)\]')
    required_badges.append(r'\[!\[License\]\(https://img\.shields\.io/github/license/[^)]+\)\]')
    if name not in config.tags_exceptions:
        required_badges.append(
            r'\[!\[GitHub commits since latest release[^\]]+\]\(https://img\.shields\.io/github/'
            r'commits-since/[^)]+\)\]')
    required_badges += [
        (r'\[!\[CodeQL\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/codeql\.yml/badge\.svg'
         r'\)\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/codeql\.yml\)'),
        r'\[!\[QA\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/qa\.yml/badge\.svg\)\]'
    ]
    if name not in config.tests_exceptions and not is_python_stubs:
        required_badges += [
            (r'\[!\[Tests\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/tests\.yml/'
             r'badge\.svg\)\]'),
            r'\[!\[Coverage Status\]\(https://coveralls\.io/repos/github/Tatsh/[^)]+\)\]',
        ]
    if project_type != 'python' or is_python_stubs:
        required_badges.append((
            r'\[!\[GitHub Pages\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/pages\.yml/'
            r'badge\.svg\)\]') if pages_yml else (
                r'\[!\[GitHub Pages\]\(https://github\.com/Tatsh/[^)]+/actions/workflows/pages/'
                r'pages-build-deployment/badge\.svg\)\]'))
        if is_python_stubs:
            required_badges.append(
                r'\[!\[mypy\]\(https://www\.mypy-lang\.org/static/mypy_badge\.svg\)\]'
                r'\(http://mypy-lang\.org/\)')
    else:
        required_badges.append(
            r'\[!\[Documentation Status\]\(https://readthedocs\.org/projects/[^)]+/badge/\?'
            r'version=latest\)\]')
        if uses_django:
            required_badges.append(
                r'\[!\[Django\]\(https://img.shields.io/badge/Django-092E20\?logo=django&logoColor='
                r'green\)\]')
        required_badges.append(
            r'\[!\[mypy\]\(https://www\.mypy-lang\.org/static/mypy_badge\.svg\)\]'
            r'\(http://mypy-lang\.org/\)')
    required_badges.append(
        r'\[!\[pre-commit\]\(https://img\.shields\.io/badge/pre--commit-enabled-brightgreen\?'
        r'logo=pre-commit&logoColor=white\)\]\(https://github\.com/pre-commit/pre-commit\)')
    if project_type == 'python':
        if not is_python_stubs:
            required_badges += [
                (r'\[!\[pydocstyle\]\(https://img\.shields\.io/badge/pydocstyle-enabled-[^)]+\)\]'
                 r'\(http://www\.pydocstyle\.org/en/stable/\)'),
                (r'\[!\[pytest\]\(https://img\.shields\.io/badge/pytest-[^)]+\)\]\(https://docs'
                 r'\.pytest\.org/en/stable/\)')
            ]
        required_badges += [
            (r'\[!\[Ruff\]\(https://img\.shields\.io/endpoint\?url=https://raw\.githubusercontent'
             r'\.com/astral-sh/ruff/main/assets/badge/v2\.json\)\]\(https://github\.com/astral-sh/'
             r'ruff\)'),
            r'\[!\[Downloads\]\(https://static\.pepy\.tech/badge/' + re.escape(name) +
            r'/month\)\]\(https://pepy\.tech/project/[^)]+\)',
        ]
    elif project_type == 'typescript' and name not in config.npm_publish_exceptions:
        required_badges.append(r'\[!\[NPM Downloads\]\(https://img\.shields\.io/npm/dm/[^)]+\)\]'
                               r'\(https://www\.npmjs\.com/package/[^)]+\)')
    required_badges += [
        (r'\[!\[Stargazers\]\(https://img\.shields\.io/github/stars/Tatsh/[^)]+\)\]\(https://github'
         r'\.com/Tatsh/[^)]+/stargazers\)'),
        # cspell: disable  # noqa: ERA001
        (r'\[!\[@Tatsh\]\(https://img\.shields\.io/badge/dynamic/json\?url=https%3A%2F%2Fpublic\.'
         r'api\.bsky\.app%2Fxrpc%2Fapp\.bsky\.actor\.getProfile%2F%3Factor%3Ddid%3Aplc%3Auq42idtvuc'
         r'cnmtl57nsucz72%26query%3D%24\.followersCount%26style%3Dsocial%26logo%3Dbluesky%26label%3'
         r'DFollow%2520%40Tatsh&query=%24\.followersCount&style=social&logo=bluesky&label=Follow%20'
         r'%40Tatsh\)\]\(https://bsky\.app/profile/Tatsh\.bsky\.social\)'),
        # cspell: enable  # noqa: ERA001
        (r'\[!\[Mastodon Follow\]\(https://img\.shields\.io/mastodon/follow/109370961877277568\?'
         r'domain=hostux\.social&style=social\)\]\(https://hostux\.social/@Tatsh\)')
    ]
    for i, (badge_re, line) in enumerate(zip(required_badges, lines, strict=False), start=3):
        if not re.search(badge_re, line):
            log.warning('%s: Badge not found or incorrect on line %d: "%s". Should match re:"%s".',
                        name, i, line, badge_re)
            log.debug(
                'Project: %s\nCorrected badges markdown:\n\n%s\n', name,
                get_fixed_badges_markdown(project_type,
                                          repo,
                                          latest_tag,
                                          config,
                                          pages_yml=pages_yml,
                                          uses_django=uses_django))
            break
    return True


def check_correct_changelog_links(tags_data: list[dict[str, Any]], login: str, name: str) -> None:
    """Check if the CHANGELOG.md has the correct tag footer links."""
    if not tags_data:
        return
    latest_tag = tags_data[0]['name']
    links = [f'[unreleased]: https://github.com/{login}/{name}/compare/{latest_tag}...HEAD']
    for tag in tags_data:
        current_tag = tag['name']
        prior_tag = tags_data[tags_data.index(tag) +
                              1]['name'] if tags_data.index(tag) + 1 < len(tags_data) else None
        if not prior_tag:
            break
        links.append(f'[{current_tag[1:]}]: '
                     f'https://github.com/{login}/{name}/compare/{prior_tag}...{current_tag}')
    links.append(f'[{tags_data[-1]["name"][1:]}]: https://github.com/{login}/{name}/releases/tag/'
                 f'{tags_data[-1]["name"]}')
    log.info('Corrected tag markdown links for %s/%s:\n\n%s\n', login, name, '\n'.join(links))


@dataclass
class UltraTodoConfig:
    """Configuration for ``UltraTodo``."""
    badge_exceptions: set[str]
    """Projects not required to have correct ``README.md`` badges."""
    coverage_exceptions: set[str]
    """Projects not required to have coverage."""
    docs_exceptions: set[str]
    """Projects not required to have documentation."""
    exclusions: set[str]
    """Projects to exclude from the table."""
    fork_exceptions: set[str]
    """Forks to still include in the table."""
    man_exceptions: set[str]
    """Projects that not required to have a manual page."""
    npm_publish_exceptions: set[str]
    """TypeScript or other Node-based projects not published on NPM."""
    python_exceptions: set[str]
    """Projects that may look like Python projects but are not."""
    rtd_mapping: dict[str, str]
    """Mapping of Github project names to ReadTheDocs/PyPI names."""
    tags_exceptions: set[str]
    """Projects not required to have tags."""
    tests_exceptions: set[str]
    """Projects not required to have tests."""
    github_pages_badge_template: str = (
        '[![pages-build-deployment](https://github.com/%(github_username)s/%(project_name)s/actions/'
        'workflows/pages/pages-build-deployment/badge.svg)](https://%(lower_github_username)s.github.io/'
        '/%(project_name)s/)')
    """
    Markdown badge template for GitHub pages deployment.

    Must have references to ``github_username``, ``project_name``, and ``lower_github_username``.
    """
    requests_timeout: int = 10
    """Timeout for HTTP requests."""


class UltraTodo:
    """Gather data for the ultra todo table."""
    def __init__(self, gh_token: str, rtd_token: str, config: UltraTodoConfig) -> None:
        """Initialise the UltraTodo class.

        Parameters
        ----------
        gh_token : str
            Github token.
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
        """Check if a repository should be skipped."""
        if repo['owner']['login'] != 'Tatsh':
            log.debug('Skipping %s: not owned by Tatsh.', repo['name'])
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
        """Check that the request to ``tags_url`` is possible and not blocked by a 451 error."""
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
            cov_r = self.gh_session.get(f'https://coveralls.io/github/Tatsh/{repo["name"]}.json',
                                        timeout=self._config.requests_timeout)
            legacy_pages = False
            if not is_python and repo['has_pages']:
                pages_info_r = self.gh_session.get(
                    f'https://api.github.com/repos/Tatsh/{repo["name"]}/pages')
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
        do_extra_checks = os.environ.get('_ULTRA_TODO_EXTRA_CHECKS', '0') == '1'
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
                wiswa_data = ''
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
                login = repo['owner']['login']
                name = repo['name']
                log.info('Repo %s/%s is of type "%s".', login, name, repo['project_type'])
                r = self.gh_session.get(f'https://api.github.com/repos/{login}/{name}/readme',
                                        timeout=self._config.requests_timeout)
                r.raise_for_status()
                readme_json = r.json()
                assert readme_json['encoding'] == 'base64'
                readme_data = b64decode(readme_json['content']).decode()
                tags_url = repo['tags_url']
                r = self.gh_session.get(f'{tags_url}',
                                        params={'per_page': '100'},
                                        timeout=self._config.requests_timeout)
                tags_data = []
                if r.ok:
                    tags_data = r.json()
                    tags_data[0]['name'] if tags_data else ''
                if do_extra_checks:
                    check_correct_changelog_links(tags_data, login, name)
                    if repo['project_type'] == 'python' and not project_is_stubs_only(repo, name):
                        self._check_uses_bascom(contents_url, login, name)
                    r = self.gh_session.get(f'{contents_url}/.github/workflows/pages.yml',
                                            timeout=self._config.requests_timeout)
                    if name not in self._config.badge_exceptions and tags_data:
                        check_correct_readme_badges(readme_data,
                                                    repo['project_type'],
                                                    repo,
                                                    self._config,
                                                    tags_data[0]['name'],
                                                    pages_yml=r.ok,
                                                    uses_django=" django: '^" in wiswa_data)
                        if repo['project_type'] == 'python':
                            log.info(
                                'Corrected reST badges for %s/%s:\n\n%s\n', login, name,
                                get_fixed_badges_rest(repo['project_type'],
                                                      repo,
                                                      tags_data[0]['name'],
                                                      self._config,
                                                      uses_django=" django: '^" in wiswa_data))
                yield repo

    def _check_uses_bascom(self, contents_url: str, login: str, name: str) -> None:
        if name == 'bascom':
            return
        r = self.gh_session.get(f'https://api.github.com/repos/{login}/{name}/git/trees/master',
                                params={'recursive': 'true'},
                                timeout=self._config.requests_timeout)
        r.raise_for_status()
        tree_data = r.json()
        try:
            utils_py = next(x for x in tree_data['tree'] if x['path'].endswith('/utils.py'))
        except StopIteration:
            return
        try:
            next(x for x in tree_data['tree']
                 if x['path'].endswith('/__main__.py') or x['path'].endswith('/main.py'))
        except StopIteration:
            return
        r = self.gh_session.get(f'{contents_url}/{utils_py["path"]}',
                                timeout=self._config.requests_timeout)
        r.raise_for_status()
        utils_json = r.json()
        assert utils_json['encoding'] == 'base64'
        utils_data = b64decode(utils_json['content']).decode()
        if 'def setup_logging(' in utils_data:
            log.warning('%s/%s does not use bascom for logging setup (file: %s).', login, name,
                        utils_py['path'])
        r = self.gh_session.get(f'{contents_url}/pyproject.toml',
                                timeout=self._config.requests_timeout)
        r.raise_for_status()
        pyproject_json = r.json()
        assert pyproject_json['encoding'] == 'base64'
        pyproject_data = b64decode(pyproject_json['content']).decode()
        if 'bascom = "' not in pyproject_data:
            log.warning('%s/%s does not depend on Bascom.', login, name)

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
