'use client';

import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Grid from '@mui/material/Grid';
import MuiLink from '@mui/material/Link';
import Paper from '@mui/material/Paper';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Tabs from '@mui/material/Tabs';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Typography from '@mui/material/Typography';
import { DataGrid, type GridColDef } from '@mui/x-data-grid';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';

import {
  ChartCard,
  CIOutcomesChart,
  ConclusionPie,
  DurationChart,
  SnapshotChart,
  SuccessRateChart,
  WorkflowRateChart,
} from '@/components/charts';
import EventList from '@/components/EventList';
import { ConclusionIcon } from '@/components/HealthIcon';
import ProjectAvatar from '@/components/ProjectAvatar';
import StatTiles from '@/components/StatTiles';
import { formatDuration, formatPercent, relativeTime } from '@/lib/format';
import { useProject, useProjectStats, useRefresh } from '@/lib/queries';
import type { Project, Workflow, WorkflowRun } from '@/lib/types';

const runDuration = (run: WorkflowRun) =>
  run.status === 'completed' && run.run_started_at && run.updated_at
    ? (new Date(run.updated_at).getTime() - new Date(run.run_started_at).getTime()) / 1000
    : null;

const RUN_COLUMNS: GridColDef<WorkflowRun>[] = [
  {
    field: 'conclusion',
    headerName: '',
    renderCell: ({ row }) => <ConclusionIcon conclusion={row.conclusion} status={row.status} />,
    width: 50,
  },
  {
    field: 'name',
    flex: 1,
    headerName: 'Workflow',
    minWidth: 160,
    renderCell: ({ row }) => (
      <MuiLink href={row.html_url} rel="noreferrer" target="_blank">
        {row.name} #{row.run_number}
      </MuiLink>
    ),
  },
  { field: 'commit_message', flex: 2, headerName: 'Commit', minWidth: 200 },
  { field: 'branch', headerName: 'Branch', width: 130 },
  { field: 'event', headerName: 'Event', width: 120 },
  { field: 'actor', headerName: 'Actor', width: 120 },
  {
    field: 'duration',
    headerName: 'Duration',
    renderCell: ({ row }) => formatDuration(runDuration(row)),
    valueGetter: (_v, row) => runDuration(row),
    width: 100,
  },
  {
    field: 'created_at',
    headerName: 'Started',
    renderCell: ({ value }) => relativeTime(value as string),
    width: 130,
  },
];

const WorkflowCard = ({ workflow }: { workflow: Workflow }) => {
  const run = workflow.latest_run;
  return (
    <Paper sx={{ height: '100%', p: 1.5 }} variant="outlined">
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <ConclusionIcon conclusion={run?.conclusion ?? ''} status={run?.status} />
        <MuiLink
          href={workflow.html_url}
          noWrap
          rel="noreferrer"
          sx={{ fontWeight: 600 }}
          target="_blank"
          underline="hover"
        >
          {workflow.name}
        </MuiLink>
      </Stack>
      <Typography color="textSecondary" component="div" noWrap variant="caption">
        {workflow.path}
        {workflow.state !== 'active' ? ` · ${workflow.state.replaceAll('_', ' ')}` : ''}
      </Typography>
      <Typography variant="body2">
        {run ? (
          <MuiLink href={run.html_url} rel="noreferrer" target="_blank">
            #{run.run_number}{' '}
            {run.status === 'completed' ? run.conclusion : run.status.replace('_', ' ')}{' '}
            {relativeTime(run.created_at)}
          </MuiLink>
        ) : (
          'No runs on the default branch'
        )}
      </Typography>
    </Paper>
  );
};

const WorkflowSection = ({ title, workflows }: { title: string; workflows: Workflow[] }) =>
  workflows.length ? (
    <Box>
      <Typography gutterBottom variant="h6">
        {title}
      </Typography>
      <Grid container spacing={1.5}>
        {workflows.map((w) => (
          <Grid key={w.id} size={{ lg: 3, md: 4, sm: 6, xs: 12 }}>
            <WorkflowCard workflow={w} />
          </Grid>
        ))}
      </Grid>
    </Box>
  ) : null;

const WiswaSettings = ({ project }: { project: Project }) => {
  const [raw, setRaw] = useState(false);
  const { _overridden: overridden, ...settings } = project.wiswa as Record<string, unknown> & {
    _overridden?: string[];
  };
  if (!project.wiswa_raw) {
    return <Alert severity="info">This project does not have a .wiswa.jsonnet file.</Alert>;
  }
  return (
    <Stack spacing={1}>
      <ToggleButtonGroup
        exclusive
        onChange={(_e, v: boolean | null) => v !== null && setRaw(v)}
        size="small"
        value={raw}
      >
        <ToggleButton value={false}>Settings</ToggleButton>
        <ToggleButton value>Source</ToggleButton>
      </ToggleButtonGroup>
      {raw ? (
        <Paper
          component="pre"
          sx={{ fontSize: 13, m: 0, overflow: 'auto', p: 2 }}
          variant="outlined"
        >
          {project.wiswa_raw}
        </Paper>
      ) : (
        <Paper variant="outlined">
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Setting</TableCell>
                <TableCell>Value</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {Object.entries(settings)
                .sort(([a], [b]) => a.localeCompare(b))
                .map(([key, value]) => (
                  <TableRow key={key}>
                    <TableCell sx={{ fontFamily: 'monospace' }}>{key}</TableCell>
                    <TableCell>
                      {typeof value === 'boolean' ? (
                        <Chip
                          color={value ? 'success' : 'default'}
                          label={String(value)}
                          size="small"
                        />
                      ) : Array.isArray(value) ? (
                        <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 0.5 }}>
                          {value.map((v) => (
                            <Chip
                              key={String(v)}
                              label={String(v)}
                              size="small"
                              variant="outlined"
                            />
                          ))}
                        </Stack>
                      ) : (
                        String(value)
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              {overridden?.length ? (
                <TableRow>
                  <TableCell sx={{ fontFamily: 'monospace' }}>overridden sections</TableCell>
                  <TableCell>{overridden.join(', ')}</TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </Paper>
      )}
    </Stack>
  );
};

const ProjectCharts = ({ fullName }: { fullName: string }) => {
  const [days, setDays] = useState(90);
  const { data: stats } = useProjectStats(fullName, days);
  return (
    <Stack spacing={2}>
      <ToggleButtonGroup
        exclusive
        onChange={(_e, v: number | null) => v && setDays(v)}
        size="small"
        value={days}
      >
        {[30, 90, 180, 365].map((d) => (
          <ToggleButton key={d} value={d}>
            {d} days
          </ToggleButton>
        ))}
      </ToggleButtonGroup>
      {!stats ? (
        <Skeleton height={300} variant="rounded" />
      ) : (
        <Grid container spacing={2}>
          <Grid size={{ md: 8, xs: 12 }}>
            <ChartCard subtitle="Completed runs per day, all branches" title="CI outcomes">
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
            <ChartCard title="Success rate by workflow">
              <WorkflowRateChart workflows={stats.workflows} />
            </ChartCard>
          </Grid>
          <Grid size={12}>
            <ChartCard title="Run durations">
              <DurationChart durations={stats.durations} />
            </ChartCard>
          </Grid>
          {(
            [
              ['stars', 'Stars'],
              ['open_issues', 'Open issues'],
              ['open_pull_requests', 'Open pull requests'],
              ['commits_since', 'Commits since release'],
            ] as const
          ).map(([field, label]) => (
            <Grid key={field} size={{ md: 3, sm: 6, xs: 12 }}>
              <ChartCard subtitle="Recorded at each full refresh" title={label}>
                <SnapshotChart field={field} label={label} snapshots={stats.snapshots} />
              </ChartCard>
            </Grid>
          ))}
        </Grid>
      )}
    </Stack>
  );
};

const ProjectView = ({ fullName }: { fullName: string }) => {
  const { data, error, isPending } = useProject(fullName);
  const refresh = useRefresh();
  const [tab, setTab] = useState('ci');
  if (error) {
    return (
      <Alert severity="error">
        Could not load {fullName}: {error.message}
      </Alert>
    );
  }
  if (isPending) {
    return <Skeleton height={400} variant="rounded" />;
  }
  const { events, project, recent_runs: runs, workflows } = data;
  const failing = new Set(project.failing_workflows.map((w) => w.name));
  return (
    <Stack spacing={3}>
      <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
        <ProjectAvatar project={project} size={56} />
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography variant="h4">{project.name}</Typography>
          <Typography color="textSecondary">{project.description}</Typography>
          <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 0.5, mt: 1 }}>
            <Chip label={project.project_type} size="small" />
            {project.language && <Chip label={project.language} size="small" variant="outlined" />}
            <Chip label={project.license} size="small" variant="outlined" />
            {project.topics.map((t) => (
              <Chip key={t} label={t} size="small" variant="outlined" />
            ))}
          </Stack>
        </Box>
        <Stack direction="row" spacing={1}>
          <Button
            disabled={refresh.isPending}
            onClick={() => refresh.mutate(project.name)}
            variant="outlined"
          >
            Refresh
          </Button>
          <Button
            endIcon={<OpenInNewIcon />}
            href={project.html_url}
            rel="noreferrer"
            target="_blank"
            variant="contained"
          >
            GitHub
          </Button>
        </Stack>
      </Stack>
      <StatTiles
        tiles={[
          { label: 'Score', value: project.score },
          { label: 'Failing workflows', tone: 'error', value: failing.size },
          { label: 'CI success (30 d)', value: formatPercent(project.success_rate_30d, 1) },
          {
            label: 'Coverage',
            value: project.coverage === null ? 'n/a' : formatPercent(project.coverage / 100, 1),
          },
          {
            hint: project.commits_since ? `${project.commits_since} commits since` : undefined,
            label: 'Latest release',
            value: project.latest_tag || 'n/a',
          },
          { label: 'Open issues', value: project.open_issues },
          { label: 'Open pull requests', value: project.open_pull_requests },
          { hint: `${project.forks} forks`, label: 'Stars', value: project.stars },
          {
            hint: `refreshed ${relativeTime(project.refreshed_at)}`,
            label: 'Last push',
            value: relativeTime(project.pushed_at),
          },
        ]}
      />
      <Tabs onChange={(_e, v: string) => setTab(v)} value={tab}>
        <Tab label="CI" value="ci" />
        <Tab label="Charts" value="charts" />
        <Tab label="Runs" value="runs" />
        <Tab label="Wiswa" value="wiswa" />
        <Tab label={`Activity (${events.length})`} value="activity" />
      </Tabs>
      {tab === 'ci' && (
        <Stack spacing={3}>
          {!workflows.length && <Alert severity="info">No GitHub Actions workflows.</Alert>}
          <WorkflowSection
            title="Workflows not in the table"
            workflows={workflows.filter((w) => !w.in_table)}
          />
          <WorkflowSection title="QA and tests" workflows={workflows.filter((w) => w.in_table)} />
        </Stack>
      )}
      {tab === 'charts' && <ProjectCharts fullName={fullName} />}
      {tab === 'runs' && (
        <DataGrid
          autoHeight
          columns={RUN_COLUMNS}
          density="compact"
          disableRowSelectionOnClick
          rows={runs}
          sx={{ bgcolor: 'background.paper' }}
        />
      )}
      {tab === 'wiswa' && <WiswaSettings project={project} />}
      {tab === 'activity' && <EventList events={events} />}
    </Stack>
  );
};

const ProjectPageContent = () => {
  const fullName = useSearchParams().get('repo') ?? '';
  return fullName ? (
    <ProjectView fullName={fullName} />
  ) : (
    <Alert severity="warning">No project selected.</Alert>
  );
};

export default function ProjectPage() {
  return (
    <Suspense fallback={<Skeleton height={400} variant="rounded" />}>
      <ProjectPageContent />
    </Suspense>
  );
}
