import Grid from '@mui/material/Grid';
import Paper from '@mui/material/Paper';
import Skeleton from '@mui/material/Skeleton';
import Typography from '@mui/material/Typography';
import type { ReactNode } from 'react';

export interface Tile {
  hint?: string;
  label: string;
  tone?: 'error' | 'success';
  value: ReactNode | undefined;
}

export default function StatTiles({ tiles }: { tiles: Tile[] }) {
  return (
    <Grid container spacing={2}>
      {tiles.map((tile) => (
        <Grid key={tile.label} size={{ md: 'grow', sm: 4, xs: 6 }}>
          <Paper sx={{ height: '100%', px: 2, py: 1.5 }} variant="outlined">
            <Typography color="textSecondary" variant="body2">
              {tile.label}
            </Typography>
            <Typography
              sx={{
                color: tile.tone && tile.value ? `${tile.tone}.main` : 'text.primary',
                fontWeight: 600,
              }}
              variant="h5"
            >
              {tile.value === undefined ? <Skeleton width={60} /> : tile.value}
            </Typography>
            {tile.hint && (
              <Typography color="textSecondary" variant="caption">
                {tile.hint}
              </Typography>
            )}
          </Paper>
        </Grid>
      ))}
    </Grid>
  );
}
