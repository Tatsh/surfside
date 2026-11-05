from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlsplit
import json
import re

import pytest

from ultra_todo.providers import GitHubProvider, ProviderConfig
from ultra_todo.web.github import GitHubAPI, event_summary, event_url, parse_github_time

if TYPE_CHECKING:
    from niquests_mock.router import MockRoute
    from pytest_mock import MockerFixture

    from conftest import NiquestsMocker

HOOKS_URL = 'https://api.github.com/repos/Tatsh/demo/hooks'
PAYLOAD_URL = 'https://status.example.com/api/webhooks/github'


def with_query(url: str) -> re.Pattern[str]:
    return re.compile(re.escape(url) + r'(\?.*)?$')


OPEN_GRAPH_URL = 'https://opengraph.githubassets.com/1/Tatsh/demo'
RUNS_URL = with_query('https://api.github.com/repos/Tatsh/demo/actions/runs')


def make_api() -> GitHubAPI:
    return GitHubAPI(GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok')))


def sent_json(route: MockRoute) -> Any:
    body = route.calls[-1].request.body
    assert isinstance(body, bytes)
    return json.loads(body)


def sent_header(route: MockRoute, name: str) -> str | bytes:
    headers = route.calls[-1].request.headers
    assert headers is not None
    return headers[name]


@pytest.mark.parametrize(('type_', 'payload', 'expected'), [
    ('PullRequestEvent', {
        'action': 'opened',
        'pull_request': {
            'number': 2,
            'title': 'Fix'
        }
    }, 'Pull request #2 opened: Fix'),
    ('issue_comment', {
        'issue': {
            'number': 5
        }
    }, 'Comment on #5.'),
    ('IssueCommentEvent', {
        'issue': {
            'number': 5,
            'title': 'Crash'
        }
    }, 'Comment on #5: Crash'),
    ('PullRequestReviewEvent', {
        'pull_request': {
            'number': 6
        },
        'review': {
            'state': 'approved'
        }
    }, 'Review of #6: approved.'),
    ('PullRequestReviewCommentEvent', {
        'pull_request': {
            'number': 6
        }
    }, 'Review comment on #6.'),
    ('CommitCommentEvent', {}, 'Comment on a commit.'),
    ('ForkEvent', {}, 'Forked.'),
    ('release', {
        'action': 'published',
        'release': {
            'tag_name': 'v1.0.0'
        }
    }, 'Release v1.0.0 published.'),
    ('DeleteEvent', {
        'ref': 'old',
        'ref_type': 'branch'
    }, 'Deleted branch old.'),
    ('ping', {
        'action': 'x'
    }, 'ping x.'),
])
def test_event_summary_other_types(type_: str, payload: dict[str, object], expected: str) -> None:
    assert event_summary(type_, payload) == expected


def test_parse_github_time_empty() -> None:
    assert parse_github_time('') is None
    assert parse_github_time(None) is None


async def test_ensure_webhook_hooks_unavailable(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(with_query(HOOKS_URL),
                      status_code=403,
                      headers={'x-ratelimit-remaining': '41'})
    api = make_api()
    assert await api.ensure_webhook('Tatsh/demo', PAYLOAD_URL, 'secret', ('push',)) == 'failed'
    assert api.rate_limit_remaining == 41
    await api.aclose()


@pytest.mark.parametrize(('status_code', 'expected'), [(200, 'updated'), (422, 'failed')])
async def test_ensure_webhook_updates_existing_hook(requests_mock: NiquestsMocker, status_code: int,
                                                    expected: str) -> None:
    requests_mock.get(with_query(HOOKS_URL),
                      json=[{
                          'config': None,
                          'id': 1
                      }, {
                          'config': {
                              'url': PAYLOAD_URL
                          },
                          'id': 7
                      }])
    route = requests_mock.patch(f'{HOOKS_URL}/7', status_code=status_code, json={'id': 7})
    api = make_api()
    assert await api.ensure_webhook('Tatsh/demo', PAYLOAD_URL, 'secret',
                                    ('push', 'create')) == expected
    assert sent_json(route) == {
        'active': True,
        'config': {
            'content_type': 'json',
            'insecure_ssl': '0',
            'secret': 'secret',
            'url': PAYLOAD_URL
        },
        'events': ['create', 'push']
    }
    await api.aclose()


@pytest.mark.parametrize(('status_code', 'expected'), [(201, 'created'), (404, 'failed')])
async def test_ensure_webhook_creates_hook(requests_mock: NiquestsMocker, status_code: int,
                                           expected: str) -> None:
    requests_mock.get(with_query(HOOKS_URL),
                      json=[{
                          'config': {
                              'url': 'https://other.example.com/'
                          },
                          'id': 1
                      }])
    route = requests_mock.post(HOOKS_URL, status_code=status_code, json={'id': 2})
    api = make_api()
    assert await api.ensure_webhook('Tatsh/demo', PAYLOAD_URL, 'secret', ('push',)) == expected
    assert sent_json(route)['name'] == 'web'
    assert sent_json(route)['events'] == ['push']
    await api.aclose()


async def test_repo(requests_mock: NiquestsMocker) -> None:
    requests_mock.get('https://api.github.com/repos/Tatsh/demo', json={'language': 'Python'})
    requests_mock.get('https://api.github.com/repos/Tatsh/gone', status_code=404)
    api = make_api()
    assert await api.repo('Tatsh/demo') == {'language': 'Python'}
    assert await api.repo('Tatsh/gone') is None
    await api.aclose()


async def test_workflows(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(with_query('https://api.github.com/repos/Tatsh/demo/actions/workflows'),
                      json={'workflows': [{
                          'id': 1
                      }]})
    requests_mock.get(with_query('https://api.github.com/repos/Tatsh/gone/actions/workflows'),
                      status_code=404)
    api = make_api()
    assert await api.workflows('Tatsh/demo') == [{'id': 1}]
    assert await api.workflows('Tatsh/gone') == []
    await api.aclose()


async def test_runs_paginates_until_short_page(requests_mock: NiquestsMocker) -> None:
    full_page = [{'id': i} for i in range(100)]
    route = requests_mock.get(RUNS_URL, [{
        'json': {
            'workflow_runs': full_page
        }
    }, {
        'json': {
            'workflow_runs': [{
                'id': 100
            }]
        }
    }])
    api = make_api()
    runs = await api.runs('Tatsh/demo', pages=5)
    assert len(runs) == 101
    assert runs[-1] == {'id': 100}
    assert route.call_count == 2
    await api.aclose()


async def test_runs_stops_at_page_limit(requests_mock: NiquestsMocker) -> None:
    route = requests_mock.get(RUNS_URL, json={'workflow_runs': [{'id': i} for i in range(100)]})
    api = make_api()
    assert len(await api.runs('Tatsh/demo')) == 100
    assert route.call_count == 1
    await api.aclose()


async def test_runs_failure_returns_empty(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(RUNS_URL, status_code=500)
    api = make_api()
    assert await api.runs('Tatsh/demo') == []
    await api.aclose()


async def test_user_events(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(with_query('https://api.github.com/users/Tatsh/events'), json=[{'id': '1'}])
    requests_mock.get(with_query('https://api.github.com/users/gone/events'), status_code=404)
    api = make_api()
    assert await api.user_events('Tatsh') == [{'id': '1'}]
    assert await api.user_events('gone') == []
    await api.aclose()


@pytest.mark.parametrize(('repo', 'payload', 'expected'), [
    ('o/r', {
        'comment': {
            'html_url': 'https://github.com/o/r/issues/1#issuecomment-2'
        },
        'issue': {
            'html_url': 'https://github.com/o/r/issues/1'
        }
    }, 'https://github.com/o/r/issues/1#issuecomment-2'),
    ('o/r', {
        'pull_request': {
            'number': 3
        }
    }, 'https://github.com/o/r/pull/3'),
    ('o/r', {}, 'https://github.com/o/r'),
    ('', {}, ''),
])
def test_event_url(repo: str, payload: dict[str, Any], expected: str) -> None:
    assert event_url(repo, payload) == expected


async def test_involved_issues(requests_mock: NiquestsMocker) -> None:
    route = requests_mock.get(with_query('https://api.github.com/search/issues'),
                              json={'items': [{
                                  'id': 1
                              }]})
    api = make_api()
    assert await api.involved_issues('Tatsh') == [{'id': 1}]
    query = parse_qs(urlsplit(str(route.calls[-1].request.url)).query)
    assert query['q'] == ['involves:Tatsh -user:Tatsh']
    assert query['sort'] == ['updated']
    await api.aclose()


async def test_involved_issues_failure_returns_empty(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(with_query('https://api.github.com/search/issues'), status_code=403)
    api = make_api()
    assert await api.involved_issues('Tatsh') == []
    await api.aclose()


async def test_issue_comments(requests_mock: NiquestsMocker) -> None:
    requests_mock.get(with_query('https://api.github.com/repos/o/r/issues/1/comments'),
                      json=[{
                          'id': 2
                      }])
    requests_mock.get(with_query('https://api.github.com/repos/o/r/issues/9/comments'),
                      status_code=404)
    api = make_api()
    since = datetime(2026, 11, 1, tzinfo=UTC)
    assert await api.issue_comments('o/r', 1, since) == [{'id': 2}]
    assert await api.issue_comments('o/r', 9, since) == []
    await api.aclose()


async def test_exchange_oauth_code(requests_mock: NiquestsMocker) -> None:
    route = requests_mock.post('https://github.com/login/oauth/access_token',
                               json={
                                   'access_token': 'gho_x',
                                   'scope': 'repo'
                               })
    api = make_api()
    assert await api.exchange_oauth_code(client_id='id',
                                         client_secret='secret',
                                         code='code',
                                         redirect_uri='http://localhost/cb') == ('gho_x', 'repo')
    assert sent_json(route) == {
        'client_id': 'id',
        'client_secret': 'secret',
        'code': 'code',
        'redirect_uri': 'http://localhost/cb'
    }
    assert sent_header(route, 'Accept') == 'application/json'
    await api.aclose()


@pytest.mark.parametrize(('status_code', 'body', 'message'), [
    (200, {
        'error': 'bad_verification_code'
    }, 'GitHub rejected the OAuth code with error `bad_verification_code`.'),
    (500, {}, 'GitHub rejected the OAuth code with error `500`.'),
])
async def test_exchange_oauth_code_rejected(requests_mock: NiquestsMocker,
                                            caplog: pytest.LogCaptureFixture, status_code: int,
                                            body: dict[str, str], message: str) -> None:
    requests_mock.post('https://github.com/login/oauth/access_token',
                       json=body,
                       status_code=status_code)
    api = make_api()
    assert await api.exchange_oauth_code(client_id='id',
                                         client_secret='secret',
                                         code='code',
                                         redirect_uri='http://localhost/cb') is None
    assert message in caplog.messages
    await api.aclose()


async def test_oauth_login(requests_mock: NiquestsMocker) -> None:
    route = requests_mock.get('https://api.github.com/user', [{
        'json': {
            'login': 'Tatsh'
        }
    }, {
        'status_code': 401,
        'json': {}
    }])
    api = make_api()
    assert await api.oauth_login('gho_x') == 'Tatsh'
    assert sent_header(route, 'Authorization') == 'Bearer gho_x'
    assert await api.oauth_login('bad') is None
    await api.aclose()


@pytest.mark.parametrize(('status_code', 'content', 'expected'), [(200, b'\x89PNG', b'\x89PNG'),
                                                                  (200, b'', None),
                                                                  (404, b'x', None)])
async def test_social_preview(requests_mock: NiquestsMocker, status_code: int, content: bytes,
                              expected: bytes | None) -> None:
    requests_mock.post('https://api.github.com/graphql',
                       json={'data': {
                           'repository': {
                               'openGraphImageUrl': OPEN_GRAPH_URL
                           }
                       }})
    requests_mock.get(OPEN_GRAPH_URL, content=content, status_code=status_code)
    api = make_api()
    assert await api.social_preview('Tatsh/demo') == expected
    await api.aclose()


async def test_social_preview_requests_the_custom_image_with_the_token(
        requests_mock: NiquestsMocker) -> None:
    custom_url = 'https://repository-images.githubusercontent.com/1/custom'
    route = requests_mock.post('https://api.github.com/graphql',
                               json={'data': {
                                   'repository': {
                                       'openGraphImageUrl': custom_url
                                   }
                               }})
    requests_mock.get(custom_url, content=b'custom')
    api = make_api()
    assert await api.social_preview('Tatsh/demo') == b'custom'
    assert sent_header(route, 'Authorization') == 'token tok'
    assert sent_json(route)['variables'] == {'name': 'demo', 'owner': 'Tatsh'}
    await api.aclose()


async def test_social_preview_does_not_send_the_token_to_the_image_host(
        requests_mock: NiquestsMocker) -> None:
    custom_url = 'https://repository-images.githubusercontent.com/1/custom'
    requests_mock.post('https://api.github.com/graphql',
                       json={'data': {
                           'repository': {
                               'openGraphImageUrl': custom_url
                           }
                       }})
    image = requests_mock.get(custom_url, content=b'custom')
    api = make_api()
    assert await api.social_preview('Tatsh/demo') == b'custom'
    headers = image.calls[-1].request.headers
    assert headers is not None
    assert 'Authorization' not in headers
    await api.aclose()


async def test_social_preview_custom_image_failure_does_not_fall_back(
        requests_mock: NiquestsMocker) -> None:
    custom_url = 'https://repository-images.githubusercontent.com/1/custom'
    requests_mock.post('https://api.github.com/graphql',
                       json={'data': {
                           'repository': {
                               'openGraphImageUrl': custom_url
                           }
                       }})
    requests_mock.get(custom_url, status_code=404)
    generated = requests_mock.get(OPEN_GRAPH_URL, content=b'generated')
    api = make_api()
    assert await api.social_preview('Tatsh/demo') is None
    assert not generated.calls
    await api.aclose()


async def test_social_preview_uses_the_token_from_use_token(requests_mock: NiquestsMocker) -> None:
    route = requests_mock.post('https://api.github.com/graphql',
                               json={'data': {
                                   'repository': None
                               }})
    requests_mock.get(OPEN_GRAPH_URL, content=b'generated')
    api = make_api()
    api.use_token('gho_new')
    await api.social_preview('Tatsh/demo')
    assert sent_header(route, 'Authorization') == 'token gho_new'
    await api.aclose()


@pytest.mark.parametrize('response', [{
    'status_code': 502
}, {
    'content': b'<html>'
}, {
    'content': b''
}, {
    'content': b'null'
}, {
    'json': {
        'data': None,
        'errors': [{}]
    }
}, {
    'json': {
        'data': {
            'repository': None
        },
        'errors': [{}]
    }
}, {
    'json': {
        'data': {
            'repository': {
                'openGraphImageUrl': None
            }
        }
    }
}])
async def test_social_preview_falls_back_to_generated_image(requests_mock: NiquestsMocker,
                                                            response: dict[str, Any]) -> None:
    requests_mock.post('https://api.github.com/graphql', **response)
    requests_mock.get(OPEN_GRAPH_URL, content=b'generated')
    api = make_api()
    assert await api.social_preview('Tatsh/demo') == b'generated'
    await api.aclose()


async def test_use_token() -> None:
    provider = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
    api = GitHubAPI(provider)
    api.use_token('gho_new')
    assert provider.session.headers['Authorization'] == 'token gho_new'
    await api.aclose()


async def test_aclose_closes_provider_session(mocker: MockerFixture) -> None:
    provider = GitHubProvider(ProviderConfig(type='github', username='Tatsh', token='tok'))
    close = mocker.patch.object(provider.session, 'close')
    await GitHubAPI(provider).aclose()
    close.assert_awaited_once_with()
