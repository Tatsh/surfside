import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useSearchParams } from 'next/navigation';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { ProjectDetail, ProjectStats, Workflow, WorkflowRun } from '@/lib/types';
import { chartCalls, chartsOf } from '@/test/charts';
import {
  json,
  makeEvent,
  makeProject,
  mockFetch,
  renderWithClient,
  requestBody,
  type Route,
} from '@/test/utils';

import ProjectPage from './page';

vi.mock('@mui/x-charts/BarChart', async () => ({
  BarChart: (await import('@/test/charts')).fakeChart('BarChart'),
}));
vi.mock('@mui/x-charts/LineChart', async () => ({
  LineChart: (await import('@/test/charts')).fakeChart('LineChart'),
}));
vi.mock('@mui/x-charts/PieChart', async () => ({
  PieChart: (await import('@/test/charts')).fakeChart('PieChart'),
}));
vi.mock('@mui/x-charts/ScatterChart', async () => ({
  ScatterChart: (await import('@/test/charts')).fakeChart('ScatterChart'),
}));

const run = (overrides: Partial<WorkflowRun>): WorkflowRun => ({
  actor: 'octocat',
  branch: 'master',
  commit_message: 'Fix things',
  conclusion: 'success',
  created_at: '2026-11-03T00:00:00Z',
  event: 'push',
  head_sha: 'abc',
  html_url: 'https://github.com/owner/demo/actions/runs/1',
  id: 1,
  name: 'QA',
  project_id: 1,
  run_attempt: 1,
  run_number: 41,
  run_started_at: '2026-11-03T00:00:00Z',
  status: 'completed',
  updated_at: '2026-11-03T00:02:05Z',
  workflow_id: 1,
  ...overrides,
});

const workflow = (overrides: Partial<Workflow>): Workflow => ({
  html_url: 'https://github.com/owner/demo/actions/workflows/qa.yml',
  id: 1,
  in_table: true,
  latest_run: run({}),
  name: 'QA',
  path: '.github/workflows/qa.yml',
  project_id: 1,
  state: 'active',
  ...overrides,
});

const detail = (overrides: Partial<ProjectDetail> = {}): ProjectDetail => ({
  events: [makeEvent()],
  project: makeProject({
    failing_workflows: [{ name: 'Tests', url: '' }],
    wiswa: {
      _overridden: ['pyproject', 'tests'],
      features: ['docs', 'man'],
      name: 'demo',
      strict: true,
      typed: false,
    },
    wiswa_raw: 'local x = 1;',
  }),
  recent_runs: [
    run({ id: 1 }),
    run({ conclusion: '', id: 2, name: 'Tests', run_number: 7, status: 'in_progress' }),
    run({ id: 3, run_started_at: null }),
    run({ id: 4, updated_at: null }),
  ],
  workflows: [
    workflow({ id: 1 }),
    workflow({
      id: 2,
      in_table: false,
      latest_run: run({ conclusion: '', run_number: 9, status: 'in_progress' }),
      name: 'Pages',
      state: 'disabled_manually',
    }),
    workflow({ id: 3, in_table: false, latest_run: null, name: 'Release' }),
  ],
  ...overrides,
});

const day = { date: '2026-11-04', failure: 1, other: 0, rate: 0.5, success: 1 };
const stats: ProjectStats = {
  conclusions: { success: 3 },
  daily: [day],
  durations: [],
  snapshots: [],
  workflows: [],
};

const setup = (routes: Record<string, Route> = {}, repo: string | null = 'owner/demo') => {
  vi.mocked(useSearchParams).mockReturnValue(
    new URLSearchParams(repo ? { repo } : {}) as unknown as ReturnType<typeof useSearchParams>,
  );
  const spy = mockFetch({
    'GET /api/projects/owner/demo': json(detail()),
    'GET /api/projects/owner/demo/stats?days=90': json(stats),
    'POST /api/refresh': json({ status: 'queued' }),
    ...routes,
  });
  renderWithClient(<ProjectPage />);
  return spy;
};

const ready = () => screen.findByRole('heading', { name: 'demo' });
const openTab = async (name: string | RegExp) => {
  await ready();
  await userEvent.click(screen.getByRole('tab', { name }));
};
const tile = (label: string) => screen.getByText(label).parentElement!;
const cell = (id: number, field: string) =>
  document.querySelector<HTMLElement>(`tr[data-id="${id}"] td[data-field="${field}"]`)!;

beforeEach(() => {
  chartCalls.length = 0;
});

describe('ProjectPage', () => {
  it('asks for a project when none is selected', () => {
    setup({}, null);
    expect(screen.getByText('No project selected.')).toBeInTheDocument();
  });

  it('shows a skeleton while loading', () => {
    setup({ 'GET /api/projects/owner/demo': () => new Promise<Response>(() => undefined) });
    expect(document.querySelector('.MuiSkeleton-rounded')).not.toBeNull();
  });

  it('reports a load failure', async () => {
    setup({ 'GET /api/projects/owner/demo': json({ detail: 'Not found' }, 404) });
    expect(await screen.findByText('Could not load owner/demo: Not found')).toBeInTheDocument();
  });

  it('shows the project header and tiles', async () => {
    vi.useFakeTimers({ now: Date.parse('2026-11-04T00:00:00Z'), toFake: ['Date'] });
    setup();
    await ready();
    expect(screen.getByText('A demo project')).toBeInTheDocument();
    for (const label of ['python', 'Python', 'MIT', 'cli']) {
      expect(screen.getByText(label, { selector: '.MuiChip-label' })).toBeInTheDocument();
    }
    expect(screen.getByRole('link', { name: 'GitHub' })).toHaveAttribute(
      'href',
      'https://github.com/owner/demo',
    );
    expect(tile('Score')).toHaveTextContent('Score10');
    expect(tile('Failing workflows')).toHaveTextContent('Failing workflows1');
    expect(tile('CI success (30 d)')).toHaveTextContent('90.0%');
    expect(tile('Coverage')).toHaveTextContent('Coverage95.4%');
    expect(tile('Latest release')).toHaveTextContent('Latest releasev1.0.02 commits since');
    expect(tile('Stars')).toHaveTextContent('Stars73 forks');
    expect(tile('Last push')).toHaveTextContent('Last push2 days agorefreshed yesterday');
  });

  it('shows placeholders for missing project details', async () => {
    const sparse = detail();
    sparse.project = makeProject({
      commits_since: 0,
      coverage: null,
      language: '',
      latest_tag: '',
    });
    setup({ 'GET /api/projects/owner/demo': json(sparse) });
    await ready();
    expect(tile('Coverage')).toHaveTextContent('Coveragen/a');
    expect(tile('Latest release')).toHaveTextContent(/^Latest releasen\/a$/);
    expect(screen.queryByText('Python', { selector: '.MuiChip-label' })).toBeNull();
  });

  it('refreshes the project', async () => {
    const spy = setup({ 'POST /api/refresh': () => new Promise<Response>(() => undefined) });
    await ready();
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Refresh' })).toBeDisabled());
    expect(requestBody(spy, 'POST /api/refresh')).toEqual({ name: 'demo' });
  });

  it('groups workflows with their latest runs on the CI tab', async () => {
    setup();
    await ready();
    const notInTable = screen.getByRole('heading', {
      name: 'Workflows not in the table',
    }).parentElement!;
    const inTable = screen.getByRole('heading', { name: 'QA and tests' }).parentElement!;
    expect(
      within(notInTable).getByText('.github/workflows/qa.yml · disabled manually'),
    ).toBeInTheDocument();
    expect(within(notInTable).getByRole('link', { name: /#9 in progress/ })).toBeInTheDocument();
    expect(within(notInTable).getByText('No runs on the default branch')).toBeInTheDocument();
    expect(within(notInTable).getByLabelText('no runs')).toBeInTheDocument();
    expect(within(inTable).getByRole('link', { name: 'QA' })).toHaveAttribute(
      'href',
      'https://github.com/owner/demo/actions/workflows/qa.yml',
    );
    expect(within(inTable).getByRole('link', { name: /#41 success/ })).toHaveAttribute(
      'href',
      'https://github.com/owner/demo/actions/runs/1',
    );
    expect(within(inTable).getByText('.github/workflows/qa.yml')).toBeInTheDocument();
  });

  it('reports a project without workflows', async () => {
    setup({ 'GET /api/projects/owner/demo': json(detail({ workflows: [] })) });
    await ready();
    expect(screen.getByText('No GitHub Actions workflows.')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'QA and tests' })).toBeNull();
  });

  it('lists recent runs with durations', async () => {
    setup();
    await openTab('Runs');
    expect(within(cell(1, 'conclusion')).getByLabelText('success')).toBeInTheDocument();
    expect(within(cell(2, 'conclusion')).getByLabelText('in progress')).toBeInTheDocument();
    expect(within(cell(1, 'name')).getByRole('link', { name: 'QA #41' })).toHaveAttribute(
      'href',
      'https://github.com/owner/demo/actions/runs/1',
    );
    expect(cell(1, 'duration')).toHaveTextContent('2m 5s');
    expect(cell(2, 'duration')).toHaveTextContent('n/a');
    expect(cell(3, 'duration')).toHaveTextContent('n/a');
    expect(cell(4, 'duration')).toHaveTextContent('n/a');
    expect(cell(1, 'created_at')).toHaveTextContent(/ago|yesterday/);
    expect(cell(1, 'commit_message')).toHaveTextContent('Fix things');
  });

  it('draws charts and switches the period', async () => {
    setup({
      'GET /api/projects/owner/demo/stats?days=30': () => new Promise<Response>(() => undefined),
    });
    await openTab('Charts');
    expect(await screen.findByText('CI outcomes')).toBeInTheDocument();
    for (const title of [
      'Conclusions',
      'CI success rate',
      'Success rate by workflow',
      'Run durations',
    ]) {
      expect(screen.getByText(title)).toBeInTheDocument();
    }
    expect(chartsOf('LineChart').map((p) => p.series[0].label)).toEqual(
      expect.arrayContaining([
        'Stars',
        'Open issues',
        'Open pull requests',
        'Commits since release',
      ]),
    );
    await userEvent.click(screen.getByRole('button', { name: '90 days' }));
    expect(screen.getByRole('button', { name: '90 days' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(screen.getByRole('button', { name: '30 days' }));
    expect(screen.getByRole('button', { name: '30 days' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByText('CI outcomes')).toBeInTheDocument();
  });

  it('shows a skeleton before the first stats arrive', async () => {
    setup({
      'GET /api/projects/owner/demo/stats?days=90': () => new Promise<Response>(() => undefined),
    });
    await openTab('Charts');
    expect(document.querySelector('.MuiSkeleton-rounded')).not.toBeNull();
    expect(screen.queryByText('CI outcomes')).toBeNull();
  });

  it('shows the Wiswa settings and their source', async () => {
    setup();
    await openTab('Wiswa');
    const rows = screen.getAllByRole('row').map((r) => r.textContent);
    expect(rows).toEqual([
      'SettingValue',
      'featuresdocsman',
      'namedemo',
      'stricttrue',
      'typedfalse',
      'overridden sectionspyproject, tests',
    ]);
    expect(screen.getByText('true')).toHaveClass('MuiChip-label');
    await userEvent.click(screen.getByRole('button', { name: 'Settings' }));
    expect(screen.getByRole('table')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Source' }));
    expect(screen.getByText('local x = 1;').tagName).toBe('PRE');
    expect(screen.queryByRole('table')).toBeNull();
  });

  it('omits overridden sections when there are none', async () => {
    const plain = detail();
    plain.project = makeProject({ wiswa: { _overridden: [], name: 'demo' }, wiswa_raw: '{}' });
    setup({ 'GET /api/projects/owner/demo': json(plain) });
    await openTab('Wiswa');
    expect(screen.getAllByRole('row').map((r) => r.textContent)).toEqual([
      'SettingValue',
      'namedemo',
    ]);
  });

  it('reports a project without a Wiswa file', async () => {
    const plain = detail();
    plain.project = makeProject();
    setup({ 'GET /api/projects/owner/demo': json(plain) });
    await openTab('Wiswa');
    expect(
      screen.getByText('This project does not have a .wiswa.jsonnet file.'),
    ).toBeInTheDocument();
  });

  it('lists project activity', async () => {
    setup();
    await openTab('Activity (1)');
    expect(screen.getByRole('link', { name: 'Pushed 2 commits' })).toBeInTheDocument();
  });
});
