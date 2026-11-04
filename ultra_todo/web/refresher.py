"""Background refresh of project data from GitHub."""
from __future__ import annotations

from collections import Counter
from dataclasses import MISSING, asdict, dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, cast
import asyncio
import logging

from sqlmodel import col, select
import anyio
import tomlkit

from ultra_todo.dataclasses import UltraTodoConfig
from ultra_todo.providers import GitHubProvider, ProviderConfig
from ultra_todo.utils import UltraTodo

from .github import WEBHOOK_EVENTS, GitHubAPI, event_summary, parse_github_time, run_fields
from .models import Event, Project, ProjectSnapshot, Workflow, WorkflowRun, utc_now
from .stats import IGNORED_CONCLUSIONS
from .wiswa import parse_wiswa

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from sqlmodel.ext.asyncio.session import AsyncSession

    from ultra_todo.dataclasses import Project as GatheredProject

    from .db import Database
    from .events import Broadcaster
    from .settings import Settings

__all__ = ('NON_FAILING_CONCLUSIONS', 'RefreshStatus', 'Refresher', 'load_config')

log = logging.getLogger(__name__)

NON_FAILING_CONCLUSIONS = IGNORED_CONCLUSIONS | {'success'}
"""Run conclusions that do not count as failures.

:meta hide-value:
"""


async def load_config(path: Path, username: str, max_concurrent_requests: int) -> UltraTodoConfig:
    """
    Load the exception lists from the ultra-todo ``config.toml``.

    Parameters
    ----------
    path : ~pathlib.Path
        Configuration file. A missing file results in empty exception lists.
    username : str
        GitHub user whose repositories are tracked.
    max_concurrent_requests : int
        Maximum number of in-flight HTTP requests.

    Returns
    -------
    UltraTodoConfig
        The configuration.
    """
    raw: dict[str, Any] = {}
    if await (file := anyio.Path(path)).is_file():
        raw = tomlkit.loads(await file.read_text(encoding='utf-8')).unwrap().get('tool', {}).get(
            'ultra-todo', {})
    required: dict[str, Any] = {
        k: set(raw.get(k, ())) if str(f.type).startswith('set[') else dict(raw.get(k, {}))
        for k, f in UltraTodoConfig.__dataclass_fields__.items()
        if f.default is MISSING and f.default_factory is MISSING
    }
    return UltraTodoConfig(**required,
                           github_username=username,
                           max_concurrent_requests=max_concurrent_requests)


@dataclass
class RefreshStatus:
    """State of the refresher, reported by the status endpoint."""

    events_last_polled_at: datetime | None = None
    """Time of the last events API poll."""
    last_error: str = ''
    """Message of the most recent refresh failure."""
    last_finished_at: datetime | None = None
    """End time of the last full refresh."""
    last_started_at: datetime | None = None
    """Start time of the current or last full refresh."""
    projects_refreshed: int = 0
    """Projects stored during the current or last full refresh."""
    rate_limit_remaining: int | None = None
    """GitHub API requests remaining in the current window."""
    running: bool = False
    """Whether a full refresh is running."""
    webhooks: dict[str, int] = field(default_factory=dict)
    """Counts of webhook installation outcomes since the server started."""


class Refresher:
    """Gather data with :py:class:`~ultra_todo.utils.UltraTodo` and store it."""
    def __init__(self, settings: Settings, db: Database, broadcaster: Broadcaster,
                 config: UltraTodoConfig) -> None:
        """
        Initialise the refresher.

        Parameters
        ----------
        settings : Settings
            Application settings.
        db : Database
            Database.
        broadcaster : Broadcaster
            Receiver of change notifications.
        config : UltraTodoConfig
            Exception lists, as returned by :py:func:`load_config`.
        """
        self._broadcaster = broadcaster
        self._db = db
        self._full_lock = asyncio.Lock()
        self._project_tasks: dict[str, asyncio.Task[None]] = {}
        self._settings = settings
        semaphore = asyncio.Semaphore(settings.max_concurrent_requests)
        self.config = config
        """Exception lists."""
        self.provider = GitHubProvider(ProviderConfig(type='github',
                                                      username=settings.github_username,
                                                      token=settings.github_token),
                                       semaphore=semaphore,
                                       timeout=self.config.requests_timeout)
        """GitHub provider for the tracked user."""
        self.api = GitHubAPI(self.provider)
        """Client for the GitHub endpoints used only by the web application."""
        self.status = RefreshStatus()
        """Refresh status reported by the status endpoint."""
        self._hooked: set[str] = set()
        self.ultra = UltraTodo('',
                               settings.rtd_token,
                               self.config,
                               providers=(self.provider,),
                               semaphore=semaphore)
        """Gatherer of project data."""

    async def aclose(self) -> None:
        """Cancel project refreshes and close every HTTP session."""
        for task in self._project_tasks.values():
            task.cancel()
        await self.api.aclose()
        await self.ultra.rtd_session.close()

    def _publish(self, event: str, data: Any) -> None:
        self._broadcaster.publish(event, data)

    def status_dict(self) -> dict[str, Any]:
        """
        Get the status as a JSON-compatible mapping.

        Returns
        -------
        dict[str, Any]
            Status values.
        """
        self.status.rate_limit_remaining = self.api.rate_limit_remaining
        return {
            k: v.isoformat() if isinstance(v, datetime) else v
            for k, v in asdict(self.status).items()
        }

    async def full_refresh(self) -> None:
        """Refresh every project. A call made while a refresh is running returns immediately."""
        if self._full_lock.locked():
            return
        async with self._full_lock:
            self.status.running = True
            self.status.last_started_at = utc_now()
            self.status.projects_refreshed = 0
            self._publish('status', self.status_dict())
            try:
                await self._store_all()
                if self._settings.manage_webhooks:
                    await self.install_webhooks()
                self.status.last_error = ''
            except Exception as e:
                log.exception('Full refresh failed.')
                self.status.last_error = str(e)
            finally:
                self.status.running = False
                self.status.last_finished_at = utc_now()
                self._publish('status', self.status_dict())

    async def _store_all(self) -> None:
        async for gathered in self.ultra.iter_projects():
            try:
                await self._store(gathered, snapshot=True)
            except Exception:
                log.exception('Storing `%s` failed.', gathered.name)
            self.status.projects_refreshed += 1

    async def install_webhooks(self, *, force: bool = False) -> dict[str, int]:
        """
        Install the webhook on every stored project.

        Projects that already received the webhook since the server started are skipped unless
        *force* is set.

        Parameters
        ----------
        force : bool
            Whether to rewrite webhooks installed earlier.

        Returns
        -------
        dict[str, int]
            Counts of outcomes for this run.

        Raises
        ------
        ValueError
            When ``public_url`` or ``webhook_secret`` is not configured.
        """
        if not self._settings.manage_webhooks:
            msg = 'Set ULTRA_TODO_PUBLIC_URL and ULTRA_TODO_WEBHOOK_SECRET to install webhooks.'
            raise ValueError(msg)
        url = f'{self._settings.public_url}/api/webhooks/github'
        async with self._db.sessionmaker() as session:
            names = (await session.exec(select(col(Project.full_name)))).all()
        counts: Counter[str] = Counter()
        for full_name in names:
            if full_name in self._hooked and not force:
                continue
            result = await self.api.ensure_webhook(full_name, url, self._settings.webhook_secret,
                                                   WEBHOOK_EVENTS)
            counts[result] += 1
            if result != 'failed':
                self._hooked.add(full_name)
            else:
                log.warning('Installing the webhook on `%s` failed.', full_name)
        self.status.webhooks = dict(Counter(self.status.webhooks) + counts)
        self._publish('status', self.status_dict())
        return dict(counts)

    async def refresh_project(self, name: str) -> None:
        """
        Refresh one project owned by the configured user.

        Parameters
        ----------
        name : str
            Repository name.
        """
        if (repo := await self.provider.get_repo(name)) is None:
            log.warning('Repository `%s` could not be fetched.', name)
            return
        if (gathered := await self.ultra.build_project(repo)) is not None:
            await self._store(gathered, snapshot=False)

    def schedule_project(self, name: str) -> None:
        """
        Start a refresh of one project unless a refresh of the project is already running.

        Parameters
        ----------
        name : str
            Repository name.
        """
        if (task := self._project_tasks.get(name)) and not task.done():
            return
        task = asyncio.create_task(self.refresh_project(name))
        self._project_tasks[name] = task
        task.add_done_callback(self._log_task_error)

    @staticmethod
    def _log_task_error(task: asyncio.Task[None]) -> None:
        if not task.cancelled() and (exc := task.exception()):
            log.error('Project refresh failed with `%s`.', exc)

    async def _store(self, gathered: GatheredProject, *, snapshot: bool) -> None:
        full_name = f'{gathered.owner_login}/{gathered.name}'
        details = await self.api.repo(full_name) or {}
        wiswa_raw = (await self.provider.get_file_content(gathered.repo, '.wiswa.jsonnet')
                     or b'').decode(errors='replace')
        async with self._db.sessionmaker() as session:
            row = (await session.exec(select(Project).where(Project.full_name == full_name)
                                      )).first() or Project(full_name=full_name, name=gathered.name)
            for key, value in self._project_values(gathered, details, wiswa_raw).items():
                setattr(row, key, value)
            session.add(row)
            await session.commit()
            await session.refresh(row)
            await self._sync_runs(session, row)
            if snapshot and row.id is not None:
                session.add(
                    ProjectSnapshot(commits_since=row.commits_since,
                                    coverage=row.coverage,
                                    forks=row.forks,
                                    open_issues=row.open_issues,
                                    open_pull_requests=row.open_pull_requests,
                                    project_id=row.id,
                                    score=row.score,
                                    stars=row.stars,
                                    watchers=row.watchers))
                await session.commit()
            self._publish('project', row.model_dump(mode='json', exclude={'wiswa_raw'}))

    @staticmethod
    def _project_values(p: GatheredProject, details: dict[str, Any],
                        wiswa_raw: str) -> dict[str, Any]:
        docs_url = ''
        if p.is_python and p.rtd:
            rtd = cast('dict[str, Any]', p.rtd)
            docs_url = (rtd.get('urls') or {}).get('documentation', '')
        elif p.has_pages:
            docs_url = f'https://{p.owner_login.lower()}.github.io/{p.name}/'
        return {
            'archived': p.repo['archived'],
            'avatar_url': (details.get('owner') or {}).get('avatar_url', ''),
            'commits_since': p.commits_since_count,
            'coverage': p.covered_percent,
            'created_at': parse_github_time(details.get('created_at')),
            'default_branch': p.default_branch,
            'description': details.get('description') or '',
            'docs_url': docs_url,
            'forks': p.forks,
            'has_man_page': p.has_man_page,
            'has_pages': p.has_pages,
            'has_qa': p.has_qa_yml,
            'has_tags': p.has_tags,
            'has_tests': p.tests_in_ci,
            'homepage': details.get('homepage') or '',
            'html_url': p.html_url,
            'is_python': p.is_python,
            'language': details.get('language') or '',
            'latest_release_has_release': p.latest_release_has_release,
            'latest_tag': p.latest_release_tag or '',
            'license': p.license,
            'open_issues': p.open_issues,
            'open_pull_requests': p.open_pull_requests_count,
            'owner': p.owner_login,
            'pages_in_ci': p.pages_in_ci,
            'project_type': p.type,
            'provider_type': p.provider_type,
            'pushed_at': parse_github_time(p.last_updated),
            'refreshed_at': utc_now(),
            'score': p.score,
            'size': p.size,
            'stars': p.stars,
            'stubs_only': p.stubs_only,
            'topics': list(details.get('topics') or []),
            'watchers': p.watchers,
            'wiswa': parse_wiswa(wiswa_raw) if wiswa_raw else {},
            'wiswa_raw': wiswa_raw,
        }

    async def _sync_runs(self, session: AsyncSession, row: Project) -> None:
        project_id = cast('int', row.id)
        for wf in await self.api.workflows(row.full_name):
            await session.merge(
                Workflow(html_url=wf.get('html_url', ''),
                         id=wf['id'],
                         name=wf.get('name', ''),
                         path=wf.get('path', ''),
                         project_id=project_id,
                         state=wf.get('state', '')))
        has_runs = (await session.exec(
            select(WorkflowRun.id).where(WorkflowRun.project_id == project_id).limit(1))).first()
        pages = 1 if has_runs else self._settings.run_backfill_pages
        await self._merge_runs(session, row, await self.api.runs(row.full_name, pages))

    async def _merge_runs(self, session: AsyncSession, row: Project,
                          runs: Iterable[dict[str, Any]]) -> None:
        for run in runs:
            await session.merge(WorkflowRun(project_id=cast('int', row.id), **run_fields(run)))
        await session.commit()
        await self._recompute_ci(session, row)

    @staticmethod
    async def _recompute_ci(session: AsyncSession, row: Project) -> None:
        workflows = {
            w.id: w
            for w in await session.exec(select(Workflow).where(Workflow.project_id == row.id))
        }
        runs = (await session.exec(
            select(WorkflowRun).where(WorkflowRun.project_id == row.id,
                                      WorkflowRun.branch == row.default_branch).order_by(
                                          col(WorkflowRun.created_at).desc()).limit(500))).all()
        latest: dict[int, WorkflowRun] = {}
        for run in runs:
            if run.status == 'completed':
                latest.setdefault(run.workflow_id, run)
        by_file = {
            (wf.path.rsplit('/', 1)[-1] if (wf := workflows.get(wid)) else ''): run
            for wid, run in latest.items()
        }
        row.qa_conclusion = r.conclusion if (r := by_file.get('qa.yml')) else ''
        row.tests_conclusion = r.conclusion if (r := by_file.get('tests.yml')) else ''
        row.failing_workflows = [{
            'name': run.name,
            'url': run.html_url
        } for run in latest.values() if run.conclusion not in NON_FAILING_CONCLUSIONS]
        cutoff = utc_now() - timedelta(days=30)
        decided = [
            r for r in runs if r.status == 'completed' and r.created_at >= cutoff
            and r.conclusion not in IGNORED_CONCLUSIONS
        ]
        row.success_rate_30d = (sum(r.conclusion == 'success'
                                    for r in decided) / len(decided) if decided else None)
        row.last_run_at = runs[0].created_at if runs else row.last_run_at
        session.add(row)
        await session.commit()
        await session.refresh(row)

    async def apply_workflow_run(self, full_name: str, run: dict[str, Any]) -> bool:
        """
        Store a workflow run delivered by a webhook and update the project CI fields.

        Parameters
        ----------
        full_name : str
            ``owner/name`` of the repository.
        run : dict[str, Any]
            Workflow run object.

        Returns
        -------
        bool
            ``True`` when the project is tracked and the run was stored.
        """
        async with self._db.sessionmaker() as session:
            row = (await
                   session.exec(select(Project).where(Project.full_name == full_name))).first()
            if row is None:
                return False
            await self._merge_runs(session, row, (run,))
            self._publish('project', row.model_dump(mode='json', exclude={'wiswa_raw'}))
        return True

    async def record_event(self, event: Event) -> bool:
        """
        Store an event and notify subscribers, unless an event with the same ID exists.

        Parameters
        ----------
        event : Event
            Event to store.

        Returns
        -------
        bool
            ``True`` when the event is new.
        """
        async with self._db.sessionmaker() as session:
            if await session.get(Event, event.id) is not None:
                return False
            session.add(event)
            await session.commit()
            await session.refresh(event)
        self._publish('event', event.model_dump(mode='json'))
        return True

    async def poll_events(self, *, schedule: bool = True) -> None:
        """
        Store new events from the GitHub user events API and refresh affected projects.

        Parameters
        ----------
        schedule : bool
            Whether to refresh projects with new events.
        """
        username = self._settings.github_username
        affected: set[str] = set()
        for ev in reversed(await self.api.user_events(username)):
            repo_name = (ev.get('repo') or {}).get('name', '')
            payload = ev.get('payload') or {}
            is_new = await self.record_event(
                Event(actor=(ev.get('actor') or {}).get('login', ''),
                      created_at=parse_github_time(ev.get('created_at')) or utc_now(),
                      id=f'gh-{ev["id"]}',
                      repo_full_name=repo_name,
                      source='events-api',
                      summary=event_summary(ev.get('type', ''), payload),
                      type=ev.get('type', ''),
                      url=f'https://github.com/{repo_name}' if repo_name else ''))
            if is_new and repo_name.startswith(f'{username}/'):
                affected.add(repo_name.split('/', 1)[1])
        self.status.events_last_polled_at = utc_now()
        if schedule:
            for name in affected:
                self.schedule_project(name)

    async def _seconds_until_due(self) -> float:
        async with self._db.sessionmaker() as session:
            last = (await session.exec(
                select(Project.refreshed_at).order_by(col(
                    Project.refreshed_at).desc()).limit(1))).first()
        if last is None:
            return 0
        return max(0.0, self._settings.refresh_interval - (utc_now() - last).total_seconds())

    async def run_full_refresh_loop(self) -> None:
        """Run full refreshes forever, starting when the stored data is older than the interval."""
        await asyncio.sleep(await self._seconds_until_due())
        while True:
            await self.full_refresh()
            await asyncio.sleep(self._settings.refresh_interval)

    async def run_events_loop(self) -> None:
        """Poll the events API forever. The first poll only records events."""
        first = True
        while True:
            try:
                await self.poll_events(schedule=not first)
                first = False
            except Exception:
                log.exception('Polling events failed.')
            await asyncio.sleep(max(60, self._settings.events_interval))
