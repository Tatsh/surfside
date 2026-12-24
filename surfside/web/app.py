"""FastAPI application."""
from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator  # ruff: ignore[typing-only-standard-library-import]
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import TYPE_CHECKING, Annotated, Any
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Header, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlmodel import col, select
from sse_starlette import EventSourceResponse
import anthropic

from .auth import load_github_token, router as auth_router
from .chat import ChatRequest, build_system_prompt, stream_reply
from .db import Database
from .deps import RefresherDep, SessionDep, SettingsDep, require_user
from .events import Broadcaster
from .github import event_summary, verify_signature
from .models import Event, Project, ProjectSnapshot, Workflow, WorkflowRun, utc_now
from .refresher import Refresher, load_config
from .stats import (
    IGNORED_CONCLUSIONS,
    conclusion_counts,
    daily_ci,
    durations,
    events_per_day,
    histogram,
    project_counts,
    snapshot_series,
    workflow_breakdown,
)

if TYPE_CHECKING:
    from .settings import Settings

__all__ = ('InstallWebhooksRequest', 'RefreshRequest', 'create_app', 'public_router', 'router')

log = logging.getLogger(__name__)

_IN_TABLE_WORKFLOW_FILES = frozenset({'qa.yml', 'tests.yml'})
_OF_EXISTING_WORKFLOW = col(WorkflowRun.workflow_id).not_in(
    select(Workflow.id).where(Workflow.state == 'deleted'))
_STATS_DAYS = Query(ge=1, le=730)

router = APIRouter(dependencies=[Depends(require_user)], prefix='/api')
"""API routes that require a signed-in user.

:meta hide-value:
"""
public_router = APIRouter(prefix='/api')
"""API routes that authenticate by other means.

:meta hide-value:
"""


class RefreshRequest(BaseModel):
    """Body of ``POST /api/refresh``."""

    name: str | None = None
    """Repository name to refresh. When omitted, every project is refreshed."""


class InstallWebhooksRequest(BaseModel):
    """Body of ``POST /api/webhooks/install``."""

    force: bool = False
    """Whether to rewrite webhooks installed since the server started."""


async def _get_project(session: SessionDep, owner: str, name: str) -> Project:
    project = (await
               session.exec(select(Project).where(Project.full_name == f'{owner}/{name}'))).first()
    if project is None or project.id is None:
        raise HTTPException(status_code=404, detail='Project not found.')
    return project


@router.get('/projects')
async def list_projects(session: SessionDep) -> list[dict[str, Any]]:
    """
    List every project, highest score first.

    Parameters
    ----------
    session : AsyncSession
        Database session.

    Returns
    -------
    list[dict[str, Any]]
        Projects without the raw ``.wiswa.jsonnet`` content.
    """
    projects = await session.exec(select(Project).order_by(col(Project.score).desc()))
    return [p.model_dump(mode='json', exclude={'wiswa_raw'}) for p in projects]


@router.get('/projects/{owner}/{name}')
async def project_detail(owner: str, name: str, session: SessionDep) -> dict[str, Any]:
    """
    Get a project with its workflows, recent runs, and events.

    Parameters
    ----------
    owner : str
        Owner login.
    name : str
        Repository name.
    session : AsyncSession
        Database session.

    Returns
    -------
    dict[str, Any]
        Project details. Workflows marked as deleted are omitted from ``workflows`` but their runs
        remain in ``recent_runs``. Each workflow includes ``in_table`` (whether the table view
        shows its status) and ``latest_run`` (most recent run on the default branch).
    """
    project = await _get_project(session, owner, name)
    workflows = (await session.exec(
        select(Workflow).where(Workflow.project_id == project.id, Workflow.state
                               != 'deleted').order_by(col(Workflow.name)))).all()
    runs = (await session.exec(
        select(WorkflowRun).where(WorkflowRun.project_id == project.id).order_by(
            col(WorkflowRun.created_at).desc()).limit(300))).all()
    latest: dict[int, WorkflowRun] = {}
    for run in runs:
        if run.branch == project.default_branch:
            latest.setdefault(run.workflow_id, run)
    events = (await session.exec(
        select(Event).where(Event.repo_full_name == project.full_name).order_by(
            col(Event.created_at).desc()).limit(50))).all()
    return {
        'events': [e.model_dump(mode='json') for e in events],
        'project':
            project.model_dump(mode='json'),
        'recent_runs': [r.model_dump(mode='json') for r in runs[:50]],
        'workflows': [{
            **wf.model_dump(mode='json'),
            'in_table':
                wf.path.rsplit('/', 1)[-1] in _IN_TABLE_WORKFLOW_FILES,
            'latest_run':
                latest[wf.id].model_dump(mode='json') if wf.id in latest else None,
        } for wf in workflows],
    }


@router.get('/projects/{owner}/{name}/stats')
async def project_stats(owner: str,
                        name: str,
                        session: SessionDep,
                        days: Annotated[int, _STATS_DAYS] = 90) -> dict[str, Any]:
    """
    Get chart data for a project.

    Parameters
    ----------
    owner : str
        Owner login.
    name : str
        Repository name.
    session : AsyncSession
        Database session.
    days : int
        Number of days to include.

    Returns
    -------
    dict[str, Any]
        Daily CI outcomes, conclusions, durations, per-workflow summaries, and snapshots.
    """
    project = await _get_project(session, owner, name)
    until = utc_now()
    since = until - timedelta(days=days)
    runs = (await session.exec(
        select(WorkflowRun).where(WorkflowRun.project_id == project.id, WorkflowRun.created_at
                                  >= since, _OF_EXISTING_WORKFLOW))).all()
    workflows = {
        w.id: w
        for w in await session.exec(select(Workflow).where(Workflow.project_id == project.id))
    }
    snapshots = await session.exec(
        select(ProjectSnapshot).where(ProjectSnapshot.project_id == project.id,
                                      ProjectSnapshot.captured_at >= since))
    return {
        'conclusions': conclusion_counts(runs),
        'daily': daily_ci(runs, since, until),
        'durations': durations(runs),
        'snapshots': snapshot_series(snapshots),
        'workflows': workflow_breakdown(runs, workflows),
    }


@router.get('/projects/{owner}/{name}/preview.png')
async def project_preview(owner: str, name: str, session: SessionDep,
                          refresher: RefresherDep) -> Response:
    """
    Get the Open Graph preview image of a project through the server.

    Parameters
    ----------
    owner : str
        Owner login.
    name : str
        Repository name.
    session : AsyncSession
        Database session.
    refresher : Refresher
        Refresher with the GitHub client.

    Returns
    -------
    Response
        PNG image.

    Raises
    ------
    HTTPException
        When the image cannot be fetched.
    """
    project = await _get_project(session, owner, name)
    if (data := await refresher.api.social_preview(project.full_name)) is None:
        raise HTTPException(status_code=404, detail='No preview.')
    return Response(content=data,
                    headers={'Cache-Control': 'public, max-age=86400'},
                    media_type='image/png')


@router.get('/stats')
async def global_stats(session: SessionDep,
                       days: Annotated[int, _STATS_DAYS] = 90) -> dict[str, Any]:
    """
    Get chart data across every project.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    days : int
        Number of days to include.

    Returns
    -------
    dict[str, Any]
        Aggregates for the dashboard.
    """
    until = utc_now()
    since = until - timedelta(days=days)
    projects = (await session.exec(select(Project))).all()
    names = {p.id: p.full_name for p in projects}
    runs = (await session.exec(
        select(WorkflowRun).where(WorkflowRun.created_at >= since, _OF_EXISTING_WORKFLOW))).all()
    events = (await session.exec(select(Event).where(Event.created_at >= since))).all()
    per_project: dict[str, list[WorkflowRun]] = {}
    for run in runs:
        per_project.setdefault(names.get(run.project_id, '?'), []).append(run)
    project_rates: list[dict[str, Any]] = []
    for full_name, items in per_project.items():
        decided = [
            r for r in items if r.status == 'completed' and r.conclusion not in IGNORED_CONCLUSIONS
        ]
        if decided:
            project_rates.append({
                'failures': sum(r.conclusion != 'success' for r in decided),
                'full_name': full_name,
                'rate': sum(r.conclusion == 'success' for r in decided) / len(decided),
                'runs': len(items),
            })
    return {
        'conclusions':
            conclusion_counts(runs),
        'coverage_histogram':
            histogram([p.coverage for p in projects if p.coverage is not None], 10),
        'daily':
            daily_ci(runs, since, until),
        'events_daily':
            events_per_day(events, since, until),
        'languages':
            project_counts(projects, 'language'),
        'licenses':
            project_counts(projects, 'license'),
        'project_rates':
            sorted(project_rates, key=lambda x: (x['rate'], -x['runs'])),
        'project_types':
            project_counts(projects, 'project_type'),
        'score_histogram':
            histogram([p.score for p in projects], 10),
        'totals': {
            'failing_projects': sum(bool(p.failing_workflows) for p in projects),
            'open_issues': sum(p.open_issues for p in projects),
            'open_pull_requests': sum(p.open_pull_requests for p in projects),
            'projects': len(projects),
            'runs': len(runs),
            'stars': sum(p.stars for p in projects),
        },
    }


@router.get('/events')
async def list_events(session: SessionDep,
                      limit: Annotated[int, Query(ge=1, le=500)] = 100,
                      repo: str | None = None) -> list[dict[str, Any]]:
    """
    List recent events, newest first.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    limit : int
        Maximum number of events.
    repo : str | None
        ``owner/name`` to filter by.

    Returns
    -------
    list[dict[str, Any]]
        Events.
    """
    query = select(Event).order_by(col(Event.created_at).desc()).limit(limit)
    if repo:
        query = query.where(Event.repo_full_name == repo)
    return [e.model_dump(mode='json') for e in await session.exec(query)]


@router.get('/status')
async def status(request: Request, refresher: RefresherDep,
                 settings: SettingsDep) -> dict[str, Any]:
    """
    Get the refresher status.

    Parameters
    ----------
    request : Request
        Request.
    refresher : Refresher
        Refresher.
    settings : Settings
        Settings.

    Returns
    -------
    dict[str, Any]
        Status values.
    """
    broadcaster: Broadcaster = request.app.state.broadcaster
    return {
        **refresher.status_dict(),
        'chat_enabled': settings.chat_enabled,
        'manage_webhooks': settings.manage_webhooks,
        'subscribers': broadcaster.subscriber_count,
        'username': settings.github_username,
        'webhooks_enabled': bool(settings.webhook_secret),
    }


@router.get('/stream')
async def stream(request: Request) -> EventSourceResponse:
    """
    Stream ``project``, ``event``, and ``status`` messages as server-sent events.

    Parameters
    ----------
    request : Request
        Request.

    Returns
    -------
    EventSourceResponse
        Event stream.
    """
    broadcaster: Broadcaster = request.app.state.broadcaster

    async def generate() -> AsyncIterator[dict[str, str]]:
        with broadcaster.subscribe() as queue:
            while True:
                event, data = await queue.get()
                yield {  # ruff: ignore[yield-in-context-manager-in-async-generator]
                    'data': json.dumps(data),
                    'event': event
                }

    return EventSourceResponse(generate(), ping=15)


@router.post('/chat')
async def chat(body: ChatRequest, request: Request, session: SessionDep,
               settings: SettingsDep) -> EventSourceResponse:
    """
    Stream a reply from Claude about the tracked projects as server-sent events.

    Parameters
    ----------
    body : ChatRequest
        Conversation.
    request : Request
        Request.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.

    Returns
    -------
    EventSourceResponse
        ``delta``, then ``done`` or ``error`` messages.

    Raises
    ------
    HTTPException
        When chat is disabled or the conversation does not end with a user message.
    """
    if not settings.chat_enabled:
        raise HTTPException(status_code=404, detail='Chat is disabled.')
    if body.messages[-1].role != 'user':
        raise HTTPException(status_code=422, detail='The last message must be from the user.')
    system = build_system_prompt((await session.exec(select(Project))).all())
    client: anthropic.AsyncAnthropic = request.app.state.anthropic

    async def generate() -> AsyncIterator[dict[str, str]]:
        async for event, data in stream_reply(client,
                                              effort=settings.chat_effort,
                                              messages=body.messages,
                                              model=settings.chat_model,
                                              system=system):
            yield {'data': json.dumps(data), 'event': event}

    return EventSourceResponse(generate(), ping=15)


@router.post('/webhooks/install')
async def install_webhooks(body: InstallWebhooksRequest, refresher: RefresherDep) -> dict[str, int]:
    """
    Install the webhook on every project now.

    Parameters
    ----------
    body : InstallWebhooksRequest
        Request body.
    refresher : Refresher
        Refresher.

    Returns
    -------
    dict[str, int]
        Counts of ``created``, ``updated``, and ``failed`` repositories.

    Raises
    ------
    HTTPException
        When the public URL or the webhook secret is not configured.
    """
    try:
        return await refresher.install_webhooks(force=body.force)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post('/refresh', status_code=202)
async def refresh(body: RefreshRequest, request: Request,
                  refresher: RefresherDep) -> dict[str, str]:
    """
    Schedule a refresh of one project or of every project.

    Parameters
    ----------
    body : RefreshRequest
        Request body.
    request : Request
        Request.
    refresher : Refresher
        Refresher.

    Returns
    -------
    dict[str, str]
        Acknowledgement.
    """
    if body.name:
        refresher.schedule_project(body.name)
    else:
        tasks: set[asyncio.Task[None]] = request.app.state.tasks
        task = asyncio.create_task(refresher.full_refresh())
        tasks.add(task)
        task.add_done_callback(tasks.discard)
    return {'status': 'scheduled'}


@public_router.post('/webhooks/github', status_code=202)
async def github_webhook(request: Request,
                         refresher: RefresherDep,
                         settings: SettingsDep,
                         x_github_delivery: Annotated[str, Header()] = '',
                         x_github_event: Annotated[str, Header()] = '',
                         x_hub_signature_256: Annotated[str, Header()] = '') -> dict[str, str]:
    """
    Receive a GitHub webhook delivery.

    Workflow run deliveries are stored immediately. Other deliveries for tracked repositories
    schedule a refresh of the repository.

    Parameters
    ----------
    request : Request
        Request.
    refresher : Refresher
        Refresher.
    settings : Settings
        Settings.
    x_github_delivery : str
        Delivery identifier.
    x_github_event : str
        Event name.
    x_hub_signature_256 : str
        HMAC SHA-256 signature of the body.

    Returns
    -------
    dict[str, str]
        Acknowledgement.

    Raises
    ------
    HTTPException
        When the signature is invalid or webhooks are not configured.
    """
    body = await request.body()
    if not verify_signature(settings.webhook_secret, body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail='Invalid signature.')
    payload: dict[str, Any] = json.loads(body)
    repo = payload.get('repository') or {}
    full_name = repo.get('full_name', '')
    await refresher.record_event(
        Event(actor=(payload.get('sender') or {}).get('login', ''),
              id=f'wh-{x_github_delivery}',
              repo_full_name=full_name,
              source='webhook',
              summary=event_summary(x_github_event, payload),
              type=x_github_event,
              url=repo.get('html_url', '')))
    if x_github_event == 'workflow_run' and 'workflow_run' in payload:
        await refresher.apply_workflow_run(full_name, payload['workflow_run'])
    elif x_github_event != 'ping' and full_name.startswith(f'{settings.github_username}/'):
        refresher.schedule_project(repo.get('name', ''))
    return {'status': 'accepted'}


def create_app(settings: Settings, *, background: bool = True) -> FastAPI:
    """
    Create the application.

    Parameters
    ----------
    settings : Settings
        Settings.
    background : bool
        Whether to start the refresh and events loops.

    Returns
    -------
    FastAPI
        The application.
    """
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        app.state.settings = settings
        app.state.db = db = Database(settings.database_url)
        await db.upgrade()
        app.state.anthropic = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key or None)
        app.state.broadcaster = broadcaster = Broadcaster()
        config = await load_config(settings.config_file, settings.github_username,
                                   settings.max_concurrent_requests)
        app.state.refresher = refresher = Refresher(settings, db, broadcaster, config)
        async with db.sessionmaker() as session:
            if token := await load_github_token(session, settings):
                log.info('Using the GitHub OAuth token of `%s`.', settings.github_username)
                refresher.api.use_token(token)
        tasks: set[asyncio.Task[None]] = set()
        app.state.tasks = tasks
        if background:
            tasks.update((asyncio.create_task(refresher.run_full_refresh_loop()),
                          asyncio.create_task(refresher.run_events_loop())))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            for task in tuple(tasks):
                with suppress(asyncio.CancelledError):
                    await task
            await refresher.aclose()
            await app.state.anthropic.close()
            await db.dispose()
            log.info('Database closed.')

    app = FastAPI(lifespan=lifespan, title='surfside')
    app.include_router(auth_router)
    app.include_router(public_router)
    app.include_router(router)
    if settings.static_dir:
        app.mount('/', StaticFiles(directory=settings.static_dir, html=True), name='static')
    return app
