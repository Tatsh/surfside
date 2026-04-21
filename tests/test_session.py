"""Tests for ultra_todo.utils.session via public APIs."""
from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock
import asyncio

from ultra_todo.utils.session import (
    build_github_session,
    build_readthedocs_session,
    build_retry,
    build_session,
)

if TYPE_CHECKING:
    from conftest import NiquestsMocker
    from pytest_mock import MockerFixture


def _sleep_durations(mock: AsyncMock) -> list[float]:
    return [call.args[0] for call in mock.call_args_list]


def test_build_retry_includes_rate_limit_statuses() -> None:
    retry = build_retry()
    assert HTTPStatus.TOO_MANY_REQUESTS in retry.status_forcelist
    assert HTTPStatus.FORBIDDEN in retry.status_forcelist


async def test_build_session_request(requests_mock: NiquestsMocker) -> None:
    sem = asyncio.Semaphore(1)
    session = build_session(sem)
    requests_mock.get('https://example.com/data', status_code=HTTPStatus.OK, text='ok')
    response = await session.get('https://example.com/data')
    assert response.status_code == HTTPStatus.OK


async def test_github_session_succeeds_without_rate_limit(requests_mock: NiquestsMocker) -> None:
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/repos/Tatsh/x', status_code=HTTPStatus.OK)
    response = await session.get('https://api.github.com/repos/Tatsh/x')
    assert response.status_code == HTTPStatus.OK


async def test_github_session_429_with_retry_after(mocker: MockerFixture,
                                                   requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.TOO_MANY_REQUESTS,
            'headers': {
                'retry-after': '2'
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [2.0]


async def test_github_session_429_uses_ratelimit_reset(mocker: MockerFixture,
                                                       requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    mocker.patch('ultra_todo.utils.session.time', return_value=1000.0)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.TOO_MANY_REQUESTS,
            'headers': {
                'x-ratelimit-remaining': '0',
                'x-ratelimit-reset': '1010',
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [10.0]


async def test_github_session_429_invalid_reset_falls_back_to_secondary(
        mocker: MockerFixture, requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.TOO_MANY_REQUESTS,
            'headers': {
                'x-ratelimit-remaining': '0',
                'x-ratelimit-reset': 'not-a-number',
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [60.0]


async def test_github_session_429_invalid_retry_after_uses_secondary(
        mocker: MockerFixture, requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.TOO_MANY_REQUESTS,
            'headers': {
                'retry-after': 'soon'
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [60.0]


async def test_github_session_403_rate_limit_remaining_zero(mocker: MockerFixture,
                                                            requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    mocker.patch('ultra_todo.utils.session.time', return_value=500.0)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.FORBIDDEN,
            'headers': {
                'x-ratelimit-remaining': '0',
                'x-ratelimit-reset': '505',
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [5.0]


async def test_github_session_403_body_hint(mocker: MockerFixture,
                                            requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.FORBIDDEN,
            'text': 'You have exceeded a secondary rate limit.'
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [60.0]


async def test_github_session_403_not_rate_limit(requests_mock: NiquestsMocker) -> None:
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.FORBIDDEN,
                      text='just forbidden')
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.FORBIDDEN


async def test_github_session_gives_up_after_max_retries(mocker: MockerFixture,
                                                         requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.TOO_MANY_REQUESTS,
                      headers={'retry-after': '1'})
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert len(_sleep_durations(sleep_mock)) == 5


async def test_github_session_parks_when_depleted(mocker: MockerFixture,
                                                  requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    mocker.patch('ultra_todo.utils.session.time', return_value=100.0)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.OK,
                      headers={
                          'x-ratelimit-remaining': '0',
                          'x-ratelimit-reset': '105',
                      })
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [5.0]


async def test_github_session_park_invalid_reset(requests_mock: NiquestsMocker) -> None:
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.OK,
                      headers={
                          'x-ratelimit-remaining': '0',
                          'x-ratelimit-reset': 'bad',
                      })
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK


async def test_github_session_park_no_reset_header(requests_mock: NiquestsMocker) -> None:
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.OK,
                      headers={'x-ratelimit-remaining': '0'})
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK


async def test_github_session_403_with_retry_after(mocker: MockerFixture,
                                                   requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.FORBIDDEN,
            'headers': {
                'retry-after': '3'
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [3.0]


async def test_github_session_429_remaining_zero_no_reset(mocker: MockerFixture,
                                                          requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x', [
        {
            'status_code': HTTPStatus.TOO_MANY_REQUESTS,
            'headers': {
                'x-ratelimit-remaining': '0'
            }
        },
        {
            'status_code': HTTPStatus.OK
        },
    ])
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock) == [60.0]


async def test_github_session_park_reset_in_past(mocker: MockerFixture,
                                                 requests_mock: NiquestsMocker) -> None:
    mocker.patch('ultra_todo.utils.session.time', return_value=200.0)
    session = build_github_session(asyncio.Semaphore(1))
    requests_mock.get('https://api.github.com/x',
                      status_code=HTTPStatus.OK,
                      headers={
                          'x-ratelimit-remaining': '0',
                          'x-ratelimit-reset': '100',
                      })
    response = await session.get('https://api.github.com/x')
    assert response.status_code == HTTPStatus.OK


async def test_readthedocs_session_request(requests_mock: NiquestsMocker) -> None:
    session = build_readthedocs_session(asyncio.Semaphore(1))
    requests_mock.get('https://readthedocs.org/api/v3/projects/x',
                      status_code=HTTPStatus.OK,
                      json={'ok': True})
    response = await session.get('https://readthedocs.org/api/v3/projects/x')
    assert response.status_code == HTTPStatus.OK


async def test_readthedocs_session_rate_limit_waits(mocker: MockerFixture,
                                                    requests_mock: NiquestsMocker) -> None:
    sleep_mock = AsyncMock()
    mocker.patch('ultra_todo.utils.session.asyncio.sleep', sleep_mock)
    mocker.patch('ultra_todo.utils.session.monotonic', side_effect=[0.0, 61.0])
    session = build_readthedocs_session(asyncio.Semaphore(1))
    session._timestamps.extend([0.0] * 60)  # noqa: SLF001
    requests_mock.get('https://readthedocs.org/api/v3/projects/x', status_code=HTTPStatus.OK)
    response = await session.get('https://readthedocs.org/api/v3/projects/x')
    assert response.status_code == HTTPStatus.OK
    assert _sleep_durations(sleep_mock)
    assert _sleep_durations(sleep_mock)[0] > 0
