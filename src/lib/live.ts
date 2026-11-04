'use client';

import { type QueryClient, type QueryKey, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { queryKeys } from './queries';
import { useUIStore } from './store';
import type { ActivityEvent, Project, RefreshStatus } from './types';

export const upsertProject = (projects: Project[] | undefined, project: Project): Project[] => {
  const others = (projects ?? []).filter((p) => p.full_name !== project.full_name);
  return [...others, project].sort((a, b) => b.score - a.score);
};

/** Collects query keys and invalidates them together after a quiet period. */
const createBatchedInvalidator = (client: QueryClient, delay: number) => {
  const pending = new Map<string, QueryKey>();
  let timer: ReturnType<typeof setTimeout> | undefined;
  return {
    cancel: () => clearTimeout(timer),
    queue: (...keys: QueryKey[]) => {
      for (const key of keys) {
        pending.set(JSON.stringify(key), key);
      }
      clearTimeout(timer);
      timer = setTimeout(() => {
        for (const key of pending.values()) {
          void client.invalidateQueries({ queryKey: key });
        }
        pending.clear();
      }, delay);
    },
  };
};

/** Subscribes to the server event stream and applies messages to the query cache. */
export const useLiveUpdates = () => {
  const client = useQueryClient();
  const setConnection = useUIStore((s) => s.setConnection);

  useEffect(() => {
    const invalidator = createBatchedInvalidator(client, 1500);
    const source = new EventSource('/api/stream');
    source.onopen = () => {
      setConnection('open');
      // Refetch projects, status, and events missed while disconnected.
      invalidator.queue(queryKeys.projects, queryKeys.status, queryKeys.eventsAll);
    };
    source.onerror = () =>
      setConnection(source.readyState === EventSource.CLOSED ? 'closed' : 'connecting');
    source.addEventListener('project', (message: MessageEvent<string>) => {
      const project = JSON.parse(message.data) as Project;
      client.setQueryData<Project[]>(queryKeys.projects, (old) => upsertProject(old, project));
      invalidator.queue(
        queryKeys.project(project.full_name),
        ['project-stats', project.full_name],
        queryKeys.statsAll,
      );
    });
    source.addEventListener('event', (message: MessageEvent<string>) => {
      const event = JSON.parse(message.data) as ActivityEvent;
      client.setQueryData<ActivityEvent[]>(queryKeys.events(), (old) =>
        [event, ...(old ?? [])].slice(0, 100),
      );
      if (event.repo_full_name) {
        invalidator.queue(queryKeys.events(event.repo_full_name));
      }
    });
    source.addEventListener('status', (message: MessageEvent<string>) => {
      const status = JSON.parse(message.data) as RefreshStatus;
      client.setQueryData<RefreshStatus>(queryKeys.status, (old) => ({ ...old, ...status }));
    });
    return () => {
      invalidator.cancel();
      source.close();
      setConnection('closed');
    };
  }, [client, setConnection]);
};
