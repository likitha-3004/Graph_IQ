'use client';

import React, { useState } from 'react';
import { ALGORITHMS, type CompareResponse, type OptimizationResponse } from '../../lib/api';
import { formatDuration, formatMoney, formatNumber, formatPercent, type Currency } from '../../lib/format';

export interface ComparabilityInfo {
  comparable: boolean;
  reason: string | null;
  simulationCount: number | null;
  randomSeed: number | null;
}

/** Results are comparable only when every algorithm was evaluated on the same worlds and graph. */
export function comparability(cmp: CompareResponse): ComparabilityInfo {
  const rows = cmp.ranking_by_expected_spread.map((k) => cmp.results[k]).filter((r): r is OptimizationResponse => !!r);
  if (rows.length < 2) return { comparable: false, reason: 'Fewer than two algorithms returned a result.', simulationCount: null, randomSeed: null };
  const sigs = new Set(rows.map((r) => `${r.evaluation.simulation_count}|${r.evaluation.random_seed}|${r.dataset_hash}|${r.evaluation.probability_model_hash}`));
  if (sigs.size !== 1) {
    return { comparable: false, reason: 'Algorithms were evaluated with different simulation settings.', simulationCount: null, randomSeed: null };
  }
  return { comparable: true, reason: null, simulationCount: rows[0].evaluation.simulation_count, randomSeed: rows[0].evaluation.random_seed };
}

export type Leader =
  | { kind: 'none'; reason: string }
  | { kind: 'tie'; keys: string[] }
  | { kind: 'leader'; key: string; overlapsWith: string[] };

/** Leader by expected IC spread, only for comparable results; CI overlap is reported, not hidden. */
export function leaderOf(cmp: CompareResponse): Leader {
  const c = comparability(cmp);
  if (!c.comparable) return { kind: 'none', reason: c.reason ?? 'Results are not comparable.' };
  const rows = cmp.ranking_by_expected_spread
    .map((k) => cmp.results[k])
    .filter((r): r is OptimizationResponse => !!r && r.seed_count > 0);
  if (rows.length === 0) return { kind: 'none', reason: 'No algorithm selected any creator within the budget.' };
  const top = rows[0];
  const tied = rows.filter((r) => r.expected_ic_spread === top.expected_ic_spread);
  if (tied.length > 1) return { kind: 'tie', keys: tied.map((r) => r.algorithm) };
  const [lo] = top.evaluation.confidence_interval;
  const overlapsWith = rows.slice(1).filter((r) => r.evaluation.confidence_interval[1] >= lo).map((r) => r.algorithm);
  return { kind: 'leader', key: top.algorithm, overlapsWith };
}

const th = 'py-3 px-3 text-left whitespace-nowrap';
const td = 'py-3 px-3 whitespace-nowrap';

export function ComparisonTable({ cmp, currency }: { cmp: CompareResponse; currency: Currency }) {
  const [open, setOpen] = useState<string | null>(null);
  const c = comparability(cmp);
  const leader = leaderOf(cmp);
  const rows = cmp.ranking_by_expected_spread.map((k) => cmp.results[k]).filter((r): r is OptimizationResponse => !!r);
  const maxSpread = Math.max(1e-9, ...rows.map((r) => r.expected_ic_spread));
  const name = (k: string) => cmp.results[k]?.algorithm_name ?? k;
  const failed = Object.entries(cmp.failures ?? {});

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2 text-xs font-body" data-testid="comparison-verdict">
        {leader.kind === 'leader' && (
          <span className="px-2.5 py-1 rounded-md bg-accent/10 text-accent-soft border border-accent/30 font-semibold">
            Highest expected spread: {name(leader.key)}
            {leader.overlapsWith.length > 0 && (
              <span className="font-normal text-fg-2">
                {' '}— 95% interval overlaps {leader.overlapsWith.map(name).join(', ')}, so the difference may not be meaningful
              </span>
            )}
          </span>
        )}
        {leader.kind === 'tie' && (
          <span className="px-2.5 py-1 rounded-md bg-elevated border border-line text-fg">
            Tie on expected spread: {leader.keys.map(name).join(', ')}
          </span>
        )}
        {leader.kind === 'none' && (
          <span className="px-2.5 py-1 rounded-md bg-elevated border border-line text-fg-2">
            No leader declared: {leader.reason}
          </span>
        )}
        {c.comparable && (
          <span className="text-muted">
            Same evaluation for all: {c.simulationCount} IC simulations, seed {c.randomSeed}, dataset {cmp.results[rows[0].algorithm]?.dataset_hash.slice(0, 12)}
          </span>
        )}
      </div>

      <div className="relative overflow-x-auto rounded-lg border border-line">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="bg-bg/40 text-muted text-[11px] font-semibold uppercase tracking-wide border-b border-line">
              <th className={th}>Rank</th>
              <th className={th}>Algorithm</th>
              <th className={`${th} text-right`}>Seeds</th>
              <th className={`${th} text-right`}>Spent</th>
              <th className={`${th} text-right`}>Remaining</th>
              <th className={`${th} text-right`}>Expected IC spread</th>
              <th className={`${th} text-right`}>Spread %</th>
              <th className={`${th} text-right`}>Cost / activated</th>
              <th className={`${th} text-right`}>Run time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line text-fg-2 text-sm">
            {rows.map((r, idx) => (
              <React.Fragment key={r.algorithm}>
                <tr className="hover:bg-elevated/40">
                  <td className={td}>{idx + 1}</td>
                  <td className={td}>
                    <div className="flex flex-col">
                      <span className="font-bold">{r.algorithm_name}</span>
                      <span className="text-xs text-muted">{r.classification}</span>
                    </div>
                  </td>
                  <td className={`${td} text-right`}>
                    <button type="button" className="underline decoration-dotted cursor-pointer" onClick={() => setOpen(open === r.algorithm ? null : r.algorithm)}
                      aria-expanded={open === r.algorithm} aria-label={`Show selected influencers for ${r.algorithm_name}`}>
                      {r.seed_count}
                    </button>
                  </td>
                  <td className={`${td} text-right`}>{formatMoney(r.total_cost, currency)}</td>
                  <td className={`${td} text-right text-muted`}>{formatMoney(r.remaining_budget, currency)}</td>
                  <td className={`${td} text-right`}>
                    <div className="flex items-center justify-end gap-2">
                      <div className="w-20 h-1.5 rounded-full bg-elevated overflow-hidden hidden lg:block">
                        <div className="h-full bg-accent" style={{ width: `${(r.expected_ic_spread / maxSpread) * 100}%` }} />
                      </div>
                      <span className="font-bold">{formatNumber(r.expected_ic_spread, 1)}</span>
                    </div>
                    <div className="text-xs text-muted">
                      95% CI {formatNumber(r.evaluation.confidence_interval[0], 1)}–{formatNumber(r.evaluation.confidence_interval[1], 1)}
                    </div>
                  </td>
                  <td className={`${td} text-right`}>{formatPercent(r.spread_percentage)}</td>
                  <td className={`${td} text-right`}>{formatMoney(r.cost_per_activated_node, currency)}</td>
                  <td className={`${td} text-right text-muted`}>{formatDuration(r.execution_time_ms)}</td>
                </tr>
                {open === r.algorithm && (
                  <tr>
                    <td colSpan={9} className="px-3 pb-3 bg-bg/40">
                      {r.selected_influencers.length === 0 ? (
                        <span className="text-muted">{r.message ?? 'No creators selected.'}</span>
                      ) : (
                        <div className="flex flex-wrap gap-1.5 pt-2">
                          {r.selected_influencers.map((s) => (
                            <span key={s.influencer_id} className="px-2 py-0.5 rounded-md bg-elevated border border-line font-mono text-[11px]"
                              title={`${s.niche ?? ''} · ${formatMoney(s.cost, currency)} · gain ${formatNumber(s.marginal_gain, 2)}`}>
                              {s.selection_order}. {s.influencer_id}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {failed.length > 0 && (
        <div role="alert" className="rounded-lg border border-red-900/50 bg-red-950/30 p-3 text-xs text-red-200 flex flex-col gap-1" data-testid="comparison-failures">
          <strong className="font-bold">{failed.length === 1 ? 'One optimizer failed' : `${failed.length} optimizers failed`}; the results above are from the others.</strong>
          <ul className="list-disc pl-5">
            {failed.map(([k, msg]) => <li key={k}><span className="font-mono">{ALGORITHMS.find((a) => a.key === k)?.name ?? k}</span>: {msg}</li>)}
          </ul>
        </div>
      )}
      <p className="text-xs text-faint">
        Expected IC spread = expected number of distinct creators activated (seeds included) under the Independent Cascade model.
        Ranked by expected spread; total comparison time {formatDuration(cmp.execution_time_ms)}.
      </p>
    </div>
  );
}
