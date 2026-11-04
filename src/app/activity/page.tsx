'use client';

import Alert from '@mui/material/Alert';
import Grid from '@mui/material/Grid';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { BarChart } from '@mui/x-charts/BarChart';

import { ChartCard, useCategorical } from '@/components/charts';
import EventList from '@/components/EventList';
import { useEvents, useStats } from '@/lib/queries';

export default function ActivityPage() {
  const colors = useCategorical();
  const { data: events, error } = useEvents();
  const { data: stats } = useStats(30);
  const types = Object.keys(stats?.events_daily[0] ?? {})
    .filter((k) => k !== 'date')
    .sort();
  return (
    <Stack spacing={2}>
      <Typography variant="h5">Activity</Typography>
      <Grid container spacing={2}>
        <Grid size={{ md: 5, xs: 12 }}>
          {error && <Alert severity="error">{error.message}</Alert>}
          {events ? (
            <EventList events={events} showRepo />
          ) : (
            <Skeleton height={400} variant="rounded" />
          )}
        </Grid>
        <Grid size={{ md: 7, xs: 12 }}>
          <ChartCard
            subtitle="Last 30 days. Types past the eighth are not shown."
            title="Events per day"
          >
            {stats && (
              <BarChart
                dataset={stats.events_daily}
                height={320}
                series={types.slice(0, 8).map((t, i) => ({
                  color: colors[i],
                  dataKey: t,
                  label: t.replace(/Event$/, ''),
                  stack: 'events',
                }))}
                xAxis={[
                  { dataKey: 'date', scaleType: 'band', tickLabelInterval: (_v, i) => i % 7 === 0 },
                ]}
              />
            )}
          </ChartCard>
        </Grid>
      </Grid>
    </Stack>
  );
}
