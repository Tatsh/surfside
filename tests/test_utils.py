"""Tests for ultra_todo.utils."""

from __future__ import annotations

from base64 import b64encode
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
import re

from typing_extensions import override
import pytest

from conftest import make_repo
from ultra_todo.dataclasses import Project, UltraTodoConfig
from ultra_todo.providers import GitHubProvider, Provider
from ultra_todo.typing import FailingWorkflow
from ultra_todo.utils import RowDisplayedValues, UltraTodo, common_to_cells

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pytest_mock import MockerFixture

    from conftest import NiquestsMocker
    from ultra_todo.typing import ProviderType, Repo

_GH_REPOS_URL = ('https://api.github.com/user/repos'
                 '?direction=desc&page={page}&per_page=100'
                 '&sort=pushed&type=public')


class TestRowDisplayedValues:
    @staticmethod
    def test_fields() -> None:
        row = RowDisplayedValues(
            project_name='name',
            workflows_status=':white_check_mark:',
            qa_badge='qa',
            has_tags='tags',
            tests_badge='tests',
            coverage_badge='cov',
            has_man_page='man',
            published_docs='docs',
            latest_release='v1.0.0',
            commits_since='3',
            type='python',
            license='MIT',
            open_issues='3',
            open_pull_requests='1',
            last_updated='2025-01-01',
            forks='2',
            stars_watchers='10',
            score='50',
        )
        assert row.project_name == 'name'
        assert row.score == '50'
        assert row.latest_release == 'v1.0.0'
        assert row.commits_since == '3'


class TestCommonToCells:
    @staticmethod
    def test_basic_project(project: Project) -> None:
        result = common_to_cells(project)
        assert isinstance(result, RowDisplayedValues)
        assert 'test-repo' in result.project_name
        assert result.type == 'python'
        assert result.license == 'MIT'
        assert result.forks == ('[2](https://github.com/Tatsh/test-repo/forks)')
        assert result.open_issues == ('[3](https://github.com/Tatsh/test-repo/issues)')
        assert result.open_pull_requests == '0'
        assert result.stars_watchers == ('[10](https://github.com/Tatsh/test-repo/stargazers)')

    @staticmethod
    def test_open_pull_requests_populated(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=2)
        result = common_to_cells(project)
        assert result.open_pull_requests == ('[2](https://github.com/Tatsh/test-repo/pulls)')

    @staticmethod
    def test_stubs_only_coverage_na(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    @staticmethod
    def test_tests_exception_coverage_na(config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    @staticmethod
    def test_coverage_exception_na(config: UltraTodoConfig, repo: Repo) -> None:
        config.coverage_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    @staticmethod
    def test_no_issues(config: UltraTodoConfig) -> None:
        repo = make_repo(has_issues=False)
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.open_issues == 'n/a'

    @staticmethod
    def test_tags_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tags_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.has_tags == 'n/a'

    @staticmethod
    def test_man_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.man_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.has_man_page == 'n/a'

    @staticmethod
    def test_stubs_only_man_na(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.has_man_page == 'n/a'

    @staticmethod
    def test_docs_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.docs_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.published_docs == 'n/a'

    @staticmethod
    def test_python_project_docs(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        result = common_to_cells(project)
        assert 'readthedocs.org' in result.published_docs

    @staticmethod
    def test_non_python_no_pages(config: UltraTodoConfig) -> None:
        repo = make_repo(project_type='typescript')
        project = Project(config=config, name='test-repo', repo=repo, is_python=False)
        result = common_to_cells(project)
        assert result.published_docs == ':x:'

    @staticmethod
    def test_stubs_only_tests_na(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.tests_badge == 'n/a'

    @staticmethod
    def test_workflows_status_all_passing(project: Project) -> None:
        result = common_to_cells(project)
        assert result.workflows_status == ':white_check_mark:'

    @staticmethod
    def test_workflows_status_single_failure(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          failing_workflows=(FailingWorkflow(
                              name='qa', url='https://github.com/Tatsh/test-repo/actions/runs/1'),),
                          name='test-repo',
                          repo=repo)
        result = common_to_cells(project)
        assert result.workflows_status == (
            ':x: - [qa](https://github.com/Tatsh/test-repo/actions/runs/1)')

    @staticmethod
    def test_workflows_status_multiple_failures(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            failing_workflows=(FailingWorkflow(
                name='qa', url='https://github.com/Tatsh/test-repo/actions/runs/1'),
                               FailingWorkflow(
                                   name='tests',
                                   url='https://github.com/Tatsh/test-repo/actions/runs/2')),
            name='test-repo',
            repo=repo)
        result = common_to_cells(project)
        assert result.workflows_status == (
            ':x: - [qa](https://github.com/Tatsh/test-repo/actions/runs/1)'
            ' - [tests](https://github.com/Tatsh/test-repo/actions/runs/2)')

    @staticmethod
    def test_commits_since_no_tags(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.commits_since == 'n/a'
        assert result.latest_release == 'n/a'

    @staticmethod
    def test_commits_since_with_version_tag(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            name='test-repo',
            repo=repo,
            tags=[{
                'name': 'v1.2.3'
            }, {
                'name': 'v1.2.2'
            }],
            commits_since_count=4,
        )
        result = common_to_cells(project)
        assert result.latest_release == ('[v1.2.3](https://github.com/Tatsh/test-repo/tree/v1.2.3)')
        assert result.commits_since == (
            '[4](https://github.com/Tatsh/test-repo/compare/v1.2.3...HEAD)')

    @staticmethod
    def test_commits_since_skips_non_version_tags(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            name='test-repo',
            repo=repo,
            tags=[{
                'name': 'docs-snapshot'
            }, {
                'name': 'v0.1.0'
            }],
            commits_since_count=2,
        )
        result = common_to_cells(project)
        assert result.latest_release == ('[v0.1.0](https://github.com/Tatsh/test-repo/tree/v0.1.0)')
        assert result.commits_since == (
            '[2](https://github.com/Tatsh/test-repo/compare/v0.1.0...HEAD)')

    @staticmethod
    def test_commits_since_count_unavailable(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        result = common_to_cells(project)
        assert result.latest_release == ('[v1.0.0](https://github.com/Tatsh/test-repo/tree/v1.0.0)')
        assert result.commits_since == 'n/a'

    @staticmethod
    def test_commits_since_tags_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tags_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        result = common_to_cells(project)
        assert result.commits_since == 'n/a'
        assert result.latest_release == 'n/a'


class _FakeProvider(Provider):
    """Minimal stub satisfying the ``Provider`` interface for skip-repo tests."""
    def __init__(self, *, can_get_tags: bool = True) -> None:
        self._can_get_tags = can_get_tags
        self._session = None  # type: ignore[assignment]

    @override
    def _setup_session(self) -> None:
        pass

    @property
    @override
    def username(self) -> str:
        return 'Tatsh'

    @property
    @override
    def provider_type(self) -> ProviderType:
        return 'github'

    @property
    @override
    def web_base_url(self) -> str:
        return ''

    @property
    @override
    def api_base_url(self) -> str:
        return ''

    @override
    async def iter_repos(self) -> AsyncIterator[Repo]:
        if False:
            yield

    @override
    async def file_exists(self, repo: Repo, path: str) -> bool:
        return False

    @override
    async def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        return None

    @override
    async def can_get_tags(self, repo: Repo) -> bool:
        return self._can_get_tags

    @override
    async def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        return []

    @override
    async def commits_since(self, repo: Repo, tag: str) -> int | None:
        return None

    @override
    async def release_exists(self, repo: Repo, tag: str) -> bool:
        return False

    @override
    async def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        return None

    @override
    async def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        return None

    @override
    async def all_workflows_successful(self, repo: Repo) -> tuple[FailingWorkflow, ...]:
        return ()

    @override
    async def open_pull_requests_count(self, repo: Repo) -> int:
        return 0


class TestShouldSkipRepo:
    @staticmethod
    async def test_skip_archived(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd', config, providers=[_FakeProvider()])
        repo = make_repo(archived=True)
        assert await ut.should_skip_repo(repo) is True

    @staticmethod
    async def test_skip_fork(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd', config, providers=[_FakeProvider()])
        repo = make_repo(fork=True)
        assert await ut.should_skip_repo(repo) is True

    @staticmethod
    async def test_fork_exception_not_skipped(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd', config, providers=[_FakeProvider(can_get_tags=True)])
        config.fork_exceptions = {'test-repo'}
        repo = make_repo(fork=True)
        assert await ut.should_skip_repo(repo) is False

    @staticmethod
    async def test_skip_excluded(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd', config, providers=[_FakeProvider()])
        config.exclusions = {'test-repo'}
        repo = make_repo()
        assert await ut.should_skip_repo(repo) is True


class TestUltraTodoInit:
    @staticmethod
    def test_init_sets_sessions(
            config: UltraTodoConfig,
            requests_mock: NiquestsMocker) -> None:  # ruff: ignore[unused-static-method-argument]
        ut = UltraTodo('gh-token', 'rtd-token', config)
        assert ut.gh_session.headers['Authorization'] == 'token gh-token'
        assert ut.rtd_session.headers['Authorization'] == 'token rtd-token'


class TestShouldSkipRepoWithHTTP:
    @staticmethod
    async def test_skip_when_tags_url_returns_451(config: UltraTodoConfig,
                                                  requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS)
        assert await ut.should_skip_repo(repo) is True

    @staticmethod
    async def test_not_skipped_when_tags_url_ok(config: UltraTodoConfig,
                                                requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert await ut.should_skip_repo(repo) is False

    @staticmethod
    async def test_falls_back_to_first_provider_for_unmatched_repo(
            config: UltraTodoConfig, requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(provider_type='gitlab', owner={'login': 'other'})
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert await ut.should_skip_repo(repo) is False

    @staticmethod
    async def test_no_providers_skips_tags_check(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd-token', config, providers=[])
        repo = make_repo()
        assert await ut.should_skip_repo(repo) is False


class TestGitHubProviderIterRepos:
    @staticmethod
    def _make_wiswa_content(text: str) -> dict[str, str]:
        return {'encoding': 'base64', 'content': b64encode(text.encode()).decode()}

    @staticmethod
    def _make_provider() -> GitHubProvider:
        from ultra_todo.providers import ProviderConfig

        return GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='gh-token'))

    @staticmethod
    async def test_single_repo_yielded(requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(
            f'{contents_url}/.wiswa.jsonnet',
            json=TestGitHubProviderIterRepos._make_wiswa_content("project_type: 'python',"),
        )
        repos = [r async for r in provider.iter_repos()]
        assert len(repos) == 1
        assert repos[0]['name'] == 'test-repo'
        assert repos[0]['project_type'] == 'python'
        assert repos[0]['provider_type'] == 'github'

    @staticmethod
    async def test_skips_non_matching_owner(requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        repo = make_repo(owner={'login': 'other'})
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        repos = [r async for r in provider.iter_repos()]
        assert len(repos) == 0

    @staticmethod
    async def test_no_wiswa_sets_other_type(requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet', status_code=HTTPStatus.NOT_FOUND)
        repos = [r async for r in provider.iter_repos()]
        assert len(repos) == 1
        assert repos[0]['project_type'] == 'other'

    @staticmethod
    async def test_wiswa_no_project_type_defaults_python(requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(
            f'{contents_url}/.wiswa.jsonnet',
            json=TestGitHubProviderIterRepos._make_wiswa_content('some_other_key: true,'),
        )
        repos = [r async for r in provider.iter_repos()]
        assert repos[0]['project_type'] == 'python'

    @staticmethod
    async def test_pagination(requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        repo1 = make_repo(name='repo1')
        repo2 = make_repo(name='repo2')
        requests_mock.get(
            _GH_REPOS_URL.format(page=1),
            json=[repo1],
            headers={'link': '<https://api.github.com/user/repos?page=2>; rel="next"'},
        )
        requests_mock.get(_GH_REPOS_URL.format(page=2), json=[repo2])
        for name in ('repo1', 'repo2'):
            contents_url = f'https://api.github.com/repos/Tatsh/{name}/contents'
            requests_mock.get(f'{contents_url}/.wiswa.jsonnet', status_code=HTTPStatus.NOT_FOUND)
        repos = [r async for r in provider.iter_repos()]
        assert len(repos) == 2


class TestGatherData:
    @staticmethod
    async def test_yields_projects(config: UltraTodoConfig, requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        readme_content = b64encode(b'# Test\n\nBadges').decode()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test-repo/readme',
            json={
                'encoding': 'base64',
                'content': readme_content
            },
        )
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        p = projects[0]
        assert p.name == 'test-repo'
        assert p.is_python is True
        assert p.has_qa_yml is True
        assert p.tests_in_ci is True
        assert p.has_man_page is False

    @staticmethod
    async def test_non_python_with_legacy_pages(config: UltraTodoConfig,
                                                requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'typescript',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/setup.py', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/ts-proj.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://api.github.com/repos/Tatsh/ts-proj/pages',
                          json={'build_type': 'legacy'})
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].legacy_pages is True
        assert projects[0].is_python is False

    @staticmethod
    async def test_skips_archived_repo_in_gather_data(config: UltraTodoConfig,
                                                      requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(archived=True)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 0

    @staticmethod
    async def test_non_python_pages_info_none(config: UltraTodoConfig,
                                              requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'typescript',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/setup.py', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/ts-proj.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://api.github.com/repos/Tatsh/ts-proj/pages',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].legacy_pages is False

    @staticmethod
    async def test_non_python_pages_not_legacy(config: UltraTodoConfig,
                                               requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'typescript',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/setup.py', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/ts-proj.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://api.github.com/repos/Tatsh/ts-proj/pages',
                          json={'build_type': 'workflow'})
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].legacy_pages is False

    @staticmethod
    async def test_python_detected_via_setup_py(config: UltraTodoConfig,
                                                requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='old-proj')
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/setup.py', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/old-proj.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].is_python is True

    @staticmethod
    async def test_iter_sorts_by_score(config: UltraTodoConfig,
                                       requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo1 = make_repo(name='low-score')
        repo2 = make_repo(name='high-score')
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo1, repo2])
        for name in ('low-score', 'high-score'):
            tags_url = f'https://api.github.com/repos/Tatsh/{name}/tags'
            contents_url = f'https://api.github.com/repos/Tatsh/{name}/contents'
            requests_mock.get(tags_url, json=[{'name': 'v1.0.0'}])
            wiswa_content = b64encode(b"project_type: 'python',").decode()
            requests_mock.get(
                f'{contents_url}/.wiswa.jsonnet',
                json={
                    'encoding': 'base64',
                    'content': wiswa_content
                },
            )
            readme_content = b64encode(b'# Test\n\nBadges').decode()
            requests_mock.get(
                f'https://api.github.com/repos/Tatsh/{name}/readme',
                json={
                    'encoding': 'base64',
                    'content': readme_content
                },
            )
            requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.NOT_FOUND)
            requests_mock.get(f'{contents_url}/setup.py', status_code=HTTPStatus.NOT_FOUND)
            requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
            requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                              status_code=HTTPStatus.NOT_FOUND)
            requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                              status_code=HTTPStatus.NOT_FOUND)
            requests_mock.get(f'https://coveralls.io/github/Tatsh/{name}.json',
                              status_code=HTTPStatus.NOT_FOUND)
        contents_url_low = 'https://api.github.com/repos/Tatsh/low-score/contents'
        contents_url_high = 'https://api.github.com/repos/Tatsh/high-score/contents'
        requests_mock.get(f'{contents_url_low}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url_high}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.OK)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 2
        assert projects[0].name == 'high-score'
        assert projects[1].name == 'low-score'

    @staticmethod
    async def test_with_explicit_providers(config: UltraTodoConfig,
                                           requests_mock: NiquestsMocker) -> None:
        from ultra_todo.providers import ProviderConfig

        provider = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
        ut = UltraTodo('', 'rtd-token', config, providers=[provider])
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].name == 'test-repo'

    @staticmethod
    async def test_tags_exception_results_in_no_tags(config: UltraTodoConfig,
                                                     requests_mock: NiquestsMocker) -> None:
        config.tags_exceptions = {'test-repo'}
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].has_tags is False

    @staticmethod
    @pytest.mark.parametrize('name', ['test-repo', 'test-kit'])
    async def test_rtd_data_populates_project(config: UltraTodoConfig,
                                              requests_mock: NiquestsMocker, name: str) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name=name)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'https://coveralls.io/github/Tatsh/{name}.json',
                          status_code=HTTPStatus.NOT_FOUND)
        builds_url = f'https://readthedocs.org/api/v3/projects/{name}/builds/'
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get(
            'https://readthedocs.org/api/v3/projects/',
            json={
                'results': [{
                    'repository': {
                        'url': f'https://github.com/Tatsh/{name}.git'
                    },
                    '_links': {
                        'builds': builds_url
                    },
                }],
                'next': None,
            },
        )
        requests_mock.get(builds_url, json={'results': [{'id': 1, 'success': True}]})
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].rtd is not None
        assert projects[0].rtd['last_build'] == {'id': 1, 'success': True}

    @staticmethod
    async def test_commits_since_count_propagated(config: UltraTodoConfig,
                                                  requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'],
                          json=[{
                              'name': 'snapshot'
                          }, {
                              'name': 'v2.3.4'
                          }, {
                              'name': 'v2.3.3'
                          }])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get('https://api.github.com/repos/Tatsh/test-repo/compare/v2.3.4...master',
                          json={'ahead_by': 17})
        requests_mock.get('https://api.github.com/repos/Tatsh/test-repo/releases/tags/v2.3.4',
                          json={'tag_name': 'v2.3.4'})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].commits_since_count == 17
        assert projects[0].latest_release_has_release is True

    @staticmethod
    async def test_commits_since_count_none_without_version_tag(
            config: UltraTodoConfig, requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'snapshot'}, {'name': 'rolling'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].commits_since_count is None
        assert projects[0].has_tags is False

    @staticmethod
    async def test_commits_since_count_none_for_tags_exception(
            config: UltraTodoConfig, requests_mock: NiquestsMocker) -> None:
        config.tags_exceptions = {'test-repo'}
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].commits_since_count is None
        assert projects[0].tags == []

    @staticmethod
    async def test_rtd_empty_builds(config: UltraTodoConfig, requests_mock: NiquestsMocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        builds_url = 'https://readthedocs.org/api/v3/projects/test-repo/builds/'
        requests_mock.get(re.compile(r'.*/actions/workflows(\?.*)?$'), json={'workflows': []})
        requests_mock.get(re.compile(r'.*/search/issues.*'), json={'total_count': 0})
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get(
            'https://readthedocs.org/api/v3/projects/',
            json={
                'results': [{
                    'repository': {
                        'url': 'https://github.com/Tatsh/test-repo'
                    },
                    '_links': {
                        'builds': builds_url
                    },
                }],
                'next': None,
            },
        )
        requests_mock.get(builds_url, json={'results': []})
        projects = [p async for p in ut]
        assert len(projects) == 1
        assert projects[0].rtd is not None
        assert projects[0].rtd['last_build'] is None


class TestBuildProject:
    @staticmethod
    async def test_builds_project_with_matching_provider(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', '', config, providers=[_FakeProvider()])
        project = await ut.build_project(make_repo(name='demo'))
        assert project is not None
        assert project.name == 'demo'
        assert project.rtd is None

    @staticmethod
    async def test_returns_none_without_providers(config: UltraTodoConfig) -> None:
        ut = UltraTodo('', '', config, providers=[])
        assert await ut.build_project(make_repo()) is None


class TestIterProjectsWithoutRTDToken:
    @staticmethod
    async def test_skips_readthedocs(config: UltraTodoConfig, mocker: MockerFixture) -> None:
        ut = UltraTodo('', '', config, providers=[_FakeProvider()])
        get = mocker.patch.object(ut.rtd_session, 'get')
        assert [p async for p in ut.iter_projects()] == []
        get.assert_not_called()
