'use client';

import React, { useEffect, useMemo, useState } from 'react';

import { BookmarkPlus, Download, Lock, LockOpen, Play, RotateCcw, Sigma, Users, Waypoints, Wallet, X } from 'lucide-react';
import {
  ALGORITHMS, BACKGROUND_ALGORITHMS, LIMITS, toAlgorithmKey, createCampaign, optimizeCampaign, runOptimizer,
  type AlgorithmKey, type CampaignRequest, type SelectedInfluencer,
} from '../lib/api';
import { useAction } from '../lib/useApi';
import { useWorkspace } from '../lib/workspace';
import { DEFAULT_CAMPAIGN, toCampaignRequest, validateCampaign, type CampaignErrors, type CampaignForm } from '../lib/campaign';
import { formatDuration, formatMoney, formatNumber, formatPercent, formatScore, formatTime } from '../lib/format';
import { CampaignControls } from './optimization/CampaignControls';
import { Dialog } from './ui/Dialog';
import { useToast } from './ui/Toast';
import { EmptyState, ErrorState, FieldError, LoadingState } from './ui/StatePanel';
import { Badge, Button, Card, Field, IconButton, Kpi, PageHeader, TIPS, inputCls, numCls, selectCls } from './ui/kit';
import { BarChartView, CHART_COLORS, DonutView, LineView } from './charts';

/** Seconds since `active` became true (0 while inactive), updated once a second. */
function useElapsed(active: boolean): number {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    if (!active) return;
    const start = Date.now();
    const t = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => { clearInterval(t); setElapsed(0); };
  }, [active]);
  return active ? elapsed : 0;
}

function formatElapsed(s: number): string {
  const m = Math.floor(s / 60);
  return m ? `${m} min ${String(s % 60).padStart(2, '0')} s` : `${s} s`;
}

interface OptimizerEngineViewProps {
  onNavigateToCascade?: () => void;
  onOpenCampaigns?: () => void;
}


export function exportRosterCsv(rows: SelectedInfluencer[], filename: string): void {
  const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const headers = ['selection_order', 'influencer_id', 'name', 'niche', 'industry', 'community_id', 'followers', 'cost_inr',
    'pagerank', 'influence_score', 'marginal_gain', 'selection_ratio', 'locked', 'selection_reason'];
  const lines = rows.map((r) => [r.selection_order, r.influencer_id, esc(r.name), esc(r.niche), esc(r.industry), r.community_id,
    r.followers ?? '', r.cost, r.pagerank ?? '', r.influence_score ?? '', r.marginal_gain, r.selection_ratio, r.locked ? 'yes' : 'no',
    esc(r.selection_reason)].join(','));
  const url = URL.createObjectURL(new Blob([[headers.join(','), ...lines].join('\n')], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function OptimizerEngineView({ onNavigateToCascade, onOpenCampaigns }: OptimizerEngineViewProps) {
  const { currency, inrPerUsd, taxonomy, lastOptimization, setLastOptimization } = useWorkspace();
  const [saveOpen, setSaveOpen] = useState(false);
  const [form, setForm] = useState<CampaignForm>(DEFAULT_CAMPAIGN);
  const [algorithm, setAlgorithm] = useState<AlgorithmKey>('celf');
  const [candidateFraction, setCandidateFraction] = useState('0.30');
  const [communityAllocation, setCommunityAllocation] = useState<'size' | 'influence'>('size');
  const [maxPerCommunity, setMaxPerCommunity] = useState('');
  const [locked, setLocked] = useState<string[]>([]);
  const [errors, setErrors] = useState<CampaignErrors & { advanced?: string }>({});

  const action = useAction((signal, key: AlgorithmKey, body: CampaignRequest) => runOptimizer(key, body, { signal }));
  const [runningAlgo, setRunningAlgo] = useState<AlgorithmKey | null>(null);
  const elapsed = useElapsed(action.running);

  const buildRequest = (): CampaignRequest | null => {
    const e: CampaignErrors & { advanced?: string } = validateCampaign(form, currency, inrPerUsd, taxonomy, locked.length);
    const frac = Number(candidateFraction);
    if (algorithm === 'prefilter_celf' && !(frac > 0 && frac <= 1)) e.advanced = 'Shortlist fraction must be greater than 0 and at most 1.';
    if (algorithm === 'community' && maxPerCommunity.trim() && !(Number.isInteger(Number(maxPerCommunity)) && Number(maxPerCommunity) >= 1)) {
      e.advanced = 'Max per community must be a whole number of at least 1.';
    }
    setErrors(e);
    if (Object.keys(e).length) return null;
    const body = toCampaignRequest(form, currency, inrPerUsd, locked);
    if (algorithm === 'prefilter_celf') body.candidate_fraction = frac;
    if (algorithm === 'community') {
      body.community_allocation = communityAllocation;
      body.max_seeds_per_community = maxPerCommunity.trim() ? Number(maxPerCommunity) : null;
    }
    return body;
  };

  const run = async () => {
    if (action.running) return;
    const body = buildRequest();
    if (!body) return;
    setRunningAlgo(algorithm);
    const res = await action.run(algorithm, body);
    if (res) setLastOptimization({ result: res, request: { ...body, algorithm }, completedAt: Date.now() });
  };

  const toggleLock = (id: string) =>
    setLocked((l) => (l.includes(id) ? l.filter((x) => x !== id) : l.length >= LIMITS.lockedSeedsMax ? l : [...l, id]));

  const result = lastOptimization?.result ?? null;
  const usedLocks = lastOptimization?.request.locked_seed_ids ?? [];
  const locksChanged = !!result && (usedLocks.length !== locked.length || usedLocks.some((x) => !locked.includes(x)));
  const algo = ALGORITHMS.find((a) => a.key === algorithm);
  const money = (v: number | null | undefined) => formatMoney(v ?? null, currency);

  const allocation = useMemo(() => {
    if (!result) return [];
    const sorted = [...result.selected_influencers].sort((a, b) => b.cost - a.cost);
    const top = sorted.slice(0, 7).map((s, i) => ({ label: s.influencer_id, value: s.cost, color: CHART_COLORS[i % CHART_COLORS.length] }));
    const rest = sorted.slice(7).reduce((acc, s) => acc + s.cost, 0);
    return [
      ...top,
      ...(rest > 0 ? [{ label: `${sorted.length - 7} other creators`, value: rest, color: '#475569' }] : []),
      ...(result.remaining_budget > 0 ? [{ label: 'Remaining budget', value: result.remaining_budget, color: '#1E293B' }] : []),
    ];
  }, [result]);
  const cumulative = useMemo(() => (result?.selected_influencers ?? []).reduce<{ order: number; gain: number; total: number }[]>(
    (acc, s) => [...acc, { order: s.selection_order, gain: s.marginal_gain, total: (acc[acc.length - 1]?.total ?? 0) + s.marginal_gain }], []), [result]);

  return (
    <div className="flex flex-col gap-5 w-full">
      <PageHeader title="Budget Optimizer"
        description="Finds the creators that maximise expected Independent Cascade spread within your budget. Every number below comes from the optimizer response." />

      <Card title="Campaign configuration"
        actions={<Button size="sm" variant="ghost" icon={RotateCcw} disabled={action.running} title="Reset the form to its defaults (the last result stays visible)"
          onClick={() => { setForm(DEFAULT_CAMPAIGN); setAlgorithm('celf'); setLocked([]); setErrors({}); }}>Reset form</Button>}>
        <div className="flex flex-col gap-4">
          <CampaignControls form={form} onChange={setForm} errors={errors} taxonomy={taxonomy} currency={currency} idPrefix="opt" />
          <div className="grid grid-cols-1 gap-4 md:grid-cols-12 md:items-end">
            <div className="md:col-span-5">
              <Field label="Algorithm" htmlFor="opt-algorithm">
                <select id="opt-algorithm" value={algorithm} onChange={(e) => setAlgorithm(toAlgorithmKey(e.target.value) ?? algorithm)} className={selectCls}>
                  <optgroup label="Approximation guarantee">
                    {ALGORITHMS.filter((a) => a.classification === 'approximation').map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
                  </optgroup>
                  <optgroup label="Heuristic (no guarantee)">
                    {ALGORITHMS.filter((a) => a.classification === 'heuristic').map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
                  </optgroup>
                </select>
              </Field>
            </div>
            {algorithm === 'prefilter_celf' && (
              <div className="md:col-span-3">
                <Field label="Shortlist fraction" htmlFor="opt-frac" hint="share of creators kept before CELF">
                  <input id="opt-frac" inputMode="decimal" value={candidateFraction} onChange={(e) => setCandidateFraction(e.target.value)} className={inputCls} />
                </Field>
              </div>
            )}
            {algorithm === 'community' && (
              <>
                <div className="md:col-span-2">
                  <Field label="Budget split by" htmlFor="opt-alloc">
                    <select id="opt-alloc" value={communityAllocation} onChange={(e) => setCommunityAllocation(e.target.value === 'influence' ? 'influence' : 'size')} className={selectCls}>
                      <option value="size">Community size</option>
                      <option value="influence">Community influence</option>
                    </select>
                  </Field>
                </div>
                <div className="md:col-span-2">
                  <Field label="Max per community" htmlFor="opt-maxcomm">
                    <input id="opt-maxcomm" inputMode="numeric" placeholder="No limit" value={maxPerCommunity} onChange={(e) => setMaxPerCommunity(e.target.value)} className={inputCls} />
                  </Field>
                </div>
              </>
            )}
            <div className="flex gap-2 md:col-span-3 md:col-start-10">
              <Button variant="primary" icon={Play} loading={action.running} onClick={() => void run()} className="flex-1">
                {action.running ? 'Optimizing…' : 'Run optimization'}
              </Button>
              {action.running && <Button onClick={action.cancel}>Cancel</Button>}
            </div>
          </div>
          {algo && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <Badge tone={algo.classification === 'heuristic' ? 'warning' : 'accent'}>{algo.classification === 'heuristic' ? 'Heuristic' : 'Approximation guarantee'}</Badge>
              {ALGO_NOTES[algo.key]}
            </div>
          )}
          <FieldError message={errors.advanced} />

          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="text-xs font-medium text-muted">Locked creators</span>
            {locked.length === 0 ? (
              <span className="text-xs text-faint">None. Lock rows in the results to require them in the next run; their cost comes out of the budget.</span>
            ) : (
              locked.map((id) => (
                <span key={id} className="inline-flex items-center gap-1 rounded-md border border-accent/40 bg-accent/10 py-0.5 pl-2 pr-0.5 font-mono text-xs text-accent-soft">
                  <Lock className="h-3 w-3" aria-hidden="true" />{id}
                  <IconButton label={`Unlock ${id}`} icon={X} className="h-6 w-6" onClick={() => toggleLock(id)} />
                </span>
              ))
            )}
            <FieldError message={errors.locked} />
          </div>
          <p className="text-xs text-faint">GraphSAGE and Temporal GNN-LSTM optimizers are not implemented. Their legacy API paths run the heuristic pre-filter and the growth-and-recency heuristic, which are listed here under their real names.</p>
          {action.error && <ErrorState error={action.error} compact onRetry={() => void run()} />}
        </div>
      </Card>

      {action.running && runningAlgo && BACKGROUND_ALGORITHMS.has(runningAlgo) && (
        <div data-testid="optimizer-background-note">
          <LoadingState compact label={`Running in the background (${formatElapsed(elapsed)}). Greedy evaluates every candidate at every step, so a large budget can take several minutes on the hosted server; you can keep this page open or cancel. CELF gives the same guarantee much faster.`} />
        </div>
      )}
      {action.running && !result && <LoadingState label="Optimizing on the backend…" />}
      {!result && !action.running && (
        <Card><EmptyState title="No influencers selected yet">Set the budget and filters above, then run the optimization.</EmptyState></Card>
      )}
      {result && lastOptimization && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <span className="flex flex-wrap items-center gap-2">
              <Badge tone={result.classification === 'heuristic' ? 'warning' : 'accent'}>{result.classification}</Badge>
              {result.algorithm_name} · {result.implementation_type} · finished {formatTime(lastOptimization.completedAt)}
              {action.running && ' · a new run is in progress'}
            </span>
            {locksChanged && <span className="text-warning">Locked creators changed since this run. Run again to apply them.</span>}
          </div>
          {result.message && <div className="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-xs text-warning">{result.message}</div>}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="optimizer-summary">
            <Kpi label="Selected influencers" value={result.seed_count} sub={`of ${formatNumber(result.evaluation.eligible_node_count)} eligible`} icon={Users} />
            <Kpi label="Total budget spent" value={money(result.total_cost)} sub={`of ${formatMoney(result.budget, currency, { digits: 0 })}`} icon={Wallet} tone="sky" />
            <Kpi label="Remaining budget" value={money(result.remaining_budget)} sub={`${formatPercent(result.budget > 0 ? (result.total_cost / result.budget) * 100 : 0, 1)} utilised`} icon={Wallet} tone="sky"
              tip="Utilisation is total spent divided by the budget, both from the response." />
            <Kpi label="Expected IC spread" value={<span className="text-accent">{formatNumber(result.expected_ic_spread, 1)}</span>} tip={TIPS.spread}
              sub={`95% CI ${formatNumber(result.evaluation.confidence_interval[0], 1)}–${formatNumber(result.evaluation.confidence_interval[1], 1)} · ${result.evaluation.simulation_count} sims`} icon={Waypoints} />
            <Kpi label="Spread percentage" value={formatPercent(result.spread_percentage)} sub={`of ${formatNumber(result.evaluation.eligible_node_count)} creators`} tone="violet" />
            <Kpi label="Cost per activated node" value={money(result.cost_per_activated_node)} tone="violet" tip="Total spent divided by expected activations, from the response." />
            <Kpi label="Execution time" value={formatDuration(result.execution_time_ms)} sub={`+ ${formatDuration(result.evaluation.evaluation_time_ms)} evaluation`} />
            <Kpi label="Guarantee" value={<span className="text-base">{result.classification === 'heuristic' ? 'None' : 'Approximation'}</span>} sub={result.approximation_guarantee} />
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
            <Card title="Budget allocation" subtitle="Cost of the seven most expensive selected creators, the rest, and what is left">
              <DonutView height={200} ariaLabel="Budget allocation across selected creators" valueFormat={(v) => formatMoney(v, currency)} data={allocation}
                center={{ value: formatPercent(result.budget > 0 ? (result.total_cost / result.budget) * 100 : 0, 0), label: 'of budget used' }} />
              <ul className="mt-3 flex flex-col gap-1 text-xs">
                {allocation.map((a) => (
                  <li key={a.label} className="flex items-center gap-2"><span className="h-2 w-2 rounded-sm" style={{ background: a.color }} aria-hidden="true" />
                    <span className="flex-1 truncate text-fg-2">{a.label}</span><span className={`${numCls} text-muted`}>{formatMoney(a.value, currency)}</span></li>
                ))}
              </ul>
            </Card>
            <Card className="xl:col-span-2" title="Optimization progress" tip="Marginal gain: extra creators the optimizer expected to activate when it added each seed, on its own simulation worlds. The line is the running total of those gains."
              subtitle={`Gain per selection in order; ${formatNumber(result.gain_evaluations)} gain evaluations`}>
              {result.selected_influencers.length > 0 ? (
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <BarChartView height={220} ariaLabel="Marginal gain per selected influencer" xLabel="Selection order" yLabel="Marginal gain"
                    data={result.selected_influencers.map((r) => ({ label: String(r.selection_order), value: r.marginal_gain, color: r.locked ? '#64748B' : CHART_COLORS[0] }))}
                    valueFormat={(v) => formatNumber(v, 2)} />
                  <LineView height={220} ariaLabel="Running total of marginal gains" xKey="order" xLabel="Selection order" yLabel="Total gain"
                    data={cumulative} series={[{ key: 'total', label: 'Running total', color: CHART_COLORS[1] }]} yFormat={(v) => formatNumber(v, 1)} />
                </div>
              ) : <EmptyState title="No creator selected" />}
              <p className="mt-2 text-xs text-faint">Grey bars are locked creators. Optimizer worlds give {formatNumber(result.optimizer_world_spread, 1)}; the evaluation above uses {result.evaluation.simulation_count} separate simulations.</p>
            </Card>
          </div>

          <Card title="Selected influencers" subtitle="In selection order, as returned by the optimizer"
            actions={
              <>
                <Button size="sm" icon={Download} disabled={result.selected_influencers.length === 0}
                  onClick={() => exportRosterCsv(result.selected_influencers, `graphiq_${result.algorithm}_${Math.round(result.budget)}.csv`)}>Export CSV</Button>
                <Button size="sm" icon={BookmarkPlus} onClick={() => setSaveOpen(true)} disabled={result.seed_count === 0 || action.running}
                  title={result.seed_count === 0 ? 'Nothing to save: no creator was selected' : 'Save these settings as a campaign and store this portfolio'}>Save as campaign</Button>
                {onNavigateToCascade && (
                  <Button size="sm" icon={Sigma} onClick={onNavigateToCascade} disabled={result.seed_count === 0}>Validate with Monte Carlo</Button>
                )}
              </>
            }>
            <RosterTable rows={result.selected_influencers} locked={locked} onToggleLock={toggleLock} currency={currency} />
          </Card>
        </>
      )}
      <SaveCampaignDialog open={saveOpen} onClose={() => setSaveOpen(false)} onOpenCampaigns={onOpenCampaigns} />
    </div>
  );
}

const ALGO_NOTES: Record<AlgorithmKey, string> = {
  celf: 'Lazy-forward greedy on IC marginal gains, best of cost-benefit, unit-cost and best single creator: (1/2)(1 − 1/e) ≈ 0.316 of optimum.',
  celf_pp: 'CELF++ caching of look-ahead gains; same selections and guarantee as greedy, often fewer evaluations.',
  greedy: 'Plain greedy (cost-benefit, unit-cost and best singleton); the slow reference with the same guarantee.',
  blii: 'Cost-benefit greedy without the best-singleton correction: fast, no guarantee.',
  community: 'Splits the budget across Louvain communities by size, runs CELF in each, evaluates globally; no guarantee.',
  prefilter_celf: 'Shortlists creators with a documented feature score (no trained model), then CELF; the bound holds only within the shortlist.',
  growth_recency: 'Scores growth, outgoing recency and one-hop reach, then fills the budget by score per rupee (no temporal model).',
};

function RosterTable({ rows, locked, onToggleLock, currency }: {
  rows: SelectedInfluencer[]; locked: string[]; onToggleLock: (id: string) => void; currency: 'INR' | 'USD';
}) {
  if (rows.length === 0) {
    return <EmptyState title="No creator fits" icon="inbox">No eligible creator fits the budget and filters. Increase the budget or widen the filters.</EmptyState>;
  }
  const th = 'py-2.5 px-3 whitespace-nowrap';
  return (
    <div className="relative overflow-auto max-h-[640px] rounded-lg border border-line text-sm">
      <table className="w-full text-left border-collapse">
        <thead className="sticky top-0 z-10">
          <tr className="border-b border-line text-muted text-[11px] font-semibold uppercase tracking-wide bg-card">
            <th className={th}>Order</th>
            <th className={th}>Influencer</th>
            <th className={th}>Niche</th>
            <th className={`${th} text-right`}>Community</th>
            <th className={`${th} text-right`}>Followers</th>
            <th className={`${th} text-right`}>Cost</th>
            <th className={`${th} text-right`} title="PageRank on the influence graph / composite influence score">Centrality</th>
            <th className={`${th} text-right`}>Marginal gain</th>
            <th className={`${th} text-right`} title="Marginal gain per rupee">Selection ratio</th>
            <th className={th}>Reason</th>
            <th className={`${th} text-center`}>Lock</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line text-fg-2">
          {rows.map((r) => {
            const isLocked = locked.includes(r.influencer_id);
            return (
              <tr key={r.influencer_id} className="hover:bg-elevated/40">
                <td className="py-3 px-3 font-mono">{r.selection_order}</td>
                <td className="py-3 px-3">
                  <div className="flex flex-col">
                    <span className="font-semibold">{r.name ?? '—'}</span>
                    <span className="font-mono text-xs text-muted">{r.influencer_id}{r.account_active === false ? ' · inactive' : ''}</span>
                  </div>
                </td>
                <td className="py-3 px-3"><div className="flex flex-col"><span>{r.niche ?? '—'}</span><span className="text-xs text-muted">{r.industry ?? ''}</span></div></td>
                <td className="py-3 px-3 text-right font-mono">{r.community_id}</td>
                <td className="py-3 px-3 text-right font-mono">{formatNumber(r.followers)}</td>
                <td className="py-3 px-3 text-right font-mono text-fg">{formatMoney(r.cost, currency)}</td>
                <td className="py-3 px-3 text-right font-mono">
                  <div className="flex flex-col"><span>PR {formatScore(r.pagerank, 5)}</span><span className="text-xs text-muted">score {formatScore(r.influence_score, 3)}</span></div>
                </td>
                <td className="py-3 px-3 text-right font-mono">{formatNumber(r.marginal_gain, 2)}</td>
                <td className="py-3 px-3 text-right font-mono">{r.selection_ratio.toExponential(2)}</td>
                <td className="py-3 px-3 max-w-[280px] text-xs text-muted whitespace-normal">{r.selection_reason}</td>
                <td className="py-3 px-3 text-center">
                  <button type="button" onClick={() => onToggleLock(r.influencer_id)} aria-pressed={isLocked}
                    aria-label={`${isLocked ? 'Unlock' : 'Lock'} ${r.influencer_id}`}
                    className={`px-2.5 py-1 rounded border font-mono text-xs flex items-center gap-1 mx-auto cursor-pointer ${
                      isLocked ? 'bg-accent text-on-accent border-accent' : 'bg-elevated hover:border-accent border-line text-fg'}`}>
                    {isLocked ? <Lock className="h-3.5 w-3.5" aria-hidden="true" /> : <LockOpen className="h-3.5 w-3.5" aria-hidden="true" />}
                    <span>{isLocked ? 'Locked' : 'Lock'}</span>
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Saves the last optimizer run as a campaign: POST /api/v1/campaigns with the run's
 * budget and filters, then POST /campaigns/{id}/optimize so the campaign holds a
 * persisted run and portfolio. The optimizers are deterministic, so the stored
 * portfolio is checked against the one on screen and any difference is reported.
 */
function SaveCampaignDialog({ open, onClose, onOpenCampaigns }: { open: boolean; onClose: () => void; onOpenCampaigns?: () => void }) {
  const { lastOptimization } = useWorkspace();
  const toast = useToast();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [nameError, setNameError] = useState<string | null>(null);
  const [saved, setSaved] = useState<{ name: string; matches: boolean } | null>(null);
  const save = useAction(async (_s, body: Parameters<typeof createCampaign>[0], algorithm: AlgorithmKey) => {
    const created = await createCampaign(body);
    const run = await optimizeCampaign(created.campaign_id, algorithm);
    return { created, run };
  });

  const close = () => {
    if (save.running) return;
    setSaved(null); setName(''); setDescription(''); setNameError(null);
    onClose();
  };
  if (!lastOptimization) return null;
  const req = lastOptimization.request;
  const algorithm = toAlgorithmKey(req.algorithm) ?? 'celf';
  const advanced = algorithm === 'prefilter_celf' || algorithm === 'community';

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (save.running) return;
    const n = name.trim();
    if (!n) return setNameError('Enter a campaign name.');
    if (n.length > 120) return setNameError('Keep the name to 120 characters or fewer.');
    setNameError(null);
    const out = await save.run({
      name: n, description: description.trim() || null, budget: req.budget,
      industry_filter: req.industry_filter ?? null, niche_filter: req.niche_filter ?? null, max_seeds: req.max_seeds ?? null,
      active_only: req.active_only ?? true, locked_seed_ids: req.locked_seed_ids ?? [], keywords: [], algorithm,
    }, algorithm);
    if (!out) return;
    const stored = out.run.run.seed_ids;
    const shown = lastOptimization.result.seed_ids;
    const matches = stored.length === shown.length && stored.every((id, i) => id === shown[i]);
    setSaved({ name: out.created.name, matches });
    toast.success(`Campaign “${out.created.name}” saved with ${stored.length} creators.`);
  };

  const btn = 'h-9 px-3.5 rounded-lg border border-line bg-elevated text-sm text-fg disabled:opacity-40 cursor-pointer';
  const primary = 'h-9 px-3.5 rounded-lg bg-accent text-on-accent text-sm font-semibold disabled:opacity-50 cursor-pointer';
  return (
    <Dialog open={open} onClose={close} busy={save.running} title={saved ? 'Campaign saved' : 'Save as campaign'}
      description={saved ? undefined : `Stores the budget, filters and ${lastOptimization.result.algorithm_name} so you can re-run, simulate and compare it later.`}
      footer={saved ? (
        <>
          <button type="button" className={btn} onClick={close}>Close</button>
          {onOpenCampaigns && <button type="button" className={primary} onClick={() => { close(); onOpenCampaigns(); }}>Open Campaigns</button>}
        </>
      ) : (
        <>
          <button type="button" className={btn} onClick={close} disabled={save.running}>Cancel</button>
          <button type="submit" form="save-campaign-form" className={primary} disabled={save.running}>{save.running ? 'Saving…' : 'Save campaign'}</button>
        </>
      )}>
      {saved ? (
        <div className="text-sm font-body text-on-surface-variant flex flex-col gap-2" data-testid="save-campaign-done">
          <p>“{saved.name}” is in your campaigns with its first optimization run as the portfolio.</p>
          {!saved.matches && (
            <p className="text-warning text-xs" role="status">
              The stored portfolio differs from the one on screen{advanced ? ' because campaigns use the default settings for this algorithm’s advanced options' : ''}. Open the campaign to review it.
            </p>
          )}
        </div>
      ) : (
        <form id="save-campaign-form" onSubmit={(e) => void submit(e)} className="flex flex-col gap-3" noValidate>
          <label className="flex flex-col gap-1">
            <span className="text-xs font-medium text-muted">Name</span>
            <input data-autofocus value={name} onChange={(e) => setName(e.target.value)} maxLength={120} required aria-invalid={!!nameError}
              aria-describedby={nameError ? 'save-campaign-name-error' : undefined}
              className={inputCls} placeholder="e.g. Diwali launch" />
          </label>
          {nameError && <span id="save-campaign-name-error" role="alert" className="text-[11px] font-mono text-red-300 -mt-2">{nameError}</span>}
          <label className="flex flex-col gap-1">
            <span className="text-xs font-medium text-muted">Description (optional)</span>
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} rows={2}
              className={`${inputCls} h-auto py-2`} />
          </label>
          {advanced && (
            <p className="text-[11px] text-outline font-body">Advanced {algorithm === 'community' ? 'community allocation' : 'shortlist'} options are not stored with a campaign; it uses their defaults.</p>
          )}
          {save.error && <ErrorState error={save.error} compact />}
        </form>
      )}
    </Dialog>
  );
}
