#!/usr/bin/env node
// Next.js binds to HOSTNAME, and shells often set HOSTNAME to the machine name.
process.env.HOSTNAME = process.env.SURFSIDE_FRONTEND_HOSTNAME ?? '127.0.0.1';
process.env.PORT = process.env.SURFSIDE_FRONTEND_PORT ?? '3000';
await import('../.next/standalone/server.js');
