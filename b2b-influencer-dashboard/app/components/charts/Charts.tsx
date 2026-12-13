'use client';

/**
 * Recharts wrappers in the GraphIQ theme. Loaded lazily (charts/index.tsx) so
 * pages render their numbers before the chart bundle arrives. Charts only draw
 * the values they are given; they never derive or estimate data.
 */
import React from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, ErrorBar, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis, Label, Legend,
} from 'recharts';

import { CHART_COLORS } from './palette';
export { CHART_COLORS };
const AXIS = { stroke: '#334155', tick: { fill: '#94A3B8', fontSize: 11 }, tickLine: false } as const;
const GRID = <CartesianGrid stroke="#263449" strokeDasharray="3 3" vertical={false} />;
const TOOLTIP = {
  contentStyle: { background: '#1C2B42', border: '1px solid #263449', borderRadius: 8, fontSize: 12, color: '#F1F5F9' },
  labelStyle: { color: '#CBD5E1' }, itemStyle: { color: '#F1F5F9' }, cursor: { fill: 'rgba(148,163,184,0.08)' },
};

export interface BarDatum { label: string; value: number; color?: string; range?: [number, number] }

export function BarChartView({ data, height = 240, valueFormat = (v) => String(v), xLabel, yLabel, horizontal = false, ariaLabel, color = CHART_COLORS[0] }: {
  data: BarDatum[]; height?: number; valueFormat?: (v: number) => string; xLabel?: string; yLabel?: string;
  horizontal?: boolean; ariaLabel: string; color?: string;
}) {
  const rows = data.map((d) => ({ ...d, err: d.range ? [d.value - d.range[0], d.range[1] - d.value] : undefined }));
  const labelWidth = Math.min(170, Math.max(64, Math.max(0, ...data.map((d) => Math.min(24, d.label.length))) * 6.6 + 12));
  const hasErr = rows.some((r) => r.err);
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }} className="w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout={horizontal ? 'vertical' : 'horizontal'} margin={{ top: 8, right: 16, bottom: xLabel ? 18 : 4, left: yLabel ? 8 : 0 }}>
          {GRID}
          {horizontal ? (
            <>
              <XAxis type="number" {...AXIS} tickFormatter={(v: number) => valueFormat(v)} />
              <YAxis type="category" dataKey="label" {...AXIS} width={labelWidth} interval={0} tickFormatter={(v: string) => (v.length > 24 ? `${v.slice(0, 23)}…` : v)} />
            </>
          ) : (
            <>
              <XAxis dataKey="label" {...AXIS} interval="preserveStartEnd" minTickGap={4}>
                {xLabel && <Label value={xLabel} position="insideBottom" offset={-12} fill="#94A3B8" fontSize={11} />}
              </XAxis>
              <YAxis {...AXIS} width={52} tickFormatter={(v: number) => valueFormat(v)}>
                {yLabel && <Label value={yLabel} angle={-90} position="insideLeft" fill="#94A3B8" fontSize={11} style={{ textAnchor: 'middle' }} />}
              </YAxis>
            </>
          )}
          <Tooltip {...TOOLTIP} formatter={(v) => valueFormat(Number(v))} />
          <Bar dataKey="value" radius={horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} isAnimationActive={false} name={yLabel ?? 'Value'}>
            {rows.map((r, i) => <Cell key={i} fill={r.color ?? color} />)}
            {hasErr && <ErrorBar dataKey="err" stroke="#CBD5E1" width={6} strokeWidth={1.2} direction={horizontal ? 'x' : 'y'} />}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export interface ScatterDatum { x: number; y: number; label: string; color?: string }

export function ScatterView({ data, height = 260, xLabel, yLabel, xFormat = (v) => String(v), yFormat = (v) => String(v), ariaLabel }: {
  data: ScatterDatum[]; height?: number; xLabel: string; yLabel: string; xFormat?: (v: number) => string; yFormat?: (v: number) => string; ariaLabel: string;
}) {
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }} className="w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 12, right: 20, bottom: 22, left: 8 }}>
          <CartesianGrid stroke="#263449" strokeDasharray="3 3" />
          <XAxis type="number" dataKey="x" name={xLabel} {...AXIS} tickFormatter={(v: number) => xFormat(v)} domain={['auto', 'auto']}>
            <Label value={xLabel} position="insideBottom" offset={-14} fill="#94A3B8" fontSize={11} />
          </XAxis>
          <YAxis type="number" dataKey="y" name={yLabel} {...AXIS} width={56} tickFormatter={(v: number) => yFormat(v)} domain={['auto', 'auto']}>
            <Label value={yLabel} angle={-90} position="insideLeft" fill="#94A3B8" fontSize={11} style={{ textAnchor: 'middle' }} />
          </YAxis>
          <ZAxis range={[90, 90]} />
          <Tooltip {...TOOLTIP} cursor={{ strokeDasharray: '3 3' }}
            content={({ payload }) => {
              const d = payload?.[0]?.payload as ScatterDatum | undefined;
              if (!d) return null;
              return (
                <div style={TOOLTIP.contentStyle}>
                  <div style={{ padding: '6px 10px' }}>
                    <div style={{ fontWeight: 600 }}>{d.label}</div>
                    <div>{xLabel}: {xFormat(d.x)}</div>
                    <div>{yLabel}: {yFormat(d.y)}</div>
                  </div>
                </div>
              );
            }} />
          <Scatter data={data} isAnimationActive={false}>
            {data.map((d, i) => <Cell key={i} fill={d.color ?? CHART_COLORS[i % CHART_COLORS.length]} />)}
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

export interface DonutDatum { label: string; value: number; color: string }

export function DonutView({ data, height = 220, ariaLabel, center, valueFormat = (v) => String(v) }: {
  data: DonutDatum[]; height?: number; ariaLabel: string; center?: { value: string; label: string }; valueFormat?: (v: number) => string;
}) {
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }} className="relative w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="label" innerRadius="62%" outerRadius="88%" paddingAngle={1.5} stroke="none" isAnimationActive={false}>
            {data.map((d, i) => <Cell key={i} fill={d.color} />)}
          </Pie>
          <Tooltip {...TOOLTIP} formatter={(v) => valueFormat(Number(v))} />
        </PieChart>
      </ResponsiveContainer>
      {center && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-lg font-semibold tabular-nums text-fg">{center.value}</span>
          <span className="text-[11px] text-muted">{center.label}</span>
        </div>
      )}
    </div>
  );
}

export interface LineSeries { key: string; label: string; color: string; dashed?: boolean }

export function LineView({ data, xKey, series, height = 240, xLabel, yLabel, yFormat = (v) => String(v), ariaLabel }: {
  data: Record<string, number | string | null>[]; xKey: string; series: LineSeries[]; height?: number;
  xLabel?: string; yLabel?: string; yFormat?: (v: number) => string; ariaLabel: string;
}) {
  return (
    <div role="img" aria-label={ariaLabel} style={{ height }} className="w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: xLabel ? 18 : 4, left: 0 }}>
          {GRID}
          <XAxis dataKey={xKey} {...AXIS} interval="preserveStartEnd" minTickGap={12}>
            {xLabel && <Label value={xLabel} position="insideBottom" offset={-12} fill="#94A3B8" fontSize={11} />}
          </XAxis>
          <YAxis {...AXIS} width={56} tickFormatter={(v: number) => yFormat(v)} domain={['auto', 'auto']}>
            {yLabel && <Label value={yLabel} angle={-90} position="insideLeft" fill="#94A3B8" fontSize={11} style={{ textAnchor: 'middle' }} />}
          </YAxis>
          <Tooltip {...TOOLTIP} formatter={(v) => yFormat(Number(v))} />
          {series.length > 1 && <Legend wrapperStyle={{ fontSize: 11, color: '#CBD5E1' }} />}
          {series.map((s) => (
            <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2}
              strokeDasharray={s.dashed ? '5 4' : undefined} dot={false} isAnimationActive={false} connectNulls />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
