"""Tests for ultra_todo.utils."""
from __future__ import annotations

from base64 import b64encode
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from conftest import make_repo
from ultra_todo.dataclasses import Project, UltraTodoConfig
from ultra_todo.providers import GitHubProvider, Provider
from ultra_todo.utils import (
    RowDisplayedValues,
    UltraTodo,
    common_to_cells,
    mount_retry,
)
import pytest
import requests

if TYPE_CHECKING:
    from collections.abc import Iterator

    from requests_mock import Mocker
    from ultra_todo.typing import ProviderType, Repo


class TestMountRetry:
    def test_returns_session(self) -> None:
        session = requests.Session()
        result = mount_retry(session)
        assert result is session

    def test_has_https_adapter(self) -> None:
        session = mount_retry(requests.Session())
        assert 'https://' in session.adapters


class TestRowDisplayedValues:
    def test_fields(self) -> None:
        row = RowDisplayedValues(
            project_name='name',
            qa_badge='qa',
            has_tags='tags',
            tests_badge='tests',
            coverage_badge='cov',
            has_man_page='man',
            published_docs='docs',
            type='python',
            license='MIT',
            open_issues='3',
            last_updated='2025-01-01',
            forks='2',
            stars_watchers='10',
            score='50',
        )
        assert row.project_name == 'name'
        assert row.score == '50'


class TestCommonToCells:
    def test_basic_project(self, project: Project) -> None:
        result = common_to_cells(project)
        assert isinstance(result, RowDisplayedValues)
        assert 'test-repo' in result.project_name
        assert result.type == 'python'
        assert result.license == 'MIT'
        assert result.forks == '2'
        assert result.stars_watchers == '10'

    def test_stubs_only_coverage_na(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    def test_tests_exception_coverage_na(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    def test_coverage_exception_na(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.coverage_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.coverage_badge == 'n/a'

    def test_no_issues(self, config: UltraTodoConfig) -> None:
        repo = make_repo(has_issues=False)
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.open_issues == 'n/a'

    def test_tags_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.tags_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.has_tags == 'n/a'

    def test_man_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.man_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.has_man_page == 'n/a'

    def test_stubs_only_man_na(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.has_man_page == 'n/a'

    def test_docs_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.docs_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        result = common_to_cells(project)
        assert result.published_docs == 'n/a'

    def test_python_project_docs(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        result = common_to_cells(project)
        assert 'readthedocs.org' in result.published_docs

    def test_non_python_no_pages(self, config: UltraTodoConfig) -> None:
        repo = make_repo(project_type='typescript')
        project = Project(config=config, name='test-repo', repo=repo, is_python=False)
        result = common_to_cells(project)
        assert result.published_docs == ':x:'

    def test_stubs_only_tests_na(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        result = common_to_cells(project)
        assert result.tests_badge == 'n/a'


class _FakeProvider(Provider):
    """Minimal stub satisfying the Provider interface for skip-repo tests."""
    def __init__(self, *, can_get_tags: bool = True) -> None:
        self._can_get_tags = can_get_tags

    def _setup_session(self) -> None:
        pass

    @property
    def username(self) -> str:
        return 'Tatsh'

    @property
    def provider_type(self) -> ProviderType:
        return 'github'

    @property
    def web_base_url(self) -> str:
        return ''

    @property
    def api_base_url(self) -> str:
        return ''

    def iter_repos(self) -> Iterator[Repo]:
        yield from ()

    def file_exists(self, repo: Repo, path: str) -> bool:
        return False

    def get_file_content(self, repo: Repo, path: str) -> bytes | None:
        return None

    def can_get_tags(self, repo: Repo) -> bool:
        return self._can_get_tags

    def get_tags(self, repo: Repo) -> list[dict[str, str]]:
        return []

    def get_pages_info(self, repo: Repo) -> dict[str, Any] | None:
        return None

    def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        return None


class TestShouldSkipRepo:
    @pytest.fixture
    def ultra_todo(self) -> UltraTodo:
        return UltraTodo.__new__(UltraTodo)

    def _setup(self,
               ultra_todo: UltraTodo,
               config: UltraTodoConfig,
               *,
               can_get_tags: bool = True) -> None:
        ultra_todo._config = config
        ultra_todo._providers = [_FakeProvider(can_get_tags=can_get_tags)]
        ultra_todo.gh_session = requests.Session()

    def test_skip_archived(self, ultra_todo: UltraTodo, config: UltraTodoConfig) -> None:
        self._setup(ultra_todo, config)
        repo = make_repo(archived=True)
        assert ultra_todo.should_skip_repo(repo) is True

    def test_skip_fork(self, ultra_todo: UltraTodo, config: UltraTodoConfig) -> None:
        self._setup(ultra_todo, config)
        repo = make_repo(fork=True)
        assert ultra_todo.should_skip_repo(repo) is True

    def test_fork_exception_not_skipped(self, ultra_todo: UltraTodo,
                                        config: UltraTodoConfig) -> None:
        self._setup(ultra_todo, config, can_get_tags=True)
        config.fork_exceptions = {'test-repo'}
        repo = make_repo(fork=True)
        assert ultra_todo.should_skip_repo(repo) is False

    def test_skip_excluded(self, ultra_todo: UltraTodo, config: UltraTodoConfig) -> None:
        self._setup(ultra_todo, config)
        config.exclusions = {'test-repo'}
        repo = make_repo()
        assert ultra_todo.should_skip_repo(repo) is True


class TestUltraTodoInit:
    def test_init_sets_sessions(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        assert ut.gh_session.headers['Authorization'] == 'token gh-token'
        assert ut.rtd_session.headers['Authorization'] == 'token rtd-token'


class TestShouldSkipRepoWithHTTP:
    def test_skip_when_tags_url_returns_451(self, config: UltraTodoConfig,
                                            requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS)
        assert ut.should_skip_repo(repo) is True

    def test_not_skipped_when_tags_url_ok(self, config: UltraTodoConfig,
                                          requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert ut.should_skip_repo(repo) is False

    def test_falls_back_to_first_provider_for_unmatched_repo(self, config: UltraTodoConfig,
                                                             requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(provider_type='gitlab', owner={'login': 'other'})
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert ut.should_skip_repo(repo) is False

    def test_no_providers_skips_tags_check(self, config: UltraTodoConfig) -> None:
        ut = UltraTodo('', 'rtd-token', config, providers=[])
        repo = make_repo()
        assert ut.should_skip_repo(repo) is False


class TestGatherRtdData:
    def test_empty_results(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        assert ut._gather_rtd_data() == {}

    def test_single_page(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        builds_url = 'https://readthedocs.org/api/v3/projects/my-proj/builds/'
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [{
                                  'repository': {
                                      'url': 'https://github.com/Tatsh/my-proj.git'
                                  },
                                  '_links': {
                                      'builds': builds_url
                                  },
                              }],
                              'next': None
                          })
        requests_mock.get(builds_url, json={'results': [{'id': 1, 'success': True}]})
        result = ut._gather_rtd_data()
        assert 'my-proj' in result
        assert result['my-proj']['last_build'] == {'id': 1, 'success': True}

    def test_pagination(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        builds_url_1 = 'https://readthedocs.org/api/v3/projects/proj1/builds/'
        builds_url_2 = 'https://readthedocs.org/api/v3/projects/proj2/builds/'
        page2_url = 'https://readthedocs.org/api/v3/projects/?page=2'
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [{
                                  'repository': {
                                      'url': 'https://github.com/Tatsh/proj1'
                                  },
                                  '_links': {
                                      'builds': builds_url_1
                                  },
                              }],
                              'next': page2_url,
                          })
        requests_mock.get(page2_url,
                          json={
                              'results': [{
                                  'repository': {
                                      'url': 'https://github.com/Tatsh/proj2'
                                  },
                                  '_links': {
                                      'builds': builds_url_2
                                  },
                              }],
                              'next': None,
                          })
        requests_mock.get(builds_url_1, json={'results': [{'id': 10}]})
        requests_mock.get(builds_url_2, json={'results': [{'id': 20}]})
        result = ut._gather_rtd_data()
        assert 'proj1' in result
        assert 'proj2' in result

    def test_empty_builds(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        builds_url = 'https://readthedocs.org/api/v3/projects/my-proj/builds/'
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [{
                                  'repository': {
                                      'url': 'https://github.com/Tatsh/my-proj'
                                  },
                                  '_links': {
                                      'builds': builds_url
                                  },
                              }],
                              'next': None,
                          })
        requests_mock.get(builds_url, json={'results': []})
        result = ut._gather_rtd_data()
        assert result['my-proj']['last_build'] is None


class TestGitHubProviderIterRepos:
    def _make_wiswa_content(self, text: str) -> dict[str, str]:
        return {'encoding': 'base64', 'content': b64encode(text.encode()).decode()}

    @staticmethod
    def _make_provider() -> GitHubProvider:
        from ultra_todo.providers import ProviderConfig
        return GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='gh-token'))

    def test_single_repo_yielded(self, requests_mock: Mocker) -> None:
        provider = self._make_provider()
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json=self._make_wiswa_content("project_type: 'python',"))
        repos = list(provider.iter_repos())
        assert len(repos) == 1
        assert repos[0]['name'] == 'test-repo'
        assert repos[0]['project_type'] == 'python'
        assert repos[0]['provider_type'] == 'github'

    def test_skips_non_matching_owner(self, requests_mock: Mocker) -> None:
        provider = self._make_provider()
        repo = make_repo(owner={'login': 'other'})
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        repos = list(provider.iter_repos())
        assert len(repos) == 0

    def test_no_wiswa_sets_other_type(self, requests_mock: Mocker) -> None:
        provider = self._make_provider()
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet', status_code=HTTPStatus.NOT_FOUND)
        repos = list(provider.iter_repos())
        assert len(repos) == 1
        assert repos[0]['project_type'] == 'other'

    def test_wiswa_no_project_type_defaults_python(self, requests_mock: Mocker) -> None:
        provider = self._make_provider()
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json=self._make_wiswa_content('some_other_key: true,'))
        repos = list(provider.iter_repos())
        assert repos[0]['project_type'] == 'python'

    def test_pagination(self, requests_mock: Mocker) -> None:
        provider = self._make_provider()
        repo1 = make_repo(name='repo1')
        repo2 = make_repo(name='repo2')
        requests_mock.get('https://api.github.com/user/repos', [
            {
                'json': [repo1],
                'headers': {
                    'link': '<https://api.github.com/user/repos?page=2>; rel="next"'
                }
            },
            {
                'json': [repo2]
            },
        ])
        for name in ('repo1', 'repo2'):
            contents_url = f'https://api.github.com/repos/Tatsh/{name}/contents'
            requests_mock.get(f'{contents_url}/.wiswa.jsonnet', status_code=HTTPStatus.NOT_FOUND)
        repos = list(provider.iter_repos())
        assert len(repos) == 2


class TestGatherData:
    def test_yields_projects(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        requests_mock.get(repo['tags_url'], json=[{'name': 'v1.0.0'}])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        readme_content = b64encode(b'# Test\n\nBadges').decode()
        requests_mock.get('https://api.github.com/repos/Tatsh/test-repo/readme',
                          json={
                              'encoding': 'base64',
                              'content': readme_content
                          })
        requests_mock.get(f'{contents_url}/pyproject.toml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/man', status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(f'{contents_url}/.github/workflows/qa.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/tests.yml', status_code=HTTPStatus.OK)
        requests_mock.get(f'{contents_url}/.github/workflows/pages.yml',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://coveralls.io/github/Tatsh/test-repo.json',
                          status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut._gather_data())
        assert len(projects) == 1
        p = projects[0]
        assert p.name == 'test-repo'
        assert p.is_python is True
        assert p.has_qa_yml is True
        assert p.tests_in_ci is True
        assert p.has_man_page is False

    def test_non_python_with_legacy_pages(self, config: UltraTodoConfig,
                                          requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut._gather_data())
        assert len(projects) == 1
        assert projects[0].legacy_pages is True
        assert projects[0].is_python is False

    def test_skips_archived_repo_in_gather_data(self, config: UltraTodoConfig,
                                                requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(archived=True)
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 0

    def test_non_python_pages_info_none(self, config: UltraTodoConfig,
                                        requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 1
        assert projects[0].legacy_pages is False

    def test_non_python_pages_not_legacy(self, config: UltraTodoConfig,
                                         requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript', has_pages=True)
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 1
        assert projects[0].legacy_pages is False

    def test_python_detected_via_setup_py(self, config: UltraTodoConfig,
                                          requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo(name='old-proj')
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 1
        assert projects[0].is_python is True

    def test_iter_sorts_by_score(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo1 = make_repo(name='low-score')
        repo2 = make_repo(name='high-score')
        requests_mock.get('https://api.github.com/user/repos', json=[repo1, repo2])
        for name in ('low-score', 'high-score'):
            tags_url = f'https://api.github.com/repos/Tatsh/{name}/tags'
            contents_url = f'https://api.github.com/repos/Tatsh/{name}/contents'
            requests_mock.get(tags_url, json=[{'name': 'v1.0.0'}])
            wiswa_content = b64encode(b"project_type: 'python',").decode()
            requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                              json={
                                  'encoding': 'base64',
                                  'content': wiswa_content
                              })
            readme_content = b64encode(b'# Test\n\nBadges').decode()
            requests_mock.get(f'https://api.github.com/repos/Tatsh/{name}/readme',
                              json={
                                  'encoding': 'base64',
                                  'content': readme_content
                              })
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 2
        assert projects[0].name == 'high-score'
        assert projects[1].name == 'low-score'

    def test_with_explicit_providers(self, config: UltraTodoConfig, requests_mock: Mocker) -> None:
        from ultra_todo.providers import ProviderConfig
        provider = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
        ut = UltraTodo('', 'rtd-token', config, providers=[provider])
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 1
        assert projects[0].name == 'test-repo'

    def test_tags_exception_results_in_no_tags(self, config: UltraTodoConfig,
                                               requests_mock: Mocker) -> None:
        config.tags_exceptions = {'test-repo'}
        ut = UltraTodo('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get('https://api.github.com/user/repos', json=[repo])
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
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = list(ut)
        assert len(projects) == 1
        assert projects[0].has_tags is False
