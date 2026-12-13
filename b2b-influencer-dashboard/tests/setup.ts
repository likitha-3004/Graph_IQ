import { afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';
import React from 'react';

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  localStorage.clear();
  window.location.hash = '';
});

// next/dynamic → React.lazy so dynamically imported client components render in tests.
vi.mock('next/dynamic', () => ({
  default: (loader: () => Promise<unknown>) => {
    type C = React.ComponentType<Record<string, unknown>>;
    // next/dynamic accepts a module with a default export or the component itself
    const Lazy = React.lazy(() => loader().then((m) => (m && typeof m === 'object' && 'default' in m ? (m as { default: C }) : { default: m as C })));
    return function DynamicStub(props: Record<string, unknown>) {
      return React.createElement(React.Suspense, { fallback: null }, React.createElement(Lazy, props));
    };
  },
}));

// The canvas renderer needs a real browser; tests use a DOM stub that lists the same nodes and edges.
vi.mock('../app/components/NetworkTopology/ForceGraphCanvas', async () => (await import('./stubs/ForceGraphCanvasStub')));

if (!('ResizeObserver' in globalThis)) {
  (globalThis as unknown as { ResizeObserver: unknown }).ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
if (!URL.createObjectURL) {
  (URL as unknown as { createObjectURL: () => string }).createObjectURL = () => 'blob:test';
  (URL as unknown as { revokeObjectURL: () => void }).revokeObjectURL = () => {};
}

// Recharts needs real layout; tests check the values handed to the chart instead.
vi.mock('../app/components/charts/Charts', async () => (await import('./stubs/ChartsStub')));
