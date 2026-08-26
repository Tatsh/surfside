"""Configuration for Pytest."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, NoReturn, cast
import os
import re

from click.testing import CliRunner
from niquests_cache import AsyncCachedSession
from niquests_mock import MockRouter
from niquests_mock.router import build_response
import pytest

from ultra_todo.dataclasses import Project, UltraTodoConfig

if TYPE_CHECKING:
    from collections.abc import Iterator

    from niquests import Response
    from niquests.models import PreparedRequest

    from ultra_todo.typing import Repo

if os.getenv('_PYTEST_RAISE', '0') != '0':  # pragma no cover

    @pytest.hookimpl(tryfirst=True)
    def pytest_exception_interact(call: pytest.CallInfo[None]) -> NoReturn:
        assert call.excinfo is not None
        raise call.excinfo.value

    @pytest.hookimpl(tryfirst=True)
    def pytest_internalerror(excinfo: pytest.ExceptionInfo[BaseException]) -> NoReturn:
        raise excinfo.value


class NiquestsMocker:
    """Thin ``requests_mock``-style shim backed by :py:class:`~niquests_mock.MockRouter`."""
    def __init__(self, router: MockRouter) -> None:
        """
        Initialise the mocker.

        Parameters
        ----------
        router : MockRouter
            The underlying niquests-mock router.
        """
        self._router = router

    def _register(self, method: str, url: Any, args: tuple[Any, ...], kwargs: dict[str,
                                                                                   Any]) -> None:
        if args and isinstance(args[0], list):
            specs = args[0]
            route = self._router.request(method, url=url)
            idx = 0

            def side_effect(request: PreparedRequest) -> Response:
                nonlocal idx
                spec = specs[min(idx, len(specs) - 1)]
                idx += 1
                return build_response(request, **spec)

            route.mock(side_effect=side_effect)
            return
        route = self._router.request(method, url=url)
        route.respond(**kwargs)

    def get(self, url: Any, *args: Any, **kwargs: Any) -> None:
        """Register a ``GET`` mock response."""
        self._register('GET', url, args, kwargs)

    def head(self, url: Any, *args: Any, **kwargs: Any) -> None:
        """Register a ``HEAD`` mock response."""
        self._register('HEAD', url, args, kwargs)

    def post(self, url: Any, *args: Any, **kwargs: Any) -> None:
        """Register a ``POST`` mock response."""
        self._register('POST', url, args, kwargs)


@pytest.fixture
def requests_mock(monkeypatch: pytest.MonkeyPatch) -> Iterator[NiquestsMocker]:
    """
    Install a niquests-mock router and expose a requests_mock-style API.

    Caching is disabled so mock responses are never stored or replayed by
    :py:class:`~niquests_cache.AsyncCachedSession`.

    Yields
    ------
    NiquestsMocker
        A mock adapter wrapping the router.
    """
    orig_init = AsyncCachedSession.__init__

    def _patched_init(self: Any, *args: Any, **kwargs: Any) -> None:
        orig_init(self, *args, **kwargs)
        self.settings.disabled = True

    monkeypatch.setattr(AsyncCachedSession, '__init__', _patched_init)
    with MockRouter(assert_all_mocked=False, assert_all_called=False) as router:
        yield NiquestsMocker(router)


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def config() -> UltraTodoConfig:
    return UltraTodoConfig(github_username='Tatsh',
                           coverage_exceptions=set(),
                           docs_exceptions=set(),
                           exclusions=set(),
                           fork_exceptions=set(),
                           man_exceptions=set(),
                           npm_publish_exceptions=set(),
                           python_exceptions=set(),
                           rtd_mapping={},
                           tags_exceptions=set(),
                           tests_exceptions=set())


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
        'watchers_count': 10
    }
    defaults.update(overrides)
    return cast('Repo', defaults)


@pytest.fixture
def repo() -> Repo:
    return make_repo()


@pytest.fixture
def project(repo: Repo, config: UltraTodoConfig) -> Project:
    return Project(config=config, name='test-repo', repo=repo)


_ = re  # re is re-exported implicitly via test usage — keep for convenience.
