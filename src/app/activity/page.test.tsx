import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { chartCalls, chartsOf } from '@/test/charts';
import { json, makeEvent, makeProject, mockFetch, renderWithClient } from '@/test/utils';

import ActivityPage from './page';

vi.mock('@mui/x-charts/BarChart', async () => ({
  BarChart: (await import('@/test/charts')).fakeChart('BarChart'),
}));

const eventTypes = Array.from({ length: 9 }, (_v, i) => `Type${i}Event`);

beforeEach(() => {
  chartCalls.length = 0;
});

describe('ActivityPage', () => {
  it('shows skeletons until events load', () => {
    mockFetch({
      'GET /api/events?limit=100': () => new Promise<Response>(() => undefined),
      'GET /api/stats?days=30': () => new Promise<Response>(() => undefined),
    });
    renderWithClient(<ActivityPage />);
    expect(screen.getByText('Events per day')).toBeInTheDocument();
    expect(document.querySelector('.MuiSkeleton-rounded')).not.toBeNull();
    expect(chartsOf('BarChart')).toHaveLength(0);
  });

  it('lists events with their repositories and stacks event types per day', async () => {
    const day = Object.fromEntries([['date', '2026-11-04'], ...eventTypes.map((t) => [t, 1])]);
    mockFetch({
      'GET /api/events?limit=100': json([makeEvent()]),
      'GET /api/projects': json([makeProject({ full_name: 'owner/demo' })]),
      'GET /api/stats?days=30': json({ events_daily: [day] }),
    });
    renderWithClient(<ActivityPage />);
    expect(await screen.findByRole('link', { name: 'demo' })).toHaveAttribute(
      'href',
      '/project/?repo=owner%2Fdemo',
    );
    await screen.findByTestId('BarChart');
    const props = chartsOf('BarChart').at(-1)!;
    expect(props.dataset).toEqual([day]);
    expect(props.series.map((s: { label: string }) => s.label)).toEqual(
      eventTypes.slice(0, 8).map((t) => t.replace(/Event$/, '')),
    );
    expect(props.series[0]).toMatchObject({
      color: '#2a78d6',
      dataKey: 'Type0Event',
      stack: 'events',
    });
    expect([0, 3, 7].map((i) => props.xAxis[0].tickLabelInterval(null, i))).toEqual([
      true,
      false,
      true,
    ]);
  });

  it('draws an empty chart without daily data', async () => {
    mockFetch({
      'GET /api/events?limit=100': json([]),
      'GET /api/stats?days=30': json({ events_daily: [] }),
    });
    renderWithClient(<ActivityPage />);
    expect(await screen.findByText('No activity recorded yet.')).toBeInTheDocument();
    await screen.findByTestId('BarChart');
    expect(chartsOf('BarChart').at(-1)!.series).toEqual([]);
  });

  it('reports an event load failure', async () => {
    mockFetch({
      'GET /api/events?limit=100': json({ detail: 'Events unavailable' }, 500),
      'GET /api/stats?days=30': json({ events_daily: [] }),
    });
    renderWithClient(<ActivityPage />);
    expect(await screen.findByText('Events unavailable')).toBeInTheDocument();
  });
});
