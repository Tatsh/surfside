'use client';

import GridViewIcon from '@mui/icons-material/GridView';
import SearchIcon from '@mui/icons-material/Search';
import TableRowsIcon from '@mui/icons-material/TableRows';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import FormControl from '@mui/material/FormControl';
import InputAdornment from '@mui/material/InputAdornment';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Tooltip from '@mui/material/Tooltip';
import Typography from '@mui/material/Typography';
import { useMemo } from 'react';
import { useShallow } from 'zustand/react/shallow';

import ProjectsGrid from '@/components/ProjectsGrid';
import ProjectsTable from '@/components/ProjectsTable';
import StatTiles from '@/components/StatTiles';
import { filterProjects } from '@/lib/format';
import { useProjects } from '@/lib/queries';
import { type CIFilter, useUIStore, type ViewMode } from '@/lib/store';

export default function ProjectsPage() {
  const { data, error, isPending } = useProjects();
  const filters = useUIStore(
    useShallow(({ ciFilter, search, typeFilter }) => ({ ciFilter, search, typeFilter })),
  );
  const { resetColumns, setCIFilter, setSearch, setTypeFilter, setViewMode, viewMode } =
    useUIStore();
  const projects = useMemo(() => filterProjects(data ?? [], filters), [data, filters]);
  const types = useMemo(() => [...new Set((data ?? []).map((p) => p.project_type))].sort(), [data]);

  return (
    <Stack spacing={2}>
      <StatTiles
        tiles={[
          { label: 'Projects', value: data?.length },
          {
            label: 'Failing CI',
            tone: 'error',
            value: data?.filter((p) => p.failing_workflows.length).length,
          },
          { label: 'Open issues', value: data?.reduce((n, p) => n + p.open_issues, 0) },
          {
            label: 'Open pull requests',
            value: data?.reduce((n, p) => n + p.open_pull_requests, 0),
          },
          {
            label: 'Unreleased commits',
            value: data?.reduce((n, p) => n + (p.commits_since ?? 0), 0),
          },
        ]}
      />
      <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 2 }}>
        <TextField
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name, description, or topic"
          size="small"
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon />
                </InputAdornment>
              ),
            },
          }}
          sx={{ minWidth: 280 }}
          value={filters.search}
        />
        <FormControl size="small" sx={{ minWidth: 160 }}>
          <InputLabel id="type-filter">Type</InputLabel>
          <Select
            label="Type"
            labelId="type-filter"
            multiple
            // A multiple select passes an array, including on autofill.
            onChange={(e) => setTypeFilter(e.target.value as string[])}
            value={filters.typeFilter}
          >
            {types.map((t) => (
              <MenuItem key={t} value={t}>
                {t}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
        <ToggleButtonGroup
          exclusive
          onChange={(_e, value: CIFilter | null) => value && setCIFilter(value)}
          size="small"
          value={filters.ciFilter}
        >
          <ToggleButton value="all">All</ToggleButton>
          <ToggleButton value="failing">Failing</ToggleButton>
          <ToggleButton value="passing">Passing</ToggleButton>
        </ToggleButtonGroup>
        <Typography color="textSecondary" sx={{ flexGrow: 1 }} variant="body2">
          {projects.length} shown
        </Typography>
        {viewMode === 'table' && (
          <Button onClick={resetColumns} size="small">
            Reset columns
          </Button>
        )}
        <ToggleButtonGroup
          exclusive
          onChange={(_e, v: ViewMode | null) => v && setViewMode(v)}
          size="small"
          value={viewMode}
        >
          <ToggleButton aria-label="Table view" value="table">
            <Tooltip title="Table">
              <TableRowsIcon />
            </Tooltip>
          </ToggleButton>
          <ToggleButton aria-label="Grid view" value="grid">
            <Tooltip title="Grid">
              <GridViewIcon />
            </Tooltip>
          </ToggleButton>
        </ToggleButtonGroup>
      </Stack>
      {error && <Alert severity="error">Could not load projects: {error.message}</Alert>}
      {data?.length === 0 && (
        <Alert severity="info">
          No projects yet. The first refresh is running and results appear here live.
        </Alert>
      )}
      {viewMode === 'table' ? (
        <ProjectsTable loading={isPending} projects={projects} />
      ) : isPending ? (
        <Skeleton height={400} variant="rounded" />
      ) : (
        <ProjectsGrid projects={projects} />
      )}
    </Stack>
  );
}
