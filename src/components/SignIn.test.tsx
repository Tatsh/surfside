import {
  browserSupportsWebAuthn,
  startAuthentication,
  startRegistration,
} from '@simplewebauthn/browser';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { startGitHubSignIn } from '@/lib/auth';
import type { AuthState } from '@/lib/types';
import { json, makeAuth, mockFetch, renderWithClient, requestBody } from '@/test/utils';

import SignIn from './SignIn';

vi.mock('@/lib/auth', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  startGitHubSignIn: vi.fn(),
}));

const signedOut = (overrides: Partial<AuthState> = {}) => makeAuth({ user: null, ...overrides });

const routes = () =>
  mockFetch({
    'POST /api/auth/login/options': json({ challenge_id: 'c', options: {} }),
    'POST /api/auth/login/verify': json({ user: null }),
    'POST /api/auth/register/options': json({ challenge_id: 'c', options: {} }),
    'POST /api/auth/register/verify': json({ user: null }),
  });

describe('SignIn', () => {
  it('offers passkey sign-in to returning users', async () => {
    routes();
    vi.mocked(startAuthentication).mockResolvedValue({} as never);
    renderWithClient(<SignIn state={signedOut()} />);
    expect(screen.queryByRole('button', { name: 'Sign in with GitHub' })).toBeNull();
    expect(screen.queryByLabelText(/User name/)).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Sign in with a passkey' }));
    await waitFor(() => expect(startAuthentication).toHaveBeenCalledTimes(1));
  });

  it('starts GitHub sign-in', async () => {
    renderWithClient(<SignIn state={signedOut({ github_oauth: true })} />);
    const button = screen.getByRole('button', { name: 'Sign in with GitHub' });
    expect(button).toHaveClass('MuiButton-contained');
    await userEvent.click(button);
    expect(startGitHubSignIn).toHaveBeenCalledTimes(1);
  });

  it('creates the first account without a registration token', async () => {
    const spy = routes();
    vi.mocked(startRegistration).mockResolvedValue({} as never);
    renderWithClient(
      <SignIn
        state={signedOut({ first_user: true, github_oauth: true, registration_open: true })}
      />,
    );
    expect(screen.getByText(/No account exists yet/)).toBeInTheDocument();
    expect(screen.queryByText('or create an account')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Sign in with a passkey' })).toBeNull();
    expect(screen.queryByLabelText(/Registration token/)).toBeNull();
    expect(screen.getByRole('button', { name: 'Sign in with GitHub' })).toHaveClass(
      'MuiButton-outlined',
    );
    await userEvent.type(screen.getByLabelText(/User name/), 'octocat');
    await userEvent.type(screen.getByLabelText(/Display name/), 'Octo Cat');
    await userEvent.click(screen.getByRole('button', { name: 'Create account with a passkey' }));
    await waitFor(() => expect(startRegistration).toHaveBeenCalledTimes(1));
    expect(requestBody(spy, 'POST /api/auth/register/options')).toEqual({
      display_name: 'Octo Cat',
      name: 'octocat',
    });
  });

  it('requires a registration token for later accounts', async () => {
    const spy = routes();
    vi.mocked(startRegistration).mockResolvedValue({} as never);
    renderWithClient(<SignIn state={signedOut({ registration_open: true })} />);
    expect(screen.getByText('or create an account')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Create account with a passkey' })).toHaveClass(
      'MuiButton-outlined',
    );
    await userEvent.type(screen.getByLabelText(/User name/), 'second');
    await userEvent.type(screen.getByLabelText(/Registration token/), 'secret');
    await userEvent.click(screen.getByRole('button', { name: 'Create account with a passkey' }));
    await waitFor(() => expect(startRegistration).toHaveBeenCalledTimes(1));
    expect(requestBody(spy, 'POST /api/auth/register/options')).toEqual({
      display_name: '',
      name: 'second',
      registration_token: 'secret',
    });
  });

  it('warns and disables passkey buttons without WebAuthn support', () => {
    vi.mocked(browserSupportsWebAuthn).mockReturnValue(false);
    renderWithClient(<SignIn state={signedOut({ registration_open: true })} />);
    expect(screen.getByText('This browser does not support passkeys.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sign in with a passkey' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Create account with a passkey' })).toBeDisabled();
  });

  it.each([
    [
      Object.assign(new Error('denied'), { name: 'NotAllowedError' }),
      'The passkey prompt was cancelled or timed out.',
    ],
    [new Error('Unknown credential'), 'Unknown credential'],
    ['plain failure', 'plain failure'],
  ])('reports a failed sign-in (%s)', async (failure, message) => {
    routes();
    vi.mocked(startAuthentication).mockRejectedValue(failure);
    renderWithClient(<SignIn state={signedOut()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Sign in with a passkey' }));
    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it('reports a failed registration', async () => {
    mockFetch({ 'POST /api/auth/register/options': json({ detail: 'Bad token' }, 403) });
    renderWithClient(<SignIn state={signedOut({ registration_open: true })} />);
    await userEvent.type(screen.getByLabelText(/User name/), 'x');
    await userEvent.type(screen.getByLabelText(/Registration token/), 'y');
    await userEvent.click(screen.getByRole('button', { name: 'Create account with a passkey' }));
    expect(await screen.findByText('Bad token')).toBeInTheDocument();
  });

  it('shows the error from the GitHub callback once', () => {
    window.history.replaceState(null, '', '/?auth_error=GitHub%20denied%20access');
    renderWithClient(<SignIn state={signedOut()} />);
    expect(screen.getByText('GitHub denied access')).toBeInTheDocument();
    expect(window.location.search).toBe('');
  });
});
