'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { getCommunities, type CommunitySummary } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useWorkspace } from '../../lib/workspace';
import { formatNumber } from '../../lib/format';
import { EmptyState, ErrorState, LoadingState, RefreshingBadge } from '../ui/StatePanel';
import { Download } from 'lucide-react';
import { Button, PageHeader, TIPS, MetricList } from '../ui/kit';
import { formatScore } from '../../lib/format';
import { downloadCsv } from '../../lib/csv';
import { NetworkCanvas, type CanvasHandle } from './NetworkCanvas';
import { NetworkControls } from './NetworkControls';
import { NodeDetailsPanel } from './NodeDetailsPanel';
import { EdgeDetailsPanel } from './EdgeDetailsPanel';
import { CommunityLegend } from './CommunityLegend';
import { useNetworkData } from './useNetworkData';
import {
  categoricalColor, communityCounts, neighborsOf, normalizer, rampColor, searchNodes,
  type ColorMode, type GraphLink, type GraphNode, type HighlightMode, type SizeMetric,
} from './graphModel';

/**
 * Interactive view of the real influencer graph. Nodes, directed edges, weights,
 * communities and centralities all come from /api/v1/graph/* and /api/v1/analytics/*.
 * The default view is a best-first sample grown from the top hubs along their most
 * probable edges, so it contains connected relationships rather than isolated top nodes.
 */
export function NetworkTopologyView({ externalSearch, initialCommunity }: { externalSearch?: { query: string; at: number } | null; initialCommunity?: number | null }) {
  const { currency, taxonomy } = useWorkspace();
  const data = useNetworkData(initialCommunity != null
    ? { kind: 'community', communityId: initialCommunity, maxNodes: 150 }
    : { kind: 'sample', query: { max_nodes: 120, hubs: 5, rank_by: 'influence_score' } });
  const communities = useApi((signal) => getCommunities(1, 200, { signal }), 'communities');
  const summaries = useMemo(() => {
    const m = new Map<number, CommunitySummary>();
    for (const c of communities.data?.items ?? []) m.set(c.community_id, c);
    return m;
  }, [communities.data]);

  const [sizeMetric, setSizeMetric] = useState<SizeMetric>('influence_score');
  const [colorMode, setColorMode] = useState<ColorMode>('community');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedLink, setSelectedLink] = useState<GraphLink | null>(null);
  const [filter, setFilter] = useState<Set<number>>(new Set());
  const [search, setSearch] = useState('');
  const [notice, setNotice] = useState<string | null>(null);
  const [showLabels, setShowLabels] = useState(false);
  const [highlightMode, setHighlightMode] = useState<HighlightMode>('both');
  const [industryFilter, setIndustryFilter] = useState('');
  const [minScore, setMinScore] = useState(0);
  const [hovered, setHovered] = useState<GraphNode | null>(null);
  const canvas = useRef<CanvasHandle | null>(null);

  const { model } = data;
  const ids = useMemo(() => new Set(model.nodes.map((n) => n.id)), [model]);
  const norm = useMemo(() => normalizer(model.nodes, sizeMetric), [model, sizeMetric]);
  const highlight = useMemo(() => {
    if (!selectedId) return new Set<string>();
    const { incoming, outgoing } = neighborsOf(model, selectedId);
    if (highlightMode === 'in') return incoming;
    if (highlightMode === 'out') return outgoing;
    return new Set([...incoming, ...outgoing]);
  }, [model, selectedId, highlightMode]);
  const counts = useMemo(() => communityCounts(model), [model]);
  const results = useMemo(() => searchNodes(model, search), [model, search]);

  const radius = useCallback((n: GraphNode) => {
    const t = norm(n);
    return 3 + 9 * Math.sqrt(t ?? 0);
  }, [norm]);
  const color = useCallback((n: GraphNode) => {
    if (colorMode === 'community') return categoricalColor(n.community_id);
    if (colorMode === 'industry') return categoricalColor(n.industry ?? null);
    return rampColor(norm(n));
  }, [colorMode, norm]);
  // Display filters hide nodes already on screen; they do not change or re-rank any metric.
  const isHidden = useCallback((n: GraphNode) => (filter.size > 0 && !filter.has(n.community_id))
    || (!!industryFilter && n.industry !== industryFilter)
    || (minScore > 0 && (n.influence_score ?? 0) < minScore), [filter, industryFilter, minScore]);
  const visibleCount = useMemo(() => model.nodes.filter((n) => !isHidden(n)).length, [model, isHidden]);
  const isDimmed = useCallback(
    (n: GraphNode) => !!selectedId && n.id !== selectedId && !highlight.has(n.id),
    [selectedId, highlight],
  );

  const select = useCallback(async (id: string) => {
    setSelectedLink(null);
    setNotice(null);
    if (!ids.has(id)) {
      const ok = await data.include(id);
      if (!ok) {
        setNotice(`No creator with ID “${id}” exists in the network.`);
        return;
      }
    }
    setSelectedId(id);
    setTimeout(() => canvas.current?.focus(id), 300);
  }, [ids, data]);

  // Header search from the dashboard shell.
  const lastExternal = useRef<number | null>(null);
  useEffect(() => {
    if (!externalSearch || externalSearch.at === lastExternal.current || data.status === 'loading') return;
    lastExternal.current = externalSearch.at;
    const q = externalSearch.query;
    const t = setTimeout(() => {
      setSearch(q);
      const hit = searchNodes(model, q, 1)[0];
      if (hit) void select(hit.id);
      else if (/^[A-Za-z0-9_.-]+$/.test(q)) void select(q);
    }, 0);
    return () => clearTimeout(t);
  }, [externalSearch, data.status, model, select]);

  const loadSource = (src: Parameters<typeof data.load>[0]) => {
    setSelectedId(null);
    setSelectedLink(null);
    setFilter(new Set());
    setNotice(null);
    data.load(src);
  };

  const exportCsv = () => downloadCsv('graphiq_subgraph_edges.csv',
    ['source', 'target', 'activation_probability', 'influence_probability', 'relationship_type'],
    model.links.map((l) => [l.source, l.target, l.edge.activation_probability, l.edge.influence_probability, l.edge.relationship_type]));

  const meta = data.meta;
  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Network Topology"
        description="Creators and their directed relationships from the backend graph. Select a creator to see who influences it and whom it influences; expand a neighbourhood to grow the view."
        actions={<Button icon={Download} onClick={exportCsv} disabled={model.links.length === 0}>Export edges (CSV)</Button>} />

      <NetworkControls
        taxonomy={taxonomy}
        communities={communities.data?.items ?? []}
        onLoad={loadSource}
        loading={data.status === 'loading' || data.status === 'refreshing'}
        sizeMetric={sizeMetric}
        onSizeMetric={setSizeMetric}
        colorMode={colorMode}
        onColorMode={setColorMode}
        search={search}
        onSearch={setSearch}
        results={results}
        onPickResult={(id) => { setSearch(''); void select(id); }}
        onLoadEgoForQuery={(q) => { setSearch(''); void select(q); }}
        showLabels={showLabels} onShowLabels={setShowLabels}
        highlightMode={highlightMode} onHighlightMode={setHighlightMode}
        industryFilter={industryFilter} onIndustryFilter={setIndustryFilter}
        minScore={minScore} onMinScore={setMinScore}
      />

      {meta && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted" data-testid="graph-meta">
          <span className="font-medium text-fg">{meta.description}</span>
          <span>{formatNumber(model.nodes.length)} nodes · {formatNumber(model.links.length)} directed edges</span>
          {visibleCount !== model.nodes.length && <span className="text-accent">{formatNumber(visibleCount)} shown after display filters</span>}
          <span>Layout: force-directed (the only layout implemented)</span>
          <span>{meta.components} weakly connected component{meta.components === 1 ? '' : 's'} (as loaded)</span>
          {meta.totalGraphNodes && <span>of {formatNumber(meta.totalGraphNodes)} creators / {formatNumber(meta.totalGraphEdges)} edges</span>}
          {meta.truncated && <span className="text-primary">truncated to the node limit</span>}
          {meta.expandedFrom.length > 0 && <span>expanded from {meta.expandedFrom.join(', ')}</span>}
          <RefreshingBadge show={data.status === 'refreshing'} />
        </div>
      )}
      {notice && <div role="status" className="text-xs text-accent">{notice}</div>}
      {data.expandError && data.expandError.kind !== 'not_found' && <ErrorState error={data.expandError} compact />}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-space-md">
        <div className="xl:col-span-8">
          {data.status === 'loading' && <LoadingState label="Loading graph from the backend…" />}
          {data.status === 'error' && data.error && <ErrorState error={data.error} onRetry={data.reload} />}
          {data.status === 'empty' && <EmptyState title="No creators match" icon="hub">Change the filters and load the graph again.</EmptyState>}
          {(data.status === 'success' || data.status === 'refreshing') && model.nodes.length > 0 && (
            <NetworkCanvas
              model={model}
              radius={radius}
              color={color}
              isDimmed={isDimmed}
              isHidden={isHidden}
              selectedId={selectedId}
              selectedLinkId={selectedLink?.id ?? null}
              highlight={highlight}
              onNodeClick={(n) => { setSelectedLink(null); setSelectedId(n.id === selectedId ? null : n.id); }}
              onLinkClick={(l) => { setSelectedId(null); setSelectedLink(l); }}
              onBackgroundClick={() => { setSelectedId(null); setSelectedLink(null); }}
              onNodeHover={setHovered}
              showLabels={showLabels}
              handleRef={canvas}
              overlay={hovered && (
                <div className="pointer-events-none absolute left-3 top-3 w-60 rounded-lg border border-line bg-elevated/95 p-3 text-xs shadow-xl" data-testid="hover-card">
                  <div className="font-semibold text-fg">{hovered.id}</div>
                  <div className="truncate text-muted">{hovered.name ?? ''}{hovered.niche ? ` · ${hovered.niche}` : ''}</div>
                  <div className="mt-2 grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-fg-2">
                    <span className="text-muted">Influence</span><span className="text-right">{formatScore(hovered.influence_score, 3)}</span>
                    <span className="text-muted">PageRank</span><span className="text-right">{formatScore(hovered.pagerank, 5)}</span>
                    <span className="text-muted">Community</span><span className="text-right">#{hovered.community_id}</span>
                    <span className="text-muted">In / out</span><span className="text-right">{hovered.in_degree} / {hovered.out_degree}</span>
                  </div>
                </div>
              )}
            />
          )}
        </div>

        <div className="xl:col-span-4 flex flex-col gap-space-md">
          <div className="min-h-[160px] rounded-xl border border-line bg-card p-4">
            {selectedId ? (
              <NodeDetailsPanel
                key={selectedId}
                nodeId={selectedId}
                inGraph={(id) => ids.has(id)}
                onSelect={(id) => void select(id)}
                onExpand={(id) => void data.expand(id)}
                expanding={data.expanding === selectedId}
                onClose={() => setSelectedId(null)}
                currency={currency}
              />
            ) : selectedLink ? (
              <EdgeDetailsPanel
                key={selectedLink.id}
                source={selectedLink.source}
                target={selectedLink.target}
                onClose={() => setSelectedLink(null)}
                onSelectNode={(id) => void select(id)}
              />
            ) : (
              <div className="flex flex-col gap-3">
                <p className="text-sm text-muted">Select a creator or an edge in the graph to see its details. Hover a creator for a quick summary.</p>
                <MetricList rows={[
                  { label: 'Node size', value: sizeMetric.replace(/_/g, ' ') },
                  { label: 'Edge width', value: 'influence probability', tip: TIPS.edgeProb },
                  { label: 'Colour', value: colorMode === 'metric' ? 'size metric' : colorMode },
                ]} />
              </div>
            )}
          </div>
          <div className="rounded-xl border border-line bg-card p-4">
            {communities.error && <ErrorState error={communities.error} compact onRetry={communities.reload} />}
            <CommunityLegend
              counts={counts}
              summaries={summaries}
              filter={filter}
              colorByCommunity={colorMode === 'community'}
              onToggle={(id) => setFilter((f) => { const n = new Set(f); if (n.has(id)) n.delete(id); else n.add(id); return n; })}
              onClear={() => setFilter(new Set())}
              onLoadCommunity={(id) => loadSource({ kind: 'community', communityId: id, maxNodes: 150 })}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

export default NetworkTopologyView;
