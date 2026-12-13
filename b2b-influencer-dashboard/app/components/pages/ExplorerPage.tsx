'use client';

import React, { useEffect, useState } from 'react';
import { ArrowDown, ArrowUp, Download, Eye, Network, Waypoints, X } from 'lucide-react';
import {
  RANK_METRICS, getCommunities, getRankings,
  type CommunitiesResponse, type RankingItem, type RankingResponse,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useWorkspace } from '../../lib/workspace';
import type { Navigate } from '../../lib/router';
import { formatMoney, formatNumber, formatScore, toInr } from '../../lib/format';
import { downloadCsv } from '../../lib/csv';
import { Badge, Button, Card, Drawer, Field, IconButton, PageHeader, SkeletonBlock, TIPS, InfoTip, cx, inputCls, numCls, selectCls, tdCls, thCls } from '../ui/kit';
import { EmptyState, ErrorState, RefreshingBadge } from '../ui/StatePanel';
import { CreatorProfile } from '../CreatorProfile';

/**
 * Influencer Explorer: GET /analytics/rankings with backend search, sort, order,
 * industry / niche / community / inactive / cost / influence-score filters and
 * paging; profiles from /analytics/nodes/{id} and /graph/neighbors/{id}.
 */
const PAGE_SIZE = 25;
const SORTABLE: { key: string; title: string; digits: number; tip: string }[] = [
  { key: 'influence_score', title: 'Influence', digits: 3, tip: TIPS.influence },
  { key: 'pagerank', title: 'PageRank', digits: 5, tip: TIPS.pagerank },
  { key: 'betweenness', title: 'Betweenness', digits: 5, tip: TIPS.betweenness },
  { key: 'degree_centrality', title: 'Degree c.', digits: 4, tip: TIPS.degree },
];
const CSV_HEADERS = ['influencer_id', 'name', 'industry', 'niche', 'platform', 'followers', 'cost_inr', 'influence_score', 'pagerank',
  'betweenness', 'degree_centrality', 'closeness', 'community_id', 'account_active', 'global_rank'];
const csvRow = (r: RankingItem) => [r.influencer_id, r.name, r.industry, r.niche, r.platform, r.followers, r.cost_quote, r.influence_score,
  r.pagerank, r.betweenness, r.degree_centrality, r.closeness, r.community_id, r.account_active, r.global_rank];

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}
const num = (s: string): number | null => (s.trim() === '' || !Number.isFinite(Number(s)) ? null : Number(s));

export function ExplorerPage({ params, navigate }: { params: URLSearchParams; navigate: Navigate }) {
  const { currency, inrPerUsd, taxonomy } = useWorkspace();
  const communities = useApi<CommunitiesResponse>((signal) => getCommunities(1, 200, { signal }), 'communities');
  const urlQ = params.get('q') ?? '';
  const [searchInput, setSearchInput] = useState(urlQ);
  const [lastUrlQ, setLastUrlQ] = useState(urlQ);
  if (urlQ !== lastUrlQ) { setLastUrlQ(urlQ); setSearchInput(urlQ); }  // a new global search
  const search = useDebounced(searchInput.trim(), 300);
  const [rankBy, setRankBy] = useState('influence_score');
  const [order, setOrder] = useState<'desc' | 'asc'>('desc');
  const [industry, setIndustry] = useState('');
  const [niche, setNiche] = useState('');
  const [community, setCommunity] = useState<number | null>(() => {
    const c = params.get('community');
    return c !== null && /^\d+$/.test(c) ? Number(c) : null;
  });
  const [includeInactive, setIncludeInactive] = useState(false);
  const [minScore, setMinScore] = useState('');
  const [costMinInput, setCostMinInput] = useState('');
  const [costMaxInput, setCostMaxInput] = useState('');
  const costMin = useDebounced(costMinInput, 400);
  const costMax = useDebounced(costMaxInput, 400);
  const [selected, setSelected] = useState<Map<string, RankingItem>>(new Map());
  const [profile, setProfile] = useState<string | null>(null);

  const cMin = num(costMin);
  const cMax = num(costMax);
  const costError = (cMin !== null && cMin < 0) || (cMax !== null && cMax < 0) ? 'Costs cannot be negative.'
    : cMin !== null && cMax !== null && cMin > cMax ? 'Minimum cost is above the maximum.' : null;
  const minCostInr = cMin === null ? null : toInr(cMin, currency, inrPerUsd);
  const maxCostInr = cMax === null ? null : toInr(cMax, currency, inrPerUsd);

  const querySig = JSON.stringify([search, rankBy, order, industry, niche, community, includeInactive, minScore, minCostInr, maxCostInr]);
  const [paging, setPaging] = useState({ sig: querySig, page: 1 });
  const page = paging.sig === querySig ? paging.page : 1;
  const setPage = (p: number) => setPaging({ sig: querySig, page: p });

  const ranking = useApi<RankingResponse>(costError ? null : (signal) => getRankings({
    rank_by: rankBy, order, page, page_size: PAGE_SIZE, active_only: !includeInactive,
    industry: industry || null, niche: niche || null, community_id: community, search: search || null,
    min_influence_score: minScore ? Number(minScore) : null, min_cost: minCostInr, max_cost: maxCostInr,
  }, { signal }), `${querySig}|${page}`, (d) => d.items.length === 0);

  const r = ranking.data;
  const niches = industry ? (taxonomy?.industry_niches?.[industry] ?? []) : (taxonomy?.niches ?? []);
  const metricLabel = RANK_METRICS.find((m) => m.key === rankBy)?.label ?? rankBy;
  const filtersActive = !!(search || industry || niche || community !== null || includeInactive || minScore || costMinInput || costMaxInput);
  const clearFilters = () => {
    setSearchInput(''); setIndustry(''); setNiche(''); setCommunity(null); setIncludeInactive(false);
    setMinScore(''); setCostMinInput(''); setCostMaxInput('');
  };
  const sortBy = (k: string) => { if (k === rankBy) setOrder((o) => (o === 'desc' ? 'asc' : 'desc')); else { setRankBy(k); setOrder('desc'); } };
  const toggle = (it: RankingItem) => setSelected((m) => { const n = new Map(m); if (n.has(it.influencer_id)) n.delete(it.influencer_id); else n.set(it.influencer_id, it); return n; });
  const pageIds = r?.items.map((i) => i.influencer_id) ?? [];
  const allOnPage = pageIds.length > 0 && pageIds.every((id) => selected.has(id));
  const togglePage = () => setSelected((m) => {
    const n = new Map(m);
    if (allOnPage) pageIds.forEach((id) => n.delete(id)); else r?.items.forEach((it) => n.set(it.influencer_id, it));
    return n;
  });
  const money = (v: number | null | undefined) => formatMoney(v ?? null, currency, { rate: inrPerUsd });

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Influencer Explorer"
        description="Search, sort and filter every creator by the graph metrics the backend computed. Select rows to export them or simulate them as a seed set." />

      <Card>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
          <div className="sm:col-span-2">
            <Field label="Search" htmlFor="ex-search">
              <input id="ex-search" type="search" className={inputCls} placeholder="Name or ID, e.g. user_42" maxLength={100}
                aria-label="Search creators by ID or name" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} />
            </Field>
          </div>
          <Field label="Industry" htmlFor="ex-ind">
            <select id="ex-ind" aria-label="Ranking industry" className={selectCls} value={industry} onChange={(e) => { setIndustry(e.target.value); setNiche(''); }}>
              <option value="">All industries</option>
              {(taxonomy?.industries ?? []).map((i) => <option key={i} value={i}>{i}</option>)}
            </select>
          </Field>
          <Field label="B2B niche" htmlFor="ex-niche">
            <select id="ex-niche" aria-label="Ranking niche" className={selectCls} value={niche} onChange={(e) => setNiche(e.target.value)}>
              <option value="">All niches</option>
              {niches.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </Field>
          <Field label="Community" htmlFor="ex-comm">
            <select id="ex-comm" aria-label="Ranking community" className={selectCls} value={community ?? ''}
              onChange={(e) => setCommunity(e.target.value === '' ? null : Number(e.target.value))}>
              <option value="">All communities</option>
              {(communities.data?.items ?? []).filter((c) => c.size > 1).map((c) => <option key={c.community_id} value={c.community_id}>#{c.community_id} ({c.size})</option>)}
            </select>
          </Field>
          <Field label="Rank by" htmlFor="ex-rank">
            <select id="ex-rank" aria-label="Rank by" className={selectCls} value={rankBy} onChange={(e) => { setRankBy(e.target.value); setOrder('desc'); }}>
              {RANK_METRICS.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}
            </select>
          </Field>
          <Field label="Min influence score" htmlFor="ex-minscore">
            <select id="ex-minscore" aria-label="Minimum influence score" className={selectCls} value={minScore} onChange={(e) => setMinScore(e.target.value)}>
              <option value="">Any</option>
              {['0.1', '0.2', '0.3', '0.4', '0.5'].map((v) => <option key={v} value={v}>≥ {v}</option>)}
            </select>
          </Field>
          <Field label={`Min cost (${currency})`} htmlFor="ex-cmin">
            <input id="ex-cmin" inputMode="decimal" className={inputCls} placeholder="0" value={costMinInput} onChange={(e) => setCostMinInput(e.target.value)} />
          </Field>
          <Field label={`Max cost (${currency})`} htmlFor="ex-cmax" error={costError}>
            <input id="ex-cmax" inputMode="decimal" className={inputCls} placeholder="No limit" value={costMaxInput} onChange={(e) => setCostMaxInput(e.target.value)} />
          </Field>
          <div className="flex items-end gap-3 sm:col-span-2">
            <label className="flex h-9 items-center gap-2 text-sm text-fg-2 cursor-pointer">
              <input type="checkbox" checked={includeInactive} onChange={(e) => setIncludeInactive(e.target.checked)} className="h-4 w-4 accent-[#14B8A6]" />
              Include inactive accounts
            </label>
            {filtersActive && <Button size="sm" variant="ghost" icon={X} onClick={clearFilters}>Clear filters</Button>}
          </div>
        </div>
      </Card>

      {selected.size > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-accent/40 bg-accent/10 px-4 py-2.5 text-sm" data-testid="selection-bar">
          <span className="font-medium text-fg">{selected.size} selected</span>
          <Button size="sm" icon={Download} onClick={() => downloadCsv('graphiq_selected_influencers.csv', CSV_HEADERS, [...selected.values()].map(csvRow))}>Export selected (CSV)</Button>
          <Button size="sm" icon={Waypoints} disabled={selected.size > 50} title={selected.size > 50 ? 'At most 50 seeds' : undefined}
            onClick={() => navigate('propagation', { seeds: [...selected.keys()].join(',') })}>Simulate as seed set</Button>
          <Button size="sm" variant="ghost" onClick={() => setSelected(new Map())}>Clear selection</Button>
        </div>
      )}

      <Card title={r ? `${formatNumber(r.total)} creators` : 'Creators'} subtitle={`Sorted by ${metricLabel}, ${order === 'desc' ? 'highest' : 'lowest'} first`}
        actions={
          <>
            <RefreshingBadge show={ranking.status === 'refreshing'} />
            <Button size="sm" icon={order === 'desc' ? ArrowDown : ArrowUp} onClick={() => setOrder((o) => (o === 'desc' ? 'asc' : 'desc'))}
              aria-label={`Sort order: ${order === 'desc' ? 'highest first' : 'lowest first'}. Activate to reverse.`}>
              {order === 'desc' ? 'Highest first' : 'Lowest first'}
            </Button>
            <Button size="sm" icon={Download} disabled={!r || r.items.length === 0}
              onClick={() => r && downloadCsv(`graphiq_influencers_page${r.page}.csv`, CSV_HEADERS, r.items.map(csvRow))}>Export page</Button>
          </>
        } bodyClassName="px-0 sm:px-0 pb-0 sm:pb-0">
        {costError && <div className="px-5 pb-4"><EmptyState title="Fix the cost range to search" /></div>}
        {ranking.error && <div className="px-5 pb-4"><ErrorState error={ranking.error} onRetry={ranking.reload} compact /></div>}
        {ranking.status === 'loading' && !r && <div className="px-5 pb-5"><SkeletonBlock rows={8} label="Ranking creators…" /></div>}
        {ranking.status === 'empty' && (
          <div className="px-5 pb-5">
            <EmptyState title="No creators match"
              action={filtersActive ? <Button size="sm" onClick={clearFilters}>Clear filters</Button> : undefined}>
              {search ? `Nothing matches “${search}” with these filters.` : 'No creator matches these filters.'}
            </EmptyState>
          </div>
        )}
        {r && r.items.length > 0 && (
          <>
            <div className="relative overflow-x-auto">
              <table className="w-full" data-testid="rankings-table">
                <caption className="sr-only">Creators ranked by {metricLabel}, {order === 'desc' ? 'highest' : 'lowest'} first</caption>
                <thead className="border-y border-line bg-bg/40">
                  <tr>
                    <th scope="col" className={`${thCls} w-10`}>
                      <input type="checkbox" aria-label="Select all creators on this page" checked={allOnPage} onChange={togglePage} className="h-4 w-4 accent-[#14B8A6]" />
                    </th>
                    <th scope="col" className={thCls}>#</th>
                    <th scope="col" className={thCls}>Influencer</th>
                    <th scope="col" className={thCls}>Category</th>
                    <th scope="col" className={`${thCls} text-right`}>Audience</th>
                    {SORTABLE.map((c) => (
                      <th key={c.key} scope="col" className={`${thCls} text-right`} aria-sort={rankBy === c.key ? (order === 'desc' ? 'descending' : 'ascending') : 'none'}>
                        <span className="inline-flex items-center gap-1">
                          <button type="button" onClick={() => sortBy(c.key)} title={`Sort by ${c.title}`}
                            className={cx('inline-flex items-center gap-0.5 uppercase cursor-pointer', rankBy === c.key && 'text-accent')}>
                            {c.title}{rankBy === c.key && (order === 'desc' ? <ArrowDown className="h-3 w-3" aria-hidden="true" /> : <ArrowUp className="h-3 w-3" aria-hidden="true" />)}
                          </button>
                          <InfoTip text={c.tip} label={`About ${c.title}`} />
                        </span>
                      </th>
                    ))}
                    {!SORTABLE.some((c) => c.key === rankBy) && <th scope="col" className={`${thCls} text-right text-accent`}>{metricLabel}</th>}
                    <th scope="col" className={`${thCls} text-right`}>Community</th>
                    <th scope="col" className={`${thCls} text-right`}>Cost</th>
                    <th scope="col" className={`${thCls} text-right`}><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {r.items.map((it) => {
                    const on = selected.has(it.influencer_id);
                    return (
                      <tr key={it.influencer_id} className={cx(on ? 'bg-accent/5' : 'hover:bg-elevated/40')}>
                        <td className={tdCls}><input type="checkbox" aria-label={`Select ${it.influencer_id}`} checked={on} onChange={() => toggle(it)} className="h-4 w-4 accent-[#14B8A6]" /></td>
                        <td className={`${tdCls} ${numCls} text-muted`} title={`Overall rank ${it.global_rank}`}>{it.position}</td>
                        <td className={tdCls}>
                          <button type="button" className="font-medium text-fg hover:text-accent cursor-pointer" onClick={() => setProfile(it.influencer_id)}>{it.name ?? it.influencer_id}</button>
                          <div className="font-mono text-xs text-muted">{it.influencer_id}{it.account_active === false ? ' · inactive' : ''}</div>
                        </td>
                        <td className={tdCls}><div className="text-fg-2">{it.niche ?? '—'}</div><div className="text-xs text-muted">{it.industry ?? ''}</div></td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatNumber(it.followers)}</td>
                        <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatScore(it.influence_score, 3)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatScore(it.pagerank, 5)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatScore(it.betweenness, 5)}</td>
                        <td className={`${tdCls} ${numCls} text-right`}>{formatScore(it.degree_centrality, 4)}</td>
                        {!SORTABLE.some((c) => c.key === rankBy) && <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatScore(it.value, 4)}</td>}
                        <td className={`${tdCls} text-right`}><Badge tone="violet">#{it.community_id}</Badge></td>
                        <td className={`${tdCls} ${numCls} text-right`}>{money(it.cost_quote)}</td>
                        <td className={`${tdCls} text-right`}>
                          <span className="inline-flex gap-0.5">
                            <IconButton label={`Details for ${it.influencer_id}`} icon={Eye} onClick={() => setProfile(it.influencer_id)} />
                            <IconButton label={`Show ${it.influencer_id} in Network Topology`} icon={Network} onClick={() => navigate('topology', { node: it.influencer_id })} />
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-5 py-3 text-xs text-muted">
              <span data-testid="rankings-total">{formatNumber(r.total)} creators · page {r.page} of {formatNumber(Math.max(1, r.pages))}</span>
              <div className="flex gap-2">
                <Button size="sm" disabled={page <= 1 || ranking.status === 'refreshing'} onClick={() => setPage(page - 1)}>Previous</Button>
                <Button size="sm" disabled={page >= r.pages || ranking.status === 'refreshing'} onClick={() => setPage(page + 1)}>Next</Button>
              </div>
            </div>
          </>
        )}
      </Card>

      <Drawer open={profile !== null} onClose={() => setProfile(null)} title="Influencer profile" testId="creator-details">
        {profile && (
          <CreatorProfile key={profile} id={profile} onSelectCreator={setProfile}
            onOpenGraph={(id) => navigate('topology', { node: id })}
            onSimulate={(id) => navigate('propagation', { seeds: id })} />
        )}
      </Drawer>
    </div>
  );
}
