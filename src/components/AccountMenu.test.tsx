import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { startGitHubSignIn } from '@/lib/auth';
import { useUIStore } from '@/lib/store';
import type { AuthState, RefreshStatus } from '@/lib/types';
import {
  json,
  makeAuth,
  makeStatus,
  mockFetch,
  renderWithClient,
  requestBody,
  type Route,
} from '@/test/utils';

import AccountMenu from './AccountMenu';

vi.mock('@/lib/auth', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  startGitHubSignIn: vi.fn(),
}));

const setup = (
  auth: AuthState | null = makeAuth(),
  status: Partial<RefreshStatus> = {},
  routes: Record<string, Route> = {},
) => {
  const spy = mockFetch({
    'GET /api/auth/credentials': json([]),
    'GET /api/auth/state': auth ? json(auth) : () => new Promise<Response>(() => undefined),
    'GET /api/status': json(makeStatus(status)),
    ...routes,
  });
  renderWithClient(<AccountMenu />);
  return spy;
};

const openMenu = async () => {
  await userEvent.click(screen.getByRole('button', { name: 'Account' }));
  return screen.findByRole('menu');
};

const item = (name: string | RegExp) => screen.findByRole('menuitem', { name });

describe('AccountMenu', () => {
  it('shows the display name and closes on Escape', async () => {
    setup();
    await openMenu();
    expect(await screen.findByText('Octo Cat')).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: /GitHub/ })).toBeNull();
    expect(screen.queryByRole('menuitem', { name: /chat/ })).toBeNull();
    expect(screen.queryByRole('menuitem', { name: 'Install webhooks' })).toBeNull();
    await userEvent.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull());
  });

  it('shows no name before the auth state loads', async () => {
    setup(null);
    await openMenu();
    expect(document.querySelector('.MuiListSubheader-root')).toHaveTextContent('');
  });

  it('opens and closes the passkeys dialog', async () => {
    setup();
    await openMenu();
    await userEvent.click(await item('Passkeys'));
    expect(await screen.findByRole('dialog', { name: 'Passkeys' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Close' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });

  it('connects GitHub', async () => {
    setup(makeAuth({ github_oauth: true }));
    await openMenu();
    await userEvent.click(await item('Connect GitHub'));
    expect(startGitHubSignIn).toHaveBeenCalledTimes(1);
  });

  it('disconnects GitHub', async () => {
    const spy = setup(
      makeAuth({
        github_oauth: true,
        user: { display_name: 'Octo Cat', github_login: 'octo', id: 1, name: 'octocat' },
      }),
      {},
      { 'DELETE /api/auth/github': new Response(null, { status: 204 }) },
    );
    await openMenu();
    await userEvent.click(await item('Disconnect GitHub (octo)'));
    await waitFor(() =>
      expect(spy).toHaveBeenCalledWith(
        '/api/auth/github',
        expect.objectContaining({ method: 'DELETE' }),
      ),
    );
  });

  it('hides and shows the chat', async () => {
    setup(makeAuth(), { chat_enabled: true });
    await openMenu();
    await userEvent.click(await item('Hide chat'));
    expect(useUIStore.getState().chatHidden).toBe(true);
    await openMenu();
    await userEvent.click(await item('Show chat'));
    expect(useUIStore.getState().chatHidden).toBe(false);
  });

  it('installs webhooks and summarises the result until dismissed', async () => {
    const spy = setup(
      makeAuth(),
      { manage_webhooks: true },
      {
        'POST /api/webhooks/install': json({ installed: 3, skipped: 1 }),
      },
    );
    await openMenu();
    await userEvent.click(await item('Install webhooks'));
    expect(await screen.findByText('Webhooks: 3 installed, 1 skipped.')).toBeInTheDocument();
    expect(requestBody(spy, 'POST /api/webhooks/install')).toEqual({ force: true });
    await userEvent.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByText(/^Webhooks:/)).toBeNull());
  });

  it('reports when there are no projects to install webhooks on', async () => {
    setup(makeAuth(), { manage_webhooks: true }, { 'POST /api/webhooks/install': json({}) });
    await openMenu();
    await userEvent.click(await item('Install webhooks'));
    expect(await screen.findByText('Webhooks: No projects.')).toBeInTheDocument();
  });

  it('reports a failed webhook installation', async () => {
    setup(
      makeAuth(),
      { manage_webhooks: true },
      {
        'POST /api/webhooks/install': json({ detail: 'Missing scope' }, 403),
      },
    );
    await openMenu();
    await userEvent.click(await item('Install webhooks'));
    expect(
      await screen.findByText('Installing webhooks failed: Missing scope'),
    ).toBeInTheDocument();
  });

  it('disables webhook installation while it runs', async () => {
    setup(
      makeAuth(),
      { manage_webhooks: true },
      {
        'POST /api/webhooks/install': () => new Promise<Response>(() => undefined),
      },
    );
    await openMenu();
    await userEvent.click(await item('Install webhooks'));
    await openMenu();
    await waitFor(async () =>
      expect(await item('Install webhooks')).toHaveAttribute('aria-disabled', 'true'),
    );
  });

  it('signs out', async () => {
    const spy = setup(
      makeAuth(),
      {},
      {
        'POST /api/auth/logout': new Response(null, { status: 204 }),
      },
    );
    await openMenu();
    await userEvent.click(await item('Sign out'));
    await waitFor(() =>
      expect(spy).toHaveBeenCalledWith(
        '/api/auth/logout',
        expect.objectContaining({ method: 'POST' }),
      ),
    );
  });
});
