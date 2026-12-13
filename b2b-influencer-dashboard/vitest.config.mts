import { defineConfig } from 'vitest/config';
import path from 'node:path';

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  resolve: {
    alias: {
      '@': path.resolve(__dirname),
      '@designcodeio/threeui/style.css': path.resolve(__dirname, 'tests/stubs/empty.css'),
      '@designcodeio/threeui': path.resolve(__dirname, 'tests/stubs/threeui.tsx'),
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./tests/setup.ts'],
    include: ['tests/**/*.test.{ts,tsx}'],
    css: false,
    restoreMocks: true,
    testTimeout: 15000,
  },
});
