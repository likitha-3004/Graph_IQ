'use client';

import React, { useState } from 'react';
import { Network, Waypoints } from 'lucide-react';
import { getNeighbors, getNodeDetails, type NeighborsResponse, type NodeDetailsResponse } from '../lib/api';
import { useApi } from '../lib/useApi';
import { useWorkspace } from '../lib/workspace';
import { formatMoney, formatNumber, formatPercent, formatScore } from '../lib/format';
import { Badge, Button, MetricList, SkeletonBlock, Tabs, TIPS, numCls } from './ui/kit';
import { ErrorState } from './ui/StatePanel';

/**
 * One creator's profile: GET /analytics/nodes/{id} (metrics, ranks) and
 * GET /graph/neighbors/{id} (who influences it, whom it influences).
 */
export function CreatorProfile({ id, onOpenGraph, onSimulate, onSelectCreator }: {
  id: string; onOpenGraph?: (id: string) => void; onSimulate?: (id: string) => void; onSelectCreator?: (id: string) => void;
}) {
  const { currency, inrPerUsd } = useWorkspace();
  const det = useApi<NodeDetailsResponse>((signal) => getNodeDetails(id, { signal }), `node-${id}`);
  const [dir, setDir] = useState<'out' | 'in'>('out');
  const nb = useApi<NeighborsResponse>((signal) => getNeighbors(id, dir, 1, 10, { signal }), `nb-${id}-${dir}`);
  const d = det.data;
  const page = dir === 'out' ? nb.data?.outgoing : nb.data?.incoming;

  if (det.error) return <ErrorState error={det.error} onRetry={det.reload} />;
  if (!d) return <SkeletonBlock rows={10} label="Loading creator profile…" />;
  return (
    <div className="flex flex-col gap-5" data-testid="creator-profile">
      <div>
        <div className="text-lg font-semibold text-fg">{d.name ?? d.influencer_id}</div>
        <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted">
          <span className="font-mono">{d.influencer_id}</span>
          {d.industry && <Badge tone="sky">{d.industry}</Badge>}
          {d.niche && <Badge>{d.niche}</Badge>}
          <Badge tone="violet">Community #{d.community_id}</Badge>
          {d.account_active === false && <Badge tone="warning">inactive account</Badge>}
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {onOpenGraph && <Button size="sm" icon={Network} onClick={() => onOpenGraph(d.influencer_id)}>Show in Network Topology</Button>}
          {onSimulate && <Button size="sm" icon={Waypoints} onClick={() => onSimulate(d.influencer_id)}>Simulate as seed</Button>}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <div>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Audience and cost</h3>
          <MetricList rows={[
            { label: 'Platform', value: d.platform ?? '—' },
            { label: 'Followers', value: formatNumber(d.followers) },
            { label: 'Engagement rate', value: d.engagement_rate == null ? '—' : formatPercent(d.engagement_rate * 100, 2) },
            { label: 'Cost quote', value: formatMoney(d.cost_quote ?? null, currency, { rate: inrPerUsd }) },
          ]} />
        </div>
        <div>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Network metrics</h3>
          <MetricList rows={[
            { label: 'Influence score', value: formatScore(d.influence_score.score, 4), tip: TIPS.influence },
            { label: 'PageRank', value: formatScore(d.pagerank, 6), tip: TIPS.pagerank },
            { label: 'Betweenness', value: formatScore(d.betweenness, 6), tip: TIPS.betweenness },
            { label: 'Closeness', value: formatScore(d.closeness, 6), tip: TIPS.closeness },
            { label: 'Degree centrality', value: d.degree_metrics.degree_centrality == null ? '—' : formatScore(d.degree_metrics.degree_centrality, 5), tip: TIPS.degree },
            { label: 'In / out degree', value: `${formatNumber(d.degree_metrics.in_degree)} / ${formatNumber(d.degree_metrics.out_degree)}` },
            ...(d.expected_spread_singleton ? [{ label: 'Single-seed spread', value: `${formatNumber(d.expected_spread_singleton.value, 2)}`, tip: `${TIPS.spread} Evaluated with ${d.expected_spread_singleton.simulation_count} simulations.` }] : []),
          ]} />
        </div>
      </div>
      <div>
        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Rank among all creators</h3>
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(d.rank).map(([k, v]) => <Badge key={k}>{k.replace(/_/g, ' ')}: #{formatNumber(v)}</Badge>)}
        </div>
      </div>
      <div>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">Connected influencers</h3>
          <Tabs label="Connection direction" value={dir} onChange={setDir}
            tabs={[{ id: 'out', label: 'Influences' }, { id: 'in', label: 'Influenced by' }]} />
        </div>
        {nb.error && <ErrorState error={nb.error} onRetry={nb.reload} compact />}
        {!nb.data && !nb.error && <SkeletonBlock rows={4} />}
        {page && (
          <>
            <p className="mb-1.5 text-xs text-muted">{formatNumber(page.total)} {dir === 'out' ? 'followers this creator can influence' : 'creators it follows'}{page.total > page.items.length ? `, strongest ${page.items.length} shown` : ''}</p>
            {page.items.length === 0 ? <p className="text-sm text-muted">None.</p> : (
              <ul className="divide-y divide-line rounded-lg border border-line">
                {page.items.map((it) => (
                  <li key={it.neighbor.influencer_id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
                    <div className="min-w-0">
                      {onSelectCreator ? (
                        <button type="button" className="font-medium text-accent hover:underline cursor-pointer" onClick={() => onSelectCreator(it.neighbor.influencer_id)}>{it.neighbor.influencer_id}</button>
                      ) : <span className="font-medium text-fg">{it.neighbor.influencer_id}</span>}
                      <div className="truncate text-xs text-muted">{it.neighbor.niche ?? ''}{it.reciprocal ? ' · mutual' : ''}</div>
                    </div>
                    <span className={`${numCls} text-xs text-fg-2`} title="Influence probability on this edge">p = {formatScore(it.influence_probability ?? it.activation_probability, 3)}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </div>
  );
}
