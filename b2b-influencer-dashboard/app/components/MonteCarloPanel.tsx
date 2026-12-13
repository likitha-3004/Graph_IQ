'use client';

import React, { useMemo, useState } from 'react';
import { Layers, Play, Target, Waypoints } from 'lucide-react';
import { LIMITS, runMonteCarlo, type MonteCarloResponse } from '../lib/api';
import { useAction } from '../lib/useApi';
import { useWorkspace, type SeedSet } from '../lib/workspace';
import { formatNumber, formatPercent, formatTime } from '../lib/format';
import { Badge, Button, Card, Field, Kpi, MetricList, PageHeader, SkeletonBlock, TIPS, inputCls, numCls, selectCls, tdCls, thCls } from './ui/kit';
import { EmptyState, ErrorState } from './ui/StatePanel';
import { useToast } from './ui/Toast';
import { BarChartView, CHART_COLORS, LineView } from './charts';

/** Bins per-trial cascade sizes into at most `maxBins` equal-width bins (display only). */
export function histogram(values: number[], maxBins = 24): { lo: number; hi: number; count: number }[] {
  if (values.length === 0) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  if (min === max) return [{ lo: min, hi: max, count: values.length }];
  const bins = Math.min(maxBins, max - min + 1);
  const width = (max - min + 1) / bins;
  const out = Array.from({ length: bins }, (_, i) => ({ lo: min + i * width, hi: min + (i + 1) * width, count: 0 }));
  for (const v of values) out[Math.min(bins - 1, Math.floor((v - min) / width))].count += 1;
  return out;
}

/**
 * Monte Carlo Simulation: POST /evaluate/monte-carlo on the exact seeds of an
 * optimizer or comparison result from this session, plus a side-by-side run of
 * every available seed set under identical settings. All statistics are the
 * backend's; the histogram and running mean are drawn from the trial sample it returns.
 */
export function MonteCarloPanel({ onOpenOptimizer, onOpenPropagation }: { onOpenOptimizer?: () => void; onOpenPropagation?: () => void }) {
  const { seedSets, lastMonteCarlo, setLastMonteCarlo } = useWorkspace();
  const toast = useToast();
  const [choice, setChoice] = useState<string | null>(null);
  const [sims, setSims] = useState(500);
  const [seedInput, setSeedInput] = useState('');
  const [compare, setCompare] = useState<{ set: SeedSet; result: MonteCarloResponse }[] | null>(null);
  const [comparing, setComparing] = useState<string | null>(null);
  const selected = seedSets.find((s) => s.id === choice) ?? seedSets[0] ?? null;
  const randomSeed = seedInput.trim() === '' ? selected?.evaluation.random_seed ?? 2026 : Number(seedInput);
  const seedError = seedInput.trim() !== '' && (!Number.isInteger(randomSeed) || randomSeed < 0 || randomSeed > 4294967295)
    ? 'Random seed must be a whole number from 0 to 4294967295.' : null;
  const simsError = !Number.isInteger(sims) || sims < LIMITS.simulationsMin || sims > LIMITS.simulationsMax
    ? `Simulations must be between ${LIMITS.simulationsMin} and ${LIMITS.simulationsMax}.` : null;

  const action = useAction((signal, seeds: string[], n: number, rs: number) => runMonteCarlo(seeds, n, rs, { signal }));
  const result = lastMonteCarlo && selected && lastMonteCarlo.seedSetId === selected.id ? lastMonteCarlo.result : null;
  const bins = useMemo(() => histogram(result?.cascade_distribution ?? []), [result]);
  const running = useMemo(() => (result?.cascade_distribution ?? []).reduce<{ trial: number; mean: number; sum: number }[]>((acc, v, i) => {
    const sum = (acc[i - 1]?.sum ?? 0) + v;
    return [...acc, { trial: i + 1, sum, mean: sum / (i + 1) }];
  }, []), [result]);

  const run = async () => {
    if (!selected || seedError || simsError || action.running) return;
    const r = await action.run(selected.seedIds, sims, randomSeed);
    if (r) setLastMonteCarlo({ result: r, seedSetId: selected.id, completedAt: Date.now() });
  };

  const compareAll = async () => {
    if (seedError || simsError || comparing) return;
    const sets = seedSets.slice(0, 8);
    const rs = seedInput.trim() === '' ? 2026 : randomSeed;
    const out: { set: SeedSet; result: MonteCarloResponse }[] = [];
    try {
      for (const s of sets) {
        setComparing(`${out.length + 1} of ${sets.length}: ${s.label}`);
        out.push({ set: s, result: await runMonteCarlo(s.seedIds, sims, rs) });
      }
      setCompare(out);
      toast.success(`Compared ${out.length} seed sets with ${sims} simulations each (seed ${rs}).`);
    } catch (e) {
      toast.error(`Comparison stopped: ${e instanceof Error ? e.message : String(e)}`);
      if (out.length) setCompare(out);
    } finally {
      setComparing(null);
    }
  };

  const header = (
    <PageHeader title="Monte Carlo Simulation"
      description="Re-simulate an optimizer's portfolio with the Independent Cascade model and see the spread distribution. These are Monte Carlo estimates, not deterministic results: different random seeds give slightly different numbers." />
  );

  if (!selected) {
    return (
      <div className="flex flex-col gap-5">
        {header}
        <Card>
          <EmptyState title="No optimization result yet"
            action={
              <div className="mt-1 flex flex-wrap justify-center gap-2">
                {onOpenOptimizer && <Button variant="primary" size="sm" icon={Target} onClick={onOpenOptimizer}>Open Budget Optimizer</Button>}
                {onOpenPropagation && <Button size="sm" icon={Waypoints} onClick={onOpenPropagation}>Simulate a custom seed set</Button>}
              </div>
            }>
            Monte Carlo evaluates the seeds an optimizer actually selected. Run the Budget Optimizer or an Algorithm Comparison first; its portfolio will appear here.
          </EmptyState>
        </Card>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      {header}
      <Card title="Configuration">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <div className="lg:col-span-2">
            <Field label="Seed set" htmlFor="mc-source">
              <select id="mc-source" value={selected.id} onChange={(e) => setChoice(e.target.value)} className={selectCls}>
                {seedSets.map((s) => <option key={s.id} value={s.id}>{s.label} — {s.seedIds.length} seeds ({formatTime(s.completedAt)})</option>)}
              </select>
            </Field>
          </div>
          <Field label={`Simulations: ${sims}`} htmlFor="mc-sims" error={simsError}>
            <input id="mc-sims" type="range" min={LIMITS.simulationsMin} max={LIMITS.simulationsMax} step={10} value={sims}
              onChange={(e) => setSims(Number(e.target.value))} className="h-9 w-full accent-[#14B8A6]" />
          </Field>
          <Field label="Random seed" htmlFor="mc-seed" error={seedError}>
            <input id="mc-seed" inputMode="numeric" value={seedInput} placeholder={`${selected.evaluation.random_seed} (optimizer's seed)`}
              onChange={(e) => setSeedInput(e.target.value)} className={inputCls} />
          </Field>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-medium text-muted">Portfolio ({selected.seedIds.length} creators):</span>
          {selected.seedIds.slice(0, 40).map((u) => <Badge key={u} tone="accent">{u}</Badge>)}
          {selected.seedIds.length > 40 && <Badge>+{selected.seedIds.length - 40} more</Badge>}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button variant="primary" icon={Play} loading={action.running} disabled={!!seedError || !!simsError} onClick={() => void run()}>
            {action.running ? 'Simulating…' : 'Run Monte Carlo'}
          </Button>
          {action.running && <Button onClick={action.cancel}>Cancel</Button>}
          <span className="text-xs text-muted">
            The optimizer reported {formatNumber(selected.expectedSpread, 1)} expected activations from {selected.evaluation.simulation_count} simulations (seed {selected.evaluation.random_seed}).
          </span>
        </div>
        {action.error && <div className="mt-3"><ErrorState error={action.error} compact onRetry={() => void run()} /></div>}
      </Card>

      <Card title="Results" testId="mc-panel">
        {action.running && !result && <SkeletonBlock rows={4} label="Running simulations on the backend…" />}
        {!result && !action.running && <EmptyState title="No simulation run for this portfolio yet" />}
        {result && (
          <div className="flex flex-col gap-5" data-testid="mc-result">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Kpi label="Average spread" value={formatNumber(result.expected_spread, 2)} sub="expected activated creators (seeds included)" tip={TIPS.spread} />
              <Kpi label="Standard deviation" value={formatNumber(result.standard_deviation, 2)} sub={`standard error ${formatNumber(result.standard_error, 3)}`} tone="violet" />
              <Kpi label={`${Math.round(result.confidence_level * 100)}% confidence interval`} tip={TIPS.ci}
                value={`${formatNumber(result.confidence_interval[0], 1)} – ${formatNumber(result.confidence_interval[1], 1)}`} sub="for the mean spread" />
              <Kpi label="Share of network" value={formatPercent(result.spread_percentage)} sub={`of ${formatNumber(result.eligible_node_count)} creators`} tone="sky" />
              <Kpi label="Minimum spread" value={formatNumber(result.min_spread)} sub="smallest single cascade" tone="sky" />
              <Kpi label="Maximum spread" value={formatNumber(result.max_spread)} sub="largest single cascade" tone="sky" />
              <Kpi label="Simulations" value={formatNumber(result.simulation_count)} sub={`random seed ${result.random_seed}${result.cached ? ' · cached' : ''}`} />
              <Kpi label="Seed followers" value={formatNumber(result.seed_followers_total)} sub="audience size, not spread" />
            </div>
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div>
                <h3 className="text-sm font-semibold text-fg">Spread distribution</h3>
                <p className="mb-2 text-xs text-muted">Cascade sizes of the first {result.cascade_distribution.length} of {formatNumber(result.simulation_count)} trials returned by the backend, binned for display.</p>
                <BarChartView height={220} ariaLabel="Histogram of cascade sizes" xLabel="Activated creators" yLabel="Trials"
                  data={bins.map((b) => ({ label: `${Math.round(b.lo)}`, value: b.count }))} valueFormat={(v) => formatNumber(v)} />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-fg">Convergence</h3>
                <p className="mb-2 text-xs text-muted">Running mean over the same returned trials, against the backend&apos;s mean over all {formatNumber(result.simulation_count)} trials.</p>
                <LineView height={220} ariaLabel="Running mean of cascade size" xKey="trial" xLabel="Trial" yLabel="Mean spread"
                  data={running.map((p) => ({ ...p, overall: result.expected_spread }))}
                  series={[{ key: 'mean', label: 'Running mean (sample)', color: CHART_COLORS[0] }, { key: 'overall', label: 'Backend mean (all trials)', color: CHART_COLORS[2], dashed: true }]}
                  yFormat={(v) => formatNumber(v, 1)} />
              </div>
            </div>
            <MetricList rows={[
              { label: 'Method', value: result.method },
              { label: 'Model', value: result.probability_model.model.replace(/_/g, ' ') },
              { label: 'Edge probability attribute', value: result.probability_model.probability_attr, tip: TIPS.edgeProb },
              { label: 'Dataset hash', value: result.dataset_hash.slice(0, 16) },
            ]} />
          </div>
        )}
      </Card>

      <Card title="Compare seed sets" subtitle="Every portfolio from this session, simulated with the same number of simulations and the same random seed"
        actions={<Button icon={Layers} loading={!!comparing} disabled={seedSets.length < 2 || !!seedError || !!simsError} onClick={() => void compareAll()}
          title={seedSets.length < 2 ? 'Needs at least two seed sets (run the optimizer twice or a comparison)' : undefined}>Compare {Math.min(8, seedSets.length)} seed sets</Button>}>
        {comparing && <p role="status" className="mb-2 text-xs text-muted">Simulating {comparing}…</p>}
        {!compare && !comparing && <EmptyState title={seedSets.length < 2 ? 'Only one seed set so far' : 'Not compared yet'}>Run an Algorithm Comparison to get one portfolio per optimizer.</EmptyState>}
        {compare && compare.length > 0 && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2" data-testid="mc-compare">
            <BarChartView height={Math.max(200, compare.length * 36)} horizontal ariaLabel="Mean spread with 95% interval per seed set"
              data={compare.map((c, i) => ({ label: c.set.label.replace(/^(Optimizer|Comparison): /, ''), value: c.result.expected_spread, range: [c.result.confidence_interval[0], c.result.confidence_interval[1]], color: CHART_COLORS[i % CHART_COLORS.length] }))}
              valueFormat={(v) => formatNumber(v, 1)} />
            <div className="relative overflow-x-auto">
              <table className="w-full">
                <thead className="border-b border-line"><tr>
                  <th scope="col" className={thCls}>Seed set</th><th scope="col" className={`${thCls} text-right`}>Seeds</th>
                  <th scope="col" className={`${thCls} text-right`}>Mean</th><th scope="col" className={`${thCls} text-right`}>95% CI</th><th scope="col" className={`${thCls} text-right`}>σ</th>
                </tr></thead>
                <tbody className="divide-y divide-line">
                  {compare.map((c) => (
                    <tr key={c.set.id}>
                      <td className={tdCls}>{c.set.label}</td>
                      <td className={`${tdCls} ${numCls} text-right`}>{c.set.seedIds.length}</td>
                      <td className={`${tdCls} ${numCls} text-right text-fg`}>{formatNumber(c.result.expected_spread, 2)}</td>
                      <td className={`${tdCls} ${numCls} text-right`}>{formatNumber(c.result.confidence_interval[0], 1)}–{formatNumber(c.result.confidence_interval[1], 1)}</td>
                      <td className={`${tdCls} ${numCls} text-right`}>{formatNumber(c.result.standard_deviation, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
