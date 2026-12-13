'use client';

import React, { useState } from 'react';
import { ArrowRight } from 'lucide-react';
import {
  getAnalyticsSummary, getGraphStats, getRankings,
  type AnalyticsSummaryResponse, type GraphStatsResponse, type RankingResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import type { Navigate } from '../../lib/router';
import { formatMoney, formatNumber, formatPercent, formatScore } from '../../lib/format';
import { Button, Card, Kpi, KpiSkeleton, MetricList, PageHeader, SkeletonBlock, Tabs, TIPS, Unavailable, numCls, tdCls, thCls } from '../ui/kit';
import { ErrorState } from '../ui/StatePanel';
import { BarChartView, CHART_COLORS, LineView } from '../charts';

/**
 * Network Analytics: GET /graph/stats (size, density, degree histograms,
 * components, distributions), GET /analytics/summary (how each centrality was
 * computed) and GET /analytics/rankings (top creators per centrality). Every
 * number is the backend's; histograms are the backend's own bins.
 */
type Centrality = 'pagerank' | 'betweenness' | 'closeness' | 'degree_centrality' | 'out_strength';
const CENTRALITIES: { id: Centrality; label: string; tip: string; digits: number }[] = [
  { id: 'pagerank', label: 'PageRank', tip: TIPS.pagerank, digits: 6 },
  { id: 'betweenness', label: 'Betweenness', tip: TIPS.betweenness, digits: 6 },
  { id: 'closeness', label: 'Closeness', tip: TIPS.closeness, digits: 5 },
  { id: 'degree_centrality', label: 'Degree centrality', tip: TIPS.degree, digits: 5 },
  { id: 'out_strength', label: 'Out-strength', tip: 'Sum of influence probabilities on a creator’s outgoing edges: the expected number of followers it activates directly.', digits: 3 },
];

export function NetworkAnalyticsPage({ navigate }: { navigate: Navigate }) {
  const stats = useApi<GraphStatsResponse>((signal) => getGraphStats({ signal }), 'graph-stats');
  const summary = useApi<AnalyticsSummaryResponse>((signal) => getAnalyticsSummary({ signal }), 'analytics-summary');
  const [degDir, setDegDir] = useState<'in' | 'out'>('in');
  const [metric, setMetric] = useState<Centrality>('pagerank');
  const top = useApi<RankingResponse>((signal) => getRankings({ rank_by: metric, page_size: 200, active_only: false }, { signal }), `centrality-${metric}`);
  const s = stats.data;
  const m = CENTRALITIES.find((c) => c.id === metric) ?? CENTRALITIES[0];
  const hist = s ? (degDir === 'in' ? s.in_degree : s.out_degree) : null;
  const histogram = hist ? Object.entries(hist.histogram) : [];

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Network Analytics"
        description="Structure of the influencer graph and how centrality is distributed. Hover the info icons for plain-language explanations." />

      <section aria-label="Network statistics" className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="network-stats">
        {stats.error && <div className="col-span-full"><ErrorState error={stats.error} onRetry={stats.reload} compact /></div>}
        {!s && !stats.error && <KpiSkeleton count={8} />}
        {s && (
          <>
            <Kpi label="Nodes" value={formatNumber(s.num_nodes)} sub={`${formatNumber(s.isolated_nodes)} isolated`} tip="Creators in the graph." />
            <Kpi label="Edges" value={formatNumber(s.num_edges)} sub="directed" tip="Directed influence relationships (A → B: B follows A)." />
            <Kpi label="Density" value={s.density.toExponential(2)} tip={TIPS.density} />
            <Kpi label="Mean degree" value={formatNumber(s.in_degree.mean, 3)} sub={`in-degree σ ${formatNumber(s.in_degree.std, 2)} · out σ ${formatNumber(s.out_degree.std, 2)}`} tip={TIPS.meanDegree} />
            <Kpi label="Reciprocity" value={formatPercent(s.reciprocity * 100, 1)} tip={TIPS.reciprocity} tone="sky" />
            <Kpi label="Weak components" value={formatNumber(s.weakly_connected_components.count)} tone="sky"
              sub={`largest ${formatPercent((s.weakly_connected_components.largest_share ?? 0) * 100, 1)} of creators`} tip={TIPS.components} />
            <Kpi label="Strong components" value={formatNumber(s.strongly_connected_components.count)} tone="violet"
              sub={`largest ${formatPercent((s.strongly_connected_components.largest_share ?? 0) * 100, 1)}`} tip={TIPS.components} />
            <Kpi label="Mean edge probability" value={formatNumber(s.edge_probability.mean, 4)} tone="violet"
              sub={`median ${formatNumber(s.edge_probability.median, 4)}`} tip={TIPS.edgeProb} />
          </>
        )}
      </section>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Degree distribution" tip="How many creators have each number of connections. Bins are the backend's; the last out-degree bin groups 20 or more."
          actions={<Tabs label="Degree direction" value={degDir} onChange={setDegDir} tabs={[{ id: 'in', label: 'In-degree' }, { id: 'out', label: 'Out-degree' }]} />}>
          {!s && !stats.error && <SkeletonBlock rows={6} />}
          {s && hist && (
            <>
              <BarChartView height={260} ariaLabel={`${degDir === 'in' ? 'In' : 'Out'}-degree histogram`} xLabel={`${degDir === 'in' ? 'In' : 'Out'}-degree`} yLabel="Creators"
                data={histogram.map(([k, v]) => ({ label: k, value: v }))} valueFormat={(v) => formatNumber(v)} color={degDir === 'in' ? CHART_COLORS[0] : CHART_COLORS[1]} />
              <p className="mt-2 text-xs text-muted">
                median {formatNumber(hist.median)} · p25 {formatNumber(hist.p25)} · p75 {formatNumber(hist.p75)} · max {formatNumber(hist.max)}
                {degDir === 'out' ? ' · out-degree is skewed: a few hubs reach many followers' : ''}
              </p>
            </>
          )}
        </Card>
        <Card title="Structure not computed by the backend">
          <div className="flex flex-col gap-3">
            <Unavailable title="Average clustering coefficient">The analytics service does not compute clustering, so it is not shown rather than estimated in the browser.</Unavailable>
            <Unavailable title="Diameter">Not computed by the backend. The largest strongly connected component holds {s ? formatPercent((s.strongly_connected_components.largest_share ?? 0) * 100, 1) : '…'} of creators.</Unavailable>
          </div>
        </Card>
      </div>

      <Card title="Top creators by centrality" tip={m.tip}
        subtitle="Values of the 200 highest-ranked creators, as returned by the rankings endpoint"
        actions={<Tabs label="Centrality measure" value={metric} onChange={setMetric} tabs={CENTRALITIES.map((c) => ({ id: c.id, label: c.label }))} />}>
        {top.error && <ErrorState error={top.error} onRetry={top.reload} compact />}
        {!top.data && !top.error && <SkeletonBlock rows={8} />}
        {top.data && top.data.items.length > 0 && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-5">
            <div className="lg:col-span-3">
              <LineView height={280} ariaLabel={`${m.label} by rank for the top 200 creators`} xKey="rank" xLabel="Rank" yLabel={m.label}
                data={top.data.items.map((it) => ({ rank: it.position, value: it.value }))}
                series={[{ key: 'value', label: m.label, color: CHART_COLORS[0] }]} yFormat={(v) => formatScore(v, 4)} />
              <p className="mt-1 text-xs text-muted">How fast the measure falls off with rank: a steep curve means a few creators dominate.</p>
            </div>
            <div className="relative overflow-x-auto lg:col-span-2">
              <table className="w-full" data-testid="centrality-table">
                <thead className="border-b border-line"><tr>
                  <th scope="col" className={thCls}>#</th><th scope="col" className={thCls}>Creator</th>
                  <th scope="col" className={`${thCls} text-right`}>{m.label}</th><th scope="col" className={`${thCls} text-right`}>Comm.</th>
                </tr></thead>
                <tbody className="divide-y divide-line">
                  {top.data.items.slice(0, 10).map((it) => (
                    <tr key={it.influencer_id}>
                      <td className={`${tdCls} ${numCls} text-muted`}>{it.position}</td>
                      <td className={tdCls}>
                        <button type="button" className="font-medium text-accent hover:underline cursor-pointer" onClick={() => navigate('explorer', { q: it.influencer_id })}>{it.influencer_id}</button>
                        <div className="text-xs text-muted">{it.niche ?? ''}</div>
                      </td>
                      <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatScore(it.value, m.digits)}</td>
                      <td className={`${tdCls} ${numCls} text-right`}>#{it.community_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <Button size="sm" variant="ghost" className="mt-2" onClick={() => navigate('explorer')}>Explore all creators <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></Button>
            </div>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card title="How the metrics were computed" className="lg:col-span-2">
          {summary.error && <ErrorState error={summary.error} onRetry={summary.reload} compact />}
          {!summary.data && !summary.error && <SkeletonBlock rows={6} />}
          {summary.data && (() => {
            const a = summary.data;
            const { pagerank: pr, closeness: cl, louvain: lv } = a;
            const bw = a.betweenness.weighted;
            return (
              <MetricList rows={[
                { label: 'PageRank', value: `α ${pr.alpha} · ${pr.graph}`, tip: TIPS.pagerank },
                { label: 'Betweenness', value: `${bw.method}${bw.k ? ` (k = ${bw.k})` : ''}, path length ${bw.path_length}`, tip: TIPS.betweenness },
                { label: 'Closeness', value: cl.direction, tip: TIPS.closeness },
                { label: 'Communities', value: `Louvain, resolution ${lv.resolution}, seed ${lv.seed}, modularity ${lv.modularity}`, tip: TIPS.modularity },
                { label: 'Normalisation', value: a.normalization },
                { label: 'Computed', value: `${new Date(a.computed_at).toLocaleString()} · ${a.config_hash}` },
              ]} />
            );
          })()}
        </Card>
        <Card title="Edge probability and cost">
          {s && (
            <MetricList rows={[
              { label: 'Edge p (min – max)', value: `${formatNumber(s.edge_probability.min, 3)} – ${formatNumber(s.edge_probability.max, 3)}`, tip: TIPS.edgeProb },
              { label: 'Edge p (p25 / p75)', value: `${formatNumber(s.edge_probability.p25, 3)} / ${formatNumber(s.edge_probability.p75, 3)}` },
              { label: 'Median cost', value: formatMoney(s.cost.median ?? null, 'INR') },
              { label: 'Cost range', value: `${formatMoney(s.cost.min ?? null, 'INR')} – ${formatMoney(s.cost.max ?? null, 'INR')}` },
              { label: 'Platforms', value: formatNumber(Object.keys(s.platform_distribution).length) },
            ]} />
          )}
          {!s && !stats.error && <SkeletonBlock rows={5} />}
        </Card>
      </div>

      <Card title="Creators per B2B niche" subtitle="From /graph/stats">
        {s && (
          <BarChartView horizontal height={Math.max(260, Object.keys(s.niche_distribution).length * 22)} ariaLabel="Creators per niche"
            data={Object.entries(s.niche_distribution).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: k, value: v }))}
            valueFormat={(v) => formatNumber(v)} color={CHART_COLORS[1]} />
        )}
        {!s && !stats.error && <SkeletonBlock rows={6} />}
      </Card>
    </div>
  );
}
