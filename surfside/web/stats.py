"""Aggregations for charts."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any
import operator

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .models import Event, Project, ProjectSnapshot, Workflow, WorkflowRun

__all__ = ('IGNORED_CONCLUSIONS', 'conclusion_counts', 'daily_ci', 'durations', 'events_per_day',
           'histogram', 'project_counts', 'snapshot_series', 'workflow_breakdown')

IGNORED_CONCLUSIONS = frozenset({'cancelled', 'neutral', 'skipped'})
"""Run conclusions counted neither as a success nor as a failure.

:meta hide-value:
"""


def _days(since: date, until: date) -> Iterable[date]:
    for offset in range((until - since).days + 1):
        yield since + timedelta(days=offset)


def _duration(run: WorkflowRun) -> float | None:
    if run.status != 'completed' or not run.run_started_at or not run.updated_at:
        return None
    return max(0.0, (run.updated_at - run.run_started_at).total_seconds())


def daily_ci(runs: Iterable[WorkflowRun], since: datetime, until: datetime) -> list[dict[str, Any]]:
    """
    Count completed runs per day by outcome.

    Parameters
    ----------
    runs : Iterable[WorkflowRun]
        Runs.
    since : datetime
        First day.
    until : datetime
        Last day.

    Returns
    -------
    list[dict[str, Any]]
        One item per day with ``date``, ``success``, ``failure``, ``other``, and ``rate``
        (successes divided by successes plus failures, or ``None`` on a day with neither).
    """
    buckets: dict[date, Counter[str]] = defaultdict(Counter)
    for run in runs:
        if run.status != 'completed':
            continue
        outcome = ('success' if run.conclusion == 'success' else
                   'other' if run.conclusion in IGNORED_CONCLUSIONS else 'failure')
        buckets[run.created_at.date()][outcome] += 1
    result = []
    for day in _days(since.date(), until.date()):
        c = buckets.get(day, Counter())
        decided = c['success'] + c['failure']
        result.append({
            'date': day.isoformat(),
            'failure': c['failure'],
            'other': c['other'],
            'rate': c['success'] / decided if decided else None,
            'success': c['success'],
        })
    return result


def conclusion_counts(runs: Iterable[WorkflowRun]) -> dict[str, int]:
    """
    Count runs by conclusion. Runs that are not completed are counted by status.

    Parameters
    ----------
    runs : Iterable[WorkflowRun]
        Runs.

    Returns
    -------
    dict[str, int]
        Mapping of conclusion to count.
    """
    return dict(Counter(r.conclusion or r.status for r in runs))


def durations(runs: Iterable[WorkflowRun]) -> list[dict[str, Any]]:
    """
    List the durations of completed runs, oldest first.

    Parameters
    ----------
    runs : Iterable[WorkflowRun]
        Runs.

    Returns
    -------
    list[dict[str, Any]]
        Items with ``created_at``, ``name``, ``conclusion``, and ``seconds``.
    """
    return sorted(({
        'conclusion': r.conclusion,
        'created_at': r.created_at.isoformat(),
        'name': r.name,
        'seconds': d,
    } for r in runs if (d := _duration(r)) is not None),
                  key=operator.itemgetter('created_at'))


def workflow_breakdown(runs: Iterable[WorkflowRun],
                       workflows: Mapping[int, Workflow]) -> list[dict[str, Any]]:
    """
    Summarise runs per workflow.

    Parameters
    ----------
    runs : Iterable[WorkflowRun]
        Runs.
    workflows : Mapping[int, Workflow]
        Workflows by identifier.

    Returns
    -------
    list[dict[str, Any]]
        Items with ``workflow_id``, ``name``, ``path``, ``total``, ``success``, ``failure``,
        ``rate``, and ``average_seconds``, sorted by name.
    """
    grouped: dict[int, list[WorkflowRun]] = defaultdict(list)
    for run in runs:
        grouped[run.workflow_id].append(run)
    result = []
    for wid, items in grouped.items():
        success = sum(r.conclusion == 'success' for r in items)
        failure = sum(r.status == 'completed' and r.conclusion not in IGNORED_CONCLUSIONS
                      and r.conclusion != 'success' for r in items)
        times = [d for r in items if (d := _duration(r)) is not None]
        wf = workflows.get(wid)
        result.append({
            'average_seconds': sum(times) / len(times) if times else None,
            'failure': failure,
            'name': wf.name if wf else items[0].name,
            'path': wf.path if wf else '',
            'rate': success / (success + failure) if success + failure else None,
            'success': success,
            'total': len(items),
            'workflow_id': wid,
        })
    return sorted(result, key=lambda x: x['name'].lower())


def snapshot_series(snapshots: Iterable[ProjectSnapshot]) -> list[dict[str, Any]]:
    """
    Convert snapshots to chart points, oldest first.

    Parameters
    ----------
    snapshots : Iterable[ProjectSnapshot]
        Snapshots.

    Returns
    -------
    list[dict[str, Any]]
        Items with the capture time and counters.
    """
    return [
        s.model_dump(mode='json', exclude={'id', 'project_id'})
        for s in sorted(snapshots, key=lambda s: s.captured_at)
    ]


def events_per_day(events: Iterable[Event], since: datetime,
                   until: datetime) -> list[dict[str, Any]]:
    """
    Count events per day by type.

    Parameters
    ----------
    events : Iterable[Event]
        Events.
    since : datetime
        First day.
    until : datetime
        Last day.

    Returns
    -------
    list[dict[str, Any]]
        One item per day with ``date`` and one count per event type.
    """
    buckets: dict[date, Counter[str]] = defaultdict(Counter)
    types: set[str] = set()
    for e in events:
        buckets[e.created_at.date()][e.type] += 1
        types.add(e.type)
    return [{
        'date': day.isoformat(),
        **{
            t: buckets.get(day, Counter())[t]
            for t in sorted(types)
        }
    } for day in _days(since.date(), until.date())]


def histogram(values: Sequence[float], bucket: float) -> list[dict[str, Any]]:
    """
    Count values per bucket.

    Parameters
    ----------
    values : Sequence[float]
        Values.
    bucket : float
        Bucket width.

    Returns
    -------
    list[dict[str, Any]]
        Items with ``start`` and ``count`` for every bucket from the lowest to the highest.
    """
    if not values:
        return []
    counts = Counter(int(v // bucket) for v in values)
    return [{
        'count': counts.get(i, 0),
        'start': i * bucket
    } for i in range(min(counts),
                     max(counts) + 1)]


def project_counts(projects: Iterable[Project], attribute: str) -> dict[str, int]:
    """
    Count projects by an attribute value.

    Parameters
    ----------
    projects : Iterable[Project]
        Projects.
    attribute : str
        Attribute name, such as ``project_type``.

    Returns
    -------
    dict[str, int]
        Mapping of value to count, most common first. Empty values are counted as ``unknown``.
    """
    return dict(Counter(str(getattr(p, attribute) or 'unknown') for p in projects).most_common())
