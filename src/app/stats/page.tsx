'use client';

import Grid from '@mui/material/Grid';
import MuiLink from '@mui/material/Link';
import Paper from '@mui/material/Paper';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Typography from '@mui/material/Typography';
import Link from 'next/link';
import { useState } from 'react';

import {
  ChartCard,
  CIOutcomesChart,
  ConclusionPie,
  CountsChart,
  HistogramChart,
  SuccessRateChart,
} from '@/components/charts';
import StatTiles from '@/components/StatTiles';
import { formatPercent } from '@/lib/format';
import { projectHref } from '@/lib/links';
import { useStats } from '@/lib/queries';

export default function StatsPage() {
  const [days, setDays] = useState(90);
  const { data: stats } = useStats(days);
  return (
    <Stack spacing={2}>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <Typography variant="h5">Stats</Typography>
        <ToggleButtonGroup
          exclusive
          onChange={(_e, v: number | null) => v && setDays(v)}
          size="small"
          value={days}
        >
          {[7, 30, 90, 180, 365].map((d) => (
            <ToggleButton key={d} value={d}>
              {d} days
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Stack>
      {!stats ? (
        <Skeleton height={500} variant="rounded" />
      ) : (
        <>
          <StatTiles
            tiles={[
              { label: 'Projects', value: stats.totals.projects },
              { label: 'Failing projects', tone: 'error', value: stats.totals.failing_projects },
              { label: `Workflow runs (${days} d)`, value: stats.totals.runs },
              { label: 'Open issues', value: stats.totals.open_issues },
              { label: 'Open pull requests', value: stats.totals.open_pull_requests },
              { label: 'Stars', value: stats.totals.stars },
            ]}
          />
          <Grid container spacing={2}>
            <Grid size={{ md: 8, xs: 12 }}>
              <ChartCard subtitle="Completed runs per day across every project" title="CI outcomes">
                <CIOutcomesChart daily={stats.daily} />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 4, xs: 12 }}>
              <ChartCard title="Conclusions">
                <ConclusionPie counts={stats.conclusions} />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 6, xs: 12 }}>
              <ChartCard
                subtitle="Trailing seven days, excluding cancelled and skipped runs"
                title="CI success rate"
              >
                <SuccessRateChart daily={stats.daily} />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 6, xs: 12 }}>
              <ChartCard subtitle="Lowest success rate first" title="Least reliable projects">
                <Paper sx={{ maxHeight: 260, mt: 1, overflow: 'auto' }} variant="outlined">
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell>Project</TableCell>
                        <TableCell align="right">Success</TableCell>
                        <TableCell align="right">Failures</TableCell>
                        <TableCell align="right">Runs</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {stats.project_rates.map((r) => (
                        <TableRow key={r.full_name}>
                          <TableCell>
                            <MuiLink component={Link} href={projectHref(r.full_name)}>
                              {r.full_name.split('/')[1]}
                            </MuiLink>
                          </TableCell>
                          <TableCell align="right">{formatPercent(r.rate, 1)}</TableCell>
                          <TableCell align="right">{r.failures}</TableCell>
                          <TableCell align="right">{r.runs}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Paper>
              </ChartCard>
            </Grid>
            <Grid size={{ md: 4, xs: 12 }}>
              <ChartCard title="Project types">
                <CountsChart counts={stats.project_types} label="Projects" />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 4, xs: 12 }}>
              <ChartCard title="Languages">
                <CountsChart counts={stats.languages} label="Projects" />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 4, xs: 12 }}>
              <ChartCard title="Licenses">
                <CountsChart counts={stats.licenses} label="Projects" />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 6, xs: 12 }}>
              <ChartCard title="Score distribution">
                <HistogramChart buckets={stats.score_histogram} label="Projects" width={10} />
              </ChartCard>
            </Grid>
            <Grid size={{ md: 6, xs: 12 }}>
              <ChartCard subtitle="Projects with Coveralls data" title="Coverage distribution">
                <HistogramChart buckets={stats.coverage_histogram} label="Projects" width={10} />
              </ChartCard>
            </Grid>
          </Grid>
        </>
      )}
    </Stack>
  );
}
