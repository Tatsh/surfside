"""Configuration for Pytest."""
from __future__ import annotations

from typing import TYPE_CHECKING, NoReturn
import os

from click.testing import CliRunner
from ultra_todo.dataclasses import Project, UltraTodoConfig
import pytest

if TYPE_CHECKING:
    from ultra_todo.typing import Repo

if os.getenv('_PYTEST_RAISE', '0') != '0':  # pragma no cover

    @pytest.hookimpl(tryfirst=True)
    def pytest_exception_interact(call: pytest.CallInfo[None]) -> NoReturn:
        assert call.excinfo is not None
        raise call.excinfo.value

    @pytest.hookimpl(tryfirst=True)
    def pytest_internalerror(excinfo: pytest.ExceptionInfo[BaseException]) -> NoReturn:
        raise excinfo.value


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def config() -> UltraTodoConfig:
    return UltraTodoConfig(
        github_username='Tatsh',
        coverage_exceptions=set(),
        docs_exceptions=set(),
        exclusions=set(),
        fork_exceptions=set(),
        man_exceptions=set(),
        npm_publish_exceptions=set(),
        python_exceptions=set(),
        rtd_mapping={},
        tags_exceptions=set(),
        tests_exceptions=set(),
    )


def make_repo(**overrides: object) -> Repo:
    """Create a Repo dict with sensible defaults, overridden by keyword arguments."""
    name = str(overrides.get('name', 'test-repo'))
    defaults: dict[str, object] = {
        'archived': False,
        'contents_url': f'https://api.github.com/repos/Tatsh/{name}/contents/{{+path}}',
        'default_branch': 'master',
        'fork': False,
        'forks_count': 2,
        'has_issues': True,
        'has_pages': False,
        'html_url': f'https://github.com/Tatsh/{name}',
        'license': {
            'spdx_id': 'MIT'
        },
        'name': name,
        'open_issues_count': 3,
        'owner': {
            'login': 'Tatsh'
        },
        'project_id': f'Tatsh/{name}',
        'project_type': 'python',
        'provider_type': 'github',
        'pushed_at': '2025-01-01T00:00:00Z',
        'size': 1024,
        'stargazers_count': 10,
        'tags_url': f'https://api.github.com/repos/Tatsh/{name}/tags',
        'watchers_count': 10,
    }
    defaults.update(overrides)
    return defaults  # type: ignore[return-value]


@pytest.fixture
def repo() -> Repo:
    return make_repo()


@pytest.fixture
def project(repo: Repo, config: UltraTodoConfig) -> Project:
    return Project(config=config, name='test-repo', repo=repo)
