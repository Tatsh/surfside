import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query';

import { APIError, queryKeys } from './queries';

/** Creates the query client. A 401 from any request means the session ended. */
export const makeQueryClient = () => {
  const onError = (error: Error) => {
    if (error instanceof APIError && error.status === 401) {
      void client.invalidateQueries({ queryKey: queryKeys.auth });
    }
  };
  // Periodic refetching is only a fallback because fresh data arrives through the event stream.
  const client: QueryClient = new QueryClient({
    defaultOptions: {
      queries: { refetchInterval: 5 * 60_000, refetchOnWindowFocus: false, staleTime: 60_000 },
    },
    mutationCache: new MutationCache({ onError }),
    queryCache: new QueryCache({ onError }),
  });
  return client;
};
