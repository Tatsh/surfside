import { ThemeProvider } from '@mui/material/styles';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, renderHook } from '@testing-library/react';
import type { ReactElement, ReactNode } from 'react';
import { vi } from 'vitest';

import { theme } from '@/lib/theme';
import type { ActivityEvent, AuthState, Project, RefreshStatus } from '@/lib/types';

/** Value reported by the fake `matchMedia` for `prefers-color-scheme: dark`. */
export const media = { prefersDark: false };

type Listener = (message: MessageEvent<string>) => void;

/** Controllable stand-in for the browser `EventSource`. */
export class FakeEventSource {
  static readonly CLOSED = 2;
  static readonly CONNECTING = 0;
  static instances: FakeEventSource[] = [];
  static readonly OPEN = 1;
  close = vi.fn(() => {
    this.readyState = FakeEventSource.CLOSED;
  });
  listeners = new Map<string, Listener[]>();
  onerror: (() => void) | null = null;
  onopen: (() => void) | null = null;
  readyState = FakeEventSource.CONNECTING;

  constructor(public url: string) {
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: Listener) {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), listener]);
  }

  emit(type: string, data: unknown) {
    for (const listener of this.listeners.get(type) ?? []) {
      listener(new MessageEvent(type, { data: JSON.stringify(data) }));
    }
  }

  error(readyState: number) {
    this.readyState = readyState;
    this.onerror?.();
  }

  open() {
    this.readyState = FakeEventSource.OPEN;
    this.onopen?.();
  }
}

export const latestEventSource = () => {
  const source = FakeEventSource.instances.at(-1);
  if (!source) {
    throw new Error('No EventSource was created.');
  }
  return source;
};

export const json = (body: unknown, status = 200, statusText = '') =>
  new Response(JSON.stringify(body), {
    headers: { 'Content-Type': 'application/json' },
    status,
    statusText,
  });

/** A response whose body streams `chunks` one at a time. */
export const streamResponse = (chunks: string[]) => {
  const encoder = new TextEncoder();
  return new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        for (const chunk of chunks) {
          controller.enqueue(encoder.encode(chunk));
        }
        controller.close();
      },
    }),
    { status: 200 },
  );
};

export type Route = Response | ((init: RequestInit | undefined) => Promise<Response> | Response);

/**
 * Replaces `fetch` with a router keyed by `METHOD /path?query`. Unknown routes respond with 404.
 * A `Response` route is cloned for each request; a function route is called for each request.
 */
export const mockFetch = (routes: Record<string, Route>) =>
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const key = `${init?.method ?? 'GET'} ${input as string}`;
    const route = routes[key];
    if (!route) {
      return json({ detail: `No route for ${key}` }, 404);
    }
    return route instanceof Response ? route.clone() : route(init);
  });

/** Parses the JSON body of the `index`th call to the mocked `fetch` matching `key`. */
export const requestBody = (spy: ReturnType<typeof mockFetch>, key: string, index = 0) => {
  const calls = spy.mock.calls.filter(
    ([url, init]) => `${init?.method ?? 'GET'} ${url as string}` === key,
  );
  return JSON.parse(calls[index]![1]!.body as string);
};

export const makeTestClient = () =>
  new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } });

export const Wrapper = ({ children, client }: { children: ReactNode; client: QueryClient }) => (
  <QueryClientProvider client={client}>
    <ThemeProvider defaultMode="system" theme={theme}>
      {children}
    </ThemeProvider>
  </QueryClientProvider>
);

export const renderWithClient = (ui: ReactElement, client = makeTestClient()) => ({
  client,
  ...render(ui, { wrapper: ({ children }) => <Wrapper client={client}>{children}</Wrapper> }),
});

export const renderHookWithClient = <T,>(fn: () => T, client = makeTestClient()) => ({
  client,
  ...renderHook(fn, { wrapper: ({ children }) => <Wrapper client={client}>{children}</Wrapper> }),
});

export const makeProject = (overrides: Partial<Project> = {}): Project => ({
  archived: false,
  avatar_url: '',
  commits_since: 2,
  coverage: 95.4,
  created_at: '2020-01-01T00:00:00Z',
  default_branch: 'master',
  description: 'A demo project',
  docs_url: 'https://docs.example.com',
  failing_workflows: [],
  forks: 3,
  full_name: 'owner/demo',
  gathered_at: '2026-11-03T00:00:00Z',
  has_man_page: true,
  has_pages: true,
  has_qa: true,
  has_tags: true,
  has_tests: true,
  homepage: '',
  html_url: 'https://github.com/owner/demo',
  id: 1,
  is_python: true,
  language: 'Python',
  last_run_at: '2026-11-01T00:00:00Z',
  latest_release_date: '2026-10-01T00:00:00Z',
  latest_release_has_release: true,
  latest_tag: 'v1.0.0',
  license: 'MIT',
  name: 'demo',
  open_issues: 4,
  open_pull_requests: 1,
  owner: 'owner',
  pages_in_ci: true,
  project_type: 'python',
  provider_type: 'github',
  pushed_at: '2026-11-02T00:00:00Z',
  qa_conclusion: 'success',
  refreshed_at: '2026-11-03T00:00:00Z',
  score: 10,
  size: 120,
  stars: 7,
  stubs_only: false,
  success_rate_30d: 0.9,
  tests_conclusion: 'failure',
  topics: ['cli'],
  watchers: 5,
  wiswa: {},
  ...overrides,
});

export const makeEvent = (overrides: Partial<ActivityEvent> = {}): ActivityEvent => ({
  actor: 'octocat',
  created_at: '2026-11-03T00:00:00Z',
  id: 'event-1',
  repo_full_name: 'owner/demo',
  source: 'poll',
  summary: 'Pushed 2 commits',
  type: 'PushEvent',
  url: 'https://github.com/owner/demo/commit/abc',
  ...overrides,
});

export const makeStatus = (overrides: Partial<RefreshStatus> = {}): RefreshStatus => ({
  events_last_polled_at: null,
  last_error: '',
  last_finished_at: null,
  last_started_at: null,
  projects_refreshed: 0,
  rate_limit_remaining: null,
  running: false,
  ...overrides,
});

export const makeAuth = (overrides: Partial<AuthState> = {}): AuthState => ({
  first_user: false,
  github_oauth: false,
  registration_open: false,
  user: { display_name: 'Octo Cat', github_login: null, id: 1, name: 'octocat' },
  ...overrides,
});
