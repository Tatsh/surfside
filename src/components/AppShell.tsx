'use client';

import DarkModeIcon from '@mui/icons-material/DarkMode';
import LightModeIcon from '@mui/icons-material/LightMode';
import RefreshIcon from '@mui/icons-material/Refresh';
import AppBar from '@mui/material/AppBar';
import Box from '@mui/material/Box';
import Chip from '@mui/material/Chip';
import CircularProgress from '@mui/material/CircularProgress';
import Container from '@mui/material/Container';
import IconButton from '@mui/material/IconButton';
import { useColorScheme } from '@mui/material/styles';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Toolbar from '@mui/material/Toolbar';
import Tooltip from '@mui/material/Tooltip';
import Typography from '@mui/material/Typography';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { relativeTime } from '@/lib/format';
import { useRefresh, useStatus } from '@/lib/queries';
import { useUIStore } from '@/lib/store';

import AccountMenu from './AccountMenu';
import ChatPanel from './ChatPanel';

const NAV = [
  { href: '/', label: 'Projects' },
  { href: '/stats/', label: 'Stats' },
  { href: '/activity/', label: 'Activity' },
];

const LiveIndicator = () => {
  const connection = useUIStore((s) => s.connection);
  const { data: status } = useStatus();
  const label = status?.running
    ? `Refreshing (${status.projects_refreshed})`
    : connection === 'open'
      ? 'Live'
      : connection === 'connecting'
        ? 'Connecting'
        : 'Offline';
  const tooltip = [
    `Last full refresh: ${relativeTime(status?.last_finished_at)}`,
    `Events polled: ${relativeTime(status?.events_last_polled_at)}`,
    `GitHub requests remaining: ${status?.rate_limit_remaining ?? 'unknown'}`,
    status?.webhooks_enabled ? 'Webhooks enabled' : 'Webhooks disabled',
    status?.last_error ? `Last error: ${status.last_error}` : '',
  ]
    .filter(Boolean)
    .join('\n');
  return (
    <Tooltip title={<Box sx={{ whiteSpace: 'pre-line' }}>{tooltip}</Box>}>
      <Chip
        color={connection === 'open' ? (status?.last_error ? 'warning' : 'success') : 'default'}
        icon={status?.running ? <CircularProgress color="inherit" size={14} /> : undefined}
        label={label}
        size="small"
        variant={connection === 'open' ? 'filled' : 'outlined'}
      />
    </Tooltip>
  );
};

const ThemeToggle = () => {
  const { mode, setMode, systemMode } = useColorScheme();
  const resolved = mode === 'system' ? systemMode : mode;
  return (
    <Tooltip title="Toggle light and dark">
      <IconButton color="inherit" onClick={() => setMode(resolved === 'dark' ? 'light' : 'dark')}>
        {resolved === 'dark' ? <LightModeIcon /> : <DarkModeIcon />}
      </IconButton>
    </Tooltip>
  );
};

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const refresh = useRefresh();
  const current =
    NAV.find((n) => n.href !== '/' && pathname.startsWith(n.href.replace(/\/$/, '')))?.href ??
    (pathname === '/' ? '/' : false);
  return (
    <>
      <AppBar
        color="default"
        elevation={0}
        position="sticky"
        sx={{ borderBottom: 1, borderColor: 'divider' }}
      >
        <Toolbar sx={{ gap: 2 }}>
          <Typography
            color="inherit"
            component={Link}
            href="/"
            sx={{ fontWeight: 700, textDecoration: 'none' }}
            variant="h6"
          >
            ultra-todo
          </Typography>
          <Tabs sx={{ flexGrow: 1 }} value={current}>
            {NAV.map((n) => (
              <Tab component={Link} href={n.href} key={n.href} label={n.label} value={n.href} />
            ))}
          </Tabs>
          <LiveIndicator />
          <Tooltip title="Refresh every project now">
            <span>
              <IconButton
                color="inherit"
                disabled={refresh.isPending}
                onClick={() => refresh.mutate(undefined)}
              >
                <RefreshIcon />
              </IconButton>
            </span>
          </Tooltip>
          <ThemeToggle />
          <AccountMenu />
        </Toolbar>
      </AppBar>
      <Container maxWidth={false} sx={{ py: 3 }}>
        {children}
      </Container>
      <ChatPanel />
    </>
  );
}
