import { describe, expect, it, vi } from 'vitest';

import { APIError, queryKeys } from './queries';
import { makeQueryClient } from './query-client';

describe('makeQueryClient', () => {
  it('uses the event stream defaults', () => {
    expect(makeQueryClient().getDefaultOptions().queries).toEqual({
      refetchInterval: 300_000,
      refetchOnWindowFocus: false,
      staleTime: 60_000,
    });
  });

  it.each([
    ['a 401 from a query', new APIError(401, 'Signed out'), 1],
    ['a 500 from a query', new APIError(500, 'Broken'), 0],
    ['a network error from a query', new Error('Offline'), 0],
  ])(
    'reloads the auth state after %s only when the session ended',
    async (_label, error, calls) => {
      const client = makeQueryClient();
      const invalidate = vi.spyOn(client, 'invalidateQueries');
      await client
        .query({ queryFn: () => Promise.reject(error), queryKey: ['thing'], retry: false })
        .catch(() => undefined);
      expect(invalidate.mock.calls).toEqual(Array(calls).fill([{ queryKey: queryKeys.auth }]));
    },
  );

  it('reloads the auth state after a 401 from a mutation', async () => {
    const client = makeQueryClient();
    const invalidate = vi.spyOn(client, 'invalidateQueries');
    await client
      .getMutationCache()
      .build(client, { mutationFn: () => Promise.reject(new APIError(401, 'Signed out')) })
      .execute(undefined)
      .catch(() => undefined);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.auth });
  });
});
