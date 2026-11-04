import { act } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import {
  FakeEventSource,
  latestEventSource,
  makeEvent,
  makeProject,
  makeStatus,
  makeTestClient,
  renderHookWithClient,
} from '@/test/utils';

import { upsertProject, useLiveUpdates } from './live';
import { queryKeys } from './queries';
import { useUIStore } from './store';

const advance = (ms: number) =>
  act(() => {
    vi.advanceTimersByTime(ms);
  });

const setup = () => {
  vi.useFakeTimers();
  const client = makeTestClient();
  const invalidate = vi.spyOn(client, 'invalidateQueries').mockResolvedValue();
  const view = renderHookWithClient(useLiveUpdates, client);
  return { client, invalidate, source: latestEventSource(), view };
};

describe('upsertProject', () => {
  it('replaces a project by name and sorts by score', () => {
    const a = makeProject({ full_name: 'o/a', score: 1 });
    const b = makeProject({ full_name: 'o/b', score: 5 });
    const newA = makeProject({ full_name: 'o/a', score: 9 });
    expect(upsertProject([a, b], newA)).toEqual([newA, b]);
    expect(upsertProject(undefined, a)).toEqual([a]);
  });
});

describe('useLiveUpdates', () => {
  it('connects to the stream and tracks the connection', () => {
    const { invalidate, source } = setup();
    expect(source.url).toBe('/api/stream');
    act(() => source.open());
    expect(useUIStore.getState().connection).toBe('open');
    act(() => source.error(FakeEventSource.CONNECTING));
    expect(useUIStore.getState().connection).toBe('connecting');
    act(() => source.error(FakeEventSource.CLOSED));
    expect(useUIStore.getState().connection).toBe('closed');
    advance(1500);
    expect(invalidate.mock.calls).toEqual([
      [{ queryKey: queryKeys.projects }],
      [{ queryKey: queryKeys.status }],
      [{ queryKey: queryKeys.eventsAll }],
    ]);
  });

  it('patches projects into the cache and batches the related invalidations', () => {
    const { client, invalidate, source } = setup();
    const old = makeProject({ full_name: 'o/a', score: 1 });
    client.setQueryData(queryKeys.projects, [old]);
    const updated = makeProject({ full_name: 'o/a', score: 3 });
    const other = makeProject({ full_name: 'o/b', score: 2 });
    source.emit('project', updated);
    advance(1000);
    source.emit('project', other);
    advance(1000);
    expect(invalidate).not.toHaveBeenCalled();
    advance(500);
    expect(client.getQueryData(queryKeys.projects)).toEqual([updated, other]);
    expect(invalidate.mock.calls).toEqual([
      [{ queryKey: queryKeys.project('o/a') }],
      [{ queryKey: ['project-stats', 'o/a'] }],
      [{ queryKey: queryKeys.statsAll }],
      [{ queryKey: queryKeys.project('o/b') }],
      [{ queryKey: ['project-stats', 'o/b'] }],
    ]);
    invalidate.mockClear();
    source.emit('project', other);
    advance(1500);
    expect(invalidate).toHaveBeenCalledTimes(3);
  });

  it('prepends events, keeps the latest hundred, and invalidates the project events', () => {
    const { client, invalidate, source } = setup();
    source.emit('event', makeEvent({ id: 'first' }));
    expect(client.getQueryData(queryKeys.events())).toEqual([makeEvent({ id: 'first' })]);
    client.setQueryData(
      queryKeys.events(),
      Array.from({ length: 100 }, (_v, i) => makeEvent({ id: String(i) })),
    );
    source.emit('event', makeEvent({ id: 'new', repo_full_name: '' }));
    const events = client.getQueryData<{ id: string }[]>(queryKeys.events())!;
    expect(events).toHaveLength(100);
    expect(events[0]!.id).toBe('new');
    expect(events[99]!.id).toBe('98');
    advance(1500);
    expect(invalidate.mock.calls).toEqual([[{ queryKey: queryKeys.events('owner/demo') }]]);
  });

  it('merges status updates into the cache', () => {
    const { client, source } = setup();
    source.emit('status', { running: true });
    expect(client.getQueryData(queryKeys.status)).toEqual({ running: true });
    client.setQueryData(queryKeys.status, makeStatus({ projects_refreshed: 4 }));
    source.emit('status', { running: true });
    expect(client.getQueryData(queryKeys.status)).toEqual(
      makeStatus({ projects_refreshed: 4, running: true }),
    );
  });

  it('closes the stream and cancels pending invalidations on unmount', () => {
    const { invalidate, source, view } = setup();
    act(() => source.open());
    view.unmount();
    advance(1500);
    expect(source.close).toHaveBeenCalledTimes(1);
    expect(invalidate).not.toHaveBeenCalled();
    expect(useUIStore.getState().connection).toBe('closed');
  });
});
