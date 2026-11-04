import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  test: {
    coverage: {
      exclude: ['src/**/*.test.{ts,tsx}', 'src/test/**'],
      include: ['src/**/*.{ts,tsx}'],
      provider: 'v8',
      thresholds: { 100: true },
    },
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['src/test/setup.tsx'],
  },
});
