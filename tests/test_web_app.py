from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
import asyncio
import hashlib
import hmac
import json
import logging

from fastapi.testclient import TestClient
from sqlmodel import select
import pytest

from conftest import add_user, db_call
from surfside.web import create_app
from surfside.web.app import stream
from surfside.web.auth import encrypt_token
from surfside.web.events import Broadcaster
from surfside.web.models import Event, Project, Workflow, WorkflowRun, utc_now
from surfside.web.refresher import Refresher

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator
    from pathlib import Path

    from fastapi import FastAPI
    from httpx2 import Response
    from pytest_mock import MockerFixture
    from sqlmodel.ext.asyncio.session import AsyncSession

    from surfside.web import Settings
    from surfside.web.chat import ChatMessage


def state(client: TestClient) -> Any:
    return cast('FastAPI', client.app).state


def add_project(client: TestClient, **fields: Any) -> int:
    async def insert(session: AsyncSession) -> int:
        values: dict[str, Any] = {
            'default_branch': 'master',
            'full_name': 'Tatsh/demo',
            'html_url': 'https://github.com/Tatsh/demo',
            'name': 'demo',
            'owner': 'Tatsh',
            'score': 10,
            **fields
        }
        project = Project(**values)
        session.add(project)
        await session.commit()
        await session.refresh(project)
        return cast('int', project.id)

    return db_call(client, insert)


def add_rows(client: TestClient, *rows: Any) -> None:
    async def insert(session: AsyncSession) -> None:
        session.add_all(rows)
        await session.commit()

    db_call(client, insert)


def make_run(project_id: int, id_: int, **fields: Any) -> WorkflowRun:
    created = fields.pop('created_at', utc_now() - timedelta(hours=1))
    values: dict[str, Any] = {
        'branch': 'master',
        'conclusion': 'success',
        'created_at': created,
        'id': id_,
        'name': 'QA',
        'project_id': project_id,
        'run_started_at': created,
        'status': 'completed',
        'updated_at': created + timedelta(minutes=1),
        'workflow_id': 1,
        **fields
    }
    return WorkflowRun(**values)


def post_webhook(client: TestClient,
                 event: str,
                 payload: dict[str, object],
                 secret: str | None = None) -> Response:
    secret = secret or state(client).settings.webhook_secret
    assert secret is not None
    body = json.dumps(payload).encode()
    return client.post(
        '/api/webhooks/github',
        content=body,
        headers={
            'X-GitHub-Delivery':
                f'delivery-{event}',
            'X-GitHub-Event':
                event,
            'X-Hub-Signature-256':
                'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(),
        })


@pytest.mark.parametrize(('method', 'path'), [
    ('GET', '/api/events'),
    ('GET', '/api/projects'),
    ('GET', '/api/projects/Tatsh/demo'),
    ('GET', '/api/projects/Tatsh/demo/preview.png'),
    ('GET', '/api/projects/Tatsh/demo/stats'),
    ('GET', '/api/stats'),
    ('GET', '/api/status'),
    ('GET', '/api/stream'),
    ('POST', '/api/chat'),
    ('POST', '/api/refresh'),
    ('POST', '/api/webhooks/install'),
])
def test_protected_routes_require_sign_in(web_client: TestClient, method: str, path: str) -> None:
    response = web_client.request(method, path)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Sign in required.'}


def test_projects_empty(signed_in_client: TestClient) -> None:
    assert signed_in_client.get('/api/projects').json() == []
    assert signed_in_client.get('/api/projects/Tatsh/missing').status_code == 404


def test_projects_sorted_by_score(signed_in_client: TestClient) -> None:
    add_project(signed_in_client, wiswa_raw='raw')
    add_project(signed_in_client,
                full_name='Tatsh/top',
                html_url='https://github.com/Tatsh/top',
                name='top',
                score=50)
    projects = signed_in_client.get('/api/projects').json()
    assert [p['name'] for p in projects] == ['top', 'demo']
    assert 'wiswa_raw' not in projects[0]


def test_project_detail(signed_in_client: TestClient) -> None:
    project_id = add_project(signed_in_client)
    add_rows(
        signed_in_client,
        Workflow(id=1, name='QA', path='.github/workflows/qa.yml', project_id=project_id),
        Workflow(id=2, name='Deploy', path='.github/workflows/deploy.yml', project_id=project_id),
        make_run(project_id, 10, branch='feature', created_at=utc_now()), make_run(project_id, 11),
        Event(id='e1', repo_full_name='Tatsh/demo', summary='Starred.', type='WatchEvent'),
        Event(id='e2', repo_full_name='Tatsh/other', summary='Forked.', type='ForkEvent'))
    detail = signed_in_client.get('/api/projects/Tatsh/demo').json()
    assert not detail['project']['wiswa_raw']
    assert [r['id'] for r in detail['recent_runs']] == [10, 11]
    assert [e['id'] for e in detail['events']] == ['e1']
    deploy, qa = detail['workflows']
    assert deploy['name'] == 'Deploy'
    assert deploy['in_table'] is False
    assert deploy['latest_run'] is None
    assert qa['in_table'] is True
    assert qa['latest_run']['id'] == 11


def test_deleted_workflows_are_omitted(signed_in_client: TestClient) -> None:
    project_id = add_project(signed_in_client)
    add_rows(
        signed_in_client,
        Workflow(id=1, name='QA', path='.github/workflows/qa.yml', project_id=project_id),
        Workflow(id=2,
                 name='Tests',
                 path='.github/workflows/tests.yml',
                 project_id=project_id,
                 state='disabled_manually'),
        Workflow(id=3,
                 name='Clang static analysis',
                 path='.github/workflows/scan-build.yml',
                 project_id=project_id,
                 state='deleted'), make_run(project_id, 1),
        make_run(project_id, 2, conclusion='failure', name='Clang static analysis', workflow_id=3),
        make_run(project_id, 3, conclusion='failure', name='Tests', workflow_id=2),
        make_run(project_id, 4, name='Untracked', workflow_id=9))
    detail = signed_in_client.get('/api/projects/Tatsh/demo').json()
    assert [w['name'] for w in detail['workflows']] == ['QA', 'Tests']
    assert sorted(r['id'] for r in detail['recent_runs']) == [1, 2, 3, 4]
    stats = signed_in_client.get('/api/projects/Tatsh/demo/stats').json()
    assert stats['conclusions'] == {'failure': 1, 'success': 2}
    assert [(w['name'], w['total']) for w in stats['workflows']] == [('QA', 1), ('Tests', 1),
                                                                     ('Untracked', 1)]
    totals = signed_in_client.get('/api/stats').json()
    assert totals['conclusions'] == {'failure': 1, 'success': 2}
    assert totals['project_rates'][0]['failures'] == 1
    assert totals['totals']['runs'] == 3


def test_project_stats(signed_in_client: TestClient) -> None:
    project_id = add_project(signed_in_client)
    add_rows(signed_in_client,
             Workflow(id=1, name='QA', path='.github/workflows/qa.yml', project_id=project_id),
             make_run(project_id, 1),
             make_run(project_id, 2, created_at=utc_now() - timedelta(days=10)))
    stats = signed_in_client.get('/api/projects/Tatsh/demo/stats?days=5').json()
    assert stats['conclusions'] == {'success': 1}
    assert len(stats['daily']) == 6
    assert stats['durations'][0]['seconds'] == 60
    assert stats['snapshots'] == []
    assert stats['workflows'][0]['path'] == '.github/workflows/qa.yml'
    assert signed_in_client.get('/api/projects/Tatsh/demo/stats?days=0').status_code == 422
    assert signed_in_client.get('/api/projects/Tatsh/missing/stats').status_code == 404


def test_project_preview(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    add_project(signed_in_client)
    preview = mocker.patch.object(state(signed_in_client).refresher.api,
                                  'social_preview',
                                  return_value=b'\x89PNG')
    response = signed_in_client.get('/api/projects/Tatsh/demo/preview.png')
    assert response.status_code == 200
    assert response.content == b'\x89PNG'
    assert response.headers['content-type'] == 'image/png'
    assert response.headers['cache-control'] == 'public, max-age=86400'
    preview.assert_awaited_once_with('Tatsh/demo')
    preview.return_value = None
    response = signed_in_client.get('/api/projects/Tatsh/demo/preview.png')
    assert response.status_code == 404
    assert response.json() == {'detail': 'No preview.'}


def test_global_stats(signed_in_client: TestClient) -> None:
    demo = add_project(signed_in_client,
                       coverage=95.0,
                       failing_workflows=[{
                           'name': 'QA',
                           'url': 'u'
                       }],
                       language='Python',
                       license='MIT',
                       open_issues=2,
                       open_pull_requests=1,
                       project_type='python',
                       stars=4)
    queued = add_project(signed_in_client,
                         full_name='Tatsh/queued',
                         html_url='https://github.com/Tatsh/queued',
                         name='queued',
                         score=3)
    add_rows(signed_in_client, make_run(demo, 1), make_run(demo, 2, conclusion='failure'),
             make_run(demo, 3, conclusion='skipped'),
             make_run(queued, 4, conclusion='', status='queued'), make_run(999, 5),
             Event(id='e1', type='WatchEvent'))
    stats = signed_in_client.get('/api/stats?days=3').json()
    assert stats['conclusions'] == {'failure': 1, 'queued': 1, 'skipped': 1, 'success': 2}
    assert stats['coverage_histogram'] == [{'count': 1, 'start': 90}]
    assert len(stats['daily']) == 4
    assert stats['events_daily'][-1]['WatchEvent'] == 1
    assert stats['languages'] == {'Python': 1, 'unknown': 1}
    assert stats['licenses'] == {'MIT': 1, 'unknown': 1}
    assert stats['project_rates'] == [{
        'failures': 1,
        'full_name': 'Tatsh/demo',
        'rate': 0.5,
        'runs': 3
    }, {
        'failures': 0,
        'full_name': '?',
        'rate': 1.0,
        'runs': 1
    }]
    assert stats['project_types'] == {'other': 1, 'python': 1}
    assert stats['score_histogram'] == [{'count': 1, 'start': 0}, {'count': 1, 'start': 10}]
    assert stats['totals'] == {
        'failing_projects': 1,
        'open_issues': 2,
        'open_pull_requests': 1,
        'projects': 2,
        'runs': 5,
        'stars': 4
    }


def test_list_events(signed_in_client: TestClient) -> None:
    now = utc_now()
    add_rows(signed_in_client,
             Event(created_at=now - timedelta(minutes=2), id='old', repo_full_name='Tatsh/demo'),
             Event(created_at=now, id='new', repo_full_name='Tatsh/other'))
    assert [e['id'] for e in signed_in_client.get('/api/events').json()] == ['new', 'old']
    assert [e['id'] for e in signed_in_client.get('/api/events?limit=1').json()] == ['new']
    assert [e['id'] for e in signed_in_client.get('/api/events?repo=Tatsh/demo').json()] == ['old']


def test_status(signed_in_client: TestClient) -> None:
    status = signed_in_client.get('/api/status').json()
    assert status['running'] is False
    assert status['username'] == 'Tatsh'
    assert status['webhooks_enabled'] is True
    assert status['chat_enabled'] is True
    assert status['manage_webhooks'] is False
    assert status['subscribers'] == 0


async def test_stream_yields_published_messages(mocker: MockerFixture) -> None:
    broadcaster = Broadcaster()
    request = mocker.Mock()
    request.app.state.broadcaster = broadcaster
    response = await stream(request)
    body = cast('AsyncGenerator[dict[str, str]]', response.body_iterator)
    pending = asyncio.ensure_future(anext(body))
    await asyncio.sleep(0)
    assert broadcaster.subscriber_count == 1
    broadcaster.publish('status', {'running': True})
    assert await pending == {'data': '{"running": true}', 'event': 'status'}
    await body.aclose()
    assert broadcaster.subscriber_count == 0


def test_chat_disabled(signed_in_client: TestClient) -> None:
    state(signed_in_client).settings = replace(state(signed_in_client).settings, chat_enabled=False)
    response = signed_in_client.post('/api/chat',
                                     json={'messages': [{
                                         'content': 'Hi',
                                         'role': 'user'
                                     }]})
    assert response.status_code == 404
    assert response.json() == {'detail': 'Chat is disabled.'}


def test_chat_requires_user_message_last(signed_in_client: TestClient) -> None:
    response = signed_in_client.post('/api/chat',
                                     json={'messages': [{
                                         'content': 'Hi',
                                         'role': 'assistant'
                                     }]})
    assert response.status_code == 422
    assert response.json() == {'detail': 'The last message must be from the user.'}


def test_chat_streams_reply(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    add_project(signed_in_client)
    calls: list[dict[str, Any]] = []

    async def fake_stream_reply(client: object, *, effort: str, messages: list[ChatMessage],
                                model: str,
                                system: str) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        calls.append({
            'client': client,
            'effort': effort,
            'messages': messages,
            'model': model,
            'system': system
        })
        yield 'delta', {'text': 'Hello'}
        await asyncio.sleep(0)
        yield 'done', {'model': model, 'stop_reason': 'end_turn'}

    mocker.patch('surfside.web.app.stream_reply', fake_stream_reply)
    response = signed_in_client.post('/api/chat',
                                     json={'messages': [{
                                         'content': 'Status?',
                                         'role': 'user'
                                     }]})
    assert response.status_code == 200
    assert 'event: delta' in response.text
    assert 'data: {"text": "Hello"}' in response.text
    assert 'event: done' in response.text
    assert calls[0]['client'] is state(signed_in_client).anthropic
    assert calls[0]['effort'] == 'medium'
    assert calls[0]['model'] == 'claude-opus-5-5'
    assert calls[0]['messages'][0].content == 'Status?'
    assert '"name":"demo"' in calls[0]['system']


def test_install_webhooks(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    install = mocker.patch.object(state(signed_in_client).refresher,
                                  'install_webhooks',
                                  return_value={'created': 2})
    response = signed_in_client.post('/api/webhooks/install', json={'force': True})
    assert response.status_code == 200
    assert response.json() == {'created': 2}
    install.assert_awaited_once_with(force=True)


def test_install_webhooks_unconfigured(signed_in_client: TestClient) -> None:
    response = signed_in_client.post('/api/webhooks/install', json={})
    assert response.status_code == 409
    assert response.json() == {
        'detail': 'Set public-url in config.toml and webhook-secret in secrets.toml to install '
                  'webhooks.'
    }


def test_refresh_one_project(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    schedule = mocker.patch.object(state(signed_in_client).refresher, 'schedule_project')
    response = signed_in_client.post('/api/refresh', json={'name': 'demo'})
    assert response.status_code == 202
    assert response.json() == {'status': 'scheduled'}
    schedule.assert_called_once_with('demo')


def test_refresh_requires_sign_in(web_client: TestClient, mocker: MockerFixture) -> None:
    schedule = mocker.patch.object(state(web_client).refresher, 'schedule_project')
    assert web_client.post('/api/refresh', json={'name': 'demo'}).status_code == 401
    schedule.assert_not_called()


def test_refresh_every_project(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    full_refresh = mocker.patch.object(state(signed_in_client).refresher, 'full_refresh')
    response = signed_in_client.post('/api/refresh', json={})
    assert response.status_code == 202
    full_refresh.assert_called_once_with()


def test_webhook_rejects_bad_signature(web_client: TestClient) -> None:
    assert post_webhook(web_client, 'ping', {}, secret='wrong').status_code == 401


def test_webhook_workflow_run_updates_project(signed_in_client: TestClient) -> None:
    add_project(signed_in_client)
    run = {
        'conclusion': 'failure',
        'created_at': '2026-11-04T05:00:00Z',
        'head_branch': 'master',
        'html_url': 'https://github.com/Tatsh/demo/actions/runs/1',
        'id': 1,
        'name': 'Build',
        'run_number': 4,
        'run_started_at': '2026-11-04T05:00:00Z',
        'status': 'completed',
        'updated_at': '2026-11-04T05:03:00Z',
        'workflow_id': 42,
    }
    response = post_webhook(
        signed_in_client, 'workflow_run', {
            'action': 'completed',
            'repository': {
                'full_name': 'Tatsh/demo',
                'html_url': 'https://github.com/Tatsh/demo',
                'name': 'demo'
            },
            'sender': {
                'login': 'Tatsh'
            },
            'workflow_run': run,
        })
    assert response.status_code == 202
    project = signed_in_client.get('/api/projects').json()[0]
    assert project['failing_workflows'] == [{'name': 'Build', 'url': run['html_url']}]
    assert project['last_run_at'] == '2026-11-04T05:00:00Z'
    detail = signed_in_client.get('/api/projects/Tatsh/demo').json()
    assert detail['recent_runs'][0]['id'] == 1
    assert detail['events'][0]['summary'] == 'Build #4: failure.'
    stats = signed_in_client.get('/api/projects/Tatsh/demo/stats?days=730').json()
    assert stats['conclusions'] == {'failure': 1}
    assert stats['durations'][0]['seconds'] == 180
    assert signed_in_client.get('/api/stats').json()['totals']['projects'] == 1


def test_webhook_other_event_schedules_refresh(signed_in_client: TestClient,
                                               mocker: MockerFixture) -> None:
    schedule = mocker.patch.object(state(signed_in_client).refresher, 'schedule_project')
    post_webhook(signed_in_client, 'push', {
        'ref': 'refs/heads/master',
        'repository': {
            'full_name': 'Tatsh/demo',
            'name': 'demo'
        }
    })
    schedule.assert_called_once_with('demo')
    assert signed_in_client.get('/api/events').json()[0]['type'] == 'push'


@pytest.mark.parametrize(('event', 'full_name'), [('ping', 'Tatsh/demo'), ('push', 'someone/demo')])
def test_webhook_without_refresh(web_client: TestClient, mocker: MockerFixture, event: str,
                                 full_name: str) -> None:
    schedule = mocker.patch.object(state(web_client).refresher, 'schedule_project')
    response = post_webhook(web_client, event,
                            {'repository': {
                                'full_name': full_name,
                                'name': 'demo'
                            }})
    assert response.status_code == 202
    assert response.json() == {'status': 'accepted'}
    schedule.assert_not_called()

    async def events(session: AsyncSession) -> list[Event]:
        return list((await session.exec(select(Event))).all())

    stored = db_call(web_client, events)
    assert [(e.id, e.repo_full_name, e.source)
            for e in stored] == [(f'wh-delivery-{event}', full_name, 'webhook')]


def test_static_dir_is_served(web_settings: Settings, tmp_path: Path) -> None:
    static = tmp_path / 'static'
    static.mkdir()
    (static / 'index.html').write_text('<p>surfside</p>')
    with TestClient(create_app(replace(web_settings, static_dir=static),
                               background=False)) as client:
        response = client.get('/')
    assert response.status_code == 200
    assert response.text == '<p>surfside</p>'


@pytest.mark.parametrize(('setting', 'expected'), [('', 'environment'), ('file', 'file')])
def test_anthropic_api_key(web_settings: Settings, monkeypatch: pytest.MonkeyPatch, setting: str,
                           expected: str) -> None:
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'environment')
    with TestClient(create_app(replace(web_settings, anthropic_api_key=setting),
                               background=False)) as client:
        assert state(client).anthropic.api_key == expected


def test_static_dir_not_mounted_without_setting(web_settings: Settings) -> None:
    app = create_app(web_settings)
    assert not any(getattr(r, 'name', '') == 'static' for r in app.routes)


def test_lifespan_uses_stored_oauth_token(web_settings: Settings,
                                          caplog: pytest.LogCaptureFixture) -> None:
    from cryptography.fernet import Fernet

    settings = replace(web_settings, secret_key=Fernet.generate_key().decode())
    with TestClient(create_app(settings, background=False)) as client:
        assert state(client).refresher.provider.session.headers['Authorization'] == 'token token'
        add_user(client,
                 'tatsh',
                 github_login='Tatsh',
                 github_token=encrypt_token(settings, 'oauth'))
    caplog.set_level(logging.INFO, logger='surfside.web.app')
    with TestClient(create_app(settings, background=False)) as client:
        assert state(client).refresher.provider.session.headers['Authorization'] == 'token oauth'
    assert 'Using the GitHub OAuth token of `Tatsh`.' in caplog.messages
    assert 'Database closed.' in caplog.messages


def test_lifespan_background_loops(web_settings: Settings, mocker: MockerFixture) -> None:
    cancelled: list[str] = []

    def forever(name: str) -> Any:
        async def run(_: Refresher) -> None:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.append(name)
                raise

        return run

    full = mocker.patch.object(Refresher,
                               'run_full_refresh_loop',
                               autospec=True,
                               side_effect=forever('full'))
    events = mocker.patch.object(Refresher,
                                 'run_events_loop',
                                 autospec=True,
                                 side_effect=forever('events'))
    with TestClient(create_app(web_settings)) as client:
        assert len(state(client).tasks) == 2
    full.assert_called_once()
    events.assert_called_once()
    assert sorted(cancelled) == ['events', 'full']
