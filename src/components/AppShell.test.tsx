import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { usePathname } from 'next/navigation';
import { describe, expect, it, vi } from 'vitest';

import { useUIStore } from '@/lib/store';
import type { RefreshStatus } from '@/lib/types';
import {
  json,
  makeAuth,
  makeStatus,
  media,
  mockFetch,
  renderWithClient,
  requestBody,
} from '@/test/utils';

import AppShell from './AppShell';

const setup = (status: Partial<RefreshStatus> = {}) => {
  const spy = mockFetch({
    'GET /api/auth/state': json(makeAuth()),
    'GET /api/status': json(makeStatus(status)),
    'POST /api/refresh': json({ status: 'queued' }),
  });
  renderWithClient(<AppShell>page body</AppShell>);
  return spy;
};

const chip = () => document.querySelector<HTMLElement>('.MuiChip-root')!;

describe('AppShell', () => {
  it('shows the page, the title link, and the navigation', () => {
    setup();
    expect(screen.getByText('page body')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'ultra-todo' })).toHaveAttribute('href', '/');
    expect(screen.getByRole('tab', { name: 'Stats' })).toHaveAttribute('href', '/stats/');
  });

  it.each([
    ['/', 'Projects'],
    ['/stats/', 'Stats'],
    ['/stats', 'Stats'],
    ['/activity/', 'Activity'],
  ])('selects the tab for %s', (pathname, label) => {
    vi.mocked(usePathname).mockReturnValue(pathname);
    setup();
    expect(screen.getByRole('tab', { selected: true })).toHaveTextContent(label);
  });

  it('selects no tab on other pages', () => {
    vi.mocked(usePathname).mockReturnValue('/project/');
    setup();
    expect(screen.queryByRole('tab', { selected: true })).toBeNull();
  });

  it.each([
    ['connecting', 'Connecting', 'MuiChip-outlined'],
    ['closed', 'Offline', 'MuiChip-outlined'],
    ['open', 'Live', 'MuiChip-colorSuccess'],
  ] as const)('labels the %s connection', async (connection, label, className) => {
    setup();
    act(() => useUIStore.getState().setConnection(connection));
    await waitFor(() => expect(chip()).toHaveTextContent(label));
    expect(chip()).toHaveClass(className);
  });

  it('warns about the last error on a live connection and lists it in the tooltip', async () => {
    setup({ last_error: 'Rate limited', rate_limit_remaining: 12, webhooks_enabled: true });
    act(() => useUIStore.getState().setConnection('open'));
    await waitFor(() => expect(chip()).toHaveClass('MuiChip-colorWarning'));
    await userEvent.hover(chip());
    const tooltip = await screen.findByRole('tooltip');
    expect(tooltip).toHaveTextContent('Last full refresh: never');
    expect(tooltip).toHaveTextContent('Events polled: never');
    expect(tooltip).toHaveTextContent('GitHub requests remaining: 12');
    expect(tooltip).toHaveTextContent('Webhooks enabled');
    expect(tooltip).toHaveTextContent('Last error: Rate limited');
  });

  it('describes a quiet status in the tooltip', async () => {
    setup();
    await userEvent.hover(chip());
    const tooltip = await screen.findByRole('tooltip');
    expect(tooltip).toHaveTextContent('GitHub requests remaining: unknown');
    expect(tooltip).toHaveTextContent('Webhooks disabled');
    expect(tooltip).not.toHaveTextContent('Last error');
  });

  it('shows refresh progress', async () => {
    setup({ projects_refreshed: 3, running: true });
    await waitFor(() => expect(chip()).toHaveTextContent('Refreshing (3)'));
    expect(chip().querySelector('.MuiCircularProgress-root')).not.toBeNull();
  });

  it('refreshes every project', async () => {
    const spy = setup();
    const button = screen.getByTestId('RefreshIcon').closest('button')!;
    await userEvent.click(button);
    await waitFor(() => expect(spy).toHaveBeenCalledWith('/api/refresh', expect.anything()));
    expect(requestBody(spy, 'POST /api/refresh')).toEqual({});
  });

  it('toggles between light and dark from the light system scheme', async () => {
    setup();
    await userEvent.click(screen.getByTestId('DarkModeIcon').closest('button')!);
    expect(await screen.findByTestId('LightModeIcon')).toBeInTheDocument();
    expect(localStorage.getItem('mui-mode')).toBe('dark');
    await userEvent.click(screen.getByTestId('LightModeIcon').closest('button')!);
    expect(await screen.findByTestId('DarkModeIcon')).toBeInTheDocument();
    expect(localStorage.getItem('mui-mode')).toBe('light');
  });

  it('switches to light from the dark system scheme', async () => {
    media.prefersDark = true;
    setup();
    await userEvent.click(screen.getByTestId('LightModeIcon').closest('button')!);
    expect(await screen.findByTestId('DarkModeIcon')).toBeInTheDocument();
    expect(localStorage.getItem('mui-mode')).toBe('light');
  });

  it('includes the chat panel when the chat is enabled', async () => {
    setup({ chat_enabled: true });
    expect(await screen.findByRole('button', { name: 'Open chat' })).toBeInTheDocument();
  });
});
