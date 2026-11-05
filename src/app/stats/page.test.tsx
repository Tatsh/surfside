import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { GlobalStats } from '@/lib/types';
import { chartCalls, chartsOf } from '@/test/charts';
import { json, mockFetch, renderWithClient } from '@/test/utils';

import StatsPage from './page';

vi.mock('@mui/x-charts/BarChart', async () => ({
  BarChart: (await import('@/test/charts')).fakeChart('BarChart'),
}));
vi.mock('@mui/x-charts/LineChart', async () => ({
  LineChart: (await import('@/test/charts')).fakeChart('LineChart'),
}));
vi.mock('@mui/x-charts/PieChart', async () => ({
  PieChart: (await import('@/test/charts')).fakeChart('PieChart'),
}));

const stats = (runs: number): GlobalStats => ({
  conclusions: { failure: 1, success: 4 },
  coverage_histogram: [{ count: 3, start: 90 }],
  daily: [{ date: '2026-11-04', failure: 1, other: 0, rate: 0.8, success: 4 }],
  events_daily: [],
  languages: { Python: 5 },
  licenses: { MIT: 5 },
  project_rates: [{ failures: 2, full_name: 'owner/flaky', rate: 0.5, runs: 4 }],
  project_types: { python: 5 },
  score_histogram: [{ count: 5, start: 0 }],
  totals: {
    failing_projects: 1,
    open_issues: 8,
    open_pull_requests: 2,
    projects: 5,
    runs,
    stars: 40,
  },
});

const tile = (label: string) => screen.getByText(label).parentElement!;

beforeEach(() => {
  chartCalls.length = 0;
});

describe('StatsPage', () => {
  it('shows a skeleton while loading', () => {
    mockFetch({ 'GET /api/stats?days=90': () => new Promise<Response>(() => undefined) });
    renderWithClient(<StatsPage />);
    expect(document.querySelector('.MuiSkeleton-rounded')).not.toBeNull();
    expect(screen.queryByText('CI outcomes')).toBeNull();
  });

  it('shows totals, the least reliable projects, and every chart', async () => {
    mockFetch({ 'GET /api/stats?days=90': json(stats(12)) });
    renderWithClient(<StatsPage />);
    expect(await screen.findByText('Workflow runs (90 d)')).toBeInTheDocument();
    expect(tile('Projects')).toHaveTextContent('Projects5');
    expect(tile('Failing projects')).toHaveTextContent('Failing projects1');
    expect(tile('Workflow runs (90 d)')).toHaveTextContent('12');
    expect(tile('Stars')).toHaveTextContent('Stars40');
    expect(screen.getByRole('link', { name: 'flaky' })).toHaveAttribute(
      'href',
      '/project/?repo=owner%2Fflaky',
    );
    expect(screen.getByRole('row', { name: /flaky/ })).toHaveTextContent('flaky50.0%24');
    for (const title of [
      'Project types',
      'Languages',
      'Licenses',
      'Score distribution',
      'Coverage distribution',
    ]) {
      expect(screen.getByText(title)).toBeInTheDocument();
    }
    expect(chartsOf('BarChart').map((p) => p.dataset)).toEqual(
      expect.arrayContaining([
        [{ name: 'python', value: 5 }],
        [{ name: 'Python', value: 5 }],
        [{ name: 'MIT', value: 5 }],
        [{ count: 5, range: '0–10' }],
        [{ count: 3, range: '90–100' }],
      ]),
    );
  });

  it('switches the period and keeps it when clicked again', async () => {
    mockFetch({
      'GET /api/stats?days=7': json(stats(3)),
      'GET /api/stats?days=90': json(stats(12)),
    });
    renderWithClient(<StatsPage />);
    await screen.findByText('Workflow runs (90 d)');
    await userEvent.click(screen.getByRole('button', { name: '7 days' }));
    expect(await screen.findByText('Workflow runs (7 d)')).toBeInTheDocument();
    expect(await screen.findByText('3')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: '7 days' }));
    expect(screen.getByRole('button', { name: '7 days' })).toHaveAttribute('aria-pressed', 'true');
  });
});
