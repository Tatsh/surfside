import type { NextConfig } from 'next';

const apiOrigin = process.env.SURFSIDE_API_ORIGIN ?? 'http://127.0.0.1:8000';

// Production is a standalone Next.js server behind a reverse proxy that sends /api to FastAPI. In
// development the Next.js server proxies /api to FastAPI. Compression is disabled because it
// buffers the server-sent event stream. Agent rules and upgrade reminders are disabled to stop `next dev` from
// editing AGENTS.md.
const config: NextConfig = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  trailingSlash: true,
  ...(process.env.NODE_ENV === 'production'
    ? {
        images: { unoptimized: true },
        output: 'standalone',
        // Image optimisation is off, so the platform-specific sharp binaries are not needed.
        outputFileTracingExcludes: { '*': ['node_modules/@img/**', 'node_modules/sharp/**'] },
      }
    : {
        compress: false,
        rewrites: () =>
          Promise.resolve([{ destination: `${apiOrigin}/api/:path*`, source: '/api/:path*' }]),
        // The API routes do not end in a slash.
        skipTrailingSlashRedirect: true,
      }),
};

export default config;
