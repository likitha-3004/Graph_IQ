'use client';

import React from 'react';
import { ArrowRight, Boxes, GitCompareArrows, Network, Share2, Target, Users, Waypoints } from 'lucide-react';
import {
  getDashboardSummary, getGraphStats, listCampaigns,
  type CampaignListResponse, type DashboardResponse, type GraphStatsResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useWorkspace } from '../../lib/workspace';
import type { Navigate } from '../../lib/router';
import { formatMoney, formatNumber, formatPercent, formatScore, formatTime } from '../../lib/format';
import { Badge, Button, Card, Kpi, KpiSkeleton, MetricList, PageHeader, SkeletonBlock, TIPS, numCls, tdCls, thCls } from '../ui/kit';
import { EmptyState, ErrorState } from '../ui/StatePanel';
import { BarChartView, CHART_COLORS, DonutView } from '../charts';

/**
 * Overview: GET /dashboard/summary (totals, top influencers, communities, analytics
 * config), GET /graph/stats (degree and industry distribution) and GET /campaigns,
 * plus the latest optimizer result of this session. No value is derived here.
 */
export function OverviewPage({ navigate }: { navigate: Navigate }) {
  const { currency, inrPerUsd, lastOptimization } = useWorkspace();
  const summary = useApi<DashboardResponse>((signal) => getDashboardSummary(8, { signal }), 'dashboard-summary');
  const stats = useApi<GraphStatsResponse>((signal) => getGraphStats({ signal }), 'graph-stats');
  const campaigns = useApi<CampaignListResponse>((signal) => listCampaigns({ signal }), 'dashboard-campaigns', (d) => d.count === 0);
  const d = summary.data;
  const s = stats.data;
  const money = (v: number | null | undefined) => formatMoney(v ?? null, currency, { rate: inrPerUsd });
  const last = lastOptimization?.result;

  const quick: { label: string; to: Parameters<Navigate>[0]; icon: typeof Network }[] = [
    { label: 'Explore network', to: 'topology', icon: Network },
    { label: 'Find influencers', to: 'explorer', icon: Users },
    { label: 'Run optimization', to: 'optimizer', icon: Target },
    { label: 'Compare algorithms', to: 'comparison', icon: GitCompareArrows },
    { label: 'Analyze communities', to: 'communities', icon: Boxes },
  ];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Overview"
        description={d ? `${d.dataset.synthetic ? 'Synthetic' : 'Real'} dataset v${d.dataset.dataset_version} · validation ${d.dataset.validation_status}`
          : 'Network totals, top influencers and your latest results.'}
        actions={<Button variant="primary" icon={Target} onClick={() => navigate('optimizer')}>Run optimization</Button>} />

      <section aria-label="Key metrics" data-testid="graph-stats" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {summary.error && <div className="col-span-full"><ErrorState error={summary.error} onRetry={summary.reload} compact /></div>}
        {!d && !summary.error && <KpiSkeleton count={8} />}
        {d && (
          <>
            <Kpi testId="kpi-creators" label="Total influencers" icon={Users} value={formatNumber(d.network.num_nodes)}
              sub={`${formatNumber(d.network.isolated_nodes)} with no connections`} tip="Creators in the loaded dataset." />
            <Kpi testId="kpi-active" label="Active accounts" icon={Users} tone="sky" value={formatNumber(d.network.active_nodes)}
              sub={`${formatNumber(d.network.num_nodes - d.network.active_nodes)} inactive`} tip="Creators whose account_active flag is set. Optimizers use only these by default." />
            <Kpi testId="kpi-edges" label="Network connections" icon={Share2} value={formatNumber(d.network.num_edges)}
              sub="directed influence relationships" tip="Directed edges: an arrow from A to B means B follows A, so influence can flow from A to B." />
            <Kpi testId="kpi-communities" label="Communities" icon={Boxes} tone="violet" value={formatNumber(d.communities.count)}
              sub={`modularity ${formatNumber(d.communities.modularity, 3)}`} tip={TIPS.modularity} />
            <Kpi label="Mean degree" value={s ? formatNumber(s.in_degree.mean, 2) : '…'} sub={s ? `max in ${formatNumber(s.in_degree.max)} · max out ${formatNumber(s.out_degree.max)}` : 'loading'} tip={TIPS.meanDegree} />
            <Kpi label="Network density" value={d.network.density.toExponential(2)} sub={`reciprocity ${formatPercent(d.network.reciprocity * 100, 1)}`} tip={TIPS.density} />
            <Kpi label="Latest expected spread" icon={Waypoints} tone="sky"
              value={last ? formatNumber(last.expected_ic_spread, 1) : '—'}
              sub={last ? `${last.algorithm_name}, ${last.seed_count} seeds` : 'run the optimizer to see a spread'} tip={TIPS.spread} />
            <Kpi label="Saved campaigns" icon={Target} tone="violet"
              value={campaigns.data ? formatNumber(campaigns.data.count) : campaigns.error ? '—' : '…'}
              sub="stored in your account" tip="Campaigns you created; each keeps its settings, portfolio and run history." />
          </>
        )}
      </section>

      <Card title="Quick actions" bodyClassName="flex flex-wrap gap-2">
        {quick.map((q) => (
          <Button key={q.label} icon={q.icon} onClick={() => navigate(q.to)}>{q.label}</Button>
        ))}
      </Card>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Top influencers by influence score" tip={TIPS.influence}
          actions={<Button size="sm" variant="ghost" onClick={() => navigate('explorer')}>All influencers <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></Button>}>
          {!d && !summary.error && <SkeletonBlock rows={6} />}
          {d && d.top_influencers.length === 0 && <EmptyState title="No active creators" />}
          {d && d.top_influencers.length > 0 && (
            <div className="grid grid-cols-1 gap-4 2xl:grid-cols-5">
              <div className="2xl:col-span-2">
                <BarChartView horizontal height={260} ariaLabel="Influence score of the top influencers"
                  data={d.top_influencers.map((n) => ({ label: n.influencer_id, value: n.influence_score }))}
                  valueFormat={(v) => v.toFixed(2)} />
              </div>
              <div className="relative overflow-x-auto 2xl:col-span-3">
                <table className="w-full" data-testid="top-influencers">
                  <caption className="sr-only">Top active creators ranked by the backend influence score</caption>
                  <thead className="border-b border-line">
                    <tr><th scope="col" className={thCls}>Influencer</th><th scope="col" className={`${thCls} text-right`}>Score</th>
                      <th scope="col" className={`${thCls} text-right`}>PageRank</th><th scope="col" className={`${thCls} text-right`}>Degree c.</th>
                      <th scope="col" className={`${thCls} text-right`}>Comm.</th></tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {d.top_influencers.map((n) => (
                      <tr key={n.influencer_id} className="hover:bg-elevated/40">
                        <td className={tdCls}>
                          <button type="button" className="font-medium text-accent hover:underline cursor-pointer" title="Open in Influencer Explorer"
                            onClick={() => navigate('explorer', { q: n.influencer_id })}>{n.influencer_id}</button>
                          <div className="text-xs text-muted">{n.niche ?? '—'}</div>
                        </td>
                        <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatScore(n.influence_score, 3)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatScore(n.pagerank, 5)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatScore(n.degree_centrality, 4)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>#{n.community_id}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </Card>

        <Card title="Industry mix" subtitle="Creators per B2B industry (from /graph/stats)">
          {stats.error && <ErrorState error={stats.error} onRetry={stats.reload} compact />}
          {!s && !stats.error && <SkeletonBlock rows={5} />}
          {s && (() => {
            const rows = Object.entries(s.industry_distribution).sort((a, b) => b[1] - a[1]);
            return (
              <>
                <DonutView height={180} ariaLabel="Creators per industry" valueFormat={(v) => formatNumber(v)}
                  data={rows.map(([k, v], i) => ({ label: k, value: v, color: CHART_COLORS[i % CHART_COLORS.length] }))}
                  center={{ value: formatNumber(s.num_nodes), label: 'creators' }} />
                <ul className="mt-3 flex flex-col gap-1.5 text-xs">
                  {rows.map(([k, v], i) => (
                    <li key={k} className="flex items-center gap-2">
                      <span className="h-2 w-2 rounded-sm" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} aria-hidden="true" />
                      <span className="flex-1 truncate text-fg-2">{k}</span><span className={`${numCls} text-muted`}>{formatNumber(v)}</span>
                    </li>
                  ))}
                </ul>
              </>
            );
          })()}
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Community size distribution" tip={TIPS.modularity}
          subtitle={d ? `${formatNumber(d.communities.count)} Louvain communities, largest first` : undefined}
          actions={<Button size="sm" variant="ghost" onClick={() => navigate('communities')}>Communities <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></Button>}>
          {!d && !summary.error && <SkeletonBlock rows={5} />}
          {d && (
            <BarChartView height={230} ariaLabel="Size of the largest communities" xLabel="Community (largest first)" yLabel="Creators"
              data={d.communities.distribution.sizes_desc.filter((x) => x > 1).slice(0, 30).map((v, i) => ({ label: `#${i}`, value: v }))}
              valueFormat={(v) => formatNumber(v)} color={CHART_COLORS[2]} />
          )}
        </Card>
        <Card title="Connectivity" tip={TIPS.components}>
          {!d && !summary.error && <SkeletonBlock rows={5} />}
          {d && (
            <MetricList rows={[
              { label: 'Weak components', value: formatNumber(d.network.weakly_connected_components.count), tip: TIPS.components },
              { label: 'Largest weak component', value: formatPercent(d.network.weakly_connected_components.largest_share * 100, 1) },
              { label: 'Strong components', value: formatNumber(d.network.strongly_connected_components.count) },
              { label: 'Largest strong component', value: formatPercent(d.network.strongly_connected_components.largest_share * 100, 1) },
              { label: 'Mean edge probability', value: formatNumber(d.network.edge_probability.mean, 4), tip: TIPS.edgeProb },
              { label: 'Isolated creators', value: formatNumber(d.network.isolated_nodes) },
            ]} />
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Latest optimization (this session)" testId="latest-optimization">
          {last && lastOptimization ? (
            <div className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                <Badge tone={last.classification === 'heuristic' ? 'warning' : 'accent'}>{last.classification}</Badge>
                {last.algorithm_name} · finished {formatTime(lastOptimization.completedAt)}
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Kpi label="Selected" value={formatNumber(last.seed_count)} sub="influencers" />
                <Kpi label="Expected IC spread" value={formatNumber(last.expected_ic_spread, 1)} tip={TIPS.ci}
                  sub={`95% CI ${formatNumber(last.evaluation.confidence_interval[0], 1)}–${formatNumber(last.evaluation.confidence_interval[1], 1)}`} />
                <Kpi label="Spent" value={money(last.total_cost)} sub={`of ${money(last.budget)}`} />
                <Kpi label="Remaining" value={money(last.remaining_budget)} />
              </div>
              <Button className="self-start" size="sm" onClick={() => navigate('optimizer')}>Open in Budget Optimizer</Button>
            </div>
          ) : (
            <EmptyState title="No optimization yet"
              action={<Button size="sm" variant="primary" onClick={() => navigate('optimizer')}>Open Budget Optimizer</Button>}>
              Results from the Budget Optimizer appear here while you are signed in.
            </EmptyState>
          )}
        </Card>

        <Card title="Recent campaign activity" testId="recent-campaigns"
          actions={campaigns.data && campaigns.data.count > 0 ? <Button size="sm" variant="ghost" onClick={() => navigate('campaigns')}>Manage <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></Button> : undefined}>
          {campaigns.error && <ErrorState error={campaigns.error} onRetry={campaigns.reload} compact />}
          {campaigns.status === 'loading' && <SkeletonBlock rows={4} />}
          {campaigns.status === 'empty' && (
            <EmptyState title="No saved campaigns"
              action={<Button size="sm" onClick={() => navigate('campaigns')}>Create a campaign</Button>}>
              Save an optimizer result or create a campaign to keep its settings and run history.
            </EmptyState>
          )}
          {campaigns.data && campaigns.data.items.length > 0 && (
            <ul className="divide-y divide-line">
              {[...campaigns.data.items].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 5).map((c) => (
                <li key={c.campaign_id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                  <div className="min-w-0">
                    <div className="truncate font-medium text-fg">{c.name}</div>
                    <div className="text-xs text-muted">updated {new Date(c.updated_at).toLocaleString()}</div>
                  </div>
                  <div className={`${numCls} shrink-0 text-right text-xs text-fg-2`}>
                    {money(c.budget)}<div className="text-muted">{c.portfolio_size} seeds · {c.run_count} runs</div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {d && (
        <p className="text-xs text-faint">
          Analytics {d.analytics.config_hash}{d.analytics.computed_at ? ` · computed ${new Date(d.analytics.computed_at).toLocaleString()}` : ''}
          {' '}· influence score = {Object.entries(d.analytics.score_weights).map(([k, v]) => `${v} × ${k}`).join(' + ')} ({d.analytics.influence_score_type}).
          {' '}The dataset has no history, so no growth trend or period-over-period change is shown.
        </p>
      )}
    </div>
  );
}
