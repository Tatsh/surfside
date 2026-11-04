"""Core Ultra Todo gathering logic."""

from __future__ import annotations

__all__ = ('RowDisplayedValues', 'UltraTodo', 'common_to_cells')

from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple, TypeAlias, cast
import asyncio
import logging
import re

from ultra_todo.dataclasses import Project, UltraTodoConfig, project_is_stubs_only
from ultra_todo.markdown import check_or_x, github_pages_status_markdown, markdown_or_x
from ultra_todo.utils.session import build_session

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping, Sequence

    from ultra_todo.providers import Provider
    from ultra_todo.typing import FailingWorkflow, Repo

log = logging.getLogger(__name__)

_GatherResult: TypeAlias = tuple[bool, bool, bool, bool, bool, bool, dict[str, Any] | None,
                                 list[dict[str, str]], tuple['FailingWorkflow', ...], int]


class RowDisplayedValues(NamedTuple):
    """Values to display in a row of the table. All values are Markdown strings."""

    project_name: str
    """Project name with a link to the repository."""
    workflows_status: str
    """Combined workflow status Markdown (check mark or x with failing workflow names)."""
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
    latest_release: str
    """Markdown link to the release or tag page for the latest version-style tag, or ``n/a``."""
    commits_since: str
    """Markdown link with the number of commits since the latest version tag, or ``n/a``."""
    type: str
    """Project type."""
    license: str
    """License identifier."""
    open_issues: str
    """Markdown link to the issues page with the open-issue count as the label."""
    open_pull_requests: str
    """Markdown link to the pull requests page with the open-PR count as the label."""
    last_updated: str
    """Last updated date."""
    forks: str
    """Markdown link to the forks page with the fork count as the label."""
    stars_watchers: str
    """Markdown link to the stargazers page with the watchers count as the label."""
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
        commits_since=project.commits_since_display,
        latest_release=project.latest_release_display,
        coverage_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                        or project.name in project.config.tests_exceptions
                        or project.name in project.config.coverage_exceptions else markdown_or_x(
                            project.coverage_badge_markdown, project.coverage_badge_markdown)),
        forks=project.forks_display,
        has_man_page=('n/a' if project_is_stubs_only(project.repo, project.name) or project.name
                      in project.config.man_exceptions else check_or_x(project.has_man_page)),
        has_tags='n/a'
        if project.name in project.config.tags_exceptions else check_or_x(project.has_tags),
        last_updated=project.last_updated,
        license=project.license,
        open_issues=project.open_issues_display,
        open_pull_requests=project.open_pull_requests_display,
        project_name=f'[{project.name}]({project.html_url})',
        published_docs=('n/a' if project.name in project.config.docs_exceptions else
                        github_pages_status_markdown(project) if not project.is_python else
                        markdown_or_x(project.rtd_badge_markdown, project.rtd_badge_markdown)),
        qa_badge=(project.qa_badge_markdown if project.has_qa_yml else 'n/a'),
        workflows_status=(':x: ' + ' '.join(f'- [{w.name}]({w.url})'
                                            for w in project.failing_workflows)
                          if project.failing_workflows else ':white_check_mark:'),
        score=str(round(project.score)),
        stars_watchers=project.stars_watchers_display,
        tests_badge=('n/a' if project_is_stubs_only(project.repo, project.name)
                     or project.name in project.config.tests_exceptions else markdown_or_x(
                         project.tests_badge_markdown, project.tests_badge_markdown)),
        type=project.type,
    )


class UltraTodo:
    """Gather data for the Ultra Todo table using a bounded parallel pipeline."""
    def __init__(
        self,
        gh_token: str,
        rtd_token: str,
        config: UltraTodoConfig,
        providers: Sequence[Provider] | None = None,
        semaphore: asyncio.Semaphore | None = None,
    ) -> None:
        """
        Initialise the ``UltraTodo`` class.

        Parameters
        ----------
        gh_token : str
            GitHub token. Used only when *providers* is not supplied (backward compatibility).
        rtd_token : str
            Read the Docs token. When empty, Read the Docs data is not gathered.
        config : UltraTodoConfig
            Configuration.
        providers : Sequence[Provider] | None
            Optional sequence of providers. When ``None``, a single :class:`GitHubProvider` is
            created from *gh_token* and ``config.github_username``.
        semaphore : asyncio.Semaphore | None
            Shared semaphore bounding concurrent HTTP requests. When ``None``, a new one is created
            from ``config.max_concurrent_requests``.
        """
        self._config = config
        self._semaphore = semaphore or asyncio.Semaphore(config.max_concurrent_requests)
        self._providers: list[Provider]
        if providers is not None:
            self._providers = list(providers)
        else:
            from ultra_todo.providers import (  # ruff: ignore[import-outside-top-level, unsorted-imports]
                GitHubProvider, ProviderConfig,
            )

            self._providers = [
                GitHubProvider(
                    ProviderConfig(type='github', username=config.github_username, token=gh_token),
                    timeout=config.requests_timeout,
                    semaphore=self._semaphore,
                )
            ]
        self.gh_session = (self._providers[0].session
                           if self._providers else build_session(self._semaphore))
        self._rtd_data: dict[str, Any] = {}
        self._rtd_token = rtd_token
        self.rtd_session = build_session(self._semaphore)
        self.rtd_session.headers.update({'Authorization': f'token {rtd_token}'})

    async def should_skip_repo(self, repo: Repo) -> bool:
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
        if provider is not None and not await provider.can_get_tags(repo):
            log.debug('Skipping %s: cannot GET tags URL.', repo['name'])
            return True
        return False

    async def build_project(self, repo: Repo) -> Project | None:
        """
        Gather data for a single repository.

        Read the Docs data from the most recent :py:meth:`iter_projects` run is used.

        Parameters
        ----------
        repo : Repo
            Repository data.

        Returns
        -------
        Project | None
            The project, or ``None`` when the repository is skipped or no provider matches it.
        """
        if (provider := self._provider_for(repo)) is None:
            return None
        return await self._build_project(provider, repo, self._rtd_data)

    def _provider_for(self, repo: Repo) -> Provider | None:
        for p in self._providers:
            if p.provider_type == repo['provider_type'] and p.username == repo['owner']['login']:
                return p
        return self._providers[0] if self._providers else None

    async def __aiter__(self) -> AsyncIterator[Project]:
        """
        Iterate over the gathered project data.

        Yields
        ------
        Project
            The project data sorted by score in descending order.
        """
        projects = [p async for p in self.iter_projects()]
        projects.sort(key=lambda x: x.score, reverse=True)
        for p in projects:
            yield p

    async def iter_projects(self) -> AsyncIterator[Project]:
        """
        Iterate over the gathered project data in completion order.

        Yields
        ------
        Project
            Each project as soon as its data has been gathered.
        """
        self._rtd_data = rtd_data = await self._gather_rtd_data()
        tasks: list[asyncio.Task[Project | None]] = []
        for provider in self._providers:
            tasks.extend([
                asyncio.create_task(self._build_project(provider, repo, rtd_data))
                async for repo in provider.iter_repos()
            ])
        for coro in asyncio.as_completed(tasks):
            project = await coro
            if project is not None:
                yield project

    async def _build_project(self, provider: Provider, repo: Repo,
                             rtd_data: Mapping[str, Any]) -> Project | None:
        if await self.should_skip_repo(repo):
            return None
        cfg = self._config
        name = repo['name']
        (
            pyproject_exists,
            setup_exists,
            man_exists,
            qa_exists,
            tests_exists,
            pages_exists,
            coveralls,
            tags,
            failing_workflows,
            open_pull_requests_count,
        ) = cast(
            '_GatherResult',
            await asyncio.gather(
                provider.file_exists(repo, 'pyproject.toml'),
                provider.file_exists(repo, 'setup.py'),
                provider.file_exists(repo, 'man'),
                provider.ci_workflow_exists(repo, 'qa'),
                provider.ci_workflow_exists(repo, 'tests'),
                provider.ci_workflow_exists(repo, 'pages'),
                provider.get_coveralls_data(repo),
                self._get_tags(provider, repo),
                provider.all_workflows_successful(repo),
                provider.open_pull_requests_count(repo),
            ),
        )
        is_python = name not in cfg.python_exceptions and (pyproject_exists or setup_exists)
        legacy_pages = False
        if not is_python and repo['has_pages']:
            pages_info = await provider.get_pages_info(repo)
            if pages_info is not None:
                legacy_pages = pages_info.get('build_type') == 'legacy'
        has_tags = name not in cfg.tags_exceptions and any(
            re.match(r'^v[0-9]', x['name']) for x in tags)
        commits_since_count: int | None = None
        latest_release_has_release = False
        if name not in cfg.tags_exceptions:
            for t in tags:
                tag_name = t.get('name', '')
                if re.match(r'^v[0-9]', tag_name):
                    commits_since_count = await provider.commits_since(repo, tag_name)
                    latest_release_has_release = await provider.release_exists(repo, tag_name)
                    break
        return Project(
            config=cfg,
            coveralls=coveralls,
            has_man_page=(name not in cfg.man_exceptions and man_exists),
            has_qa_yml=qa_exists,
            has_tags=has_tags,
            is_python=is_python,
            legacy_pages=legacy_pages,
            name=name,
            pages_in_ci=name not in cfg.docs_exceptions and pages_exists,
            repo=repo,
            rtd=rtd_data.get(name),
            stubs_only=name.endswith(('-types', '-stubs')),
            tags=tags,
            tests_in_ci=name not in cfg.tests_exceptions and tests_exists,
            failing_workflows=failing_workflows,
            commits_since_count=commits_since_count,
            latest_release_has_release=latest_release_has_release,
            open_pull_requests_count=open_pull_requests_count,
        )

    async def _get_tags(self, provider: Provider, repo: Repo) -> list[dict[str, str]]:
        if repo['name'] in self._config.tags_exceptions:
            return []
        return await provider.get_tags(repo)

    async def _gather_rtd_data(self) -> dict[str, Any]:
        rtd_data: dict[str, Any] = {}
        if not self._rtd_token:
            return rtd_data
        rtd_uri: str | None = 'https://readthedocs.org/api/v3/projects/'
        while rtd_uri:
            r = await self.rtd_session.get(rtd_uri)
            r.raise_for_status()
            rtd_data_orig = r.json()
            builds = await asyncio.gather(*(
                self.rtd_session.get(val['_links']['builds'], timeout=self._config.requests_timeout)
                for val in rtd_data_orig['results']))
            for val, build_resp in zip(rtd_data_orig['results'], builds, strict=True):
                build_resp.raise_for_status()
                url = val['repository']['url'].removesuffix('.git')
                name = Path(url).name
                try:
                    last_build = build_resp.json()['results'][0]
                except IndexError:
                    last_build = None
                rtd_data[name] = {**val, 'last_build': last_build}
            rtd_uri = rtd_data_orig.get('next')
        return rtd_data
