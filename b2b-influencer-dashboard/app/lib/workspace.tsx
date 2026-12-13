'use client';

/**
 * Session-scoped results shared between dashboard views, so a result is never
 * discarded when the user switches tabs, and the Monte Carlo panel can evaluate
 * the seeds of the most recent optimization.
 */
import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';
import type {
  CampaignRelevanceResponse,
  CampaignRequest,
  CompareRequest,
  CompareResponse,
  MonteCarloResponse,
  OptimizationResponse,
  TaxonomyResponse,
} from './api';
import { INR_PER_USD, type Currency } from './format';
import type { RelevanceForm } from '../components/NLPScorerView';

export interface Timed<T, R> {
  result: T;
  request: R;
  completedAt: number;
}

export interface SeedSet {
  id: string;
  label: string;
  seedIds: string[];
  /** Evaluation used for the optimizer result, for comparison with a new Monte Carlo run. */
  evaluation: OptimizationResponse['evaluation'];
  expectedSpread: number;
  completedAt: number;
}

interface Workspace {
  currency: Currency;
  setCurrency: (c: Currency) => void;
  inrPerUsd: number | null;
  taxonomy: TaxonomyResponse | null;
  setTaxonomy: (t: TaxonomyResponse | null) => void;
  lastOptimization: Timed<OptimizationResponse, CampaignRequest & { algorithm: string }> | null;
  setLastOptimization: (v: Timed<OptimizationResponse, CampaignRequest & { algorithm: string }> | null) => void;
  lastComparison: Timed<CompareResponse, CompareRequest> | null;
  setLastComparison: (v: Timed<CompareResponse, CompareRequest> | null) => void;
  lastMonteCarlo: { result: MonteCarloResponse; seedSetId: string; completedAt: number } | null;
  setLastMonteCarlo: (v: { result: MonteCarloResponse; seedSetId: string; completedAt: number } | null) => void;
  lastRelevance: { result: CampaignRelevanceResponse; form: RelevanceForm } | null;
  setLastRelevance: (v: { result: CampaignRelevanceResponse; form: RelevanceForm } | null) => void;
  /** Seed sets available for Monte Carlo, most recent first. */
  seedSets: SeedSet[];
}

const Ctx = createContext<Workspace | null>(null);

export function WorkspaceProvider({ children, inrPerUsd = INR_PER_USD }: { children: React.ReactNode; inrPerUsd?: number | null }) {
  const [currency, setCurrencyState] = useState<Currency>('INR');
  const [taxonomy, setTaxonomy] = useState<TaxonomyResponse | null>(null);
  const [lastOptimization, setLastOptimization] = useState<Workspace['lastOptimization']>(null);
  const [lastComparison, setLastComparison] = useState<Workspace['lastComparison']>(null);
  const [lastMonteCarlo, setLastMonteCarlo] = useState<Workspace['lastMonteCarlo']>(null);
  const [lastRelevance, setLastRelevance] = useState<Workspace['lastRelevance']>(null);

  const setCurrency = useCallback(
    (c: Currency) => setCurrencyState(c === 'USD' && inrPerUsd === null ? 'INR' : c),
    [inrPerUsd],
  );

  const seedSets = useMemo(() => {
    const out: SeedSet[] = [];
    if (lastOptimization && lastOptimization.result.seed_ids.length > 0) {
      const r = lastOptimization.result;
      out.push({
        id: `opt:${lastOptimization.completedAt}`,
        label: `Optimizer: ${r.algorithm_name}`,
        seedIds: r.seed_ids,
        evaluation: r.evaluation,
        expectedSpread: r.expected_ic_spread,
        completedAt: lastOptimization.completedAt,
      });
    }
    if (lastComparison) {
      for (const key of lastComparison.result.ranking_by_expected_spread) {
        const r = lastComparison.result.results[key];
        if (!r || r.seed_ids.length === 0) continue;
        out.push({
          id: `cmp:${lastComparison.completedAt}:${key}`,
          label: `Comparison: ${r.algorithm_name}`,
          seedIds: r.seed_ids,
          evaluation: r.evaluation,
          expectedSpread: r.expected_ic_spread,
          completedAt: lastComparison.completedAt,
        });
      }
    }
    return out.sort((a, b) => b.completedAt - a.completedAt);
  }, [lastOptimization, lastComparison]);

  const value = useMemo<Workspace>(
    () => ({
      currency, setCurrency, inrPerUsd, taxonomy, setTaxonomy,
      lastOptimization, setLastOptimization, lastComparison, setLastComparison,
      lastMonteCarlo, setLastMonteCarlo, lastRelevance, setLastRelevance, seedSets,
    }),
    [currency, setCurrency, inrPerUsd, taxonomy, lastOptimization, lastComparison, lastMonteCarlo, lastRelevance, seedSets],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useWorkspace(): Workspace {
  const v = useContext(Ctx);
  if (!v) throw new Error('useWorkspace must be used inside <WorkspaceProvider>');
  return v;
}
