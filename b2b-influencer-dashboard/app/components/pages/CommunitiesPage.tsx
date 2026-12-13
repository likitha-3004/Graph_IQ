'use client';

import React, { useMemo, useState } from 'react';
import { Network, Users } from 'lucide-react';
import {
  getAnalyticsSummary, getCommunities, getCommunity, getRankings,
  type AnalyticsSummaryResponse, type CommunitiesResponse, type CommunityResponse, type RankingResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import type { Navigate } from '../../lib/router';
import { formatNumber, formatPercent, formatScore } from '../../lib/format';
import { Badge, Button, Card, Field, Kpi, KpiSkeleton, PageHeader, SkeletonBlock, TIPS, cx, numCls, selectCls, tdCls, thCls } from '../ui/kit';
import { EmptyState, ErrorState, RefreshingBadge } from '../ui/StatePanel';
import { BarChartView, CHART_COLORS } from '../charts';

/**
 * Community Detection: GET /analytics/communities (Louvain partition, sizes,
 * composition), GET /analytics/communities/{id}, members via
 * GET /analytics/rankings?community_id= and the method from GET /analytics/summary.
 */
const MEMBERS_PAGE = 10;

export function CommunitiesPage({ navigate }: { navigate: Navigate }) {
  const list = useApi<CommunitiesResponse>((signal) => getCommunities(1, 200, { signal }), 'communities');
  const method = useApi<AnalyticsSummaryResponse>((signal) => getAnalyticsSummary({ signal }), 'analytics-summary');
  const [minSize, setMinSize] = useState(2);
  const [industry, setIndustry] = useState('');
  const [selected, setSelected] = useState<number | null>(null);
  const cm = list.data;
  const industries = useMemo(() => [...new Set((cm?.items ?? []).map((c) => c.top_industries[0]?.value).filter((v): v is string => !!v))].sort(), [cm]);
  const items = (cm?.items ?? []).filter((c) => c.size >= minSize && (!industry || c.top_industries[0]?.value === industry));
  const active = selected ?? items[0]?.community_id ?? null;
  const lv = method.data?.louvain;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Community Detection"
        description={lv ? `Louvain communities (resolution ${lv.resolution}, ${lv.weighted ? 'weighted by edge probability' : 'unweighted'}, seed ${lv.seed}).`
          : 'Groups of creators that are densely connected to each other.'} />

      <section aria-label="Community overview" data-testid="community-overview" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {list.error && <div className="col-span-full"><ErrorState error={list.error} onRetry={list.reload} compact /></div>}
        {!cm && !list.error && <KpiSkeleton count={4} />}
        {cm && (
          <>
            <Kpi label="Communities" value={formatNumber(cm.count)} sub={`${formatNumber(cm.distribution.histogram['1'] ?? 0)} contain a single creator`} tone="violet" />
            <Kpi label="Modularity" value={formatNumber(cm.modularity, 4)} sub="Louvain partition quality" tip={TIPS.modularity} />
            <Kpi label="Largest community" value={formatNumber(cm.distribution.largest)} sub="creators" tone="sky" />
            <Kpi label="Algorithm" value="Louvain" sub={lv ? `resolution ${lv.resolution} · weight ${lv.weight ?? 'none'}` : 'method from /analytics/summary'} />
          </>
        )}
      </section>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Community sizes" subtitle="Largest 30 multi-creator communities">
          {!cm && !list.error && <SkeletonBlock rows={6} />}
          {cm && (
            <BarChartView height={240} ariaLabel="Size of the largest communities" xLabel="Community" yLabel="Creators"
              data={cm.items.filter((c) => c.size > 1).slice(0, 30).map((c) => ({ label: `#${c.community_id}`, value: c.size, color: c.community_id === active ? CHART_COLORS[0] : CHART_COLORS[2] }))}
              valueFormat={(v) => formatNumber(v)} />
          )}
        </Card>
        <Card title="Size distribution" subtitle="Communities per size band (backend bins)">
          {cm && (
            <BarChartView height={240} ariaLabel="Communities per size band" xLabel="Members" yLabel="Communities"
              data={Object.entries(cm.distribution.histogram).map(([k, v]) => ({ label: k, value: v }))} valueFormat={(v) => formatNumber(v)} color={CHART_COLORS[1]} />
          )}
          {!cm && !list.error && <SkeletonBlock rows={6} />}
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <Card className="xl:col-span-5" title="Community statistics"
          actions={
            <div className="flex flex-wrap gap-2">
              <Field label="Min size" htmlFor="cm-min">
                <select id="cm-min" className={`${selectCls} w-28`} value={minSize} onChange={(e) => setMinSize(Number(e.target.value))}>
                  <option value={1}>Any</option><option value={2}>≥ 2</option><option value={50}>≥ 50</option><option value={100}>≥ 100</option>
                </select>
              </Field>
              <Field label="Main industry" htmlFor="cm-ind">
                <select id="cm-ind" className={`${selectCls} w-44`} value={industry} onChange={(e) => setIndustry(e.target.value)}>
                  <option value="">All</option>
                  {industries.map((i) => <option key={i} value={i}>{i}</option>)}
                </select>
              </Field>
            </div>
          } bodyClassName="px-0 sm:px-0 pb-0 sm:pb-0">
          {cm && items.length === 0 && <div className="p-5"><EmptyState title="No community matches these filters" /></div>}
          {cm && items.length > 0 && (
            <div className="relative max-h-[560px] overflow-auto">
              <table className="w-full" data-testid="community-list">
                <caption className="sr-only">Communities, largest first</caption>
                <thead className="sticky top-0 border-y border-line bg-card"><tr>
                  <th scope="col" className={thCls}>Community</th><th scope="col" className={`${thCls} text-right`}>Size</th>
                  <th scope="col" className={`${thCls} text-right`}>Internal edges</th><th scope="col" className={thCls}>Main industry</th>
                </tr></thead>
                <tbody className="divide-y divide-line">
                  {items.map((c) => (
                    <tr key={c.community_id} className={cx(active === c.community_id ? 'bg-accent/10' : 'hover:bg-elevated/40')}>
                      <td className={tdCls}>
                        <button type="button" onClick={() => setSelected(c.community_id)} aria-pressed={active === c.community_id}
                          aria-label={`Open community ${c.community_id}`}
                          className={cx('font-mono font-medium cursor-pointer', active === c.community_id ? 'text-accent' : 'text-fg hover:text-accent')}>#{c.community_id}</button>
                      </td>
                      <td className={`${tdCls} ${numCls} text-right`}>{formatNumber(c.size)}</td>
                      <td className={`${tdCls} ${numCls} text-right`}>{formatNumber(c.internal_edges)}</td>
                      <td className={`${tdCls} max-w-[180px] truncate`}>{c.top_industries[0]?.value ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <div className="xl:col-span-7">
          {active === null ? <Card><EmptyState title="Select a community" /></Card>
            : <CommunityDetail key={active} id={active} navigate={navigate} />}
        </div>
      </div>
    </div>
  );
}

function Composition({ title, rows, color }: { title: string; rows: { value?: string | null; count: number; share: number }[]; color: string }) {
  return (
    <div className="min-w-0">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
      {rows.length === 0 ? <p className="text-xs text-muted">—</p> : (
        <ul className="flex flex-col gap-1.5">
          {rows.slice(0, 5).map((r, i) => (
            <li key={r.value ?? `u${i}`} className="text-xs">
              <div className="flex justify-between gap-2"><span className="truncate text-fg-2" title={r.value ?? 'Unknown'}>{r.value ?? 'Unknown'}</span>
                <span className={`${numCls} text-muted`}>{formatPercent(r.share * 100, 0)}</span></div>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-elevated" aria-hidden="true">
                <div className="h-full rounded-full" style={{ width: `${Math.min(100, r.share * 100)}%`, background: color }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function CommunityDetail({ id, navigate }: { id: number; navigate: Navigate }) {
  const det = useApi<CommunityResponse>((signal) => getCommunity(id, { signal }), `community-${id}`);
  const [page, setPage] = useState(1);
  const members = useApi<RankingResponse>(
    (signal) => getRankings({ rank_by: 'influence_score', community_id: id, active_only: false, page, page_size: MEMBERS_PAGE }, { signal }),
    `community-members-${id}-${page}`, (d) => d.items.length === 0);
  const d = det.data;
  const m = members.data;
  return (
    <Card title={`Community #${id}`} testId="community-detail"
      actions={
        <>
          <Button size="sm" icon={Network} onClick={() => navigate('topology', { community: id })}>Highlight in Network Topology</Button>
          <Button size="sm" icon={Users} onClick={() => navigate('explorer', { community: id })}>Explore members</Button>
        </>
      }>
      {det.error && <ErrorState error={det.error} onRetry={det.reload} compact />}
      {!d && !det.error && <SkeletonBlock rows={5} label="Loading community…" />}
      {d && (
        <div className="flex flex-col gap-5">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Kpi label="Members" value={formatNumber(d.size)} sub={`${formatNumber(d.active_members)} active`} />
            <Kpi label="Internal edges" value={formatNumber(d.internal_edges)} tone="sky" tip="Relationships between two members of this community." />
            <Kpi label="Edges out" value={formatNumber(d.edges_out_of_community)} tone="violet" tip="Relationships from a member to a creator outside the community." />
            <Kpi label="Edges in" value={formatNumber(d.edges_into_community)} tone="violet" tip="Relationships from outside into the community." />
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <Composition title="Industries" rows={d.top_industries} color={CHART_COLORS[0]} />
            <Composition title="Niches" rows={d.top_niches} color={CHART_COLORS[1]} />
            <Composition title="Platforms" rows={d.top_platforms} color={CHART_COLORS[2]} />
          </div>
        </div>
      )}
      <div className="mt-5 flex items-center gap-2">
        <h3 className="text-sm font-semibold text-fg">Top influencers in this community</h3>
        <Badge>by influence score</Badge>
        <RefreshingBadge show={members.status === 'refreshing'} />
      </div>
      {members.error && <ErrorState error={members.error} onRetry={members.reload} compact />}
      {members.status === 'loading' && !m && <SkeletonBlock rows={5} />}
      {members.status === 'empty' && <EmptyState title="No members returned" />}
      {m && m.items.length > 0 && (
        <>
          <div className="relative mt-2 overflow-x-auto">
            <table className="w-full" data-testid="community-members">
              <thead className="border-b border-line"><tr>
                <th scope="col" className={thCls}>#</th><th scope="col" className={thCls}>Creator</th><th scope="col" className={thCls}>Niche</th>
                <th scope="col" className={`${thCls} text-right`}>Influence</th><th scope="col" className={`${thCls} text-right`}>PageRank</th>
                <th scope="col" className={`${thCls} text-right`}>Degree c.</th>
              </tr></thead>
              <tbody className="divide-y divide-line">
                {m.items.map((it) => (
                  <tr key={it.influencer_id}>
                    <td className={`${tdCls} ${numCls} text-muted`}>{it.position}</td>
                    <td className={tdCls}>
                      <button type="button" className="font-medium text-accent hover:underline cursor-pointer" title="Open in Influencer Explorer"
                        onClick={() => navigate('explorer', { q: it.influencer_id })}>{it.influencer_id}</button>
                      <div className="text-xs text-muted">{it.name}{it.account_active === false ? ' · inactive' : ''}</div>
                    </td>
                    <td className={tdCls}>{it.niche ?? '—'}</td>
                    <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatScore(it.influence_score, 4)}</td>
                    <td className={`${tdCls} ${numCls} text-right`}>{formatScore(it.pagerank, 5)}</td>
                    <td className={`${tdCls} ${numCls} text-right`}>{formatScore(it.degree_centrality, 5)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-2 flex items-center justify-between text-xs text-muted">
            <span>{formatNumber(m.total)} members · page {m.page} of {formatNumber(Math.max(1, m.pages))}</span>
            <div className="flex gap-2">
              <Button size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <Button size="sm" disabled={page >= m.pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          </div>
        </>
      )}
    </Card>
  );
}
