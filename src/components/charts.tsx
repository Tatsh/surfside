'use client';

import Paper from '@mui/material/Paper';
import { useColorScheme } from '@mui/material/styles';
import Typography from '@mui/material/Typography';
import { BarChart } from '@mui/x-charts/BarChart';
import { LineChart } from '@mui/x-charts/LineChart';
import { PieChart } from '@mui/x-charts/PieChart';
import { ScatterChart } from '@mui/x-charts/ScatterChart';
import type { ReactNode } from 'react';

import { formatDuration, formatPercent } from '@/lib/format';
import type { DailyCI, HistogramBucket, RunDuration, Snapshot, WorkflowSummary } from '@/lib/types';

/** Reserved status colours. They are never used for categorical series. */
export const STATUS = { failure: '#d03b3b', other: '#8a8984', success: '#0ca30c' };

const CATEGORICAL = {
  dark: ['#3987e5', '#d95926', '#199e70', '#c98500', '#d55181', '#008300', '#9085e9', '#e66767'],
  light: ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#6250d6', '#e34948'],
};

export const useCategorical = () => {
  const { mode, systemMode } = useColorScheme();
  return CATEGORICAL[(mode === 'system' ? systemMode : mode) === 'dark' ? 'dark' : 'light'];
};

const HEIGHT = 260;

const outcomeOf = (conclusion: string): keyof typeof STATUS =>
  conclusion === 'success'
    ? 'success'
    : ['cancelled', 'neutral', 'skipped'].includes(conclusion)
      ? 'other'
      : 'failure';

export const ChartCard = ({
  children,
  subtitle,
  title,
}: {
  children: ReactNode;
  subtitle?: string;
  title: string;
}) => (
  <Paper sx={{ height: '100%', p: 2 }} variant="outlined">
    <Typography sx={{ fontWeight: 600 }}>{title}</Typography>
    {subtitle && (
      <Typography color="textSecondary" variant="caption">
        {subtitle}
      </Typography>
    )}
    {children}
  </Paper>
);

const shortDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });

/** Trailing seven-day success rate. It is steadier than the daily value. */
export const rollingRate = (daily: DailyCI[], window = 7): (number | null)[] =>
  daily.map((_day, i) => {
    const slice = daily.slice(Math.max(0, i - window + 1), i + 1);
    const success = slice.reduce((n, d) => n + d.success, 0);
    const decided = success + slice.reduce((n, d) => n + d.failure, 0);
    return decided ? success / decided : null;
  });

export const CIOutcomesChart = ({ daily }: { daily: DailyCI[] }) => (
  <BarChart
    borderRadius={4}
    dataset={daily as unknown as Record<string, number | string>[]}
    height={HEIGHT}
    series={[
      { color: STATUS.success, dataKey: 'success', label: 'Success', stack: 'runs' },
      { color: STATUS.failure, dataKey: 'failure', label: 'Failure', stack: 'runs' },
      { color: STATUS.other, dataKey: 'other', label: 'Cancelled or skipped', stack: 'runs' },
    ]}
    xAxis={[
      {
        dataKey: 'date',
        scaleType: 'band',
        tickLabelInterval: (_v, i) => i % 7 === 0,
        valueFormatter: shortDate,
      },
    ]}
  />
);

export const SuccessRateChart = ({ daily }: { daily: DailyCI[] }) => (
  <LineChart
    height={HEIGHT}
    hideLegend
    series={[
      {
        color: STATUS.success,
        connectNulls: true,
        data: rollingRate(daily),
        label: 'Success rate (7-day)',
        showMark: false,
        valueFormatter: (v) => formatPercent(v),
      },
    ]}
    xAxis={[
      {
        data: daily.map((d) => d.date),
        scaleType: 'point',
        tickLabelInterval: (_v, i) => i % 14 === 0,
        valueFormatter: shortDate,
      },
    ]}
    yAxis={[{ max: 1, min: 0, valueFormatter: (v: number) => formatPercent(v) }]}
  />
);

export const ConclusionPie = ({ counts }: { counts: Record<string, number> }) => {
  const colors = useCategorical();
  const entries = Object.entries(counts).sort(([a], [b]) => a.localeCompare(b));
  const color = (name: string, i: number) =>
    name === 'success'
      ? STATUS.success
      : name === 'failure'
        ? STATUS.failure
        : colors[i % colors.length];
  return (
    <PieChart
      height={HEIGHT}
      series={[
        {
          data: entries.map(([label, value], i) => ({
            color: color(label, i),
            id: label,
            label,
            value,
          })),
          innerRadius: 60,
          paddingAngle: 1,
        },
      ]}
    />
  );
};

export const WorkflowRateChart = ({ workflows }: { workflows: WorkflowSummary[] }) => (
  <BarChart
    borderRadius={4}
    dataset={workflows.map((w) => ({ name: w.name, rate: w.rate ?? 0 }))}
    height={Math.max(HEIGHT, workflows.length * 32)}
    hideLegend
    layout="horizontal"
    series={[
      {
        color: STATUS.success,
        dataKey: 'rate',
        label: 'Success rate',
        valueFormatter: (v) => formatPercent(v),
      },
    ]}
    xAxis={[{ max: 1, min: 0, valueFormatter: (v: number) => formatPercent(v) }]}
    yAxis={[{ dataKey: 'name', scaleType: 'band', width: 140 }]}
  />
);

export const DurationChart = ({ durations }: { durations: RunDuration[] }) => (
  <ScatterChart
    height={HEIGHT}
    series={(['success', 'failure', 'other'] as const).map((outcome) => ({
      color: STATUS[outcome],
      data: durations
        .filter((d) => outcomeOf(d.conclusion) === outcome)
        .map((d, i) => ({
          id: `${outcome}-${i}`,
          x: new Date(d.created_at).getTime(),
          y: d.seconds / 60,
        })),
      label: { failure: 'Failure', other: 'Cancelled or skipped', success: 'Success' }[outcome],
      markerSize: 4,
      valueFormatter: (v) => formatDuration(v.y * 60),
    }))}
    xAxis={[
      {
        scaleType: 'time',
        valueFormatter: (v: Date) =>
          v.toLocaleDateString(undefined, { day: 'numeric', month: 'short' }),
      },
    ]}
    yAxis={[{ label: 'minutes' }]}
  />
);

export const SnapshotChart = ({
  field,
  label,
  snapshots,
}: {
  field: keyof Omit<Snapshot, 'captured_at'>;
  label: string;
  snapshots: Snapshot[];
}) => {
  const colors = useCategorical();
  return (
    <LineChart
      height={180}
      hideLegend
      series={[
        {
          color: colors[0],
          curve: 'stepAfter',
          data: snapshots.map((s) => s[field]),
          label,
          showMark: false,
        },
      ]}
      xAxis={[{ data: snapshots.map((s) => new Date(s.captured_at)), scaleType: 'time' }]}
    />
  );
};

export const HistogramChart = ({
  buckets,
  label,
  width,
}: {
  buckets: HistogramBucket[];
  label: string;
  width: number;
}) => {
  const colors = useCategorical();
  return (
    <BarChart
      borderRadius={4}
      dataset={buckets.map((b) => ({ count: b.count, range: `${b.start}–${b.start + width}` }))}
      height={HEIGHT}
      hideLegend
      series={[{ color: colors[0], dataKey: 'count', label }]}
      xAxis={[{ dataKey: 'range', scaleType: 'band' }]}
    />
  );
};

/** Horizontal bars for counts per category. Categories past the eighth fold into Other. */
export const CountsChart = ({
  counts,
  label,
}: {
  counts: Record<string, number>;
  label: string;
}) => {
  const colors = useCategorical();
  const entries = Object.entries(counts).sort(([, a], [, b]) => b - a);
  const shown = entries.slice(0, 8);
  const rest = entries.slice(8).reduce((n, [, v]) => n + v, 0);
  const data = [...shown, ...(rest ? [['Other', rest] as [string, number]] : [])];
  return (
    <BarChart
      borderRadius={4}
      dataset={data.map(([name, value]) => ({ name, value }))}
      height={Math.max(HEIGHT, data.length * 30)}
      hideLegend
      layout="horizontal"
      series={[{ color: colors[0], dataKey: 'value', label }]}
      yAxis={[{ dataKey: 'name', scaleType: 'band', width: 110 }]}
    />
  );
};
