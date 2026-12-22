import type { NextConfig } from 'next';

const apiOrigin = process.env.ULTRA_TODO_API_ORIGIN ?? 'http://127.0.0.1:8000';

// Production is a static export served by FastAPI on the same origin as the API. In development
// the Next.js server proxies /api to FastAPI. Compression is disabled because it buffers the
// server-sent event stream. Agent rules and upgrade reminders are disabled to stop `next dev` from
// editing AGENTS.md.
const config: NextConfig = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  trailingSlash: true,
  ...(process.env.NODE_ENV === 'production'
    ? { images: { unoptimized: true }, output: 'export' }
    : {
        compress: false,
        rewrites: () =>
          Promise.resolve([{ destination: `${apiOrigin}/api/:path*`, source: '/api/:path*' }]),
        // The API routes do not end in a slash.
        skipTrailingSlashRedirect: true,
      }),
};

export default config;
