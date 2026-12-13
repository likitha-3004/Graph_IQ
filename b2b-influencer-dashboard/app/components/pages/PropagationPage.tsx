'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Play, Plus, Target, Trash2, X } from 'lucide-react';
import {
  LIMITS, RANK_METRICS, getEgoGraph, getEngineInfo, getMarginalGain, getRankings, runMonteCarlo,
  type EngineInfoResponse, type MarginalGainResponse, type MonteCarloResponse, type RankingResponse,
} from '../../lib/api';
import { useAction, useApi } from '../../lib/useApi';
import { useWorkspace } from '../../lib/workspace';
import type { Navigate } from '../../lib/router';
import { formatNumber, formatPercent, formatScore } from '../../lib/format';
import { Badge, Button, Card, Field, IconButton, Kpi, MetricList, PageHeader, SkeletonBlock, TIPS, Unavailable, inputCls, numCls, selectCls } from '../ui/kit';
import { EmptyState, ErrorState } from '../ui/StatePanel';
import { useToast } from '../ui/Toast';
import { BarChartView, CHART_COLORS } from '../charts';
import { NetworkCanvas, type CanvasHandle } from '../NetworkTopology/NetworkCanvas';
import { EMPTY_GRAPH, mergeModels, toModel, type GraphModel, type GraphNode } from '../NetworkTopology/graphModel';

/**
 * Influence Propagation: pick any seed set, run POST /evaluate/monte-carlo on
 * exactly those seeds, test one more creator with POST /evaluate/marginal-gain,
 * and see the seeds' direct followers (GET /graph/ego, out-direction). The graph
 * shows edge probabilities, not simulated activations: the backend returns
 * aggregate cascade statistics, not per-node activation traces.
 */
const MAX_SEEDS = LIMITS.lockedSeedsMax;
const MAX_VIZ_SEEDS = 8;

export function PropagationPage({ navigate }: { navigate: Navigate }) {
  const { lastOptimization } = useWorkspace();
  const toast = useToast();
  const engine = useApi<EngineInfoResponse>((signal) => getEngineInfo({ signal }), 'engine-info');
  const [seeds, setSeeds] = useState<string[]>(() => {
    if (typeof window === 'undefined') return [];
    const q = new URLSearchParams(window.location.hash.split('?')[1] ?? '').get('seeds');
    return q ? [...new Set(q.split(',').map((x) => x.trim()).filter(Boolean))].slice(0, MAX_SEEDS) : [];
  });
  const [sims, setSims] = useState('200');
  const [rseed, setRseed] = useState('2026');
  const [formError, setFormError] = useState<string | null>(null);
  const [result, setResult] = useState<{ mc: MonteCarloResponse; seeds: string[] } | null>(null);
  const mc = useAction((signal, ids: string[], n: number, s: number) => runMonteCarlo(ids, n, s, { signal }));

  const addSeeds = useCallback((ids: string[]) => setSeeds((cur) => {
    const next = [...cur];
    for (const id of ids) if (!next.includes(id) && next.length < MAX_SEEDS) next.push(id);
    return next;
  }), []);

  const validate = (): { n: number; s: number } | null => {
    const n = Number(sims);
    const s = Number(rseed);
    if (seeds.length === 0) { setFormError('Add at least one seed creator.'); return null; }
    if (!Number.isInteger(n) || n < LIMITS.simulationsMin || n > LIMITS.simulationsMax) { setFormError(`Simulations must be a whole number from ${LIMITS.simulationsMin} to ${LIMITS.simulationsMax}.`); return null; }
    if (!Number.isInteger(s) || s < 0) { setFormError('Random seed must be a whole number of 0 or more.'); return null; }
    setFormError(null);
    return { n, s };
  };

  const run = async () => {
    if (mc.running) return;
    const v = validate();
    if (!v) return;
    const ids = [...seeds];
    const out = await mc.run(ids, v.n, v.s);
    if (out) { setResult({ mc: out, seeds: ids }); toast.success(`Simulated ${out.simulation_count} cascades from ${ids.length} seed${ids.length === 1 ? '' : 's'}.`); }
  };
  const stale = result !== null && (result.seeds.length !== seeds.length || result.seeds.some((x, i) => x !== seeds[i]));
  const r = result?.mc;
  const model = engine.data?.probability_model;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Influence Propagation"
        description="Choose seed creators and simulate how influence spreads from them under the Independent Cascade model. Results are Monte Carlo estimates from the backend." />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Seed influencers" subtitle={`${seeds.length} of at most ${MAX_SEEDS}`}
          actions={seeds.length > 0 ? <Button size="sm" variant="ghost" icon={Trash2} onClick={() => setSeeds([])}>Clear</Button> : undefined}>
          <div className="flex flex-col gap-4">
            <SeedSearch onAdd={(id) => addSeeds([id])} disabled={seeds.length >= MAX_SEEDS} />
            <div className="flex flex-wrap gap-2">
              {lastOptimization && lastOptimization.result.seed_ids.length > 0 && (
                <Button size="sm" icon={Target} onClick={() => { setSeeds(lastOptimization.result.seed_ids.slice(0, MAX_SEEDS)); }}
                  title={lastOptimization.result.seed_ids.length > MAX_SEEDS ? `The first ${MAX_SEEDS} of ${lastOptimization.result.seed_ids.length} seeds` : undefined}>
                  Use latest optimizer result ({Math.min(MAX_SEEDS, lastOptimization.result.seed_ids.length)} seeds)
                </Button>
              )}
              <TopPicker onPick={(ids) => setSeeds(ids)} />
            </div>
            {seeds.length === 0 ? (
              <EmptyState title="No seeds yet">Search for creators, take the top creators by a metric, use your latest optimizer result, or select rows in the Influencer Explorer.</EmptyState>
            ) : (
              <ul className="flex flex-wrap gap-1.5" aria-label="Selected seeds" data-testid="seed-list">
                {seeds.map((id) => (
                  <li key={id} className="inline-flex items-center gap-1 rounded-md border border-accent/40 bg-accent/10 py-0.5 pl-2 pr-0.5 font-mono text-xs text-accent-soft">
                    {id}
                    <IconButton label={`Remove ${id}`} icon={X} className="h-6 w-6" onClick={() => setSeeds((s) => s.filter((x) => x !== id))} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>

        <Card title="Simulation">
          <div className="flex flex-col gap-3">
            <div className="grid grid-cols-2 gap-3">
              <Field label="Simulations" htmlFor="pg-sims" hint={`${LIMITS.simulationsMin}–${LIMITS.simulationsMax}`}>
                <input id="pg-sims" inputMode="numeric" className={inputCls} value={sims} onChange={(e) => setSims(e.target.value)} />
              </Field>
              <Field label="Random seed" htmlFor="pg-seed" hint="same seed, same result">
                <input id="pg-seed" inputMode="numeric" className={inputCls} value={rseed} onChange={(e) => setRseed(e.target.value)} />
              </Field>
            </div>
            {formError && <span role="alert" className="text-xs text-danger">{formError}</span>}
            <div className="flex gap-2">
              <Button variant="primary" icon={Play} loading={mc.running} onClick={() => void run()} className="flex-1">
                {mc.running ? 'Simulating…' : 'Run simulation'}
              </Button>
              {mc.running && <Button onClick={mc.cancel}>Cancel</Button>}
            </div>
            {mc.error && <ErrorState error={mc.error} onRetry={() => void run()} compact />}
            <div className="border-t border-line pt-3">
              <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Propagation model (fixed by the backend)</h3>
              {engine.error && <ErrorState error={engine.error} onRetry={engine.reload} compact />}
              {model ? (
                <MetricList rows={[
                  { label: 'Model', value: model.model.replace(/_/g, ' ') },
                  { label: 'Edge probability', value: `per edge (${model.probability_attr})`, tip: TIPS.edgeProb },
                  { label: 'Mean edge probability', value: formatNumber(engine.data?.edge_probability_mean, 4) },
                  { label: 'Max propagation steps', value: 'until no new activation' },
                ]} />
              ) : !engine.error && <SkeletonBlock rows={3} />}
              <p className="mt-2 text-xs text-faint">Propagation probability and step limits are not configurable in the API; each edge uses its stored probability.</p>
            </div>
          </div>
        </Card>
      </div>

      <Card title="Simulation results" testId="propagation-result"
        subtitle={r ? `Monte Carlo estimate from ${formatNumber(r.simulation_count)} cascades, random seed ${r.random_seed}${r.cached ? ' (cached)' : ''}` : undefined}>
        {mc.running && !r && <SkeletonBlock rows={4} label="Running Monte Carlo simulations on the backend…" />}
        {!r && !mc.running && <EmptyState title="No simulation yet">Add seeds and run a simulation. Every number shown comes from the backend response.</EmptyState>}
        {r && result && (
          <div className="flex flex-col gap-4">
            {stale && <div role="status" className="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-xs text-warning">The seed set changed since this run. Run the simulation again to update the results.</div>}
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Kpi label="Expected spread" value={formatNumber(r.expected_spread, 2)} sub="creators activated, seeds included" tip={TIPS.spread} />
              <Kpi label="Activation rate" value={formatPercent(r.spread_percentage)} sub={`of ${formatNumber(r.eligible_node_count)} creators`} tone="sky" />
              <Kpi label="Standard deviation" value={formatNumber(r.standard_deviation, 2)} sub={`standard error ${formatNumber(r.standard_error, 3)}`} tone="violet" />
              <Kpi label={`${Math.round(r.confidence_level * 100)}% confidence interval`} value={`${formatNumber(r.confidence_interval[0], 1)} – ${formatNumber(r.confidence_interval[1], 1)}`} tip={TIPS.ci} />
              <Kpi label="Seeds" value={formatNumber(result.seeds.length)} sub={`${formatNumber(r.seed_followers_total)} followers in total`} />
              <Kpi label="Smallest cascade" value={formatNumber(r.min_spread)} tone="sky" />
              <Kpi label="Largest cascade" value={formatNumber(r.max_spread)} tone="sky" />
              <Kpi label="Middle 95% of cascades" value={`${formatNumber(r.trial_percentile_interval[0])} – ${formatNumber(r.trial_percentile_interval[1])}`} tone="violet"
                tip="2.5th to 97.5th percentile of individual cascade sizes (spread of single runs, not of the mean)." />
            </div>
            <div>
              <h3 className="mb-1 text-sm font-semibold text-fg">Cascade sizes in the returned sample</h3>
              <p className="mb-2 text-xs text-muted">The backend returns the sizes of the first {r.cascade_distribution.length} simulated cascades; each bar is one cascade.</p>
              <BarChartView height={200} ariaLabel="Size of each returned cascade" xLabel="Cascade" yLabel="Activated"
                data={r.cascade_distribution.map((v, i) => ({ label: String(i + 1), value: v }))} valueFormat={(v) => formatNumber(v)} color={CHART_COLORS[1]} />
            </div>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <MarginalGainCard seeds={seeds} sims={sims} rseed={rseed} />
        <Card className="xl:col-span-2" title="Direct exposure from the seeds"
          subtitle={`Seeds and the followers they can activate in one step, with each edge's probability (first ${MAX_VIZ_SEEDS} seeds). This is the network structure, not a simulated activation trace.`}>
          <ExposureGraph seeds={seeds.slice(0, MAX_VIZ_SEEDS)} />
        </Card>
      </div>

      <Card title="Not provided by the backend">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <Unavailable title="Activated influencer list">The simulation endpoint returns aggregate statistics only, not which creators were activated in each run.</Unavailable>
          <Unavailable title="Propagation timeline and stages">Step-by-step activation is not returned, so no timeline or stage colouring is drawn.</Unavailable>
          <Unavailable title="Custom propagation probability">Probabilities are stored per edge in the dataset; the API does not accept an override.</Unavailable>
        </div>
        <div className="mt-3"><Button size="sm" onClick={() => navigate('monte-carlo')}>Compare seed sets in Monte Carlo Simulation</Button></div>
      </Card>
    </div>
  );
}

function SeedSearch({ onAdd, disabled }: { onAdd: (id: string) => void; disabled: boolean }) {
  const [q, setQ] = useState('');
  const [debounced, setDebounced] = useState('');
  useEffect(() => { const t = setTimeout(() => setDebounced(q.trim()), 250); return () => clearTimeout(t); }, [q]);
  const hits = useApi<RankingResponse>(debounced ? (signal) => getRankings({ rank_by: 'influence_score', search: debounced, page_size: 6, active_only: false }, { signal }) : null, `seed-search-${debounced}`);
  return (
    <div className="relative">
      <Field label="Add a creator" htmlFor="pg-search">
        <input id="pg-search" className={inputCls} placeholder="Search by name or ID" value={q} onChange={(e) => setQ(e.target.value)} disabled={disabled} autoComplete="off" maxLength={100} />
      </Field>
      {debounced && (
        <div className="absolute left-0 right-0 top-full z-20 mt-1 overflow-hidden rounded-lg border border-line-strong bg-elevated shadow-xl" role="listbox" aria-label="Matching creators">
          {hits.status === 'loading' && <div className="px-3 py-2 text-xs text-muted">Searching…</div>}
          {hits.error && <div className="px-3 py-2 text-xs text-danger">{hits.error.message}</div>}
          {hits.data && hits.data.items.length === 0 && <div className="px-3 py-2 text-xs text-muted">No creator matches “{debounced}”.</div>}
          {hits.data?.items.map((it) => (
            <button key={it.influencer_id} type="button" role="option" aria-selected={false}
              onClick={() => { onAdd(it.influencer_id); setQ(''); }}
              className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-card cursor-pointer">
              <span><span className="font-mono text-accent">{it.influencer_id}</span> <span className="text-xs text-muted">{it.niche}</span></span>
              <span className={`${numCls} text-xs text-muted`}><Plus className="inline h-3 w-3" aria-hidden="true" /> score {formatScore(it.influence_score, 2)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function TopPicker({ onPick }: { onPick: (ids: string[]) => void }) {
  const [metric, setMetric] = useState('influence_score');
  const [n, setN] = useState('5');
  const pick = useAction((signal, m: string, k: number) => getRankings({ rank_by: m, page_size: k }, { signal }));
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label className="sr-only" htmlFor="pg-topn">How many top creators</label>
      <select id="pg-topn" className={`${selectCls} w-20`} value={n} onChange={(e) => setN(e.target.value)}>
        {['3', '5', '10', '20'].map((v) => <option key={v} value={v}>{v}</option>)}
      </select>
      <label className="sr-only" htmlFor="pg-topm">Rank creators by</label>
      <select id="pg-topm" className={`${selectCls} w-48`} value={metric} onChange={(e) => setMetric(e.target.value)}>
        {RANK_METRICS.map((m) => <option key={m.key} value={m.key}>{m.label}</option>)}
      </select>
      <Button size="sm" loading={pick.running} onClick={async () => { const r = await pick.run(metric, Number(n)); if (r) onPick(r.items.map((i) => i.influencer_id)); }}>
        Use top creators
      </Button>
      {pick.error && <span role="alert" className="text-xs text-danger">{pick.error.message}</span>}
    </div>
  );
}

function MarginalGainCard({ seeds, sims, rseed }: { seeds: string[]; sims: string; rseed: string }) {
  const [candidate, setCandidate] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [res, setRes] = useState<MarginalGainResponse | null>(null);
  const act = useAction((signal, ids: string[], c: string, n: number, s: number) => getMarginalGain(ids, c, n, s, { signal }));
  const run = async () => {
    const c = candidate.trim();
    const n = Number(sims);
    const s = Number(rseed);
    if (!c) return setErr('Enter a creator ID.');
    if (seeds.includes(c)) return setErr('That creator is already a seed.');
    if (!Number.isInteger(n) || n < LIMITS.simulationsMin || n > LIMITS.simulationsMax || !Number.isInteger(s) || s < 0) return setErr('Fix the simulation settings first.');
    setErr(null);
    const out = await act.run(seeds, c, n, s);
    if (out) setRes(out);
  };
  return (
    <Card title="What if I add one more creator?" tip="Marginal gain: how many extra creators the seed set is expected to activate if this creator is added, from paired Monte Carlo runs on the same simulated worlds.">
      <div className="flex flex-col gap-3">
        <Field label="Candidate creator ID" htmlFor="pg-cand">
          <input id="pg-cand" className={inputCls} placeholder="user_42" value={candidate} onChange={(e) => setCandidate(e.target.value)} />
        </Field>
        {err && <span role="alert" className="text-xs text-danger">{err}</span>}
        <Button icon={Play} loading={act.running} onClick={() => void run()}>Estimate marginal gain</Button>
        {act.error && <ErrorState error={act.error} compact />}
        {res && (
          <div data-testid="marginal-gain">
            <MetricList rows={[
              { label: 'Spread without', value: formatNumber(res.spread_without, 2) },
              { label: 'Spread with', value: formatNumber(res.spread_with, 2) },
              { label: 'Marginal gain', value: <span className="text-accent">+{formatNumber(res.marginal_gain, 2)}</span> },
              { label: 'Simulations', value: formatNumber(res.simulation_count) },
            ]} />
            <p className="mt-1 text-xs text-muted">For {res.candidate_id} added to {res.seed_ids.length} seed{res.seed_ids.length === 1 ? '' : 's'}.</p>
          </div>
        )}
      </div>
    </Card>
  );
}

function ExposureGraph({ seeds }: { seeds: string[] }) {
  const key = seeds.join(',');
  const graph = useApi<GraphModel>(key ? async (signal) => {
    const egos = await Promise.all(key.split(',').map((id) => getEgoGraph(id, 1, 30, { signal, direction: 'out' })));
    return egos.reduce((acc, e) => mergeModels(acc, toModel(e.nodes, e.edges)), EMPTY_GRAPH);
  } : null, `exposure-${key}`);
  const canvas = useRef<CanvasHandle | null>(null);
  const seedSet = useMemo(() => new Set(seeds), [seeds]);
  const color = useCallback((n: GraphNode) => (seedSet.has(n.id) ? CHART_COLORS[0] : CHART_COLORS[1]), [seedSet]);
  const radius = useCallback((n: GraphNode) => (seedSet.has(n.id) ? 9 : 4), [seedSet]);
  const model = graph.data;
  if (seeds.length === 0) return <EmptyState title="Add seeds to see their direct followers" />;
  if (graph.error) return <ErrorState error={graph.error} onRetry={graph.reload} compact />;
  if (!model) return <SkeletonBlock rows={6} label="Loading the seeds' neighbourhoods…" />;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: CHART_COLORS[0] }} aria-hidden="true" />seed</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: CHART_COLORS[1] }} aria-hidden="true" />direct follower</span>
        <span>edge width = influence probability</span>
        <Badge>{formatNumber(model.nodes.length)} nodes · {formatNumber(model.links.length)} edges</Badge>
      </div>
      <NetworkCanvas model={model} height={380} radius={radius} color={color} isDimmed={() => false} isHidden={() => false}
        selectedId={null} selectedLinkId={null} highlight={seedSet} onNodeClick={() => {}} onLinkClick={() => {}} onBackgroundClick={() => {}}
        handleRef={canvas} />
    </div>
  );
}
