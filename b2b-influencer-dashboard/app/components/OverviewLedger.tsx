'use client';

import React, { useMemo, useState } from 'react';
import { GitCompareArrows, Sigma, X } from 'lucide-react';
import { ALGORITHMS, type AlgorithmKey, type CompareResponse, type OptimizationResponse } from '../lib/api';
import { useWorkspace } from '../lib/workspace';
import { useCompareJob } from '../lib/useCompareJob';
import { DEFAULT_CAMPAIGN, toCampaignRequest, validateCampaign, type CampaignForm } from '../lib/campaign';
import { formatDuration, formatMoney, formatNumber, formatTime } from '../lib/format';
import { CampaignControls } from './optimization/CampaignControls';
import { ComparisonTable } from './optimization/ComparisonTable';
import { EmptyState, ErrorState, LoadingState } from './ui/StatePanel';
import { Badge, Button, Card, PageHeader, TIPS, cx } from './ui/kit';
import { BarChartView, CHART_COLORS, ScatterView } from './charts';

/**
 * Algorithm Comparison: the chosen optimizers run on the same campaign through the
 * backend comparison job (POST /optimize/compare/jobs, polled), all evaluated with
 * one simulation setting and ranked by expected IC spread, never by followers.
 */
export function OverviewLedger({ onOpenMonteCarlo }: { onOpenMonteCarlo?: () => void }) {
  const { currency, inrPerUsd, taxonomy, lastComparison, setLastComparison } = useWorkspace();
  const [form, setForm] = useState<CampaignForm>(DEFAULT_CAMPAIGN);
  const [errors, setErrors] = useState<ReturnType<typeof validateCampaign>>({});
  const [algos, setAlgos] = useState<AlgorithmKey[]>(ALGORITHMS.map((a) => a.key));
  const [algoError, setAlgoError] = useState<string | null>(null);
  const job = useCompareJob((result, request) => setLastComparison({ result, request, completedAt: Date.now() }));

  const submit = () => {
    if (job.busy) return;
    const e = validateCampaign(form, currency, inrPerUsd, taxonomy);
    setErrors(e);
    const ae = algos.length < 2 ? 'Choose at least two algorithms to compare.' : null;
    setAlgoError(ae);
    if (Object.keys(e).length || ae) return;
    const all = algos.length === ALGORITHMS.length;
    void job.start({ ...toCampaignRequest(form, currency, inrPerUsd), algorithms: all ? null : algos });
  };
  const toggle = (k: AlgorithmKey) => setAlgos((a) => (a.includes(k) ? a.filter((x) => x !== k) : [...a, k]));

  const req = lastComparison?.request;
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Algorithm Comparison"
        description="Runs the chosen optimizers on the same budget and filters, then evaluates every portfolio with the same Independent Cascade simulations, so expected spreads are directly comparable." />

      <Card title="Comparison setup">
        <div className="flex flex-col gap-4">
          <CampaignControls form={form} onChange={setForm} errors={errors} taxonomy={taxonomy} currency={currency} idPrefix="ledger" />
          <fieldset>
            <legend className="mb-2 text-xs font-medium text-muted">Algorithms ({algos.length} of {ALGORITHMS.length})</legend>
            <div className="flex flex-wrap gap-2">
              {ALGORITHMS.map((a) => {
                const on = algos.includes(a.key);
                return (
                  <label key={a.key} className={cx('inline-flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-1.5 text-sm',
                    on ? 'border-accent/50 bg-accent/10 text-fg' : 'border-line text-muted hover:text-fg')}>
                    <input type="checkbox" checked={on} onChange={() => toggle(a.key)} className="h-4 w-4 accent-[#14B8A6]" />
                    {a.name}
                    <Badge tone={a.classification === 'heuristic' ? 'warning' : 'accent'}>{a.classification === 'heuristic' ? 'heuristic' : 'guarantee'}</Badge>
                  </label>
                );
              })}
            </div>
            <div className="mt-2 flex gap-2">
              <Button size="sm" variant="ghost" onClick={() => setAlgos(ALGORITHMS.map((a) => a.key))}>Select all</Button>
              <Button size="sm" variant="ghost" onClick={() => setAlgos(ALGORITHMS.filter((a) => a.classification === 'approximation').map((a) => a.key))}>Only guaranteed</Button>
            </div>
            {algoError && <span role="alert" className="mt-1 block text-xs text-danger">{algoError}</span>}
          </fieldset>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary" icon={GitCompareArrows} loading={job.busy} onClick={submit}>{job.busy ? 'Comparing…' : 'Compare all models'}</Button>
            {job.busy && <Button icon={X} onClick={() => void job.cancel()}>Cancel</Button>}
            {job.state.phase === 'running' && (
              <span className="text-xs text-muted" role="status">Job {job.state.jobId.slice(0, 8)} {job.state.status}: all seven optimizers usually take 10–30 s.</span>
            )}
            {job.state.phase === 'cancelled' && <span className="text-xs text-muted">Comparison cancelled.</span>}
          </div>
          {job.state.phase === 'error' && <ErrorState error={job.state.error} compact onRetry={submit} />}
        </div>
      </Card>

      {lastComparison ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <span>
              {req && <>{formatMoney(req.budget, currency, { digits: 0 })} · {req.industry_filter || 'all industries'} · {req.niche_filter || 'all niches'}
                {req.active_only === false ? ' · inactive allowed' : ''} · </>}finished {formatTime(lastComparison.completedAt)}
              {job.busy && ' · a new comparison is running'}
            </span>
            {onOpenMonteCarlo && <Button size="sm" icon={Sigma} onClick={onOpenMonteCarlo}>Validate a portfolio with Monte Carlo</Button>}
          </div>
          <ComparisonCharts cmp={lastComparison.result} />
          <Card title="Ranking by expected influence spread" tip={TIPS.spread}>
            <ComparisonTable cmp={lastComparison.result} currency={currency} />
          </Card>
        </>
      ) : job.busy ? (
        <LoadingState label="Running the optimizers on the backend…" />
      ) : (
        <Card><EmptyState title="No comparison yet">Set a budget, choose algorithms and compare. Results stay available while you use other pages.</EmptyState></Card>
      )}
    </div>
  );
}

function ComparisonCharts({ cmp }: { cmp: CompareResponse }) {
  const rows = cmp.ranking_by_expected_spread.map((k) => cmp.results[k]).filter((r): r is OptimizationResponse => !!r);
  const colorOf = (k: string) => CHART_COLORS[ALGORITHMS.findIndex((a) => a.key === k) % CHART_COLORS.length] ?? CHART_COLORS[0];
  const short = (r: OptimizationResponse) => ALGORITHMS.find((a) => a.key === r.algorithm)?.name.replace(/ \(.*\)$/, '').replace('Heuristic Pre-filter + CELF', 'Pre-filter + CELF').replace('Growth and Recency Heuristic', 'Growth & Recency').replace('Community-aware optimizer', 'Community') ?? r.algorithm_name;
  const overlap = useMemo(() => rows.map((a) => rows.map((b) => {
    const sb = new Set(b.seed_ids);
    const inter = a.seed_ids.filter((x) => sb.has(x)).length;
    const union = new Set([...a.seed_ids, ...b.seed_ids]).size;
    return union === 0 ? 0 : inter / union;
  })), [rows]);
  if (rows.length === 0) return null;
  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2" data-testid="comparison-charts">
      <Card title="Influence spread" subtitle="Expected IC spread with 95% confidence interval" tip={TIPS.spread}>
        <BarChartView horizontal height={Math.max(220, rows.length * 36)} ariaLabel="Expected spread per algorithm with 95% interval"
          data={rows.map((r) => ({ label: short(r), value: r.expected_ic_spread, range: [r.evaluation.confidence_interval[0], r.evaluation.confidence_interval[1]], color: colorOf(r.algorithm) }))}
          valueFormat={(v) => formatNumber(v, 1)} />
      </Card>
      <Card title="Cost versus spread" subtitle="Each point is one algorithm's portfolio">
        <ScatterView height={Math.max(220, rows.length * 36)} ariaLabel="Total cost against expected spread per algorithm" xLabel="Total cost (INR)" yLabel="Expected spread"
          xFormat={(v) => formatMoney(v, 'INR', { digits: 0 })} yFormat={(v) => formatNumber(v, 1)}
          data={rows.map((r) => ({ x: r.total_cost, y: r.expected_ic_spread, label: r.algorithm_name, color: colorOf(r.algorithm) }))} />
      </Card>
      <Card title="Execution time" subtitle="Optimizer run time (evaluation excluded)">
        <BarChartView horizontal height={Math.max(200, rows.length * 32)} ariaLabel="Execution time per algorithm"
          data={rows.map((r) => ({ label: short(r), value: r.execution_time_ms, color: colorOf(r.algorithm) }))} valueFormat={(v) => formatDuration(v)} />
      </Card>
      <Card title="Selected influencer overlap" subtitle="Share of creators two portfolios have in common (shared ÷ combined), from the returned seed lists">
        <div className="relative overflow-x-auto">
          <table className="text-xs" data-testid="overlap-matrix">
            <thead><tr><th scope="col" className="p-1.5" /><>{rows.map((r) => <th key={r.algorithm} scope="col" className="p-1.5 text-left font-medium text-muted"><span className="block max-w-[72px] truncate" title={r.algorithm_name}>{short(r)}</span></th>)}</></tr></thead>
            <tbody>
              {rows.map((a, i) => (
                <tr key={a.algorithm}>
                  <th scope="row" className="whitespace-nowrap p-1.5 text-left font-medium text-muted">{short(a)}</th>
                  {rows.map((b, j) => {
                    const v = overlap[i][j];
                    return (
                      <td key={b.algorithm} className="p-0.5">
                        <div className="flex h-9 min-w-[56px] items-center justify-center rounded font-mono tabular-nums"
                          style={{ background: `rgba(20,184,166,${0.08 + v * 0.7})`, color: v > 0.55 ? '#042F2E' : '#E2E8F0' }}
                          title={`${a.algorithm_name} vs ${b.algorithm_name}: ${Math.round(v * 100)}%`}>
                          {Math.round(v * 100)}%
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
