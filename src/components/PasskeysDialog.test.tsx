import { startRegistration } from '@simplewebauthn/browser';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { Passkey } from '@/lib/types';
import { json, mockFetch, renderWithClient } from '@/test/utils';

import PasskeysDialog from './PasskeysDialog';

const passkey = (overrides: Partial<Passkey>): Passkey => ({
  backed_up: false,
  created_at: '2026-11-01T00:00:00Z',
  id: 'p1',
  last_used_at: null,
  sign_count: 0,
  transports: [],
  ...overrides,
});

const twoKeys = [
  passkey({ backed_up: true, id: 'a/1', last_used_at: '2026-11-03T00:00:00Z' }),
  passkey({ id: 'b' }),
];

describe('PasskeysDialog', () => {
  it('lists passkeys and closes', async () => {
    mockFetch({ 'GET /api/auth/credentials': json(twoKeys) });
    const onClose = vi.fn();
    renderWithClient(<PasskeysDialog onClose={onClose} open />);
    expect(await screen.findByText('Passkey 1 (synced)')).toBeInTheDocument();
    expect(screen.getByText('Passkey 2')).toBeInTheDocument();
    expect(screen.getByText(/^Added .*, last used never$/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove passkey 1' })).toBeEnabled();
    await userEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('removes a passkey and reloads the list', async () => {
    let keys = twoKeys;
    const spy = mockFetch({
      'DELETE /api/auth/credentials/a%2F1': () => {
        keys = [twoKeys[1]!];
        return new Response(null, { status: 204 });
      },
      'GET /api/auth/credentials': () => json(keys),
    });
    renderWithClient(<PasskeysDialog onClose={vi.fn()} open />);
    await userEvent.click(await screen.findByRole('button', { name: 'Remove passkey 1' }));
    await waitFor(() => expect(screen.queryByText('Passkey 1 (synced)')).toBeNull());
    expect(spy).toHaveBeenCalledWith('/api/auth/credentials/a%2F1', expect.anything());
  });

  it('does not allow removing the last passkey', async () => {
    mockFetch({ 'GET /api/auth/credentials': json([passkey({})]) });
    renderWithClient(<PasskeysDialog onClose={vi.fn()} open />);
    expect(await screen.findByRole('button', { name: 'Remove passkey 1' })).toBeDisabled();
    expect(screen.getByLabelText('The last passkey cannot be removed')).toBeInTheDocument();
  });

  it('adds a passkey', async () => {
    mockFetch({
      'GET /api/auth/credentials': json([]),
      'POST /api/auth/register/options': json({ challenge_id: 'c', options: {} }),
      'POST /api/auth/register/verify': json({ user: null }),
    });
    vi.mocked(startRegistration).mockResolvedValue({} as never);
    renderWithClient(<PasskeysDialog onClose={vi.fn()} open />);
    await userEvent.click(screen.getByRole('button', { name: 'Add a passkey' }));
    await waitFor(() => expect(startRegistration).toHaveBeenCalledTimes(1));
  });

  it('reports a failed addition', async () => {
    mockFetch({
      'GET /api/auth/credentials': json([]),
      'POST /api/auth/register/options': json({ detail: 'Too many passkeys' }, 400),
    });
    renderWithClient(<PasskeysDialog onClose={vi.fn()} open />);
    await userEvent.click(screen.getByRole('button', { name: 'Add a passkey' }));
    expect(await screen.findByText('Too many passkeys')).toBeInTheDocument();
  });

  it('reports a failed removal', async () => {
    mockFetch({
      'DELETE /api/auth/credentials/b': json({ detail: 'Cannot remove' }, 409),
      'GET /api/auth/credentials': json(twoKeys),
    });
    renderWithClient(<PasskeysDialog onClose={vi.fn()} open />);
    await userEvent.click(await screen.findByRole('button', { name: 'Remove passkey 2' }));
    expect(await screen.findByText('Cannot remove')).toBeInTheDocument();
  });
});
