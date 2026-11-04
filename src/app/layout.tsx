import InitColorSchemeScript from '@mui/material/InitColorSchemeScript';
import { AppRouterCacheProvider } from '@mui/material-nextjs/v16-appRouter';
import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import AppShell from '@/components/AppShell';
import AuthGate from '@/components/AuthGate';

import Providers from './providers';

export const metadata: Metadata = {
  description: 'Live status of every project.',
  title: 'ultra-todo',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <InitColorSchemeScript attribute="class" defaultMode="system" />
        <AppRouterCacheProvider>
          <Providers>
            <AuthGate>
              <AppShell>{children}</AppShell>
            </AuthGate>
          </Providers>
        </AppRouterCacheProvider>
      </body>
    </html>
  );
}
