'use client';

import {
  type PublicKeyCredentialCreationOptionsJSON,
  type PublicKeyCredentialRequestOptionsJSON,
  startAuthentication,
  startRegistration,
} from '@simplewebauthn/browser';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { queryKeys, request } from './queries';
import type { AuthState, Passkey } from './types';

interface Ceremony<T> {
  challenge_id: string;
  options: T;
}

export interface RegistrationInput {
  display_name?: string;
  name?: string;
  registration_token?: string;
}

export const useAuthState = () =>
  useQuery({
    queryFn: () => request<AuthState>('/auth/state'),
    queryKey: queryKeys.auth,
    refetchInterval: false,
  });

export const registerPasskey = async (input: RegistrationInput) => {
  const { challenge_id, options } = await request<Ceremony<PublicKeyCredentialCreationOptionsJSON>>(
    '/auth/register/options',
    { body: JSON.stringify(input), method: 'POST' },
  );
  const credential = await startRegistration({ optionsJSON: options });
  return request<Pick<AuthState, 'user'>>('/auth/register/verify', {
    body: JSON.stringify({ challenge_id, credential }),
    method: 'POST',
  });
};

export const signInWithPasskey = async () => {
  const { challenge_id, options } = await request<Ceremony<PublicKeyCredentialRequestOptionsJSON>>(
    '/auth/login/options',
    { method: 'POST' },
  );
  const credential = await startAuthentication({ optionsJSON: options });
  return request<Pick<AuthState, 'user'>>('/auth/login/verify', {
    body: JSON.stringify({ challenge_id, credential }),
    method: 'POST',
  });
};

/** After the session changes, every query reloads to match the signed-in user. */
const useResetQueries = () => {
  const client = useQueryClient();
  return () => client.resetQueries();
};

export const useRegister = () =>
  useMutation({ mutationFn: registerPasskey, onSuccess: useResetQueries() });

export const useSignIn = () =>
  useMutation({ mutationFn: signInWithPasskey, onSuccess: useResetQueries() });

export const useSignOut = () =>
  useMutation({
    mutationFn: () => request<undefined>('/auth/logout', { method: 'POST' }),
    onSuccess: useResetQueries(),
  });

export const usePasskeys = () =>
  useQuery({
    queryFn: () => request<Passkey[]>('/auth/credentials'),
    queryKey: queryKeys.credentials,
  });

export const useDeletePasskey = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      request<undefined>(`/auth/credentials/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    onSuccess: () => client.invalidateQueries({ queryKey: queryKeys.credentials }),
  });
};

/** Navigates the full page to GitHub. GitHub redirects to the server, and the server to the app. */
export const startGitHubSignIn = () => {
  window.location.assign(new URL('/api/auth/github/login', window.location.origin).href);
};

export const useDisconnectGitHub = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => request<undefined>('/auth/github', { method: 'DELETE' }),
    onSuccess: () => client.invalidateQueries({ queryKey: queryKeys.auth }),
  });
};

/** Reads and removes the `auth_error` query parameter set by the GitHub callback. */
export const takeAuthError = (): string => {
  const url = new URL(window.location.href);
  const error = url.searchParams.get('auth_error') ?? '';
  if (error) {
    url.searchParams.delete('auth_error');
    window.history.replaceState(null, '', url);
  }
  return error;
};

export const useAddPasskey = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => registerPasskey({}),
    onSuccess: () => client.invalidateQueries({ queryKey: queryKeys.credentials }),
  });
};
