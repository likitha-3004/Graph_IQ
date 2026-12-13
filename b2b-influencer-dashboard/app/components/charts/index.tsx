'use client';

/** Lazy entry points for the chart bundle (recharts is only downloaded when a chart is on screen). */
import dynamic from 'next/dynamic';
import React from 'react';
import { Skeleton } from '../ui/kit';

const loading = () => <Skeleton className="h-[220px] w-full" />;
export const BarChartView = dynamic(() => import('./Charts').then((m) => m.BarChartView), { ssr: false, loading });
export const ScatterView = dynamic(() => import('./Charts').then((m) => m.ScatterView), { ssr: false, loading });
export const DonutView = dynamic(() => import('./Charts').then((m) => m.DonutView), { ssr: false, loading });
export const LineView = dynamic(() => import('./Charts').then((m) => m.LineView), { ssr: false, loading });
export { CHART_COLORS } from './palette';
export type { BarDatum, ScatterDatum, DonutDatum, LineSeries } from './Charts';
