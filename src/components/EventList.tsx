import Alert from '@mui/material/Alert';
import Chip from '@mui/material/Chip';
import MuiLink from '@mui/material/Link';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemText from '@mui/material/ListItemText';
import Paper from '@mui/material/Paper';
import Stack from '@mui/material/Stack';
import Link from 'next/link';

import { relativeTime } from '@/lib/format';
import { projectHref } from '@/lib/links';
import type { ActivityEvent } from '@/lib/types';

export default function EventList({
  events,
  showRepo = false,
  tracked,
}: {
  events: ActivityEvent[];
  showRepo?: boolean;
  tracked?: ReadonlySet<string>;
}) {
  if (!events.length) {
    return <Alert severity="info">No activity recorded yet.</Alert>;
  }
  return (
    <Paper variant="outlined">
      <List dense disablePadding>
        {events.map((e) => (
          <ListItem divider key={e.id}>
            <ListItemText
              primary={
                <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 1 }}>
                  <Chip label={e.type.replace(/Event$/, '')} size="small" variant="outlined" />
                  {showRepo &&
                    e.repo_full_name &&
                    (tracked && !tracked.has(e.repo_full_name) ? (
                      <Chip
                        clickable
                        component="a"
                        href={`https://github.com/${e.repo_full_name}`}
                        label={e.repo_full_name}
                        rel="noreferrer"
                        size="small"
                        target="_blank"
                        variant="outlined"
                      />
                    ) : (
                      <Chip
                        clickable
                        component={Link}
                        href={projectHref(e.repo_full_name)}
                        label={e.repo_full_name.split('/')[1]}
                        size="small"
                      />
                    ))}
                  {e.url ? (
                    <MuiLink href={e.url} rel="noreferrer" target="_blank" underline="hover">
                      {e.summary}
                    </MuiLink>
                  ) : (
                    <span>{e.summary}</span>
                  )}
                </Stack>
              }
              secondary={`${e.actor || 'unknown'} · ${relativeTime(e.created_at)} · ${e.source}`}
            />
          </ListItem>
        ))}
      </List>
    </Paper>
  );
}
