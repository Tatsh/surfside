'use client';

import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query';

import type {
  ActivityEvent,
  GlobalStats,
  Project,
  ProjectDetail,
  ProjectStats,
  RefreshStatus,
} from './types';

export class APIError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set('Content-Type', 'application/json');
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
    const detail = typeof body.detail === 'string' ? body.detail : response.statusText;
    throw new APIError(response.status, detail || `HTTP ${response.status}`);
  }
  return (response.status === 204 ? undefined : ((await response.json()) as unknown)) as T;
}

export const queryKeys = {
  auth: ['auth'] as const,
  credentials: ['credentials'] as const,
  events: (repo?: string) => ['events', repo ?? null] as const,
  eventsAll: ['events'] as const,
  project: (fullName: string) => ['project', fullName] as const,
  projects: ['projects'] as const,
  projectStats: (fullName: string, days: number) => ['project-stats', fullName, days] as const,
  stats: (days: number) => ['stats', days] as const,
  statsAll: ['stats'] as const,
  status: ['status'] as const,
};

export const useProjects = () =>
  useQuery({ queryFn: () => request<Project[]>('/projects'), queryKey: queryKeys.projects });

export const useProject = (fullName: string) =>
  useQuery({
    enabled: fullName.includes('/'),
    queryFn: () => request<ProjectDetail>(`/projects/${fullName}`),
    queryKey: queryKeys.project(fullName),
  });

export const useProjectStats = (fullName: string, days: number) =>
  useQuery({
    enabled: fullName.includes('/'),
    placeholderData: keepPreviousData,
    queryFn: () => request<ProjectStats>(`/projects/${fullName}/stats?days=${days}`),
    queryKey: queryKeys.projectStats(fullName, days),
  });

export const useStats = (days: number) =>
  useQuery({
    placeholderData: keepPreviousData,
    queryFn: () => request<GlobalStats>(`/stats?days=${days}`),
    queryKey: queryKeys.stats(days),
  });

export const useEvents = (repo?: string) =>
  useQuery({
    queryFn: () =>
      request<ActivityEvent[]>(
        `/events?limit=100${repo ? `&repo=${encodeURIComponent(repo)}` : ''}`,
      ),
    queryKey: queryKeys.events(repo),
  });

export const useStatus = () =>
  useQuery({ queryFn: () => request<RefreshStatus>('/status'), queryKey: queryKeys.status });

export const useRefresh = () =>
  useMutation({
    mutationFn: (name?: string) =>
      request<{ status: string }>('/refresh', { body: JSON.stringify({ name }), method: 'POST' }),
  });

export const useInstallWebhooks = () =>
  useMutation({
    mutationFn: (force: boolean) =>
      request<Record<string, number>>('/webhooks/install', {
        body: JSON.stringify({ force }),
        method: 'POST',
      }),
  });

export const previewUrl = (fullName: string, version: string) =>
  `/api/projects/${fullName}/preview.png?v=${encodeURIComponent(version)}`;
