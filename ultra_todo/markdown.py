"""Markdown generation utilities for Ultra Todo."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .project import project_is_stubs_only

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Sequence

    from .dataclasses import Project, UltraTodoConfig
    from .typing import ProjectType, Repo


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


def generate_markdown_table(rows: Sequence[Iterable[str]]) -> str:
    """Generate a markdown table from a list of rows."""
    return '\n'.join((f'|{"|".join(rows[0])}|', '|' + '|'.join('---' for _ in rows[0]) + '|',
                      *(f'|{"|".join(x)}|' for x in rows[1:])))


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
