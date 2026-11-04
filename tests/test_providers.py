"""Tests for ultra_todo.providers."""
from __future__ import annotations

from base64 import b64encode
from http import HTTPStatus
from typing import TYPE_CHECKING
import asyncio
import re

from conftest import make_repo
from ultra_todo.providers import GitHubProvider, GitLabProvider, ProviderConfig
from ultra_todo.typing import FailingWorkflow

if TYPE_CHECKING:
    from conftest import NiquestsMocker
    from ultra_todo.typing import Repo


class TestGitHubProviderProperties:
    @staticmethod
    def test_public_github() -> None:
        cfg = ProviderConfig(type='github', username='user', token='tok')
        p = GitHubProvider(cfg)
        assert p.provider_type == 'github'
        assert p.web_base_url == 'https://github.com'
        assert p.api_base_url == 'https://api.github.com'
        assert p.username == 'user'

    @staticmethod
    def test_enterprise_github() -> None:
        cfg = ProviderConfig(type='github-enterprise',
                             username='user',
                             token='tok',
                             base_url='https://github.example.com/api/v3')
        p = GitHubProvider(cfg)
        assert p.provider_type == 'github-enterprise'
        assert p.web_base_url == 'https://github.example.com'
        assert p.api_base_url == 'https://github.example.com/api/v3'

    @staticmethod
    def test_enterprise_github_without_api_suffix() -> None:
        cfg = ProviderConfig(type='github-enterprise',
                             username='user',
                             token='tok',
                             base_url='https://github.example.com')
        p = GitHubProvider(cfg)
        assert p.api_base_url == 'https://github.example.com/api/v3'

    @staticmethod
    def test_session_headers() -> None:
        cfg = ProviderConfig(type='github', username='user', token='my-token')
        p = GitHubProvider(cfg)
        assert p.session.headers['Authorization'] == 'token my-token'
        assert 'X-GitHub-Api-Version' in p.session.headers

    @staticmethod
    def test_semaphore_property() -> None:
        cfg = ProviderConfig(type='github', username='user', token='tok')
        sem = asyncio.Semaphore(3)
        p = GitHubProvider(cfg, semaphore=sem)
        assert p.semaphore is sem


class TestGitHubProviderFileOps:
    @staticmethod
    def _make_provider() -> GitHubProvider:
        cfg = ProviderConfig(type='github', username='Tatsh', token='tok')
        return GitHubProvider(cfg)

    @staticmethod
    def _make_repo() -> Repo:
        return {
            'archived': False,
            'contents_url': 'https://api.github.com/repos/Tatsh/test/contents/{+path}',
            'default_branch': 'master',
            'fork': False,
            'forks_count': 0,
            'has_issues': True,
            'has_pages': False,
            'html_url': 'https://github.com/Tatsh/test',
            'license': None,
            'name': 'test',
            'open_issues_count': 0,
            'owner': {
                'login': 'Tatsh'
            },
            'project_id': 'Tatsh/test',
            'project_type': 'python',
            'provider_type': 'github',
            'pushed_at': '2025-01-01T00:00:00Z',
            'size': 100,
            'stargazers_count': 0,
            'tags_url': 'https://api.github.com/repos/Tatsh/test/tags',
            'watchers_count': 0
        }

    @staticmethod
    async def test_file_exists_true(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/pyproject.toml',
                          status_code=HTTPStatus.OK)
        assert await p.file_exists(repo, 'pyproject.toml') is True

    @staticmethod
    async def test_file_exists_false(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/pyproject.toml',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.file_exists(repo, 'pyproject.toml') is False

    @staticmethod
    async def test_get_file_content_base64(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        content = b64encode(b'hello world').decode()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/README.md',
                          json={
                              'encoding': 'base64',
                              'content': content
                          })
        assert await p.get_file_content(repo, 'README.md') == b'hello world'

    @staticmethod
    async def test_get_file_content_not_found(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/missing',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_file_content(repo, 'missing') is None

    @staticmethod
    async def test_get_coveralls_data_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://coveralls.io/github/Tatsh/test.json',
                          json={'covered_percent': 90})
        result = await p.get_coveralls_data(repo)
        assert result is not None
        assert result['covered_percent'] == 90

    @staticmethod
    async def test_get_coveralls_data_not_found(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://coveralls.io/github/Tatsh/test.json',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_coveralls_data(repo) is None

    @staticmethod
    async def test_get_pages_info_no_pages() -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        assert await p.get_pages_info(repo) is None

    @staticmethod
    async def test_get_pages_info_with_pages(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        repo['has_pages'] = True
        requests_mock.get('https://api.github.com/repos/Tatsh/test/pages',
                          json={'build_type': 'legacy'})
        result = await p.get_pages_info(repo)
        assert result is not None
        assert result['build_type'] == 'legacy'

    @staticmethod
    async def test_detect_project_type_wiswa(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        content = b64encode(b"project_type: 'typescript',").decode()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/.wiswa.jsonnet',
                          json={
                              'encoding': 'base64',
                              'content': content
                          })
        assert await p.detect_project_type(repo) == 'typescript'

    @staticmethod
    async def test_detect_project_type_no_wiswa(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/.wiswa.jsonnet',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.detect_project_type(repo) == 'other'

    @staticmethod
    async def test_ci_workflow_exists(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/contents/.github/workflows/qa.yml',
            status_code=HTTPStatus.OK)
        assert await p.ci_workflow_exists(repo, 'qa') is True

    @staticmethod
    async def test_all_workflows_successful_all_success(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
                          json={
                              'workflows': [{
                                  'id': 1,
                                  'name': 'QA',
                                  'path': '.github/workflows/qa.yml'
                              }, {
                                  'id': 2,
                                  'name': 'Tests',
                                  'path': '.github/workflows/tests.yml'
                              }, {
                                  'id': 3,
                                  'name': 'Ignored',
                                  'path': '.github/workflows/ignored.yaml'
                              }]
                          })
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={'workflow_runs': [{
                'conclusion': 'success'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/2/runs?per_page=1&status=completed',
            json={'workflow_runs': [{
                'conclusion': 'success'
            }]})
        assert await p.all_workflows_successful(repo) == ()

    @staticmethod
    async def test_all_workflows_successful_no_runs_is_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
            json={'workflows': [{
                'id': 1,
                'name': 'QA',
                'path': '.github/workflows/qa.yml'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={'workflow_runs': []})
        assert await p.all_workflows_successful(repo) == ()

    @staticmethod
    async def test_all_workflows_successful_non_failing_conclusions(
            requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
                          json={
                              'workflows': [{
                                  'id': 1,
                                  'name': 'A',
                                  'path': '.github/workflows/a.yml'
                              }, {
                                  'id': 2,
                                  'name': 'B',
                                  'path': '.github/workflows/b.yml'
                              }, {
                                  'id': 3,
                                  'name': 'C',
                                  'path': '.github/workflows/c.yml'
                              }]
                          })
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={'workflow_runs': [{
                'conclusion': 'cancelled'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/2/runs?per_page=1&status=completed',
            json={'workflow_runs': [{
                'conclusion': 'skipped'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/3/runs?per_page=1&status=completed',
            json={'workflow_runs': [{
                'conclusion': 'neutral'
            }]})
        assert await p.all_workflows_successful(repo) == ()

    @staticmethod
    async def test_all_workflows_successful_timed_out_is_failure(
            requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
            json={'workflows': [{
                'id': 1,
                'name': 'QA',
                'path': '.github/workflows/qa.yml'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={
                'workflow_runs': [{
                    'conclusion': 'timed_out',
                    'html_url': 'https://github.com/Tatsh/test/actions/runs/100'
                }]
            })
        assert await p.all_workflows_successful(repo) == (FailingWorkflow(
            name='QA', url='https://github.com/Tatsh/test/actions/runs/100'),)

    @staticmethod
    async def test_all_workflows_successful_running_runs_ignored(
            requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
            json={'workflows': [{
                'id': 1,
                'name': 'QA',
                'path': '.github/workflows/qa.yml'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={
                'workflow_runs': [{
                    'conclusion': 'success',
                    'html_url': 'https://github.com/Tatsh/test/actions/runs/200'
                }]
            })
        assert await p.all_workflows_successful(repo) == ()

    @staticmethod
    async def test_all_workflows_successful_one_failure(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
            json={'workflows': [{
                'id': 1,
                'name': 'QA',
                'path': '.github/workflows/qa.yml'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            json={
                'workflow_runs': [{
                    'conclusion': 'failure',
                    'html_url': 'https://github.com/Tatsh/test/actions/runs/300'
                }]
            })
        assert await p.all_workflows_successful(repo) == (FailingWorkflow(
            name='QA', url='https://github.com/Tatsh/test/actions/runs/300'),)

    @staticmethod
    async def test_all_workflows_successful_list_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.all_workflows_successful(repo) == (FailingWorkflow(
            name='test', url='https://github.com/Tatsh/test/actions'),)

    @staticmethod
    async def test_all_workflows_successful_runs_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderFileOps._make_provider()
        repo = TestGitHubProviderFileOps._make_repo()
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows?per_page=100',
            json={'workflows': [{
                'id': 1,
                'name': 'QA',
                'path': '.github/workflows/qa.yml'
            }]})
        requests_mock.get(
            'https://api.github.com/repos/Tatsh/test/actions/workflows/1/runs?per_page=1&status=completed',
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR)
        assert await p.all_workflows_successful(repo) == (FailingWorkflow(
            name='QA', url='https://github.com/Tatsh/test/actions/workflows/qa.yml'),)


class TestGitHubProviderGetRepo:
    @staticmethod
    async def test_returns_normalised_repo(requests_mock: NiquestsMocker) -> None:
        p = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
        data = make_repo(name='demo', extra='ignored')
        requests_mock.get('https://api.github.com/repos/Tatsh/demo', json=data)
        requests_mock.get('https://api.github.com/repos/Tatsh/demo/contents/.wiswa.jsonnet',
                          json={
                              'content': b64encode(b"project_type: 'lua',").decode(),
                              'encoding': 'base64'
                          })
        repo = await p.get_repo('demo')
        assert repo is not None
        assert repo['project_id'] == 'Tatsh/demo'
        assert repo['project_type'] == 'lua'
        assert repo['provider_type'] == 'github'
        assert 'extra' not in repo

    @staticmethod
    async def test_returns_none_on_failure(requests_mock: NiquestsMocker) -> None:
        p = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
        requests_mock.get('https://api.github.com/repos/Tatsh/gone',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_repo('gone') is None


class TestGitLabProviderProperties:
    @staticmethod
    def test_public_gitlab() -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        assert p.provider_type == 'gitlab'
        assert p.web_base_url == 'https://gitlab.com'
        assert p.api_base_url == 'https://gitlab.com/api/v4'

    @staticmethod
    def test_self_hosted_gitlab() -> None:
        cfg = ProviderConfig(type='gitlab',
                             username='user',
                             token='tok',
                             base_url='https://gitlab.example.com')
        p = GitLabProvider(cfg)
        assert p.web_base_url == 'https://gitlab.example.com'
        assert p.api_base_url == 'https://gitlab.example.com/api/v4'

    @staticmethod
    def test_session_headers() -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='my-token')
        p = GitLabProvider(cfg)
        assert p.session.headers['Private-Token'] == 'my-token'


class TestGitLabProviderIterRepos:
    @staticmethod
    async def test_yields_normalised_repo(requests_mock: NiquestsMocker) -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        gitlab_projects_page1 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=1')
        gitlab_projects_page2 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=2')
        requests_mock.get(gitlab_projects_page1,
                          json=[{
                              'id': 42,
                              'path': 'my-proj',
                              'web_url': 'https://gitlab.com/user/my-proj',
                              'archived': False,
                              'default_branch': 'main',
                              'namespace': {
                                  'path': 'user'
                              },
                              'forks_count': 1,
                              'star_count': 5,
                              'open_issues_count': 2,
                              'last_activity_at': '2025-06-01T00:00:00Z'
                          }])
        requests_mock.get(gitlab_projects_page2, json=[])
        wiswa_url = ('https://gitlab.com/api/v4/projects/42/repository/files/'
                     '.wiswa.jsonnet?ref=main')
        requests_mock.get(wiswa_url, status_code=HTTPStatus.NOT_FOUND)
        repos = [r async for r in p.iter_repos()]
        assert len(repos) == 1
        repo = repos[0]
        assert repo['name'] == 'my-proj'
        assert repo['provider_type'] == 'gitlab'
        assert repo['html_url'] == 'https://gitlab.com/user/my-proj'
        assert repo['project_id'] == '42'
        assert repo['stargazers_count'] == 5
        assert repo['fork'] is False

    @staticmethod
    async def test_empty_page_stops(requests_mock: NiquestsMocker) -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        requests_mock.get(
            'https://gitlab.com/api/v4/projects'
            '?owned=true&visibility=public&order_by=updated_at'
            '&sort=desc&per_page=100&page=1',
            json=[])
        repos = [r async for r in p.iter_repos()]
        assert len(repos) == 0


class TestGitLabProviderFileOps:
    @staticmethod
    def _make_provider() -> GitLabProvider:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        return GitLabProvider(cfg)

    @staticmethod
    def _make_repo() -> Repo:
        return {
            'archived': False,
            'contents_url': 'https://gitlab.com/api/v4/projects/42/repository/files/{+path}',
            'default_branch': 'main',
            'fork': False,
            'forks_count': 0,
            'has_issues': True,
            'has_pages': False,
            'html_url': 'https://gitlab.com/user/test',
            'license': None,
            'name': 'test',
            'open_issues_count': 0,
            'owner': {
                'login': 'user'
            },
            'project_id': '42',
            'project_type': 'other',
            'provider_type': 'gitlab',
            'pushed_at': '2025-01-01T00:00:00Z',
            'size': 0,
            'stargazers_count': 0,
            'tags_url': 'https://gitlab.com/api/v4/projects/42/repository/tags',
            'watchers_count': 0
        }

    @staticmethod
    async def test_file_exists(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.head(
            'https://gitlab.com/api/v4/projects/42/repository/files/pyproject.toml?ref=main',
            status_code=HTTPStatus.OK)
        assert await p.file_exists(repo, 'pyproject.toml') is True

    @staticmethod
    async def test_get_file_content(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        content = b64encode(b'hello').decode()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/repository/files/README.md?ref=main',
            json={
                'encoding': 'base64',
                'content': content
            })
        assert await p.get_file_content(repo, 'README.md') == b'hello'

    @staticmethod
    async def test_ci_workflow_exists_checks_gitlab_ci(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.head(
            'https://gitlab.com/api/v4/projects/42/repository/files/.gitlab-ci.yml?ref=main',
            status_code=HTTPStatus.OK)
        assert await p.ci_workflow_exists(repo, 'qa') is True
        assert await p.ci_workflow_exists(repo, 'tests') is True

    @staticmethod
    async def test_get_coveralls_data_returns_none() -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        assert await p.get_coveralls_data(repo) is None

    @staticmethod
    async def test_get_tags(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/repository/tags',
                          json=[{
                              'name': 'v1.0.0'
                          }])
        tags = await p.get_tags(repo)
        assert len(tags) == 1
        assert tags[0]['name'] == 'v1.0.0'

    @staticmethod
    async def test_commits_since_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/repository/compare?from=v1.0.0&to=main',
            json={'commits': [{
                'id': 'a'
            }, {
                'id': 'b'
            }, {
                'id': 'c'
            }]})
        assert await p.commits_since(repo, 'v1.0.0') == 3

    @staticmethod
    async def test_commits_since_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/repository/compare?from=v1.0.0&to=main',
            status_code=HTTPStatus.NOT_FOUND)
        assert await p.commits_since(repo, 'v1.0.0') is None

    @staticmethod
    async def test_release_exists_true(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/releases/v1.0.0',
                          json={'tag_name': 'v1.0.0'})
        assert await p.release_exists(repo, 'v1.0.0') is True

    @staticmethod
    async def test_release_exists_false(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/releases/v1.0.0',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.release_exists(repo, 'v1.0.0') is False

    @staticmethod
    async def test_open_pull_requests_count_from_header(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/merge_requests?state=opened&per_page=1',
            json=[{
                'iid': 1
            }],
            headers={'X-Total': '4'})
        assert await p.open_pull_requests_count(repo) == 4

    @staticmethod
    async def test_open_pull_requests_count_fallback_to_len(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/merge_requests?state=opened&per_page=1',
            json=[{
                'iid': 1
            }])
        assert await p.open_pull_requests_count(repo) == 1

    @staticmethod
    async def test_open_pull_requests_count_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderFileOps._make_provider()
        repo = TestGitLabProviderFileOps._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/merge_requests?state=opened&per_page=1',
            status_code=HTTPStatus.NOT_FOUND)
        assert await p.open_pull_requests_count(repo) == 0


class TestGitHubProviderGetTags:
    @staticmethod
    def _make_provider() -> GitHubProvider:
        cfg = ProviderConfig(type='github', username='Tatsh', token='tok')
        return GitHubProvider(cfg)

    @staticmethod
    def _make_repo() -> Repo:
        return {
            'archived': False,
            'contents_url': 'https://api.github.com/repos/Tatsh/test/contents/{+path}',
            'default_branch': 'master',
            'fork': False,
            'forks_count': 0,
            'has_issues': True,
            'has_pages': False,
            'html_url': 'https://github.com/Tatsh/test',
            'license': None,
            'name': 'test',
            'open_issues_count': 0,
            'owner': {
                'login': 'Tatsh'
            },
            'project_id': 'Tatsh/test',
            'project_type': 'python',
            'provider_type': 'github',
            'pushed_at': '2025-01-01T00:00:00Z',
            'size': 100,
            'stargazers_count': 0,
            'tags_url': 'https://api.github.com/repos/Tatsh/test/tags',
            'watchers_count': 0
        }

    @staticmethod
    async def test_get_tags_returns_list(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/tags',
                          json=[{
                              'name': 'v1.0.0'
                          }, {
                              'name': 'v0.1.0'
                          }])
        tags = await p.get_tags(repo)
        assert len(tags) == 2
        assert tags[0]['name'] == 'v1.0.0'

    @staticmethod
    async def test_can_get_tags_true(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/tags', status_code=HTTPStatus.OK)
        assert await p.can_get_tags(repo) is True

    @staticmethod
    async def test_can_get_tags_false_on_451(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/tags',
                          status_code=HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS)
        assert await p.can_get_tags(repo) is False

    @staticmethod
    async def test_commits_since_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/compare/v1.0.0...master',
                          json={'ahead_by': 12})
        assert await p.commits_since(repo, 'v1.0.0') == 12

    @staticmethod
    async def test_commits_since_missing_field(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/compare/v1.0.0...master',
                          json={})
        assert await p.commits_since(repo, 'v1.0.0') is None

    @staticmethod
    async def test_commits_since_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/compare/v1.0.0...master',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.commits_since(repo, 'v1.0.0') is None

    @staticmethod
    async def test_release_exists_true(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/releases/tags/v1.0.0',
                          json={'tag_name': 'v1.0.0'})
        assert await p.release_exists(repo, 'v1.0.0') is True

    @staticmethod
    async def test_release_exists_false(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/releases/tags/v1.0.0',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.release_exists(repo, 'v1.0.0') is False

    @staticmethod
    async def test_get_file_content_non_base64(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get('https://api.github.com/repos/Tatsh/test/contents/file.txt',
                          json={
                              'encoding': 'utf-8',
                              'content': 'plain text'
                          })
        assert await p.get_file_content(repo, 'file.txt') == b'plain text'

    @staticmethod
    async def test_open_pull_requests_count_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get(re.compile(r'https://api\.github\.com/search/issues.*'),
                          json={'total_count': 7})
        assert await p.open_pull_requests_count(repo) == 7

    @staticmethod
    async def test_open_pull_requests_count_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        requests_mock.get(re.compile(r'https://api\.github\.com/search/issues.*'),
                          status_code=HTTPStatus.UNPROCESSABLE_ENTITY)
        assert await p.open_pull_requests_count(repo) == 0

    @staticmethod
    async def test_get_pages_info_api_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitHubProviderGetTags._make_provider()
        repo = TestGitHubProviderGetTags._make_repo()
        repo['has_pages'] = True
        requests_mock.get('https://api.github.com/repos/Tatsh/test/pages',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_pages_info(repo) is None


class TestGitLabProviderAllWorkflowsSuccessful:
    @staticmethod
    async def test_returns_true() -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        repo: Repo = {
            'archived': False,
            'contents_url': 'https://gitlab.com/api/v4/projects/42/repository/files/{+path}',
            'default_branch': 'main',
            'fork': False,
            'forks_count': 0,
            'has_issues': True,
            'has_pages': False,
            'html_url': 'https://gitlab.com/user/test',
            'license': None,
            'name': 'test',
            'open_issues_count': 0,
            'owner': {
                'login': 'user'
            },
            'project_id': '42',
            'project_type': 'other',
            'provider_type': 'gitlab',
            'pushed_at': '2025-01-01T00:00:00Z',
            'size': 0,
            'stargazers_count': 0,
            'tags_url': 'https://gitlab.com/api/v4/projects/42/repository/tags',
            'watchers_count': 0
        }
        assert await p.all_workflows_successful(repo) == ()


class TestGitLabProviderCanGetTags:
    @staticmethod
    def _make_provider() -> GitLabProvider:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        return GitLabProvider(cfg)

    @staticmethod
    def _make_repo() -> Repo:
        return {
            'archived': False,
            'contents_url': 'https://gitlab.com/api/v4/projects/42/repository/files/{+path}',
            'default_branch': 'main',
            'fork': False,
            'forks_count': 0,
            'has_issues': True,
            'has_pages': False,
            'html_url': 'https://gitlab.com/user/test',
            'license': None,
            'name': 'test',
            'open_issues_count': 0,
            'owner': {
                'login': 'user'
            },
            'project_id': '42',
            'project_type': 'other',
            'provider_type': 'gitlab',
            'pushed_at': '2025-01-01T00:00:00Z',
            'size': 0,
            'stargazers_count': 0,
            'tags_url': 'https://gitlab.com/api/v4/projects/42/repository/tags',
            'watchers_count': 0
        }

    @staticmethod
    async def test_can_get_tags_true(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/repository/tags',
                          status_code=HTTPStatus.OK)
        assert await p.can_get_tags(repo) is True

    @staticmethod
    async def test_can_get_tags_false_on_451(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/repository/tags',
                          status_code=HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS)
        assert await p.can_get_tags(repo) is False

    @staticmethod
    async def test_file_exists_false(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.head(
            'https://gitlab.com/api/v4/projects/42/repository/files/missing.txt?ref=main',
            status_code=HTTPStatus.NOT_FOUND)
        assert await p.file_exists(repo, 'missing.txt') is False

    @staticmethod
    async def test_get_file_content_not_found(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/repository/files/missing.txt?ref=main',
            status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_file_content(repo, 'missing.txt') is None

    @staticmethod
    async def test_get_file_content_non_base64(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get(
            'https://gitlab.com/api/v4/projects/42/repository/files/file.txt?ref=main',
            json={
                'encoding': 'utf-8',
                'content': 'plain text'
            })
        assert await p.get_file_content(repo, 'file.txt') == b'plain text'

    @staticmethod
    async def test_get_pages_info_ok(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/pages',
                          json={'url': 'https://user.gitlab.io/test'})
        result = await p.get_pages_info(repo)
        assert result is not None
        assert result['url'] == 'https://user.gitlab.io/test'

    @staticmethod
    async def test_get_pages_info_error(requests_mock: NiquestsMocker) -> None:
        p = TestGitLabProviderCanGetTags._make_provider()
        repo = TestGitLabProviderCanGetTags._make_repo()
        requests_mock.get('https://gitlab.com/api/v4/projects/42/pages',
                          status_code=HTTPStatus.NOT_FOUND)
        assert await p.get_pages_info(repo) is None


class TestGitLabProviderIterReposExtended:
    @staticmethod
    async def test_with_license(requests_mock: NiquestsMocker) -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        gitlab_projects_page1 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=1')
        gitlab_projects_page2 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=2')
        requests_mock.get(gitlab_projects_page1,
                          json=[{
                              'id': 42,
                              'path': 'my-proj',
                              'web_url': 'https://gitlab.com/user/my-proj',
                              'archived': False,
                              'default_branch': 'main',
                              'namespace': {
                                  'path': 'user'
                              },
                              'forks_count': 0,
                              'star_count': 0,
                              'open_issues_count': 0,
                              'last_activity_at': '2025-06-01T00:00:00Z',
                              'license': {
                                  'key': 'MIT'
                              }
                          }])
        requests_mock.get(gitlab_projects_page2, json=[])
        wiswa_url = ('https://gitlab.com/api/v4/projects/42/repository/files/'
                     '.wiswa.jsonnet?ref=main')
        requests_mock.get(wiswa_url, status_code=HTTPStatus.NOT_FOUND)
        repos = [r async for r in p.iter_repos()]
        assert len(repos) == 1
        assert repos[0]['license'] == {'spdx_id': 'MIT'}

    @staticmethod
    async def test_forked_project(requests_mock: NiquestsMocker) -> None:
        cfg = ProviderConfig(type='gitlab', username='user', token='tok')
        p = GitLabProvider(cfg)
        gitlab_projects_page1 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=1')
        gitlab_projects_page2 = ('https://gitlab.com/api/v4/projects'
                                 '?owned=true&visibility=public&order_by=updated_at'
                                 '&sort=desc&per_page=100&page=2')
        requests_mock.get(gitlab_projects_page1,
                          json=[{
                              'id': 42,
                              'path': 'forked-proj',
                              'web_url': 'https://gitlab.com/user/forked-proj',
                              'archived': False,
                              'default_branch': 'main',
                              'namespace': {
                                  'path': 'user'
                              },
                              'forks_count': 0,
                              'star_count': 0,
                              'open_issues_count': 0,
                              'last_activity_at': '2025-06-01T00:00:00Z',
                              'forked_from_project': {
                                  'id': 1
                              }
                          }])
        requests_mock.get(gitlab_projects_page2, json=[])
        wiswa_url = ('https://gitlab.com/api/v4/projects/42/repository/files/'
                     '.wiswa.jsonnet?ref=main')
        requests_mock.get(wiswa_url, status_code=HTTPStatus.NOT_FOUND)
        repos = [r async for r in p.iter_repos()]
        assert len(repos) == 1
        assert repos[0]['fork'] is True


class TestGitLabBadges:
    """Test that GitLab repos produce correct badge markdown."""
    @staticmethod
    def test_qa_badge_gitlab() -> None:
        from conftest import make_repo
        from ultra_todo.dataclasses import Project, UltraTodoConfig
        config = UltraTodoConfig(coverage_exceptions=set(),
                                 docs_exceptions=set(),
                                 exclusions=set(),
                                 fork_exceptions=set(),
                                 man_exceptions=set(),
                                 npm_publish_exceptions=set(),
                                 python_exceptions=set(),
                                 rtd_mapping={},
                                 tags_exceptions=set(),
                                 tests_exceptions=set())
        repo = make_repo(provider_type='gitlab',
                         html_url='https://gitlab.com/user/proj',
                         default_branch='main')
        project = Project(config=config, name='proj', repo=repo, has_qa_yml=True)
        assert 'pipeline.svg' in project.qa_badge_uri
        assert '/-/pipelines' in project.qa_badge_markdown

    @staticmethod
    def test_tests_badge_gitlab() -> None:
        from conftest import make_repo
        from ultra_todo.dataclasses import Project, UltraTodoConfig
        config = UltraTodoConfig(coverage_exceptions=set(),
                                 docs_exceptions=set(),
                                 exclusions=set(),
                                 fork_exceptions=set(),
                                 man_exceptions=set(),
                                 npm_publish_exceptions=set(),
                                 python_exceptions=set(),
                                 rtd_mapping={},
                                 tags_exceptions=set(),
                                 tests_exceptions=set())
        repo = make_repo(provider_type='gitlab',
                         html_url='https://gitlab.com/user/proj',
                         default_branch='main')
        project = Project(config=config, name='proj', repo=repo, tests_in_ci=True)
        assert 'pipeline.svg' in project.tests_badge_uri
        assert '/-/pipelines' in project.tests_badge_markdown

    @staticmethod
    def test_coverage_badge_gitlab() -> None:
        from conftest import make_repo
        from ultra_todo.dataclasses import Project, UltraTodoConfig
        config = UltraTodoConfig(coverage_exceptions=set(),
                                 docs_exceptions=set(),
                                 exclusions=set(),
                                 fork_exceptions=set(),
                                 man_exceptions=set(),
                                 npm_publish_exceptions=set(),
                                 python_exceptions=set(),
                                 rtd_mapping={},
                                 tags_exceptions=set(),
                                 tests_exceptions=set())
        repo = make_repo(provider_type='gitlab',
                         html_url='https://gitlab.com/user/proj',
                         default_branch='main')
        project = Project(config=config, name='proj', repo=repo, coveralls={'covered_percent': 80})
        assert 'coverage.svg' in project.coverage_badge_markdown
        assert '/-/pipelines' in project.coverage_badge_markdown
