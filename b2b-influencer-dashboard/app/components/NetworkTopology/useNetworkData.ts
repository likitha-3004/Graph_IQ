'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { getCommunitySubgraph, getEgoGraph, getGraphSample, type SampleQuery, type TopologyNode } from '../../lib/api';
import { ApiError, isAbort } from '../../lib/http';
import { EMPTY_GRAPH, mergeModels, toModel, type GraphModel } from './graphModel';

export type GraphSource =
  | { kind: 'sample'; query: SampleQuery }
  | { kind: 'community'; communityId: number; maxNodes: number }
  | { kind: 'ego'; nodeId: string; radius: number; maxNodes: number };

export interface GraphMeta {
  description: string;
  method: string;
  nodeCount: number;
  edgeCount: number;
  components: number;
  edgeSemantics: string;
  truncated: boolean;
  totalGraphNodes?: number;
  totalGraphEdges?: number;
  expandedFrom: string[];
}

export interface NetworkData {
  model: GraphModel;
  meta: GraphMeta | null;
  status: 'idle' | 'loading' | 'refreshing' | 'success' | 'empty' | 'error';
  error: ApiError | null;
  expanding: string | null;
  expandError: ApiError | null;
  load: (src: GraphSource) => void;
  reload: () => void;
  expand: (nodeId: string) => Promise<void>;
  /** Fetches one node's ego graph and merges it in; resolves false if the node does not exist. */
  include: (nodeId: string) => Promise<boolean>;
}

function describe(src: GraphSource): string {
  if (src.kind === 'sample') return `Best-first sample from the top ${src.query.hubs ?? 5} hubs by ${src.query.rank_by ?? 'influence_score'}`;
  if (src.kind === 'community') return `Community ${src.communityId}`;
  return `Ego graph of ${src.nodeId} (radius ${src.radius})`;
}

/** All topology data comes from /api/v1/graph/*; failures are surfaced, never replaced by demo data. */
export function useNetworkData(initial: GraphSource): NetworkData {
  const [source, setSource] = useState<GraphSource>(initial);
  const [nonce, setNonce] = useState(0);
  const [model, setModel] = useState<GraphModel>(EMPTY_GRAPH);
  const [meta, setMeta] = useState<GraphMeta | null>(null);
  const [status, setStatus] = useState<NetworkData['status']>('idle');
  const [error, setError] = useState<ApiError | null>(null);
  const [expanding, setExpanding] = useState<string | null>(null);
  const [expandError, setExpandError] = useState<ApiError | null>(null);
  const hasData = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const run = async () => {
      setStatus(hasData.current ? 'refreshing' : 'loading');
      setError(null);
      setExpandError(null);
      try {
        let nodes: TopologyNode[];
        let edges;
        let m;
        let totals: { n?: number; e?: number } = {};
        if (source.kind === 'sample') {
          const r = await getGraphSample(source.query, { signal: controller.signal });
          ({ nodes, edges, meta: m } = r);
          totals = { n: r.total_graph_nodes ?? undefined, e: r.total_graph_edges ?? undefined };
        } else if (source.kind === 'community') {
          ({ nodes, edges, meta: m } = await getCommunitySubgraph(source.communityId, source.maxNodes, { signal: controller.signal }));
        } else {
          ({ nodes, edges, meta: m } = await getEgoGraph(source.nodeId, source.radius, source.maxNodes, { signal: controller.signal }));
        }
        if (!active) return;
        const next = toModel(nodes, edges);
        hasData.current = next.nodes.length > 0;
        setModel(next);
        setMeta({
          description: describe(source),
          method: m.method,
          nodeCount: m.node_count,
          edgeCount: m.edge_count,
          components: m.weakly_connected_components,
          edgeSemantics: m.edge_semantics,
          truncated: !!m.truncated,
          totalGraphNodes: totals.n,
          totalGraphEdges: totals.e,
          expandedFrom: [],
        });
        setStatus(next.nodes.length === 0 ? 'empty' : 'success');
      } catch (e) {
        if (!active || isAbort(e)) return;
        hasData.current = false;
        setModel(EMPTY_GRAPH);
        setMeta(null);
        setError(e instanceof ApiError ? e : new ApiError('server', String(e)));
        setStatus('error');
      }
    };
    void run();
    return () => {
      active = false;
      controller.abort();
    };
  }, [source, nonce]);

  const load = useCallback((src: GraphSource) => {
    setSource(src);
    setNonce((n) => n + 1);
  }, []);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const mergeEgo = useCallback(async (nodeId: string): Promise<boolean> => {
    setExpanding(nodeId);
    setExpandError(null);
    try {
      const r = await getEgoGraph(nodeId, 1, 40);
      const extra = toModel(r.nodes, r.edges);
      setModel((cur) => mergeModels(cur, extra));
      setMeta((cur) => (cur ? { ...cur, expandedFrom: [...cur.expandedFrom, nodeId] } : cur));
      setStatus('success');
      return true;
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError('server', String(e));
      setExpandError(err);
      return err.kind === 'not_found' ? false : Promise.reject(err);
    } finally {
      setExpanding(null);
    }
  }, []);

  const expand = useCallback(async (nodeId: string) => {
    await mergeEgo(nodeId).catch(() => undefined);
  }, [mergeEgo]);

  const include = useCallback((nodeId: string) => mergeEgo(nodeId).catch(() => false), [mergeEgo]);

  return { model, meta, status, error, expanding, expandError, load, reload, expand, include };
}
