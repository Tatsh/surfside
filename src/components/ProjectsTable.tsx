'use client';

import Box from '@mui/material/Box';
import Chip from '@mui/material/Chip';
import LinearProgress from '@mui/material/LinearProgress';
import MuiLink from '@mui/material/Link';
import Stack from '@mui/material/Stack';
import Tooltip from '@mui/material/Tooltip';
import { DataGrid, type GridColDef } from '@mui/x-data-grid';
import Link from 'next/link';

import { formatPercent, projectHealth, relativeTime } from '@/lib/format';
import { projectHref } from '@/lib/links';
import { useUIStore } from '@/lib/store';
import type { Project } from '@/lib/types';

import { ConclusionIcon, HealthIcon } from './HealthIcon';
import ProjectAvatar from './ProjectAvatar';

const bool = (field: keyof Project, headerName: string, width = 110): GridColDef<Project> => ({
  field,
  headerName,
  type: 'boolean',
  width,
});

const date = (field: keyof Project, headerName: string): GridColDef<Project> => ({
  field,
  headerName,
  renderCell: ({ value }) => (
    <Tooltip title={value ? new Date(value as string).toLocaleString() : ''}>
      <span>{relativeTime(value as string | null)}</span>
    </Tooltip>
  ),
  width: 130,
});

const count = (
  field: keyof Project,
  headerName: string,
  segment = '',
  width = 90,
): GridColDef<Project> => ({
  field,
  headerName,
  renderCell: ({ row, value }) =>
    segment && value ? (
      <MuiLink href={`${row.html_url}/${segment}`} rel="noreferrer" target="_blank">
        {value as number}
      </MuiLink>
    ) : (
      (value as number)
    ),
  type: 'number',
  width,
});

export const COLUMNS: GridColDef<Project>[] = [
  {
    field: 'name',
    flex: 1,
    headerName: 'Project',
    minWidth: 220,
    renderCell: ({ row }) => (
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', height: '100%' }}>
        <ProjectAvatar project={row} size={26} />
        <MuiLink component={Link} href={projectHref(row.full_name)} underline="hover">
          {row.name}
        </MuiLink>
      </Stack>
    ),
  },
  {
    field: 'ci',
    headerName: 'Workflows',
    renderCell: ({ row }) =>
      row.failing_workflows.length ? (
        <Stack
          direction="row"
          spacing={0.5}
          sx={{ alignItems: 'center', height: '100%', overflow: 'hidden' }}
        >
          <HealthIcon health="failure" />
          {row.failing_workflows.map((w) => (
            <Chip
              clickable
              color="error"
              component="a"
              href={w.url}
              key={w.url}
              label={w.name}
              rel="noreferrer"
              size="small"
              target="_blank"
              variant="outlined"
            />
          ))}
        </Stack>
      ) : (
        <HealthIcon health={projectHealth(row)} />
      ),
    sortComparator: (a: number, b: number) => a - b,
    valueGetter: (_value, row) => row.failing_workflows.length,
    width: 200,
  },
  {
    field: 'qa_conclusion',
    headerName: 'QA',
    renderCell: ({ row }) =>
      row.has_qa ? <ConclusionIcon conclusion={row.qa_conclusion} /> : 'n/a',
    width: 70,
  },
  {
    field: 'tests_conclusion',
    headerName: 'Tests',
    renderCell: ({ row }) =>
      row.has_tests ? <ConclusionIcon conclusion={row.tests_conclusion} /> : 'n/a',
    width: 70,
  },
  {
    field: 'success_rate_30d',
    headerName: 'CI success (30 d)',
    renderCell: ({ value }) => formatPercent(value as number | null, 1),
    type: 'number',
    width: 130,
  },
  {
    field: 'coverage',
    headerName: 'Coverage',
    renderCell: ({ value }) =>
      value === null ? (
        'n/a'
      ) : (
        <Box sx={{ alignItems: 'center', display: 'flex', gap: 1, height: '100%' }}>
          <LinearProgress
            color={
              (value as number) >= 90 ? 'success' : (value as number) >= 60 ? 'warning' : 'error'
            }
            sx={{ flexGrow: 1 }}
            value={value as number}
            variant="determinate"
          />
          <span>{formatPercent((value as number) / 100, 1)}</span>
        </Box>
      ),
    type: 'number',
    width: 140,
  },
  {
    field: 'latest_tag',
    headerName: 'Latest release',
    renderCell: ({ row }) =>
      row.latest_tag ? (
        <MuiLink
          href={`${row.html_url}/${row.latest_release_has_release ? 'releases/tag' : 'tree'}/${row.latest_tag}`}
          rel="noreferrer"
          target="_blank"
        >
          {row.latest_tag}
        </MuiLink>
      ) : (
        'n/a'
      ),
    width: 120,
  },
  date('latest_release_date', 'Date'),
  {
    field: 'commits_since',
    headerName: 'Commits since',
    renderCell: ({ row }) =>
      row.commits_since && row.latest_tag ? (
        <MuiLink
          href={`${row.html_url}/compare/${row.latest_tag}...HEAD`}
          rel="noreferrer"
          target="_blank"
        >
          {row.commits_since}
        </MuiLink>
      ) : (
        (row.commits_since ?? 'n/a')
      ),
    type: 'number',
    width: 120,
  },
  bool('has_tags', 'Has tags', 90),
  bool('has_man_page', 'Man page', 100),
  {
    field: 'docs_url',
    headerName: 'Docs',
    renderCell: ({ value }) =>
      value ? (
        <MuiLink href={value as string} rel="noreferrer" target="_blank">
          docs
        </MuiLink>
      ) : (
        'n/a'
      ),
    width: 80,
  },
  { field: 'project_type', headerName: 'Type', width: 100 },
  { field: 'language', headerName: 'Language', width: 110 },
  { field: 'license', headerName: 'License', width: 110 },
  count('open_issues', 'Issues', 'issues'),
  count('open_pull_requests', 'PRs', 'pulls'),
  count('stars', 'Stars', 'stargazers'),
  count('forks', 'Forks', 'forks'),
  count('watchers', 'Watchers', 'watchers', 100),
  count('size', 'Size (KiB)', '', 110),
  date('pushed_at', 'Last push'),
  date('last_run_at', 'Last CI run'),
  date('created_at', 'Created'),
  date('refreshed_at', 'Refreshed'),
  { field: 'default_branch', headerName: 'Branch', width: 100 },
  { field: 'description', flex: 1, headerName: 'Description', minWidth: 240 },
  {
    field: 'topics',
    headerName: 'Topics',
    renderCell: ({ row }) => row.topics.join(', '),
    sortable: false,
    width: 200,
  },
  { field: 'score', headerName: 'Score', type: 'number', width: 80 },
];

export default function ProjectsTable({
  loading,
  projects,
}: {
  loading: boolean;
  projects: Project[];
}) {
  const { columnVisibility, density, setColumnVisibility, setDensity, setSortModel, sortModel } =
    useUIStore();
  return (
    <DataGrid
      columns={COLUMNS}
      columnVisibilityModel={columnVisibility}
      density={density}
      disableRowSelectionOnClick
      getRowId={(row) => row.full_name}
      initialState={{ pagination: { paginationModel: { pageSize: 100 } } }}
      loading={loading}
      onColumnVisibilityModelChange={setColumnVisibility}
      onDensityChange={setDensity}
      onSortModelChange={setSortModel}
      pageSizeOptions={[25, 50, 100]}
      rows={projects}
      showToolbar
      slotProps={{ toolbar: { printOptions: { disableToolbarButton: true } } }}
      sortModel={sortModel}
      sx={{ bgcolor: 'background.paper' }}
    />
  );
}
