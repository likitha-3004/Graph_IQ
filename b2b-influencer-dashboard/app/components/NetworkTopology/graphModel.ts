/**
 * Pure graph helpers for the topology view. Every node and edge comes from an API
 * response (TopologyNode / EdgeRecord); nothing here invents nodes, edges or values.
 */
import type { EdgeRecord, TopologyNode } from '../../lib/api';

export type GraphNode = TopologyNode & { id: string };
export interface GraphLink {
  id: string; // "source->target"
  source: string;
  target: string;
  edge: EdgeRecord;
}
export interface GraphModel {
  nodes: GraphNode[];
  links: GraphLink[];
}

export const EMPTY_GRAPH: GraphModel = { nodes: [], links: [] };

export function toModel(nodes: TopologyNode[], edges: EdgeRecord[]): GraphModel {
  const ns = nodes.map((n) => ({ ...n, id: n.influencer_id }));
  const ids = new Set(ns.map((n) => n.id));
  const links = edges
    .filter((e) => ids.has(e.source) && ids.has(e.target))
    .map((e) => ({ id: `${e.source}->${e.target}`, source: e.source, target: e.target, edge: e }));
  return { nodes: ns, links };
}

/** Union of two graphs (ego expansion). Node attributes from `extra` win; no edge is duplicated. */
export function mergeModels(base: GraphModel, extra: GraphModel): GraphModel {
  const nodes = new Map<string, GraphNode>();
  for (const n of base.nodes) nodes.set(n.id, n);
  for (const n of extra.nodes) nodes.set(n.id, { ...nodes.get(n.id), ...n, is_center: n.is_center || nodes.get(n.id)?.is_center });
  const links = new Map<string, GraphLink>();
  for (const l of [...base.links, ...extra.links]) links.set(l.id, l);
  return { nodes: [...nodes.values()], links: [...links.values()] };
}

export function neighborsOf(model: GraphModel, id: string): { incoming: Set<string>; outgoing: Set<string> } {
  const incoming = new Set<string>();
  const outgoing = new Set<string>();
  for (const l of model.links) {
    if (l.target === id) incoming.add(l.source);
    if (l.source === id) outgoing.add(l.target);
  }
  return { incoming, outgoing };
}

export type SizeMetric = 'pagerank' | 'influence_score' | 'betweenness' | 'out_strength' | 'in_degree' | 'followers' | 'expected_spread_singleton';
export const SIZE_METRICS: { key: SizeMetric; label: string }[] = [
  { key: 'influence_score', label: 'Influence score' },
  { key: 'pagerank', label: 'PageRank' },
  { key: 'betweenness', label: 'Betweenness' },
  { key: 'out_strength', label: 'Outgoing strength' },
  { key: 'in_degree', label: 'In-degree' },
  { key: 'followers', label: 'Followers' },
  { key: 'expected_spread_singleton', label: 'Single-seed spread' },
];

export type ColorMode = 'community' | 'industry' | 'metric';
export type HighlightMode = 'both' | 'in' | 'out';

export function metricValue(n: GraphNode, m: SizeMetric): number | null {
  const v = n[m];
  return typeof v === 'number' && Number.isFinite(v) ? v : null;
}

/** Min–max over the displayed nodes, so sizes are relative to what is on screen. */
export function normalizer(nodes: GraphNode[], m: SizeMetric): (n: GraphNode) => number | null {
  const vals = nodes.map((n) => metricValue(n, m)).filter((v): v is number => v !== null);
  if (vals.length === 0) return () => null;
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  return (n) => {
    const v = metricValue(n, m);
    if (v === null) return null;
    return hi > lo ? (v - lo) / (hi - lo) : 0.5;
  };
}

/** Categorical palette for communities / industries, drawn from the design tokens (accent, sky, violet first). */
export const PALETTE = ['#14B8A6', '#38BDF8', '#A78BFA', '#F59E0B', '#F472B6', '#22C55E', '#60A5FA', '#FB923C',
  '#2DD4BF', '#818CF8', '#FACC15', '#4ADE80', '#E879F9', '#93C5FD', '#FDA4AF', '#A3E635'];

export function categoricalColor(key: string | number | null | undefined): string {
  if (key === null || key === undefined) return '#64748B';
  const s = String(key);
  let h = 0;
  for (let i = 0; i < s.length; i += 1) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

/** Sequential slate → teal ramp for t in [0, 1]. */
export function rampColor(t: number | null): string {
  if (t === null) return '#334155';
  const a = [51, 65, 85];
  const b = [45, 212, 191];
  const c = a.map((x, i) => Math.round(x + (b[i] - x) * Math.max(0, Math.min(1, t))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

export function searchNodes(model: GraphModel, query: string, limit = 8): GraphNode[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  const exact = model.nodes.filter((n) => n.id.toLowerCase() === q);
  const partial = model.nodes.filter(
    (n) => n.id.toLowerCase() !== q && (n.id.toLowerCase().includes(q) || (n.name ?? '').toLowerCase().includes(q)),
  );
  return [...exact, ...partial].slice(0, limit);
}

export function communityCounts(model: GraphModel): { id: number; count: number }[] {
  const m = new Map<number, number>();
  for (const n of model.nodes) m.set(n.community_id, (m.get(n.community_id) ?? 0) + 1);
  return [...m.entries()].map(([id, count]) => ({ id, count })).sort((a, b) => b.count - a.count || a.id - b.id);
}
