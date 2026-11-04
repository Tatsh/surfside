import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { chartCalls, chartsOf } from '@/test/charts';
import { media, Wrapper, makeTestClient } from '@/test/utils';

import {
  ChartCard,
  CIOutcomesChart,
  ConclusionPie,
  CountsChart,
  DurationChart,
  HistogramChart,
  rollingRate,
  SnapshotChart,
  STATUS,
  SuccessRateChart,
  useCategorical,
  WorkflowRateChart,
} from './charts';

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

const LIGHT_BLUE = '#2a78d6';
const DARK_BLUE = '#3987e5';

const day = (date: string, success: number, failure: number, other = 0) => ({
  date,
  failure,
  other,
  rate: null,
  success,
});

const themed = (ui: React.ReactElement) =>
  render(ui, {
    wrapper: ({ children }) => <Wrapper client={makeTestClient()}>{children}</Wrapper>,
  });

const lastProps = (name: string) => chartsOf(name).at(-1)!;

beforeEach(() => {
  chartCalls.length = 0;
});

describe('ChartCard', () => {
  it('shows a title, an optional subtitle, and children', () => {
    const { rerender } = render(
      <ChartCard subtitle="Last week" title="Runs">
        <p>body</p>
      </ChartCard>,
    );
    expect(screen.getByText('Runs')).toBeInTheDocument();
    expect(screen.getByText('Last week')).toBeInTheDocument();
    expect(screen.getByText('body')).toBeInTheDocument();
    rerender(<ChartCard title="Runs">body</ChartCard>);
    expect(screen.queryByText('Last week')).not.toBeInTheDocument();
  });
});

describe('useCategorical', () => {
  const Probe = () => <span>{useCategorical()[0]}</span>;

  it('uses the light palette outside a theme', () => {
    render(<Probe />);
    expect(screen.getByText(LIGHT_BLUE)).toBeInTheDocument();
  });

  it('follows the system colour scheme', () => {
    media.prefersDark = true;
    themed(<Probe />);
    expect(screen.getByText(DARK_BLUE)).toBeInTheDocument();
  });

  it('uses the light palette when the system is light', () => {
    themed(<Probe />);
    expect(screen.getByText(LIGHT_BLUE)).toBeInTheDocument();
  });

  it('follows an explicit mode', () => {
    localStorage.setItem('mui-mode', 'dark');
    themed(<Probe />);
    expect(screen.getByText(DARK_BLUE)).toBeInTheDocument();
  });
});

describe('rollingRate', () => {
  it('computes the trailing success rate, skipping undecided windows', () => {
    const daily = [day('a', 0, 0, 3), day('b', 1, 1), day('c', 3, 0), day('d', 0, 0)];
    expect(rollingRate(daily)).toEqual([null, 0.5, 0.8, 0.8]);
    expect(rollingRate(daily, 2)).toEqual([null, 0.5, 0.8, 1]);
  });
});

describe('charts', () => {
  it('stacks CI outcomes per day with short date labels', () => {
    render(<CIOutcomesChart daily={[day('2026-11-04', 1, 2, 3)]} />);
    const props = lastProps('BarChart');
    expect(props.dataset).toEqual([day('2026-11-04', 1, 2, 3)]);
    expect(
      props.series.map((s: { dataKey: string; color: string }) => [s.dataKey, s.color]),
    ).toEqual([
      ['success', STATUS.success],
      ['failure', STATUS.failure],
      ['other', STATUS.other],
    ]);
    const [axis] = props.xAxis;
    expect([0, 1, 7].map((i) => axis.tickLabelInterval(null, i))).toEqual([true, false, true]);
    expect(axis.valueFormatter('2026-11-04')).toBe(
      new Date('2026-11-04T00:00:00').toLocaleDateString(undefined, {
        day: 'numeric',
        month: 'short',
      }),
    );
  });

  it('draws the rolling success rate', () => {
    render(<SuccessRateChart daily={[day('2026-11-03', 1, 1), day('2026-11-04', 1, 0)]} />);
    const props = lastProps('LineChart');
    const [series] = props.series;
    expect(series.data).toEqual([0.5, 2 / 3]);
    expect(series.valueFormatter(0.5)).toBe('50%');
    expect(props.xAxis[0].data).toEqual(['2026-11-03', '2026-11-04']);
    expect([0, 1, 14].map((i) => props.xAxis[0].tickLabelInterval(null, i))).toEqual([
      true,
      false,
      true,
    ]);
    expect(props.xAxis[0].valueFormatter('2026-11-04')).toMatch(/4/);
    expect(props.yAxis[0].valueFormatter(0.25)).toBe('25%');
  });

  it('colours conclusions by status, then by palette', () => {
    themed(<ConclusionPie counts={{ cancelled: 1, failure: 2, success: 3, timed_out: 4 }} />);
    expect(lastProps('PieChart').series[0].data).toEqual([
      { color: LIGHT_BLUE, id: 'cancelled', label: 'cancelled', value: 1 },
      { color: STATUS.failure, id: 'failure', label: 'failure', value: 2 },
      { color: STATUS.success, id: 'success', label: 'success', value: 3 },
      { color: '#eda100', id: 'timed_out', label: 'timed_out', value: 4 },
    ]);
  });

  it('wraps the palette for many conclusions', () => {
    const counts = Object.fromEntries(Array.from({ length: 9 }, (_v, i) => [`c${i}`, 1]));
    themed(<ConclusionPie counts={counts} />);
    expect(lastProps('PieChart').series[0].data.at(-1).color).toBe(LIGHT_BLUE);
  });

  it('draws success rates per workflow, sized to the workflow count', () => {
    const workflow = {
      average_seconds: 1,
      failure: 0,
      path: '',
      success: 1,
      total: 1,
      workflow_id: 1,
    };
    render(
      <WorkflowRateChart
        workflows={[
          { ...workflow, name: 'QA', rate: 0.75 },
          { ...workflow, name: 'Tests', rate: null },
        ]}
      />,
    );
    const props = lastProps('BarChart');
    expect(props.dataset).toEqual([
      { name: 'QA', rate: 0.75 },
      { name: 'Tests', rate: 0 },
    ]);
    expect(props.height).toBe(260);
    expect(props.series[0].valueFormatter(0.75)).toBe('75%');
    expect(props.xAxis[0].valueFormatter(1)).toBe('100%');
    render(
      <WorkflowRateChart
        workflows={Array.from({ length: 10 }, (_v, i) => ({ ...workflow, name: `w${i}`, rate: 1 }))}
      />,
    );
    expect(lastProps('BarChart').height).toBe(320);
  });

  it('plots run durations in minutes per outcome', () => {
    render(
      <DurationChart
        durations={[
          { conclusion: 'success', created_at: '2026-11-04T00:00:00Z', name: 'QA', seconds: 120 },
          { conclusion: 'failure', created_at: '2026-11-04T01:00:00Z', name: 'QA', seconds: 60 },
          { conclusion: 'skipped', created_at: '2026-11-04T02:00:00Z', name: 'QA', seconds: 30 },
          { conclusion: 'cancelled', created_at: '2026-11-04T03:00:00Z', name: 'QA', seconds: 90 },
        ]}
      />,
    );
    const props = lastProps('ScatterChart');
    expect(props.series.map((s: { data: unknown[]; label: string }) => [s.label, s.data])).toEqual([
      ['Success', [{ id: 'success-0', x: Date.parse('2026-11-04T00:00:00Z'), y: 2 }]],
      ['Failure', [{ id: 'failure-0', x: Date.parse('2026-11-04T01:00:00Z'), y: 1 }]],
      [
        'Cancelled or skipped',
        [
          { id: 'other-0', x: Date.parse('2026-11-04T02:00:00Z'), y: 0.5 },
          { id: 'other-1', x: Date.parse('2026-11-04T03:00:00Z'), y: 1.5 },
        ],
      ],
    ]);
    expect(props.series[0].valueFormatter({ x: 0, y: 2.5 })).toBe('2m 30s');
    const date = new Date('2026-11-04T00:00:00');
    expect(props.xAxis[0].valueFormatter(date)).toBe(
      date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' }),
    );
  });

  it('draws one snapshot field over time', () => {
    const snapshot = {
      captured_at: '2026-11-04T00:00:00Z',
      commits_since: null,
      coverage: null,
      forks: 0,
      open_issues: 3,
      open_pull_requests: 0,
      score: 0,
      stars: 9,
      watchers: 0,
    };
    themed(<SnapshotChart field="stars" label="Stars" snapshots={[snapshot]} />);
    const props = lastProps('LineChart');
    expect(props.series[0]).toMatchObject({ color: LIGHT_BLUE, data: [9], label: 'Stars' });
    expect(props.xAxis[0].data).toEqual([new Date('2026-11-04T00:00:00Z')]);
  });

  it('labels histogram buckets by range', () => {
    render(<HistogramChart buckets={[{ count: 2, start: 10 }]} label="Projects" width={10} />);
    const props = lastProps('BarChart');
    expect(props.dataset).toEqual([{ count: 2, range: '10–20' }]);
    expect(props.series[0].label).toBe('Projects');
  });

  it('folds categories past the eighth into Other', () => {
    const counts = Object.fromEntries(Array.from({ length: 10 }, (_v, i) => [`k${i}`, 10 - i]));
    render(<CountsChart counts={counts} label="Projects" />);
    const props = lastProps('BarChart');
    expect(props.dataset).toHaveLength(9);
    expect(props.dataset[0]).toEqual({ name: 'k0', value: 10 });
    expect(props.dataset.at(-1)).toEqual({ name: 'Other', value: 3 });
    expect(props.height).toBe(270);
    render(<CountsChart counts={{ a: 1, b: 2 }} label="Projects" />);
    expect(lastProps('BarChart').dataset).toEqual([
      { name: 'b', value: 2 },
      { name: 'a', value: 1 },
    ]);
    expect(lastProps('BarChart').height).toBe(260);
  });
});
