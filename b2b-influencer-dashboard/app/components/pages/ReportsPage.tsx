'use client';

import React, { useRef, useState } from 'react';
import { Download, FileSpreadsheet } from 'lucide-react';
import {
  ALGORITHMS, getCommunities, getGraphStats, getRankings, listCampaigns,
  type RankingItem,
} from '../../lib/api';
import { ApiError, isAbort } from '../../lib/http';
import { useWorkspace } from '../../lib/workspace';
import type { Navigate } from '../../lib/router';
import { formatNumber, formatTime } from '../../lib/format';
import { downloadCsv, type CsvValue } from '../../lib/csv';
import { Badge, Button, Card, PageHeader, Unavailable } from '../ui/kit';
import { useToast } from '../ui/Toast';

/**
 * Reports: CSV files assembled in the browser from API responses (no value is
 * computed). PDF export is not implemented and says so.
 */
interface Report {
  id: string;
  title: string;
  description: string;
  source: string;
  available: boolean;
  unavailableReason?: string;
  build: (signal: AbortSignal, progress: (msg: string) => void) => Promise<{ filename: string; headers: string[]; rows: CsvValue[][] }>;
}

export function ReportsPage({ navigate }: { navigate: Navigate }) {
  const { lastOptimization, lastComparison } = useWorkspace();
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [progress, setProgress] = useState('');
  const controller = useRef<AbortController | null>(null);

  const reports: Report[] = [
    {
      id: 'network', title: 'Network analytics', source: 'GET /api/v1/graph/stats', available: true,
      description: 'Size, density, reciprocity, components, degree statistics and histograms, edge-probability and cost statistics, distributions by industry, niche and platform.',
      build: async (signal) => {
        const s = await getGraphStats({ signal });
        const rows: CsvValue[][] = [
          ['dataset_version', '', s.dataset_version], ['nodes', '', s.num_nodes], ['edges', '', s.num_edges], ['density', '', s.density],
          ['reciprocity', '', s.reciprocity], ['isolated_nodes', '', s.isolated_nodes],
          ...Object.entries(s.weakly_connected_components).map(([k, v]) => ['weakly_connected_components', k, v]),
          ...Object.entries(s.strongly_connected_components).map(([k, v]) => ['strongly_connected_components', k, v]),
          ...(['mean', 'std', 'min', 'p25', 'median', 'p75', 'max'] as const).map((k) => ['in_degree', k, s.in_degree[k]]),
          ...(['mean', 'std', 'min', 'p25', 'median', 'p75', 'max'] as const).map((k) => ['out_degree', k, s.out_degree[k]]),
          ...Object.entries(s.in_degree.histogram).map(([k, v]) => ['in_degree_histogram', k, v]),
          ...Object.entries(s.out_degree.histogram).map(([k, v]) => ['out_degree_histogram', k, v]),
          ...Object.entries(s.edge_probability).map(([k, v]) => ['edge_probability', k, v]),
          ...Object.entries(s.cost).map(([k, v]) => ['cost_inr', k, v]),
          ...Object.entries(s.industry_distribution).map(([k, v]) => ['industry', k, v]),
          ...Object.entries(s.niche_distribution).map(([k, v]) => ['niche', k, v]),
          ...Object.entries(s.platform_distribution).map(([k, v]) => ['platform', k, v]),
        ];
        return { filename: 'graphiq_network_analytics.csv', headers: ['metric', 'key', 'value'], rows };
      },
    },
    {
      id: 'influencers', title: 'Influencer discovery', source: 'GET /api/v1/analytics/rankings (all pages)', available: true,
      description: 'Every creator with profile, cost and every centrality measure, ordered by influence score. Downloads all pages (about 23 requests).',
      build: async (signal, report) => {
        const all: RankingItem[] = [];
        let page = 1;
        let pages = 1;
        do {
          const r = await getRankings({ rank_by: 'influence_score', page, page_size: 200, active_only: false }, { signal });
          all.push(...r.items);
          pages = r.pages;
          report(`Fetched ${formatNumber(all.length)} of ${formatNumber(r.total)} creators…`);
          page += 1;
        } while (page <= pages);
        return {
          filename: 'graphiq_influencers.csv',
          headers: ['rank', 'influencer_id', 'name', 'industry', 'niche', 'platform', 'followers', 'engagement_rate', 'cost_inr', 'account_active', 'community_id',
            'influence_score', 'pagerank', 'betweenness', 'closeness', 'degree_centrality', 'in_degree', 'out_degree', 'out_strength', 'expected_spread_singleton'],
          rows: all.map((i) => [i.position, i.influencer_id, i.name, i.industry, i.niche, i.platform, i.followers, i.engagement_rate, i.cost_quote, i.account_active,
            i.community_id, i.influence_score, i.pagerank, i.betweenness, i.closeness, i.degree_centrality, i.in_degree, i.out_degree, i.out_strength, i.expected_spread_singleton]),
        };
      },
    },
    {
      id: 'communities', title: 'Communities', source: 'GET /api/v1/analytics/communities', available: true,
      description: 'Every Louvain community with size, active members, internal and boundary edges and its main industry, niche and platform.',
      build: async (signal) => {
        const c = await getCommunities(1, 200, { signal });
        return {
          filename: 'graphiq_communities.csv',
          headers: ['community_id', 'size', 'active_members', 'internal_edges', 'edges_out', 'edges_in', 'top_industry', 'top_industry_share', 'top_niche', 'top_niche_share', 'top_platform', 'modularity'],
          rows: c.items.map((x) => [x.community_id, x.size, x.active_members, x.internal_edges, x.edges_out_of_community, x.edges_into_community,
            x.top_industries[0]?.value, x.top_industries[0]?.share, x.top_niches[0]?.value, x.top_niches[0]?.share, x.top_platforms[0]?.value, c.modularity]),
        };
      },
    },
    {
      id: 'optimization', title: 'Latest optimization', source: 'Budget Optimizer result of this session',
      available: !!lastOptimization, unavailableReason: 'Run the Budget Optimizer first.',
      description: lastOptimization ? `${lastOptimization.result.algorithm_name}, ${lastOptimization.result.seed_count} creators, finished ${formatTime(lastOptimization.completedAt)}.`
        : 'Selected creators with cost, marginal gain and the optimizer’s selection reason.',
      build: async () => {
        const r = lastOptimization!.result;
        return {
          filename: `graphiq_optimization_${r.algorithm}.csv`,
          headers: ['selection_order', 'influencer_id', 'name', 'niche', 'industry', 'community_id', 'cost_inr', 'marginal_gain', 'selection_ratio', 'locked', 'selection_reason',
            'algorithm', 'budget', 'expected_ic_spread', 'ci_low', 'ci_high', 'simulations'],
          rows: r.selected_influencers.map((s) => [s.selection_order, s.influencer_id, s.name, s.niche, s.industry, s.community_id, s.cost, s.marginal_gain,
            s.selection_ratio, s.locked, s.selection_reason, r.algorithm, r.budget, r.expected_ic_spread, r.evaluation.confidence_interval[0],
            r.evaluation.confidence_interval[1], r.evaluation.simulation_count]),
        };
      },
    },
    {
      id: 'comparison', title: 'Algorithm comparison', source: 'Algorithm Comparison result of this session',
      available: !!lastComparison, unavailableReason: 'Run a comparison first.',
      description: lastComparison ? `${Object.keys(lastComparison.result.results).length} algorithms, finished ${formatTime(lastComparison.completedAt)}.`
        : 'One row per algorithm: seeds, cost, remaining budget, expected spread with interval, cost per activation and run time.',
      build: async () => {
        const c = lastComparison!.result;
        const rows: CsvValue[][] = c.ranking_by_expected_spread.map((k, i) => {
          const r = c.results[k];
          return [i + 1, k, r?.algorithm_name, r?.classification, r?.seed_count, r?.total_cost, r?.remaining_budget, r?.expected_ic_spread,
            r?.evaluation.confidence_interval[0], r?.evaluation.confidence_interval[1], r?.spread_percentage, r?.cost_per_activated_node, r?.execution_time_ms, ''];
        });
        for (const [k, msg] of Object.entries(c.failures ?? {})) rows.push(['', k, ALGORITHMS.find((a) => a.key === k)?.name ?? k, '', '', '', '', '', '', '', '', '', '', msg]);
        return {
          filename: 'graphiq_algorithm_comparison.csv',
          headers: ['rank', 'algorithm', 'name', 'classification', 'seeds', 'total_cost_inr', 'remaining_inr', 'expected_ic_spread', 'ci_low', 'ci_high', 'spread_percentage',
            'cost_per_activated_node', 'execution_time_ms', 'failure'],
          rows,
        };
      },
    },
    {
      id: 'campaigns', title: 'Campaigns', source: 'GET /api/v1/campaigns', available: true,
      description: 'Your saved campaigns with budget, default algorithm, portfolio size and number of runs.',
      build: async (signal) => {
        const l = await listCampaigns({ signal });
        return {
          filename: 'graphiq_campaigns.csv',
          headers: ['campaign_id', 'name', 'description', 'budget_inr', 'algorithm', 'portfolio_size', 'run_count', 'created_at', 'updated_at'],
          rows: l.items.map((c) => [c.campaign_id, c.name, c.description, c.budget, c.algorithm, c.portfolio_size, c.run_count, c.created_at, c.updated_at]),
        };
      },
    },
  ];

  const run = async (r: Report) => {
    if (busy) return;
    const ctl = new AbortController();
    controller.current = ctl;
    setBusy(r.id);
    setProgress('');
    try {
      const out = await r.build(ctl.signal, setProgress);
      downloadCsv(out.filename, out.headers, out.rows);
      toast.success(`${r.title} report downloaded (${formatNumber(out.rows.length)} rows).`);
    } catch (e) {
      if (!isAbort(e)) toast.error(`${r.title} report failed: ${e instanceof ApiError ? e.message : String(e)}`);
      else toast.info(`${r.title} report cancelled.`);
    } finally {
      setBusy(null);
      setProgress('');
      controller.current = null;
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Reports" description="Download the data behind each analysis as CSV. Files contain the values returned by the API, unchanged." />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {reports.map((r) => (
          <Card key={r.id} title={<span className="inline-flex items-center gap-2"><FileSpreadsheet className="h-4 w-4 text-accent" aria-hidden="true" />{r.title}</span>}
            testId={`report-${r.id}`}>
            <p className="text-sm text-fg-2">{r.description}</p>
            <p className="mt-2 text-xs text-faint">Source: {r.source}</p>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <Button icon={Download} loading={busy === r.id} disabled={!r.available || (busy !== null && busy !== r.id)} onClick={() => void run(r)}
                aria-label={`Download ${r.title} report as CSV`}>CSV</Button>
              {busy === r.id && <Button size="sm" variant="ghost" onClick={() => controller.current?.abort()}>Cancel</Button>}
              {!r.available && (
                <>
                  <Badge tone="warning">{r.unavailableReason}</Badge>
                  <Button size="sm" variant="ghost" onClick={() => navigate(r.id === 'optimization' ? 'optimizer' : 'comparison')}>Open</Button>
                </>
              )}
            </div>
            {busy === r.id && progress && <p role="status" className="mt-2 text-xs text-muted">{progress}</p>}
          </Card>
        ))}
      </div>
      <Unavailable title="PDF export">The backend has no report-rendering endpoint and the app does not generate PDFs. Use the CSV files, or your browser’s print dialog on any page.</Unavailable>
    </div>
  );
}
