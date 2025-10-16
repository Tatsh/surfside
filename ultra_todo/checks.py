"""Utilities."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any
import logging
import re

from .markdown import get_fixed_badges_markdown
from .project import project_is_stubs_only

if TYPE_CHECKING:

    from .dataclasses import UltraTodoConfig
    from .typing import ProjectType, Repo

log = logging.getLogger(__name__)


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
