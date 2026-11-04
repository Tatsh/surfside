import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { FakeEventSource, json, makeAuth, mockFetch, renderWithClient } from '@/test/utils';

import AuthGate from './AuthGate';

const renderGate = () => renderWithClient(<AuthGate>app content</AuthGate>);

describe('AuthGate', () => {
  it('shows a spinner while the auth state loads', () => {
    mockFetch({ 'GET /api/auth/state': () => new Promise<Response>(() => undefined) });
    renderGate();
    expect(screen.getByRole('progressbar', { name: 'Loading' })).toBeInTheDocument();
    expect(screen.queryByText('app content')).toBeNull();
  });

  it('reports an unreachable server', async () => {
    mockFetch({ 'GET /api/auth/state': json({ detail: 'Down for maintenance' }, 503) });
    renderGate();
    expect(
      await screen.findByText('Could not reach the server: Down for maintenance'),
    ).toBeInTheDocument();
  });

  it('shows the sign-in screen without a user', async () => {
    mockFetch({ 'GET /api/auth/state': json(makeAuth({ user: null })) });
    renderGate();
    expect(await screen.findByText('Sign in to ultra-todo')).toBeInTheDocument();
    expect(screen.queryByText('app content')).toBeNull();
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it('shows the app and subscribes to live updates for a signed-in user', async () => {
    mockFetch({ 'GET /api/auth/state': json(makeAuth()) });
    renderGate();
    expect(await screen.findByText('app content')).toBeInTheDocument();
    expect(FakeEventSource.instances.map((s) => s.url)).toEqual(['/api/stream']);
  });
});
