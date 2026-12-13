'use client';

import React, { useState } from 'react';
import { LIMITS, type CommunitySummary, type TaxonomyResponse } from '../../lib/api';
import { FieldError } from '../ui/StatePanel';
import { SIZE_METRICS, type ColorMode, type GraphNode, type HighlightMode, type SizeMetric } from './graphModel';
import type { GraphSource } from './useNetworkData';

const RANK_OPTIONS = [
  { key: 'influence_score', label: 'Influence score' },
  { key: 'pagerank', label: 'PageRank' },
  { key: 'betweenness', label: 'Betweenness' },
  { key: 'out_strength', label: 'Outgoing strength' },
  { key: 'expected_spread', label: 'Single-seed spread' },
];

const label = 'text-xs font-medium text-muted';
const input = 'h-9 bg-bg border border-line rounded-lg px-2.5 text-sm text-fg focus:outline-none focus:border-accent';

export function NetworkControls({
  taxonomy, communities, onLoad, loading,
  sizeMetric, onSizeMetric, colorMode, onColorMode,
  search, onSearch, results, onPickResult, onLoadEgoForQuery,
  showLabels, onShowLabels, highlightMode, onHighlightMode, industryFilter, onIndustryFilter, minScore, onMinScore,
}: {
  taxonomy: TaxonomyResponse | null;
  communities: CommunitySummary[];
  onLoad: (src: GraphSource) => void;
  loading: boolean;
  sizeMetric: SizeMetric;
  onSizeMetric: (m: SizeMetric) => void;
  colorMode: ColorMode;
  onColorMode: (c: ColorMode) => void;
  search: string;
  onSearch: (q: string) => void;
  results: GraphNode[];
  onPickResult: (id: string) => void;
  onLoadEgoForQuery: (id: string) => void;
  showLabels: boolean;
  onShowLabels: (v: boolean) => void;
  highlightMode: HighlightMode;
  onHighlightMode: (m: HighlightMode) => void;
  industryFilter: string;
  onIndustryFilter: (v: string) => void;
  minScore: number;
  onMinScore: (v: number) => void;
}) {
  const [mode, setMode] = useState<'sample' | 'community' | 'ego'>('sample');
  const [maxNodes, setMaxNodes] = useState('120');
  const [hubs, setHubs] = useState('5');
  const [rankBy, setRankBy] = useState('influence_score');
  const [industry, setIndustry] = useState('');
  const [niche, setNiche] = useState('');
  const [communityId, setCommunityId] = useState('');
  const [egoId, setEgoId] = useState('');
  const [radius, setRadius] = useState('1');
  const [err, setErr] = useState<string | null>(null);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const n = Number(maxNodes);
    if (!Number.isInteger(n) || n < 1 || n > LIMITS.graphNodesMax) return setErr(`Nodes must be 1–${LIMITS.graphNodesMax}.`);
    if (mode === 'sample') {
      const h = Number(hubs);
      if (!Number.isInteger(h) || h < 1 || h > 50) return setErr('Hubs must be 1–50.');
      setErr(null);
      onLoad({ kind: 'sample', query: { max_nodes: n, hubs: h, rank_by: rankBy, industry: industry || null, niche: niche || null } });
    } else if (mode === 'community') {
      if (communityId === '') return setErr('Choose a community.');
      setErr(null);
      onLoad({ kind: 'community', communityId: Number(communityId), maxNodes: n });
    } else {
      if (!egoId.trim()) return setErr('Enter an influencer ID, e.g. user_42.');
      setErr(null);
      onLoad({ kind: 'ego', nodeId: egoId.trim(), radius: Number(radius), maxNodes: Math.max(2, n) });
    }
  };

  const niches = taxonomy ? (industry ? taxonomy.industry_niches[industry] ?? [] : taxonomy.niches) : [];
  const q = search.trim();
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-line bg-card p-4">
      <form onSubmit={submit} className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center max-w-full bg-bg border border-line rounded-lg p-1 self-start" role="tablist" aria-label="Graph source">
          {([
            ['sample', 'Hub neighbourhood', 'grain'],
            ['community', 'Community', 'bubble_chart'],
            ['ego', 'Ego network', 'hub'],
          ] as const).map(([k, l]) => (
            <button key={k} type="button" role="tab" aria-selected={mode === k} onClick={() => setMode(k)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium flex items-center gap-1.5 cursor-pointer ${
                mode === k ? 'bg-elevated text-fg' : 'text-muted hover:text-fg'}`}>
              {l}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-end gap-3">
          {mode === 'sample' && (
            <>
              <Field id="nt-hubs" label="Hubs"><input id="nt-hubs" className={`${input} w-16`} value={hubs} onChange={(e) => setHubs(e.target.value)} inputMode="numeric" /></Field>
              <Field id="nt-rank" label="Hubs ranked by">
                <select id="nt-rank" className={input} value={rankBy} onChange={(e) => setRankBy(e.target.value)}>
                  {RANK_OPTIONS.map((o) => <option key={o.key} value={o.key}>{o.label}</option>)}
                </select>
              </Field>
              <Field id="nt-ind" label="Industry">
                <select id="nt-ind" className={input} value={industry} onChange={(e) => { setIndustry(e.target.value); setNiche(''); }}>
                  <option value="">All</option>
                  {taxonomy?.industries.map((i) => <option key={i} value={i}>{i}</option>)}
                </select>
              </Field>
              <Field id="nt-niche" label="Niche">
                <select id="nt-niche" className={input} value={niche} onChange={(e) => setNiche(e.target.value)}>
                  <option value="">All</option>
                  {niches.map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </Field>
            </>
          )}
          {mode === 'community' && (
            <Field id="nt-comm" label="Community">
              <select id="nt-comm" className={`${input} max-w-[320px]`} value={communityId} onChange={(e) => setCommunityId(e.target.value)}>
                <option value="">{communities.length ? 'Choose…' : 'Loading…'}</option>
                {communities.map((c) => (
                  <option key={c.community_id} value={c.community_id}>
                    {c.community_id} · {c.size} members · {c.top_niches[0]?.value ?? c.top_industries[0]?.value ?? ''}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {mode === 'ego' && (
            <>
              <Field id="nt-ego" label="Influencer ID"><input id="nt-ego" className={`${input} w-32`} value={egoId} onChange={(e) => setEgoId(e.target.value)} placeholder="user_42" /></Field>
              <Field id="nt-radius" label="Radius">
                <select id="nt-radius" className={input} value={radius} onChange={(e) => setRadius(e.target.value)}>
                  <option value="1">1 hop</option><option value="2">2 hops</option><option value="3">3 hops</option>
                </select>
              </Field>
            </>
          )}
          <Field id="nt-max" label="Max nodes"><input id="nt-max" className={`${input} w-20`} value={maxNodes} onChange={(e) => setMaxNodes(e.target.value)} inputMode="numeric" /></Field>
          <button type="submit" disabled={loading}
            className="h-9 px-4 rounded-lg bg-accent text-on-accent text-sm font-semibold disabled:opacity-50 cursor-pointer">
            {loading ? 'Loading…' : 'Load graph'}
          </button>
        </div>
        <FieldError message={err} />
      </form>

      <div className="flex flex-wrap items-end gap-3 pt-3 border-t border-line">
        <Field id="nt-size" label="Node size">
          <select id="nt-size" className={input} value={sizeMetric} onChange={(e) => onSizeMetric(e.target.value as SizeMetric)}>
            {SIZE_METRICS.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}
          </select>
        </Field>
        <Field id="nt-color" label="Node colour">
          <select id="nt-color" className={input} value={colorMode} onChange={(e) => onColorMode(e.target.value as ColorMode)}>
            <option value="community">Community</option>
            <option value="industry">Industry</option>
            <option value="metric">Size metric (gradient)</option>
          </select>
        </Field>
        <Field id="nt-hl" label="Highlight on select">
          <select id="nt-hl" className={input} value={highlightMode} onChange={(e) => onHighlightMode(e.target.value === 'in' ? 'in' : e.target.value === 'out' ? 'out' : 'both')}>
            <option value="both">Incoming and outgoing</option>
            <option value="in">Incoming (who influences it)</option>
            <option value="out">Outgoing (whom it influences)</option>
          </select>
        </Field>
        <Field id="nt-indf" label="Show industry">
          <select id="nt-indf" className={`${input} max-w-[200px]`} value={industryFilter} onChange={(e) => onIndustryFilter(e.target.value)}>
            <option value="">All industries</option>
            {taxonomy?.industries.map((i) => <option key={i} value={i}>{i}</option>)}
          </select>
        </Field>
        <div className="flex flex-col gap-1">
          <label htmlFor="nt-minscore" className={label}>Min influence score: {minScore.toFixed(2)}</label>
          <input id="nt-minscore" type="range" min={0} max={1} step={0.05} value={minScore} onChange={(e) => onMinScore(Number(e.target.value))}
            className="h-9 w-36 accent-[#14B8A6]" />
        </div>
        <label className="flex h-9 items-center gap-2 text-sm text-fg-2 cursor-pointer">
          <input type="checkbox" checked={showLabels} onChange={(e) => onShowLabels(e.target.checked)} className="h-4 w-4 accent-[#14B8A6]" />
          Show labels
        </label>
        <div className="flex flex-col gap-1 relative flex-1 min-w-[220px]">
          <label htmlFor="nt-search" className={label}>Search loaded graph</label>
          <input id="nt-search" className={input} value={search} onChange={(e) => onSearch(e.target.value)} placeholder="ID or name, e.g. user_42" autoComplete="off" />
          {q && (
            <div className="absolute top-full mt-1 left-0 right-0 z-20 bg-elevated border border-line-strong rounded-lg shadow-xl max-h-60 overflow-y-auto" role="listbox">
              {results.map((n) => (
                <button key={n.id} type="button" role="option" aria-selected={false} onClick={() => onPickResult(n.id)}
                  className="w-full text-left px-3 py-1.5 text-xs hover:bg-surface-container-highest flex justify-between gap-2 cursor-pointer">
                  <span className="font-mono text-primary">{n.id}</span>
                  <span className="text-outline truncate">{n.niche}</span>
                </button>
              ))}
              {!results.some((n) => n.id.toLowerCase() === q.toLowerCase()) && (
                <button type="button" onClick={() => onLoadEgoForQuery(q)}
                  className="w-full text-left px-3 py-1.5 text-xs hover:bg-surface-container-highest text-on-surface-variant cursor-pointer">
                  {results.length === 0 ? 'Not in the loaded graph. ' : ''}Add “{q}” and its neighbours from the full network
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Field({ id, label: text, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className={label}>{text}</label>
      {children}
    </div>
  );
}
