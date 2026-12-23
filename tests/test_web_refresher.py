from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast
import asyncio
import logging

from sqlmodel import select
import pytest

from conftest import make_repo
from surfside.dataclasses import Project as GatheredProject
from surfside.web.db import Database
from surfside.web.events import Broadcaster
from surfside.web.github import WEBHOOK_EVENTS
from surfside.web.models import Event, Project, ProjectSnapshot, Workflow, WorkflowRun, utc_now
from surfside.web.refresher import INVOLVED_BACKFILL, Refresher, load_config

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator
    from pathlib import Path

    from pytest_mock import MockerFixture

    from surfside.dataclasses import SurfsideConfig
    from surfside.web import Settings


class Harness:
    def __init__(self, refresher: Refresher, db: Database, broadcaster: Broadcaster) -> None:
        self.broadcaster = broadcaster
        self.db = db
        self.refresher = refresher

    async def all(self, model: type[Any]) -> list[Any]:
        async with self.db.sessionmaker() as session:
            return list((await session.exec(select(model))).all())

    async def project(self, full_name: str = 'Tatsh/demo') -> Project:
        async with self.db.sessionmaker() as session:
            return (await session.exec(select(Project).where(Project.full_name == full_name))).one()

    async def add(self, *rows: Any) -> None:
        async with self.db.sessionmaker() as session:
            session.add_all(rows)
            await session.commit()


async def iterate(*projects: GatheredProject) -> AsyncIterator[GatheredProject]:
    for project in projects:
        await asyncio.sleep(0)
        yield project


@asynccontextmanager
async def open_refresher(settings: Settings) -> AsyncGenerator[Harness]:
    db = Database(settings.database_url)
    await db.upgrade()
    broadcaster = Broadcaster()
    refresher = Refresher(settings, db, broadcaster, await load_config(
        settings.config_file, settings.github_username, 2))
    try:
        yield Harness(refresher, db, broadcaster)
    finally:
        await refresher.aclose()
        await db.dispose()


def gathered(config: SurfsideConfig,
             name: str = 'demo',
             repo: dict[str, Any] | None = None,
             **fields: Any) -> GatheredProject:
    return GatheredProject(config=config,
                           name=name,
                           repo=make_repo(name=name, **(repo or {})),
                           **fields)


def run_dict(id_: int,
             workflow_id: int,
             conclusion: str | None,
             *,
             days_ago: float = 0,
             status: str = 'completed',
             branch: str = 'master') -> dict[str, Any]:
    created = (utc_now() - timedelta(days=days_ago, minutes=id_)).isoformat()
    return {
        'conclusion': conclusion,
        'created_at': created,
        'head_branch': branch,
        'html_url': f'https://github.com/Tatsh/demo/actions/runs/{id_}',
        'id': id_,
        'name': f'Workflow {workflow_id}',
        'run_started_at': created,
        'status': status,
        'updated_at': created,
        'workflow_id': workflow_id,
    }


async def repo_pages(*pages: list[dict[str, Any]]) -> AsyncIterator[list[dict[str, Any]]]:
    for page in pages:
        await asyncio.sleep(0)
        yield page


def mock_github(harness: Harness,
                mocker: MockerFixture,
                runs: list[dict[str, Any]] | None = None,
                listing: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    api = harness.refresher.api
    return {
        'listing':
            mocker.patch.object(harness.refresher.provider,
                                'iter_repo_pages',
                                side_effect=lambda: repo_pages(listing or [])),
        'file':
            mocker.patch.object(harness.refresher.provider,
                                'get_file_content',
                                return_value=b"{\n  project_type: 'python',\n}\n"),
        'repo':
            mocker.patch.object(api,
                                'repo',
                                return_value={
                                    'created_at': '2020-01-01T00:00:00Z',
                                    'description': 'Demo.',
                                    'homepage': 'https://example.com/',
                                    'language': 'Python',
                                    'owner': {
                                        'avatar_url': 'https://avatars.example.com/1'
                                    },
                                    'topics': ['cli'],
                                }),
        'runs':
            mocker.patch.object(api, 'runs', return_value=runs or []),
        'workflows':
            mocker.patch.object(api,
                                'workflows',
                                return_value=[{
                                    'html_url': 'https://github.com/Tatsh/demo/qa',
                                    'id': 1,
                                    'name': 'QA',
                                    'path': '.github/workflows/qa.yml',
                                    'state': 'active'
                                }, {
                                    'id': 2,
                                    'path': '.github/workflows/tests.yml'
                                }]),
    }


def drain_queue(queue: asyncio.Queue[tuple[str, Any]]) -> list[tuple[str, Any]]:
    items = []
    while not queue.empty():
        items.append(queue.get_nowait())
    return items


async def finish_tasks() -> None:
    await asyncio.gather(*(asyncio.all_tasks() - {asyncio.current_task()}), return_exceptions=True)


async def test_load_config_without_file(tmp_path: Path) -> None:
    config = await load_config(tmp_path / 'missing.toml', 'Tatsh', 4)
    assert config.github_username == 'Tatsh'
    assert config.max_concurrent_requests == 4
    assert config.exclusions == set()
    assert config.rtd_mapping == {}


async def test_load_config_with_file(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text("[tool.surfside]\nexclusions = ['skip']\nrtd-mapping = { a = 'b' }\n")
    config = await load_config(path, 'Tatsh', 4)
    assert config.exclusions == {'skip'}
    assert config.rtd_mapping == {'a': 'b'}
    assert config.fork_exceptions == set()


@pytest.mark.parametrize(('fields', 'repo', 'docs_url'), [
    ({
        'is_python': True,
        'rtd': {
            'urls': {
                'documentation': 'https://demo.readthedocs.io/'
            }
        }
    }, {}, 'https://demo.readthedocs.io/'),
    ({
        'is_python': True,
        'rtd': {
            'urls': None
        }
    }, {}, ''),
    ({}, {
        'has_pages': True
    }, 'https://tatsh.github.io/demo/'),
    ({}, {}, ''),
])
async def test_full_refresh_stores_projects(web_settings: Settings, config: SurfsideConfig,
                                            mocker: MockerFixture, fields: dict[str, Any],
                                            repo: dict[str, Any], docs_url: str) -> None:
    async with open_refresher(web_settings) as harness:
        mocks = mock_github(harness, mocker, [
            run_dict(1, 1, 'success'),
            run_dict(2, 2, 'failure'),
            run_dict(3, 3, 'success'),
            run_dict(4, 1, None, status='in_progress'),
            run_dict(5, 2, 'success', branch='feature'),
            run_dict(6, 1, 'failure', days_ago=40),
        ])

        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config, repo=repo, **fields)))
        install = mocker.patch.object(harness.refresher, 'install_webhooks')
        with harness.broadcaster.subscribe() as queue:
            await harness.refresher.full_refresh()
            published = drain_queue(queue)
        row = await harness.project()
        assert row.docs_url == docs_url
        assert row.avatar_url == 'https://avatars.example.com/1'
        assert row.created_at == datetime(2020, 1, 1, tzinfo=UTC)
        assert row.description == 'Demo.'
        assert row.language == 'Python'
        assert row.topics == ['cli']
        assert row.wiswa == {'_overridden': [], 'project_type': 'python'}
        assert row.qa_conclusion == 'success'
        assert row.tests_conclusion == 'failure'
        assert row.failing_workflows == [{
            'name': 'Workflow 2',
            'url': 'https://github.com/Tatsh/demo/actions/runs/2'
        }]
        assert row.success_rate_30d == pytest.approx(2 / 3)
        assert row.last_run_at is not None
        mocks['runs'].assert_awaited_once_with('Tatsh/demo', 3)
        assert {
            w.id: w.state
            for w in await harness.all(Workflow)
        } == {
            1: 'active',
            2: '',
            3: 'deleted'
        }
        assert len(await harness.all(WorkflowRun)) == 6
        snapshots = await harness.all(ProjectSnapshot)
        assert [(s.project_id, s.stars) for s in snapshots] == [(row.id, 10)]
        assert [event for event, _ in published] == ['status', 'project', 'status']
        assert published[1][1]['full_name'] == 'Tatsh/demo'
        assert 'wiswa_raw' not in published[1][1]
        status = harness.refresher.status_dict()
        assert status['projects_refreshed'] == 1
        assert status['running'] is False
        assert not status['last_error']
        assert isinstance(status['last_finished_at'], str)
        install.assert_not_called()


async def test_full_refresh_without_wiswa_or_details(web_settings: Settings, config: SurfsideConfig,
                                                     mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mocks = mock_github(harness, mocker)
        mocks['repo'].return_value = None
        mocks['file'].return_value = None
        mocks['workflows'].return_value = []

        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config)))
        await harness.refresher.full_refresh()
        row = await harness.project()
        assert row.wiswa == {}
        assert not row.wiswa_raw
        assert not row.avatar_url
        assert row.created_at is None
        assert not row.qa_conclusion
        assert not row.tests_conclusion
        assert row.success_rate_30d is None
        assert row.last_run_at is None


@pytest.mark.parametrize(('ignore', 'failing', 'rate'), [(True, [], 1 / 3),
                                                         (False, ['Workflow 1'], 1 / 4)])
async def test_full_refresh_skips_dependabot_and_removed_workflows(
        web_settings: Settings,
        config: SurfsideConfig,
        mocker: MockerFixture,
        ignore: bool,  # ruff: ignore[boolean-annotated-positional-parameter]
        failing: list[str],
        rate: float) -> None:
    async with open_refresher(replace(web_settings, ignore_dependabot_failures=ignore)) as harness:
        await harness.add(Project(full_name='Tatsh/demo', id=1, name='demo'))
        await harness.add(Workflow(id=9, project_id=1, state='active'))
        mocks = mock_github(harness, mocker, [
            {
                **run_dict(1, 1, 'failure'), 'actor': {
                    'login': 'dependabot[bot]'
                }
            },
            run_dict(2, 1, 'success'),
            run_dict(3, 3, 'failure'),
            run_dict(4, 9, 'failure'),
        ])
        mocks['workflows'].return_value = [{
            'id': 1,
            'state': 'active'
        }, {
            'id': 3,
            'state': 'deleted'
        }]
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config)))
        await harness.refresher.full_refresh()
        row = await harness.project()
        assert [w['name'] for w in row.failing_workflows] == failing
        assert row.success_rate_30d == pytest.approx(rate)
        assert {
            w.id: w.state
            for w in await harness.all(Workflow)
        } == {
            1: 'active',
            3: 'deleted',
            9: 'deleted'
        }


@pytest.mark.parametrize(('tags', 'failing'), [([{
    'name': 'v1.0.0'
}], []), ([], ['https://github.com/Tatsh/demo/actions/runs/3'])])
async def test_full_refresh_counts_runs_on_the_latest_tag(web_settings: Settings,
                                                          config: SurfsideConfig,
                                                          mocker: MockerFixture,
                                                          tags: list[dict[str, str]],
                                                          failing: list[str]) -> None:
    async with open_refresher(web_settings) as harness:
        mock_github(harness, mocker, [
            run_dict(1, 1, 'failure', branch=''),
            run_dict(2, 1, 'success', branch='v1.0.0'),
            run_dict(3, 1, 'failure'),
        ])
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config, tags=tags)))
        await harness.refresher.full_refresh()
        row = await harness.project()
        assert [w['url'] for w in row.failing_workflows] == failing


@pytest.mark.parametrize(('listed', 'failing', 'stored'), [(True, [], {
    1: ('active', 'QA'),
    2: ('', ''),
    7: ('deleted', 'Static analysis')
}), (False, ['Static analysis'], {})])
async def test_full_refresh_skips_runs_of_unlisted_workflows(
        web_settings: Settings,
        config: SurfsideConfig,
        mocker: MockerFixture,
        listed: bool,  # ruff: ignore[boolean-annotated-positional-parameter]
        failing: list[str],
        stored: dict[int, tuple[str, str]]) -> None:
    async with open_refresher(web_settings) as harness:
        mocks = mock_github(harness, mocker, [
            run_dict(1, 1, 'success'),
            {
                **run_dict(2, 7, 'failure'), 'name': 'Static analysis'
            },
            run_dict(3, 7, 'failure'),
        ])
        if not listed:
            mocks['workflows'].return_value = []
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config)))
        await harness.refresher.full_refresh()
        row = await harness.project()
        assert [w['name'] for w in row.failing_workflows] == failing
        assert {w.id: (w.state, w.name) for w in await harness.all(Workflow)} == stored


async def test_full_refresh_keeps_stored_unlisted_workflow(web_settings: Settings,
                                                           config: SurfsideConfig,
                                                           mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        await harness.add(Project(full_name='Tatsh/demo', id=1, name='demo'))
        await harness.add(
            Workflow(html_url='https://github.com/Tatsh/demo/old',
                     id=7,
                     name='Old',
                     path='.github/workflows/old.yml',
                     project_id=1,
                     state='active'))
        mock_github(harness, mocker, [run_dict(1, 7, 'failure')])
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config)))
        await harness.refresher.full_refresh()
        row = await harness.project()
        assert not row.failing_workflows
        assert [
            (w.html_url, w.name, w.path, w.state) for w in await harness.all(Workflow) if w.id == 7
        ] == [('https://github.com/Tatsh/demo/old', 'Old', '.github/workflows/old.yml', 'deleted')]


async def test_full_refresh_records_failure(web_settings: Settings, mocker: MockerFixture,
                                            caplog: pytest.LogCaptureFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mock_github(harness, mocker)
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            side_effect=RuntimeError('GitHub is down'))
        await harness.refresher.full_refresh()
        assert harness.refresher.status.last_error == 'GitHub is down'
        assert harness.refresher.status.running is False
        assert 'Full refresh failed.' in caplog.messages


@pytest.mark.parametrize(('retry', 'stored', 'gave_up'), [({}, ['broken', 'demo'], False),
                                                          (RuntimeError('boom'), ['demo'], True)])
async def test_full_refresh_retries_failed_store(
        web_settings: Settings, config: SurfsideConfig, mocker: MockerFixture,
        caplog: pytest.LogCaptureFixture, retry: Any, stored: list[str],
        gave_up: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]
    async with open_refresher(web_settings) as harness:
        mocks = mock_github(harness, mocker)
        mocks['repo'].side_effect = [RuntimeError('boom'), {}, retry]

        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config, 'broken'), gathered(config)))
        await harness.refresher.full_refresh()
        assert harness.refresher.status.projects_refreshed == 2
        assert not harness.refresher.status.last_error
        assert sorted(p.name for p in await harness.all(Project)) == stored
        assert 'Storing `broken` failed. Retrying after the other projects.' in caplog.messages
        assert ('Storing `broken` failed again.' in caplog.messages) is gave_up


async def test_full_refresh_ignores_concurrent_call(web_settings: Settings, config: SurfsideConfig,
                                                    mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        iter_projects = mocker.patch.object(harness.refresher.surfside,
                                            'iter_projects',
                                            side_effect=lambda: iterate(gathered(config)))
        mock_github(harness, mocker)
        await asyncio.gather(harness.refresher.full_refresh(), harness.refresher.full_refresh())
        iter_projects.assert_called_once_with()
        assert harness.refresher.status.projects_refreshed == 1


async def test_full_refresh_installs_webhooks_when_configured(web_settings: Settings,
                                                              mocker: MockerFixture) -> None:
    settings = replace(web_settings, public_url='https://status.example.com')
    async with open_refresher(settings) as harness:
        mock_github(harness, mocker)
        mocker.patch.object(harness.refresher.surfside, 'iter_projects', iterate)
        install = mocker.patch.object(harness.refresher, 'install_webhooks')
        await harness.refresher.full_refresh()
        install.assert_awaited_once_with()


async def test_install_webhooks_unconfigured(web_settings: Settings) -> None:
    async with open_refresher(web_settings) as harness:
        with pytest.raises(ValueError, match='public-url'):
            await harness.refresher.install_webhooks()


async def test_install_webhooks(web_settings: Settings, mocker: MockerFixture,
                                caplog: pytest.LogCaptureFixture) -> None:
    settings = replace(web_settings, public_url='https://status.example.com')
    async with open_refresher(settings) as harness:
        await harness.add(Project(full_name='Tatsh/a', name='a'),
                          Project(full_name='Tatsh/b', name='b'))
        results = {'Tatsh/a': 'created', 'Tatsh/b': 'failed'}

        ensure_webhook = mocker.patch.object(harness.refresher.api,
                                             'ensure_webhook',
                                             side_effect=lambda full_name, *_: results[full_name])
        with harness.broadcaster.subscribe() as queue:
            assert await harness.refresher.install_webhooks() == {'created': 1, 'failed': 1}
            assert [event for event, _ in drain_queue(queue)] == ['status']
        ensure_webhook.assert_any_await('Tatsh/a', 'https://status.example.com/api/webhooks/github',
                                        'secret', WEBHOOK_EVENTS)
        assert 'Installing the webhook on `Tatsh/b` failed.' in caplog.messages
        assert await harness.refresher.install_webhooks() == {'failed': 1}
        assert ensure_webhook.await_args is not None
        assert ensure_webhook.await_args.args[0] == 'Tatsh/b'
        results['Tatsh/b'] = 'updated'
        assert await harness.refresher.install_webhooks(force=True) == {'created': 1, 'updated': 1}
        assert harness.refresher.status.webhooks == {'created': 2, 'failed': 2, 'updated': 1}


async def test_refresh_project_missing_repository(web_settings: Settings, mocker: MockerFixture,
                                                  caplog: pytest.LogCaptureFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mocker.patch.object(harness.refresher.provider, 'get_repo', return_value=None)
        build = mocker.patch.object(harness.refresher.surfside, 'build_project')
        await harness.refresher.refresh_project('gone')
        build.assert_not_called()
        assert 'Repository `gone` could not be fetched.' in caplog.messages


async def test_refresh_project_skipped(web_settings: Settings, mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mocker.patch.object(harness.refresher.provider, 'get_repo', return_value=make_repo())
        build = mocker.patch.object(harness.refresher.surfside, 'build_project', return_value=None)
        await harness.refresher.refresh_project('test-repo')
        build.assert_awaited_once()
        assert await harness.all(Project) == []


async def test_refresh_project_stores_without_snapshot(web_settings: Settings,
                                                       config: SurfsideConfig,
                                                       mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mocks = mock_github(harness, mocker, [run_dict(1, 1, 'success')])
        repo = make_repo(name='demo')
        get_repo = mocker.patch.object(harness.refresher.provider, 'get_repo', return_value=repo)
        mocker.patch.object(harness.refresher.surfside,
                            'build_project',
                            return_value=gathered(config))
        await harness.refresher.refresh_project('demo')
        await harness.refresher.refresh_project('demo')
        get_repo.assert_awaited_with('demo')
        assert [c.args for c in mocks['runs'].await_args_list] == [('Tatsh/demo', 3),
                                                                   ('Tatsh/demo', 1)]
        assert len(await harness.all(Project)) == 1
        assert await harness.all(ProjectSnapshot) == []


async def test_schedule_project_runs_once_at_a_time(web_settings: Settings,
                                                    mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        started = asyncio.Event()
        release = asyncio.Event()

        async def refresh(_: str) -> None:
            started.set()
            await release.wait()

        refresh_project = mocker.patch.object(harness.refresher,
                                              'refresh_project',
                                              side_effect=refresh)
        harness.refresher.schedule_project('demo')
        harness.refresher.schedule_project('demo')
        await started.wait()
        assert refresh_project.await_count == 1
        release.set()
        await finish_tasks()
        harness.refresher.schedule_project('demo')
        await finish_tasks()
        assert refresh_project.await_count == 2


async def test_schedule_project_logs_failure(web_settings: Settings, mocker: MockerFixture,
                                             caplog: pytest.LogCaptureFixture) -> None:
    async with open_refresher(web_settings) as harness:
        mocker.patch.object(harness.refresher, 'refresh_project', side_effect=RuntimeError('boom'))
        harness.refresher.schedule_project('demo')
        await finish_tasks()
        assert 'Project refresh failed with `boom`.' in caplog.messages


async def test_aclose_cancels_project_refreshes(web_settings: Settings, mocker: MockerFixture,
                                                caplog: pytest.LogCaptureFixture) -> None:
    cancelled = asyncio.Event()
    async with open_refresher(web_settings) as harness:
        started = asyncio.Event()

        async def refresh(_: str) -> None:
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise

        mocker.patch.object(harness.refresher, 'refresh_project', side_effect=refresh)
        harness.refresher.schedule_project('demo')
        await started.wait()
    await finish_tasks()
    assert cancelled.is_set()
    assert not any(m.startswith('Project refresh failed') for m in caplog.messages)


async def test_apply_workflow_run(web_settings: Settings) -> None:
    async with open_refresher(web_settings) as harness:
        assert await harness.refresher.apply_workflow_run('Tatsh/demo',
                                                          run_dict(1, 1, 'failure')) is False
        await harness.add(Project(full_name='Tatsh/demo', name='demo'))
        with harness.broadcaster.subscribe() as queue:
            assert await harness.refresher.apply_workflow_run('Tatsh/demo', run_dict(
                1, 1, 'failure')) is True
            published = drain_queue(queue)
        assert [event for event, _ in published] == ['project']
        row = await harness.project()
        assert row.failing_workflows == [{
            'name': 'Workflow 1',
            'url': 'https://github.com/Tatsh/demo/actions/runs/1'
        }]
        assert row.success_rate_30d == 0
        assert not row.qa_conclusion


async def test_record_event_deduplicates(web_settings: Settings) -> None:
    async with open_refresher(web_settings) as harness:
        with harness.broadcaster.subscribe() as queue:
            assert await harness.refresher.record_event(Event(id='e1', summary='Starred.')) is True
            assert await harness.refresher.record_event(Event(id='e1', summary='Again.')) is False
            published = drain_queue(queue)
        assert [(event, data['summary']) for event, data in published] == [('event', 'Starred.')]
        assert [e.summary for e in await harness.all(Event)] == ['Starred.']


@pytest.mark.parametrize('schedule', [True, False])
async def test_poll_events(
        web_settings: Settings, mocker: MockerFixture,
        schedule: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]
    async with open_refresher(web_settings) as harness:
        await harness.add(Event(id='gh-3', summary='Old.'))
        mocker.patch.object(harness.refresher.api,
                            'user_events',
                            return_value=[{
                                'actor': {
                                    'login': 'Tatsh'
                                },
                                'created_at': '2026-11-04T05:00:00Z',
                                'id': '1',
                                'payload': {
                                    'ref': 'refs/heads/master'
                                },
                                'repo': {
                                    'name': 'Tatsh/demo'
                                },
                                'type': 'PushEvent'
                            }, {
                                'id': '2',
                                'repo': {
                                    'name': 'someone/else'
                                },
                                'type': 'WatchEvent'
                            }, {
                                'id': '3',
                                'repo': {
                                    'name': 'Tatsh/old'
                                },
                                'type': 'WatchEvent'
                            }, {
                                'id': '4'
                            }])
        schedule_project = mocker.patch.object(harness.refresher, 'schedule_project')
        await harness.refresher.poll_events(schedule=schedule)
        assert harness.refresher.status.events_last_polled_at is not None
        events = {e.id: e for e in await harness.all(Event)}
        assert sorted(events) == ['gh-1', 'gh-2', 'gh-3', 'gh-4']
        assert events['gh-1'].summary == 'Pushed to master.'
        assert events['gh-1'].url == 'https://github.com/Tatsh/demo'
        assert events['gh-1'].created_at == datetime(2026, 11, 4, 5, tzinfo=UTC)
        assert not events['gh-4'].url
        assert not events['gh-4'].repo_full_name
        if schedule:
            schedule_project.assert_called_once_with('demo')
        else:
            schedule_project.assert_not_called()


async def test_status_dict_includes_rate_limit(web_settings: Settings) -> None:
    async with open_refresher(web_settings) as harness:
        harness.refresher.api.rate_limit_remaining = 12
        harness.refresher.status.last_started_at = datetime(2026, 11, 4, tzinfo=UTC)
        status = harness.refresher.status_dict()
        assert status['rate_limit_remaining'] == 12
        assert status['last_started_at'] == '2026-11-04T00:00:00+00:00'
        assert status['last_finished_at'] is None
        assert status['webhooks'] == {}


async def test_run_full_refresh_loop(web_settings: Settings, mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        full_refresh = mocker.patch.object(harness.refresher, 'full_refresh')
        sleep = mocker.patch('surfside.web.refresher.sleep',
                             side_effect=[None, None, asyncio.CancelledError()])
        with pytest.raises(asyncio.CancelledError):
            await harness.refresher.run_full_refresh_loop()
        assert full_refresh.await_count == 2
        assert [c.args[0] for c in sleep.await_args_list] == [0, 1800, 1800]


async def test_run_full_refresh_loop_waits_for_stale_data(web_settings: Settings,
                                                          mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        await harness.add(
            Project(full_name='Tatsh/demo',
                    gathered_at=utc_now() - timedelta(seconds=600),
                    name='demo',
                    refreshed_at=utc_now() - timedelta(seconds=600)),
            Project(full_name='Tatsh/old',
                    gathered_at=utc_now() - timedelta(days=1),
                    name='old',
                    refreshed_at=utc_now() - timedelta(days=1)))
        full_refresh = mocker.patch.object(harness.refresher, 'full_refresh')
        sleep = mocker.patch('surfside.web.refresher.sleep', side_effect=asyncio.CancelledError())
        with pytest.raises(asyncio.CancelledError):
            await harness.refresher.run_full_refresh_loop()
        full_refresh.assert_not_called()
        assert sleep.await_args is not None
        assert cast('float', sleep.await_args.args[0]) == pytest.approx(1200, abs=30)


async def test_run_full_refresh_loop_starts_when_details_are_pending(web_settings: Settings,
                                                                     mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        await harness.add(Project(full_name='Tatsh/demo', gathered_at=utc_now(), name='demo'),
                          Project(full_name='Tatsh/new', name='new'))
        mocker.patch.object(harness.refresher, 'full_refresh')
        sleep = mocker.patch('surfside.web.refresher.sleep', side_effect=asyncio.CancelledError())
        with pytest.raises(asyncio.CancelledError):
            await harness.refresher.run_full_refresh_loop()
        sleep.assert_awaited_once_with(0)


def listed_repo(name: str, **fields: Any) -> dict[str, Any]:
    return {
        'archived': False,
        'created_at': '2020-01-01T00:00:00Z',
        'default_branch': 'main',
        'description': None,
        'fork': False,
        'forks_count': 1,
        'full_name': f'Tatsh/{name}',
        'has_issues': True,
        'has_pages': False,
        'homepage': None,
        'html_url': f'https://github.com/Tatsh/{name}',
        'language': 'Python',
        'license': {
            'spdx_id': 'MIT'
        },
        'name': name,
        'open_issues_count': 4,
        'owner': {
            'avatar_url': 'https://avatars.example.com/1',
            'login': 'Tatsh'
        },
        'pushed_at': '2026-11-01T00:00:00Z',
        'size': 10,
        'stargazers_count': 5,
        'topics': ['cli'],
        'watchers_count': 5,
        **fields,
    }


async def test_full_refresh_stores_listing_before_details(web_settings: Settings,
                                                          mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        await harness.add(Project(full_name='Tatsh/known', name='known', stars=99))
        mock_github(harness,
                    mocker,
                    listing=[
                        listed_repo('fresh'),
                        listed_repo('known'),
                        listed_repo('old', archived=True),
                        listed_repo('quiet', has_issues=False, license=None, topics=None),
                    ])
        seen: list[str] = []

        async def no_details() -> AsyncIterator[GatheredProject]:
            seen.extend(sorted(p.name for p in await harness.all(Project)))
            async for project in iterate():
                yield project

        mocker.patch.object(harness.refresher.surfside, 'iter_projects', side_effect=no_details)
        with harness.broadcaster.subscribe() as queue:
            await harness.refresher.full_refresh()
            published = [data['name'] for event, data in drain_queue(queue) if event == 'project']
        assert seen == ['fresh', 'known', 'quiet']
        assert published == ['fresh', 'quiet']
        fresh = await harness.project('Tatsh/fresh')
        assert fresh.gathered_at is None
        assert (fresh.stars, fresh.license, fresh.open_issues, fresh.topics) == (5, 'MIT', 4, [
            'cli'
        ])
        quiet = await harness.project('Tatsh/quiet')
        assert (quiet.license, quiet.open_issues, quiet.topics) == ('unknown', 0, [])
        assert (await harness.project('Tatsh/known')).stars == 99


async def test_store_does_not_hold_the_database_during_requests(web_settings: Settings,
                                                                config: SurfsideConfig,
                                                                mocker: MockerFixture) -> None:
    mocker.patch('surfside.web.db.SQLITE_BUSY_TIMEOUT_MS', 100)
    async with open_refresher(web_settings) as harness:
        await harness.add(Project(full_name='Tatsh/demo', name='demo'))
        mocks = mock_github(harness, mocker)

        async def write_while_fetching(*_: Any) -> list[dict[str, Any]]:
            await harness.add(Event(created_at=utc_now(), id='during-request'))
            return []

        mocks['runs'].side_effect = write_while_fetching
        mocker.patch.object(harness.refresher.surfside,
                            'iter_projects',
                            return_value=iterate(gathered(config)))
        await harness.refresher.full_refresh()
        assert [e.id for e in await harness.all(Event)] == ['during-request']
        assert (await harness.project()).gathered_at is not None


def involved_item(number: int, **fields: Any) -> dict[str, Any]:
    return {
        'closed_at': None,
        'comments': 0,
        'html_url': f'https://github.com/other/lib/pull/{number}',
        'id': number * 100,
        'number': number,
        'repository_url': 'https://api.github.com/repos/other/lib',
        'title': f'Change {number}',
        'updated_at': utc_now().isoformat(),
        **fields,
    }


async def test_poll_involved(web_settings: Settings, mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        api = harness.refresher.api
        mocker.patch.object(api,
                            'involved_issues',
                            return_value=[
                                involved_item(1,
                                              closed_at='2026-11-02T00:00:00Z',
                                              pull_request={'merged_at': '2026-11-02T00:00:00Z'}),
                                involved_item(2,
                                              closed_at='2026-11-03T00:00:00Z',
                                              pull_request={'merged_at': None}),
                                involved_item(3, closed_at='2026-11-03T00:00:00Z'),
                                involved_item(
                                    4,
                                    comments=2,
                                    updated_at=(utc_now() + timedelta(hours=1)).isoformat()),
                                involved_item(5,
                                              closed_at='2020-01-01T00:00:00Z',
                                              comments=1,
                                              updated_at='2020-01-01T00:00:00Z'),
                            ])
        comments = mocker.patch.object(api,
                                       'issue_comments',
                                       return_value=[{
                                           'created_at': '2026-11-04T00:00:00Z',
                                           'html_url': 'https://github.com/other/lib/pull/4#c1',
                                           'id': 7,
                                           'user': {
                                               'login': 'maintainer'
                                           }
                                       }, {
                                           'id': 8,
                                           'user': {
                                               'login': web_settings.github_username
                                           }
                                       }])
        await harness.refresher.poll_involved()
        await harness.refresher.poll_involved()
        events = {e.id: e for e in await harness.all(Event)}
        assert sorted(events) == [
            'comment-7', 'thread-100-merged', 'thread-200-closed', 'thread-300-closed'
        ]
        assert events['thread-100-merged'].summary == 'Pull request #1 merged: Change 1'
        assert events['thread-100-merged'].repo_full_name == 'other/lib'
        assert events['thread-100-merged'].source == 'search'
        assert events['thread-200-closed'].type == 'pull_request'
        assert events['thread-300-closed'].summary == 'Issue #3 closed: Change 3'
        assert events['comment-7'].actor == 'maintainer'
        assert events['comment-7'].summary == 'Comment on #4: Change 4'
        assert events['comment-7'].url == 'https://github.com/other/lib/pull/4#c1'
        assert {c.args[1] for c in comments.await_args_list} == {4}
        first_since, second_since = (c.args[2] for c in comments.await_args_list)
        assert utc_now() - first_since == pytest.approx(INVOLVED_BACKFILL, abs=timedelta(minutes=1))
        assert second_since > first_since


async def test_poll_involved_retries_window_after_failure(web_settings: Settings,
                                                          mocker: MockerFixture) -> None:
    async with open_refresher(web_settings) as harness:
        api = harness.refresher.api
        mocker.patch.object(api, 'involved_issues', return_value=[involved_item(4, comments=1)])
        comments = mocker.patch.object(api,
                                       'issue_comments',
                                       side_effect=[RuntimeError('boom'), []])
        with pytest.raises(RuntimeError, match='boom'):
            await harness.refresher.poll_involved()
        await harness.refresher.poll_involved()
        first_since, second_since = (c.args[2] for c in comments.await_args_list)
        assert first_since == second_since


async def test_run_events_loop(web_settings: Settings, mocker: MockerFixture,
                               caplog: pytest.LogCaptureFixture) -> None:
    async with open_refresher(replace(web_settings, events_interval=5)) as harness:
        poll = mocker.patch.object(harness.refresher,
                                   'poll_events',
                                   side_effect=[None, RuntimeError('boom'), None])
        involved = mocker.patch.object(harness.refresher, 'poll_involved')
        sleep = mocker.patch('surfside.web.refresher.sleep',
                             side_effect=[None, None, asyncio.CancelledError()])
        with caplog.at_level(logging.ERROR), pytest.raises(asyncio.CancelledError):
            await harness.refresher.run_events_loop()
        assert involved.await_count == 2
        assert [c.kwargs for c in poll.await_args_list] == [{
            'schedule': False
        }, {
            'schedule': True
        }, {
            'schedule': True
        }]
        assert [c.args[0] for c in sleep.await_args_list] == [60, 60, 60]
        assert 'Polling events failed.' in caplog.messages
