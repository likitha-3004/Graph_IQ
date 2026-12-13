'use client';

/**
 * Canvas renderer (react-force-graph-2d). Loaded with next/dynamic (ssr: false)
 * from NetworkCanvas because the library needs `window`. Positions come from the
 * force layout; the nodes and the directed edges drawn are exactly those in `model`.
 */
import React, { useImperativeHandle, useMemo, useRef } from 'react';
import ForceGraph2D, { type ForceGraphMethods, type LinkObject, type NodeObject } from 'react-force-graph-2d';
import type { GraphLink, GraphModel, GraphNode } from './graphModel';

export interface CanvasHandle {
  zoomBy: (factor: number) => void;
  fit: () => void;
  focus: (id: string) => void;
}

export interface ForceGraphCanvasProps {
  model: GraphModel;
  width: number;
  height: number;
  radius: (n: GraphNode) => number;
  color: (n: GraphNode) => string;
  isDimmed: (n: GraphNode) => boolean;
  isHidden: (n: GraphNode) => boolean;
  selectedId: string | null;
  selectedLinkId: string | null;
  highlight: Set<string>;
  onNodeClick: (n: GraphNode) => void;
  onLinkClick: (l: GraphLink) => void;
  onBackgroundClick: () => void;
  onNodeHover?: (n: GraphNode | null) => void;
  showLabels?: boolean;
  handleRef: React.Ref<CanvasHandle>;
}

type N = NodeObject<GraphNode>;
type L = LinkObject<GraphNode, GraphLink>;

const endId = (end: unknown): string => (typeof end === 'object' && end !== null ? String((end as { id?: unknown }).id) : String(end));

export default function ForceGraphCanvas(p: ForceGraphCanvasProps) {
  const fg = useRef<ForceGraphMethods<N, L> | undefined>(undefined);
  // Fresh copies per model: the layout engine mutates node/link objects.
  const data = useMemo(() => ({
    nodes: p.model.nodes.map((n) => ({ ...n })),
    links: p.model.links.map((l) => ({ ...l })),
  }), [p.model]);

  const visible = useMemo(() => {
    const hidden = new Set(p.model.nodes.filter(p.isHidden).map((n) => n.id));
    return hidden;
  }, [p.model, p.isHidden]);

  useImperativeHandle(p.handleRef, () => ({
    zoomBy: (f: number) => {
      const z = fg.current?.zoom();
      if (typeof z === 'number') fg.current?.zoom(z * f, 300);
    },
    fit: () => {
      fg.current?.zoomToFit(400, 40);
    },
    focus: (id: string) => {
      const n = data.nodes.find((x) => x.id === id) as N | undefined;
      if (n && typeof n.x === 'number' && typeof n.y === 'number') {
        fg.current?.centerAt(n.x, n.y, 500);
        fg.current?.zoom(3, 500);
      }
    },
  }), [data]);

  return (
    <ForceGraph2D<GraphNode, GraphLink>
      ref={fg}
      graphData={data}
      width={p.width}
      height={p.height}
      backgroundColor="#0B1220"
      onNodeHover={(n: N | null) => p.onNodeHover?.(n ? (n as GraphNode) : null)}
      enableNodeDrag
      cooldownTicks={120}
      onEngineStop={() => fg.current?.zoomToFit(400, 40)}
      nodeId="id"
      nodeVisibility={(n: N) => !visible.has(String(n.id))}
      linkVisibility={(l: L) => !visible.has(endId(l.source)) && !visible.has(endId(l.target))}
      nodeCanvasObject={(n: N, ctx, scale) => {
        const r = p.radius(n as GraphNode);
        const dim = p.isDimmed(n as GraphNode);
        ctx.globalAlpha = dim ? 0.18 : 1;
        ctx.beginPath();
        ctx.arc(n.x ?? 0, n.y ?? 0, r, 0, 2 * Math.PI);
        ctx.fillStyle = p.color(n as GraphNode);
        ctx.fill();
        if (n.id === p.selectedId || n.is_center) {
          ctx.lineWidth = 2 / scale;
          ctx.strokeStyle = '#F1F5F9';
          ctx.stroke();
        } else if (p.highlight.has(String(n.id))) {
          ctx.lineWidth = 1.5 / scale;
          ctx.strokeStyle = '#14B8A6';
          ctx.stroke();
        }
        if (!dim && (p.showLabels || scale > 2.2 || n.id === p.selectedId)) {
          ctx.font = `${10 / scale}px JetBrains Mono, monospace`;
          ctx.fillStyle = '#F1F5F9';
          ctx.textAlign = 'center';
          ctx.fillText(String(n.id), n.x ?? 0, (n.y ?? 0) + r + 9 / scale);
        }
        ctx.globalAlpha = 1;
      }}
      nodePointerAreaPaint={(n: N, color, ctx) => {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(n.x ?? 0, n.y ?? 0, p.radius(n as GraphNode) + 2, 0, 2 * Math.PI);
        ctx.fill();
      }}
      linkColor={(l: L) => {
        const id = (l as unknown as GraphLink).id;
        if (id === p.selectedLinkId) return '#F1F5F9';
        if (p.selectedId && (endId(l.source) === p.selectedId || endId(l.target) === p.selectedId)) return 'rgba(45, 212, 191,0.9)';
        return p.selectedId ? 'rgba(148, 163, 184,0.12)' : 'rgba(148, 163, 184,0.35)';
      }}
      linkWidth={(l: L) => 0.4 + 4 * ((l as unknown as GraphLink).edge.influence_probability ?? (l as unknown as GraphLink).edge.activation_probability)}
      linkDirectionalArrowLength={3.5}
      linkDirectionalArrowRelPos={1}
      onNodeClick={(n: N) => p.onNodeClick(n as GraphNode)}
      onLinkClick={(l: L) => {
        const link = l as unknown as GraphLink;
        p.onLinkClick({ ...link, source: endId(l.source), target: endId(l.target) });
      }}
      onBackgroundClick={() => p.onBackgroundClick()}
    />
  );
}
