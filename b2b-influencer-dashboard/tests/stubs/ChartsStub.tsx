import React from 'react';

/** jsdom cannot measure layout, so charts render as labelled lists of the values they were given. */
function Stub({ ariaLabel, data }: { ariaLabel: string; data: { label?: string; value?: number; x?: number; y?: number }[] }) {
  return (
    <ul role="img" aria-label={ariaLabel} data-testid="chart">
      {data.map((d, i) => <li key={i}>{d.label ?? i}: {d.value ?? `${d.x},${d.y}`}</li>)}
    </ul>
  );
}
export const CHART_COLORS = ['#14B8A6', '#38BDF8', '#A78BFA', '#F59E0B', '#F472B6', '#22C55E', '#60A5FA', '#FB923C'];
export const BarChartView = Stub;
export const ScatterView = Stub;
export const DonutView = Stub;
export function LineView({ ariaLabel, data }: { ariaLabel: string; data: Record<string, unknown>[] }) {
  return <div role="img" aria-label={ariaLabel} data-testid="chart">{data.length} points</div>;
}
