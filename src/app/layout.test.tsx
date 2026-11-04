import type { ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it, vi } from 'vitest';

import RootLayout, { metadata } from './layout';

const { wrap } = vi.hoisted(() => ({
  wrap: (name: string) => ({
    default: ({ children }: { children: ReactNode }) => <div data-wrapper={name}>{children}</div>,
  }),
}));

vi.mock('@mui/material-nextjs/v16-appRouter', () => ({
  AppRouterCacheProvider: wrap('cache').default,
}));
vi.mock('@/components/AppShell', () => wrap('shell'));
vi.mock('@/components/AuthGate', () => wrap('auth'));
vi.mock('./providers', () => wrap('providers'));

it('describes the site', () => {
  expect(metadata).toEqual({ description: 'Live status of every project.', title: 'ultra-todo' });
});

it('nests the page inside the providers, auth gate, and shell', () => {
  const html = renderToStaticMarkup(<RootLayout>page body</RootLayout>);
  expect(html).toMatch(/^<html lang="en"><head><\/head><body><script/);
  expect(html).toContain(
    '<div data-wrapper="cache"><div data-wrapper="providers"><div data-wrapper="auth">' +
      '<div data-wrapper="shell">page body</div></div></div></div></body></html>',
  );
});
