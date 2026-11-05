import { waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import {
  json,
  makeProject,
  makeStatus,
  mockFetch,
  renderHookWithClient as hook,
  requestBody,
} from '@/test/utils';

import {
  APIError,
  previewUrl,
  queryKeys,
  request,
  useEvents,
  useInstallWebhooks,
  useProject,
  useProjects,
  useProjectStats,
  useRefresh,
  useStats,
  useStatus,
} from './queries';

describe('request', () => {
  it('returns parsed JSON and sends a JSON content type with the caller headers', async () => {
    const spy = mockFetch({ 'GET /api/thing': json({ ok: 1 }) });
    await expect(request('/thing', { headers: { 'X-Test': 'yes' } })).resolves.toEqual({ ok: 1 });
    const headers = spy.mock.calls[0]![1]!.headers as Headers;
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(headers.get('X-Test')).toBe('yes');
  });

  it('returns undefined for 204 responses', async () => {
    mockFetch({ 'POST /api/thing': new Response(null, { status: 204 }) });
    await expect(request('/thing', { method: 'POST' })).resolves.toBeUndefined();
  });

  it('raises the string detail of an error response', async () => {
    mockFetch({ 'GET /api/thing': json({ detail: 'Nope' }, 403, 'Forbidden') });
    const error = await request('/thing').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(APIError);
    expect(error).toMatchObject({ message: 'Nope', status: 403 });
  });

  it('falls back to the status text when the detail is not a string', async () => {
    mockFetch({ 'GET /api/thing': json({ detail: [{ msg: 'bad' }] }, 422, 'Unprocessable') });
    await expect(request('/thing')).rejects.toMatchObject({
      message: 'Unprocessable',
      status: 422,
    });
  });

  it('falls back to the status code when the body is not JSON and there is no status text', async () => {
    mockFetch({ 'GET /api/thing': new Response('oops', { status: 500 }) });
    await expect(request('/thing')).rejects.toMatchObject({ message: 'HTTP 500', status: 500 });
  });
});

describe('queryKeys', () => {
  it('builds keys', () => {
    expect(queryKeys.events()).toEqual(['events', null]);
    expect(queryKeys.events('a/b')).toEqual(['events', 'a/b']);
    expect(queryKeys.project('a/b')).toEqual(['project', 'a/b']);
    expect(queryKeys.projectStats('a/b', 30)).toEqual(['project-stats', 'a/b', 30]);
    expect(queryKeys.stats(7)).toEqual(['stats', 7]);
  });
});

describe('query hooks', () => {
  it('loads projects', async () => {
    const projects = [makeProject()];
    mockFetch({ 'GET /api/projects': json(projects) });
    const { result } = hook(useProjects);
    await waitFor(() => expect(result.current.data).toEqual(projects));
  });

  it('loads a project only when the name has an owner', async () => {
    const spy = mockFetch({ 'GET /api/projects/owner/demo': json({ project: makeProject() }) });
    const { result } = hook(() => useProject('owner/demo'));
    await waitFor(() => expect(result.current.data?.project.name).toBe('demo'));
    const disabled = hook(() => useProject('demo'));
    expect(disabled.result.current.fetchStatus).toBe('idle');
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('loads project stats for a number of days', async () => {
    mockFetch({ 'GET /api/projects/owner/demo/stats?days=30': json({ daily: [] }) });
    const { result } = hook(() => useProjectStats('owner/demo', 30));
    await waitFor(() => expect(result.current.data).toEqual({ daily: [] }));
    expect(hook(() => useProjectStats('demo', 30)).result.current.fetchStatus).toBe('idle');
  });

  it('loads global stats', async () => {
    mockFetch({ 'GET /api/stats?days=7': json({ totals: {} }) });
    const { result } = hook(() => useStats(7));
    await waitFor(() => expect(result.current.data).toEqual({ totals: {} }));
  });

  it('loads events for every project or one project', async () => {
    mockFetch({
      'GET /api/events?limit=100': json([{ id: 'all' }]),
      'GET /api/events?limit=100&repo=owner%2Fdemo': json([{ id: 'one' }]),
    });
    const all = hook(() => useEvents());
    const one = hook(() => useEvents('owner/demo'));
    await waitFor(() => expect(all.result.current.data).toEqual([{ id: 'all' }]));
    await waitFor(() => expect(one.result.current.data).toEqual([{ id: 'one' }]));
  });

  it('loads the refresh status', async () => {
    mockFetch({ 'GET /api/status': json(makeStatus({ running: true })) });
    const { result } = hook(useStatus);
    await waitFor(() => expect(result.current.data?.running).toBe(true));
  });

  it('requests a refresh', async () => {
    const spy = mockFetch({ 'POST /api/refresh': json({ status: 'queued' }) });
    const { result } = hook(useRefresh);
    await expect(result.current.mutateAsync('demo')).resolves.toEqual({ status: 'queued' });
    expect(requestBody(spy, 'POST /api/refresh')).toEqual({ name: 'demo' });
  });

  it('installs webhooks', async () => {
    const spy = mockFetch({ 'POST /api/webhooks/install': json({ installed: 2 }) });
    const { result } = hook(useInstallWebhooks);
    await expect(result.current.mutateAsync(true)).resolves.toEqual({ installed: 2 });
    expect(requestBody(spy, 'POST /api/webhooks/install')).toEqual({ force: true });
  });
});

describe('previewUrl', () => {
  it('points at the preview image', () => {
    expect(previewUrl('owner/demo', '2026-11-03T00:00:00Z')).toBe(
      '/api/projects/owner/demo/preview.png?v=2026-11-03T00%3A00%3A00Z',
    );
  });
});
