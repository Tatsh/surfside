"""Utilities."""
from __future__ import annotations

__all__ = ('RowDisplayedValues', 'UltraTodo', 'common_to_cells', 'mount_retry',
           'project_is_stubs_only')

from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
import logging
import re

import requests

from .dataclasses import Project, UltraTodoConfig, project_is_stubs_only
from .markdown import check_or_x, github_pages_status_markdown, markdown_or_x
from .utils_session import mount_retry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .providers import Provider
    from .typing import Repo

log = logging.getLogger(__name__)


class RowDisplayedValues(NamedTuple):
    """Values to display in a row of the table. All values are Markdown strings."""
    project_name: str
    """Project name with a link to the repository."""
    workflows_status: str
    """Combined workflow status Markdown (check mark or x)."""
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
        qa_badge=(project.qa_badge_markdown if project.has_qa_yml else 'n/a'),
        workflows_status=check_or_x(project.workflows_ok),
        score=str(round(project.score)),
        stars_watchers=str(project.watchers),
        tests_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                     or project.name in project.config.tests_exceptions else markdown_or_x(
                         project.tests_badge_markdown, project.tests_badge_markdown)),
        type=project.type)


class UltraTodo:
    """Gather data for the ultra todo table."""
    def __init__(self,
                 gh_token: str,
                 rtd_token: str,
                 config: UltraTodoConfig,
                 providers: list[Provider] | None = None) -> None:
        """
        Initialise the UltraTodo class.

        Parameters
        ----------
        gh_token : str
            GitHub token. Used only when *providers* is not supplied (backward compatibility).
        rtd_token : str
            ReadTheDocs.org token.
        config : UltraTodoConfig
            Configuration.
        providers : list[Provider] | None
            Optional list of providers. When ``None``, a single :class:`GitHubProvider` is created
            from *gh_token* and ``config.github_username``.
        """
        self._config = config
        self._providers: list[Provider]
        if providers is not None:
            self._providers = providers
        else:
            from .providers import GitHubProvider, ProviderConfig  # noqa: PLC0415
            self._providers = [
                GitHubProvider(ProviderConfig(type='github',
                                              username=config.github_username,
                                              token=gh_token),
                               timeout=config.requests_timeout)
            ]
        self.gh_session = self._providers[0].session if self._providers else mount_retry(
            requests.Session())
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

        Owner filtering is handled by the provider. This method checks archived status,
        fork status, exclusions, and tag accessibility.

        Parameters
        ----------
        repo : Repo
            Repository data to evaluate.

        Returns
        -------
        bool
            ``True`` if the repository should be excluded from the table.
        """
        if repo['archived']:
            log.debug('Skipping %s: archived.', repo['name'])
            return True
        if repo['fork'] and repo['name'] not in self._config.fork_exceptions:
            log.debug('Skipping %s: fork but not in exceptions.', repo['name'])
            return True
        if repo['name'] in self._config.exclusions:
            log.debug('Skipping %s: in other exceptions.', repo['name'])
            return True
        provider = self._provider_for(repo)
        if provider is not None and not provider.can_get_tags(repo):
            log.debug('Skipping %s: cannot GET tags URL.', repo['name'])
            return True
        return False

    def _provider_for(self, repo: Repo) -> Provider | None:
        for p in self._providers:
            if p.provider_type == repo['provider_type'] and p.username == repo['owner']['login']:
                return p
        return self._providers[0] if self._providers else None

    def __iter__(self) -> Iterator[Project]:
        """
        Iterate over the gathered project data.

        Yields
        ------
        Project
            The project data sorted by score in descending order.
        """
        yield from sorted(self._gather_data(), key=lambda x: x.score, reverse=True)

    def _gather_data(self) -> Iterator[Project]:
        rtd_data = self._gather_rtd_data()
        for provider in self._providers:
            for repo in provider.iter_repos():
                if self.should_skip_repo(repo):
                    continue
                is_python = (repo['name'] not in self._config.python_exceptions
                             and (provider.file_exists(repo, 'pyproject.toml')
                                  or provider.file_exists(repo, 'setup.py')))
                coveralls = provider.get_coveralls_data(repo)
                legacy_pages = False
                if not is_python and repo['has_pages']:
                    pages_info = provider.get_pages_info(repo)
                    if pages_info is not None:
                        legacy_pages = pages_info.get('build_type') == 'legacy'
                yield Project(config=self._config,
                              coveralls=coveralls,
                              has_man_page=(repo['name'] not in self._config.man_exceptions
                                            and provider.file_exists(repo, 'man')),
                              has_qa_yml=provider.ci_workflow_exists(repo, 'qa'),
                              has_tags=self._project_has_tags(provider, repo),
                              is_python=is_python,
                              legacy_pages=legacy_pages,
                              name=repo['name'],
                              pages_in_ci=(repo['name'] not in self._config.docs_exceptions
                                           and provider.ci_workflow_exists(repo, 'pages')),
                              repo=repo,
                              rtd=rtd_data.get(repo['name']),
                              stubs_only=repo['name'].endswith(('-types', '-stubs')),
                              tests_in_ci=(repo['name'] not in self._config.tests_exceptions
                                           and provider.ci_workflow_exists(repo, 'tests')),
                              workflows_ok=provider.all_workflows_successful(repo))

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

    def _project_has_tags(self, provider: Provider, repo: Repo) -> bool:
        if repo['name'] in self._config.tags_exceptions:
            return False
        tags = provider.get_tags(repo)
        return any(re.match(r'^v[0-9]', x['name']) for x in tags)
