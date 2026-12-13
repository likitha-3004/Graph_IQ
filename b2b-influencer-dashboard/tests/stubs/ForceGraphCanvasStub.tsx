import React, { useImperativeHandle } from 'react';
import type { ForceGraphCanvasProps } from '../../app/components/NetworkTopology/ForceGraphCanvas';

/** DOM stand-in for the canvas: renders exactly the nodes and edges it is given. */
export default function ForceGraphCanvasStub(p: ForceGraphCanvasProps) {
  useImperativeHandle(p.handleRef, () => ({ zoomBy: () => {}, fit: () => {}, focus: () => {} }), []);
  return (
    <div data-testid="graph-canvas">
      <ul aria-label="graph nodes">
        {p.model.nodes.filter((n) => !p.isHidden(n)).map((n) => (
          <li key={n.id}>
            <button type="button" data-testid={`node-${n.id}`} data-dimmed={p.isDimmed(n) ? 'yes' : 'no'} onClick={() => p.onNodeClick(n)}>
              {n.id}
            </button>
          </li>
        ))}
      </ul>
      <ul aria-label="graph edges">
        {p.model.links.map((l) => (
          <li key={l.id}>
            <button type="button" data-testid={`edge-${l.id}`} onClick={() => p.onLinkClick(l)}>{l.id}</button>
          </li>
        ))}
      </ul>
    </div>
  );
}
