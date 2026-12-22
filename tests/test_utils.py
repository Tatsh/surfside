"""Tests for surfside.utils."""

from __future__ import annotations

from base64 import b64encode
from datetime import UTC, datetime
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
import asyncio
import re

from typing_extensions import override
import pytest

from conftest import make_repo
from surfside.providers import GitHubProvider, Provider
from surfside.utils import Surfside

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pytest_mock import MockerFixture

    from conftest import NiquestsMocker
    from surfside.dataclasses import SurfsideConfig
    from surfside.typing import ProviderType, Repo

_GH_REPOS_URL = ('https://api.github.com/user/repos'
                 '?direction=desc&page={page}&per_page=100'
                 '&sort=pushed&type=public')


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
    async def tag_date(self, repo: Repo, tag: str) -> datetime | None:
        return None

    @override
    async def get_coveralls_data(self, repo: Repo) -> dict[str, Any] | None:
        return None

    @override
    async def open_pull_requests_count(self, repo: Repo) -> int:
        return 0


class _ListingProvider(_FakeProvider):
    """Provider listing ``slow`` and then ``fast``. ``slow`` blocks until *release* is set."""
    def __init__(self, release: asyncio.Event) -> None:
        super().__init__()
        self._release = release

    @override
    async def iter_repos(self) -> AsyncIterator[Repo]:
        yield make_repo(name='slow')
        yield make_repo(name='fast')

    @override
    async def open_pull_requests_count(self, repo: Repo) -> int:
        if repo['name'] == 'slow':
            await self._release.wait()
        return 0


class TestShouldSkipRepo:
    @staticmethod
    async def test_skip_archived(config: SurfsideConfig) -> None:
        surfside = Surfside('', 'rtd', config, providers=[_FakeProvider()])
        repo = make_repo(archived=True)
        assert await surfside.should_skip_repo(repo) is True

    @staticmethod
    async def test_skip_fork(config: SurfsideConfig) -> None:
        surfside = Surfside('', 'rtd', config, providers=[_FakeProvider()])
        repo = make_repo(fork=True)
        assert await surfside.should_skip_repo(repo) is True

    @staticmethod
    async def test_fork_exception_not_skipped(config: SurfsideConfig) -> None:
        surfside = Surfside('', 'rtd', config, providers=[_FakeProvider(can_get_tags=True)])
        config.fork_exceptions = {'test-repo'}
        repo = make_repo(fork=True)
        assert await surfside.should_skip_repo(repo) is False

    @staticmethod
    async def test_skip_excluded(config: SurfsideConfig) -> None:
        surfside = Surfside('', 'rtd', config, providers=[_FakeProvider()])
        config.exclusions = {'test-repo'}
        repo = make_repo()
        assert await surfside.should_skip_repo(repo) is True


class TestSurfsideInit:
    @staticmethod
    def test_init_sets_sessions(
            config: SurfsideConfig,
            requests_mock: NiquestsMocker) -> None:  # ruff: ignore[unused-static-method-parameter]
        surfside = Surfside('gh-token', 'rtd-token', config)
        assert surfside.gh_session.headers['Authorization'] == 'token gh-token'
        assert surfside.rtd_session.headers['Authorization'] == 'token rtd-token'


class TestShouldSkipRepoWithHTTP:
    @staticmethod
    async def test_skip_when_tags_url_returns_451(config: SurfsideConfig,
                                                  requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS)
        assert await surfside.should_skip_repo(repo) is True

    @staticmethod
    async def test_not_skipped_when_tags_url_ok(config: SurfsideConfig,
                                                requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
        repo = make_repo()
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert await surfside.should_skip_repo(repo) is False

    @staticmethod
    async def test_falls_back_to_first_provider_for_unmatched_repo(
            config: SurfsideConfig, requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
        repo = make_repo(provider_type='gitlab', owner={'login': 'other'})
        requests_mock.get(repo['tags_url'], status_code=HTTPStatus.OK, json=[])
        assert await surfside.should_skip_repo(repo) is False

    @staticmethod
    async def test_no_providers_skips_tags_check(config: SurfsideConfig) -> None:
        surfside = Surfside('', 'rtd-token', config, providers=[])
        repo = make_repo()
        assert await surfside.should_skip_repo(repo) is False


class TestGitHubProviderIterRepos:
    @staticmethod
    def _make_wiswa_content(text: str) -> dict[str, str]:
        return {'encoding': 'base64', 'content': b64encode(text.encode()).decode()}

    @staticmethod
    def _make_provider() -> GitHubProvider:
        from surfside.providers import ProviderConfig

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
        assert [r['name'] for r in repos] == ['repo1', 'repo2']

    @staticmethod
    async def test_detects_types_concurrently_in_listing_order(
            mocker: MockerFixture, requests_mock: NiquestsMocker) -> None:
        provider = TestGitHubProviderIterRepos._make_provider()
        names = ['first', 'second', 'third']
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[make_repo(name=n) for n in names])
        started: list[str] = []
        all_started = asyncio.Event()

        async def detect(repo: Repo) -> str:
            started.append(repo['name'])
            if len(started) == len(names):
                all_started.set()
            await all_started.wait()
            for _ in range(len(names) - names.index(repo['name'])):
                await asyncio.sleep(0)
            return 'other'

        mocker.patch.object(provider, 'detect_project_type', side_effect=detect)
        async with asyncio.timeout(1):
            repos = [r async for r in provider.iter_repos()]
        assert [r['name'] for r in repos] == names


class TestGatherData:
    @staticmethod
    async def test_yields_projects(config: SurfsideConfig, requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        p = projects[0]
        assert p.name == 'test-repo'
        assert p.is_python is True
        assert p.has_qa_yml is True
        assert p.tests_in_ci is True
        assert p.has_man_page is False

    @staticmethod
    async def test_non_python_project(config: SurfsideConfig,
                                      requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
        repo = make_repo(name='ts-proj', project_type='typescript')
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].is_python is False

    @staticmethod
    async def test_skips_archived_repo_in_gather_data(config: SurfsideConfig,
                                                      requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
        repo = make_repo(archived=True)
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[repo])
        contents_url = repo['contents_url'].replace('/{+path}', '')
        wiswa_content = b64encode(b"project_type: 'python',").decode()
        requests_mock.get(f'{contents_url}/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': wiswa_content
                          })
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 0

    @staticmethod
    async def test_python_detected_via_setup_py(config: SurfsideConfig,
                                                requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].is_python is True

    @staticmethod
    async def test_with_explicit_providers(config: SurfsideConfig,
                                           requests_mock: NiquestsMocker) -> None:
        from surfside.providers import ProviderConfig

        provider = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
        surfside = Surfside('', 'rtd-token', config, providers=[provider])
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].name == 'test-repo'

    @staticmethod
    async def test_tags_exception_results_in_no_tags(config: SurfsideConfig,
                                                     requests_mock: NiquestsMocker) -> None:
        config.tags_exceptions = {'test-repo'}
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get(re.compile(r'.*/compare/v[0-9].*'), json={'ahead_by': 0})
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].has_tags is False

    @staticmethod
    @pytest.mark.parametrize('name', ['test-repo', 'test-kit'])
    async def test_rtd_data_populates_project(config: SurfsideConfig, requests_mock: NiquestsMocker,
                                              name: str) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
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
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].rtd is not None
        assert projects[0].rtd['last_build'] == {'id': 1, 'success': True}

    @staticmethod
    async def test_commits_since_count_propagated(config: SurfsideConfig,
                                                  requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get('https://api.github.com/repos/Tatsh/test-repo/compare/v2.3.4...master',
                          json={'ahead_by': 17})
        requests_mock.get('https://api.github.com/repos/Tatsh/test-repo/releases/tags/v2.3.4',
                          json={'tag_name': 'v2.3.4'})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test-repo/commits?per_page=1&sha=v2.3.4',
            json=[{
                'commit': {
                    'committer': {
                        'date': '2026-10-01T12:00:00Z'
                    }
                }
            }])
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].commits_since_count == 17
        assert projects[0].latest_release_has_release is True
        assert projects[0].latest_release_date == datetime(2026, 10, 1, 12, tzinfo=UTC)

    @staticmethod
    async def test_commits_since_count_none_without_version_tag(
            config: SurfsideConfig, requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].commits_since_count is None
        assert projects[0].has_tags is False

    @staticmethod
    async def test_commits_since_count_none_for_tags_exception(
            config: SurfsideConfig, requests_mock: NiquestsMocker) -> None:
        config.tags_exceptions = {'test-repo'}
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
        requests_mock.get('https://readthedocs.org/api/v3/projects/',
                          json={
                              'results': [],
                              'next': None
                          })
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].commits_since_count is None
        assert projects[0].tags == []

    @staticmethod
    async def test_rtd_empty_builds(config: SurfsideConfig, requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', 'rtd-token', config)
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
        requests_mock.get(re.compile(r'.*/pulls\?.*'), json=[])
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
        projects = [p async for p in surfside.iter_projects()]
        assert len(projects) == 1
        assert projects[0].rtd is not None
        assert projects[0].rtd['last_build'] is None


class TestBuildProject:
    @staticmethod
    @pytest.mark.parametrize(('name', 'stubs_only'), [('demo', False), ('demo-stubs', True),
                                                      ('demo-types', True), ('stubs-demo', False)])
    async def test_stubs_only(
            config: SurfsideConfig, name: str,
            stubs_only: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]
        surfside = Surfside('', '', config, providers=[_FakeProvider()])
        project = await surfside.build_project(make_repo(name=name))
        assert project is not None
        assert project.stubs_only is stubs_only

    @staticmethod
    async def test_builds_project_with_matching_provider(config: SurfsideConfig) -> None:
        surfside = Surfside('', '', config, providers=[_FakeProvider()])
        project = await surfside.build_project(make_repo(name='demo'))
        assert project is not None
        assert project.name == 'demo'
        assert project.rtd is None

    @staticmethod
    async def test_returns_none_without_providers(config: SurfsideConfig) -> None:
        surfside = Surfside('', '', config, providers=[])
        assert await surfside.build_project(make_repo()) is None


class TestIterProjectsWithoutRTDToken:
    @staticmethod
    async def test_gathers_several_repositories(config: SurfsideConfig,
                                                requests_mock: NiquestsMocker) -> None:
        surfside = Surfside('gh-token', '', config)
        alpha, beta = make_repo(name='alpha'), make_repo(name='beta-stubs')
        requests_mock.get(_GH_REPOS_URL.format(page=1), json=[alpha, beta])
        requests_mock.get(alpha['tags_url'], json=[])
        requests_mock.get(beta['tags_url'], json=[])
        requests_mock.get(re.compile(r'.*/contents/.*'), status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'https://coveralls\.io/.*'), status_code=HTTPStatus.NOT_FOUND)
        requests_mock.get(re.compile(r'.*/alpha/pulls\?.*'), json=[{}])
        requests_mock.get(re.compile(r'.*/beta-stubs/pulls\?.*'), json=[])
        projects = {p.name: p async for p in surfside.iter_projects()}
        assert sorted(projects) == ['alpha', 'beta-stubs']
        assert projects['alpha'].open_pull_requests_count == 1
        assert projects['alpha'].stubs_only is False
        assert projects['beta-stubs'].open_pull_requests_count == 0
        assert projects['beta-stubs'].stubs_only is True

    @staticmethod
    async def test_yields_projects_in_completion_order(config: SurfsideConfig) -> None:
        release = asyncio.Event()
        surfside = Surfside('', '', config, providers=[_ListingProvider(release)])
        projects = surfside.iter_projects()
        async with asyncio.timeout(1):
            assert (await anext(projects)).name == 'fast'
            release.set()
            assert (await anext(projects)).name == 'slow'

    @staticmethod
    async def test_skips_readthedocs(config: SurfsideConfig, mocker: MockerFixture) -> None:
        surfside = Surfside('', '', config, providers=[_FakeProvider()])
        get = mocker.patch.object(surfside.rtd_session, 'get')
        assert [p async for p in surfside.iter_projects()] == []
        get.assert_not_called()
