'use client';

import BugReportIcon from '@mui/icons-material/BugReportOutlined';
import CallSplitIcon from '@mui/icons-material/CallSplit';
import ScheduleIcon from '@mui/icons-material/Schedule';
import ShieldIcon from '@mui/icons-material/ShieldOutlined';
import StarIcon from '@mui/icons-material/StarBorder';
import Box from '@mui/material/Box';
import Card from '@mui/material/Card';
import CardActionArea from '@mui/material/CardActionArea';
import CardContent from '@mui/material/CardContent';
import Chip from '@mui/material/Chip';
import Divider from '@mui/material/Divider';
import Grid from '@mui/material/Grid';
import Stack from '@mui/material/Stack';
import Tooltip from '@mui/material/Tooltip';
import Typography from '@mui/material/Typography';
import Link from 'next/link';
import { type ReactNode, useState } from 'react';

import { formatPercent, projectHealth, relativeTime } from '@/lib/format';
import { projectHref } from '@/lib/links';
import { previewUrl } from '@/lib/queries';
import type { Project } from '@/lib/types';

import { ConclusionIcon, HealthIcon } from './HealthIcon';
import ProjectAvatar from './ProjectAvatar';

const Stat = ({ icon, label, value }: { icon: ReactNode; label: string; value: ReactNode }) => (
  <Tooltip title={label}>
    <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', color: 'text.secondary' }}>
      {icon}
      <Typography variant="caption">{value}</Typography>
    </Stack>
  </Tooltip>
);

const Details = ({ project }: { project: Project }) => (
  <Box sx={{ maxWidth: 320, p: 0.5 }}>
    <Typography sx={{ fontWeight: 700 }}>{project.full_name}</Typography>
    {project.description && <Typography variant="body2">{project.description}</Typography>}
    <Divider sx={{ my: 1 }} />
    <Stack spacing={0.5}>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <span>QA</span>
        {project.has_qa ? <ConclusionIcon conclusion={project.qa_conclusion} /> : <span>n/a</span>}
        <span>Tests</span>
        {project.has_tests ? (
          <ConclusionIcon conclusion={project.tests_conclusion} />
        ) : (
          <span>n/a</span>
        )}
      </Stack>
      {project.failing_workflows.length > 0 && (
        <Typography color="error" variant="body2">
          Failing: {project.failing_workflows.map((w) => w.name).join(', ')}
        </Typography>
      )}
      <Typography variant="body2">
        CI success (30 d): {formatPercent(project.success_rate_30d, 1)}
      </Typography>
      <Typography variant="body2">
        {project.project_type} · {project.language || 'unknown language'} · {project.license}
      </Typography>
      <Typography variant="body2">
        Release {project.latest_tag || 'n/a'}
        {project.commits_since ? ` (+${project.commits_since} commits)` : ''}
      </Typography>
      <Typography variant="body2">Last push {relativeTime(project.pushed_at)}</Typography>
      {project.topics.length > 0 && (
        <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 0.5 }}>
          {project.topics.slice(0, 8).map((t) => (
            <Chip key={t} label={t} size="small" />
          ))}
        </Stack>
      )}
    </Stack>
  </Box>
);

const Thumbnail = ({ project }: { project: Project }) => {
  const [failed, setFailed] = useState(false);
  const hue = (project.id * 47) % 360;
  return (
    <Box
      sx={{
        aspectRatio: '2 / 1',
        background: `linear-gradient(135deg, hsl(${hue} 50% 35%), hsl(${(hue + 60) % 360} 50% 25%))`,
        position: 'relative',
      }}
    >
      {!failed && (
        // Next.js image optimisation is unavailable in a static export.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          alt=""
          loading="lazy"
          onError={() => setFailed(true)}
          src={previewUrl(project.full_name, project.refreshed_at)}
          style={{ height: '100%', objectFit: 'cover', width: '100%' }}
        />
      )}
      <Box sx={{ left: 8, position: 'absolute', top: 8 }}>
        <Chip
          icon={<HealthIcon health={projectHealth(project)} />}
          label={
            project.failing_workflows.length ? `${project.failing_workflows.length} failing` : 'CI'
          }
          size="small"
          sx={{ backdropFilter: 'blur(6px)', bgcolor: 'rgba(0, 0, 0, 0.55)', color: '#fff' }}
        />
      </Box>
      {project.latest_tag && (
        <Chip
          label={project.latest_tag}
          size="small"
          sx={{
            bgcolor: 'rgba(0, 0, 0, 0.55)',
            color: '#fff',
            position: 'absolute',
            right: 8,
            top: 8,
          }}
        />
      )}
      {project.coverage !== null && (
        <Chip
          icon={<ShieldIcon sx={{ color: 'inherit !important' }} />}
          label={formatPercent(project.coverage / 100, 1)}
          size="small"
          sx={{
            bgcolor: 'rgba(0, 0, 0, 0.55)',
            bottom: 8,
            color: '#fff',
            position: 'absolute',
            right: 8,
          }}
        />
      )}
    </Box>
  );
};

export default function ProjectsGrid({ projects }: { projects: Project[] }) {
  return (
    <Grid columns={{ lg: 12, md: 9, sm: 6, xl: 15, xs: 3 }} container spacing={2}>
      {projects.map((project) => (
        <Grid key={project.full_name} size={3}>
          <Tooltip
            enterDelay={500}
            placement="right-start"
            slotProps={{
              tooltip: { sx: { bgcolor: 'background.paper', boxShadow: 6, color: 'text.primary' } },
            }}
            title={<Details project={project} />}
          >
            <Card sx={{ height: '100%' }} variant="outlined">
              <CardActionArea
                component={Link}
                href={projectHref(project.full_name)}
                sx={{ height: '100%' }}
              >
                <Thumbnail project={project} />
                <CardContent sx={{ pb: '12px !important' }}>
                  <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
                    <ProjectAvatar project={project} size={36} />
                    <Box sx={{ minWidth: 0 }}>
                      <Typography noWrap sx={{ fontWeight: 600 }}>
                        {project.name}
                      </Typography>
                      <Typography
                        color="textSecondary"
                        sx={{
                          display: '-webkit-box',
                          overflow: 'hidden',
                          WebkitBoxOrient: 'vertical',
                          WebkitLineClamp: 2,
                        }}
                        variant="body2"
                      >
                        {project.description || project.project_type}
                      </Typography>
                    </Box>
                  </Stack>
                  <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1.5, mt: 1.5 }}>
                    <Stat
                      icon={<StarIcon fontSize="inherit" />}
                      label="Stars"
                      value={project.stars}
                    />
                    <Stat
                      icon={<BugReportIcon fontSize="inherit" />}
                      label="Open issues"
                      value={project.open_issues}
                    />
                    <Stat
                      icon={<CallSplitIcon fontSize="inherit" />}
                      label="Open pull requests"
                      value={project.open_pull_requests}
                    />
                    <Stat
                      icon={<ScheduleIcon fontSize="inherit" />}
                      label="Last push"
                      value={relativeTime(project.pushed_at)}
                    />
                  </Stack>
                </CardContent>
              </CardActionArea>
            </Card>
          </Tooltip>
        </Grid>
      ))}
    </Grid>
  );
}
