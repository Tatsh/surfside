import { startAuthentication, startRegistration } from '@simplewebauthn/browser';
import { waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { json, makeAuth, mockFetch, renderHookWithClient as hook, requestBody } from '@/test/utils';

import {
  registerPasskey,
  signInWithPasskey,
  startGitHubSignIn,
  takeAuthError,
  useAddPasskey,
  useAuthState,
  useDeletePasskey,
  useDisconnectGitHub,
  usePasskeys,
  useRegister,
  useSignIn,
  useSignOut,
} from './auth';
import { queryKeys } from './queries';

const ceremonyRoutes = () => ({
  'POST /api/auth/login/options': json({ challenge_id: 'login-1', options: { challenge: 'l' } }),
  'POST /api/auth/login/verify': json({ user: { name: 'octocat' } }),
  'POST /api/auth/register/options': json({ challenge_id: 'reg-1', options: { challenge: 'r' } }),
  'POST /api/auth/register/verify': json({ user: { name: 'octocat' } }),
});

describe('auth', () => {
  it('loads the auth state', async () => {
    mockFetch({ 'GET /api/auth/state': json(makeAuth()) });
    const { result } = hook(useAuthState);
    await waitFor(() => expect(result.current.data?.user?.name).toBe('octocat'));
  });

  it('registers a passkey', async () => {
    const spy = mockFetch(ceremonyRoutes());
    vi.mocked(startRegistration).mockResolvedValue({ id: 'cred' } as never);
    await expect(registerPasskey({ name: 'octocat' })).resolves.toEqual({
      user: { name: 'octocat' },
    });
    expect(requestBody(spy, 'POST /api/auth/register/options')).toEqual({ name: 'octocat' });
    expect(startRegistration).toHaveBeenCalledWith({ optionsJSON: { challenge: 'r' } });
    expect(requestBody(spy, 'POST /api/auth/register/verify')).toEqual({
      challenge_id: 'reg-1',
      credential: { id: 'cred' },
    });
  });

  it('signs in with a passkey', async () => {
    const spy = mockFetch(ceremonyRoutes());
    vi.mocked(startAuthentication).mockResolvedValue({ id: 'cred' } as never);
    await expect(signInWithPasskey()).resolves.toEqual({ user: { name: 'octocat' } });
    expect(startAuthentication).toHaveBeenCalledWith({ optionsJSON: { challenge: 'l' } });
    expect(requestBody(spy, 'POST /api/auth/login/verify')).toEqual({
      challenge_id: 'login-1',
      credential: { id: 'cred' },
    });
  });

  it('resets every query after registering', async () => {
    mockFetch(ceremonyRoutes());
    vi.mocked(startRegistration).mockResolvedValue({ id: 'cred' } as never);
    const { client, result } = hook(useRegister);
    const reset = vi.spyOn(client, 'resetQueries');
    await result.current.mutateAsync({ name: 'x' });
    expect(reset).toHaveBeenCalledTimes(1);
  });

  it('resets every query after signing in', async () => {
    mockFetch(ceremonyRoutes());
    vi.mocked(startAuthentication).mockResolvedValue({ id: 'cred' } as never);
    const { client, result } = hook(useSignIn);
    const reset = vi.spyOn(client, 'resetQueries');
    await result.current.mutateAsync();
    expect(reset).toHaveBeenCalledTimes(1);
  });

  it('signs out and resets every query', async () => {
    const spy = mockFetch({ 'POST /api/auth/logout': new Response(null, { status: 204 }) });
    const { client, result } = hook(useSignOut);
    const reset = vi.spyOn(client, 'resetQueries');
    await result.current.mutateAsync();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(reset).toHaveBeenCalledTimes(1);
  });

  it('lists passkeys', async () => {
    mockFetch({ 'GET /api/auth/credentials': json([{ id: 'a' }]) });
    const { result } = hook(usePasskeys);
    await waitFor(() => expect(result.current.data).toEqual([{ id: 'a' }]));
  });

  it('deletes a passkey and reloads the list', async () => {
    const spy = mockFetch({
      'DELETE /api/auth/credentials/a%2Fb': new Response(null, { status: 204 }),
    });
    const { client, result } = hook(useDeletePasskey);
    const invalidate = vi.spyOn(client, 'invalidateQueries');
    await result.current.mutateAsync('a/b');
    expect(spy).toHaveBeenCalledTimes(1);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.credentials });
  });

  it('adds a passkey to the signed-in account and reloads the list', async () => {
    const spy = mockFetch(ceremonyRoutes());
    vi.mocked(startRegistration).mockResolvedValue({ id: 'cred' } as never);
    const { client, result } = hook(useAddPasskey);
    const invalidate = vi.spyOn(client, 'invalidateQueries');
    await result.current.mutateAsync();
    expect(requestBody(spy, 'POST /api/auth/register/options')).toEqual({});
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.credentials });
  });

  it('disconnects GitHub and reloads the auth state', async () => {
    const spy = mockFetch({ 'DELETE /api/auth/github': new Response(null, { status: 204 }) });
    const { client, result } = hook(useDisconnectGitHub);
    const invalidate = vi.spyOn(client, 'invalidateQueries');
    await result.current.mutateAsync();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.auth });
  });

  it('navigates to the GitHub login endpoint', () => {
    const assign = vi.fn();
    vi.stubGlobal('location', { assign, origin: 'http://localhost:3000' });
    startGitHubSignIn();
    expect(assign).toHaveBeenCalledWith('http://localhost:3000/api/auth/github/login');
  });

  it('takes the callback error from the address and removes it', () => {
    window.history.replaceState(null, '', '/?auth_error=denied&tab=1');
    expect(takeAuthError()).toBe('denied');
    expect(window.location.search).toBe('?tab=1');
    expect(takeAuthError()).toBe('');
    expect(window.location.search).toBe('?tab=1');
  });
});
