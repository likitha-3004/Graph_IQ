'use client';

import React from 'react';
import { X } from 'lucide-react';
import { getEdgeDetails, type EdgeRecord } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { formatNumber } from '../../lib/format';
import { ErrorState, LoadingState } from '../ui/StatePanel';
import { KV } from './NodeDetailsPanel';

function EdgeFields({ e }: { e: EdgeRecord }) {
  return (
    <dl className="grid grid-cols-1 gap-y-1 font-mono">
      <KV k="Activation probability" v={e.activation_probability.toFixed(4)} />
      <KV k="Influence probability" v={e.influence_probability === null || e.influence_probability === undefined ? '—' : e.influence_probability.toFixed(4)} />
      <KV k="Relationship" v={e.relationship_type ?? '—'} />
      <KV k="Interaction frequency" v={formatNumber(e.interaction_frequency, 3)} />
      <KV k="Interactions" v={formatNumber(e.interaction_count)} />
      <KV k="Collaborations" v={formatNumber(e.collaboration_count)} />
      <KV k="Response rate" v={e.response_rate === null || e.response_rate === undefined ? '—' : `${(e.response_rate * 100).toFixed(1)}%`} />
      <KV k="Audience overlap" v={e.audience_overlap === null || e.audience_overlap === undefined ? '—' : `${(e.audience_overlap * 100).toFixed(1)}%`} />
      <KV k="Relationship age (days)" v={formatNumber(e.relationship_duration)} />
      <KV k="Days since last interaction" v={formatNumber(e.last_interaction)} />
    </dl>
  );
}

/** One directed relationship from /graph/edges/{source}/{target} and its reverse, if it exists. */
export function EdgeDetailsPanel({ source, target, onClose, onSelectNode }: {
  source: string; target: string; onClose: () => void; onSelectNode: (id: string) => void;
}) {
  const edge = useApi((signal) => getEdgeDetails(source, target, { signal }), `edge-${source}-${target}`);
  return (
    <div className="flex flex-col gap-3 text-xs" data-testid="edge-details">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-col">
          <span className="font-mono text-sm font-bold text-[#F1F5F9]">
            <button type="button" className="text-primary hover:underline cursor-pointer" onClick={() => onSelectNode(source)}>{source}</button>
            {' → '}
            <button type="button" className="text-primary hover:underline cursor-pointer" onClick={() => onSelectNode(target)}>{target}</button>
          </span>
          <span className="text-outline">{target} follows {source}; {source} can influence {target}.</span>
        </div>
        <button type="button" onClick={onClose} aria-label="Close edge details" className="text-outline hover:text-[#F1F5F9] cursor-pointer">
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      {edge.status === 'loading' && <LoadingState compact label="Loading relationship…" />}
      {edge.error && <ErrorState error={edge.error} compact onRetry={edge.reload} />}
      {edge.data && (
        <>
          <EdgeFields e={edge.data.edge} />
          <div className="pt-2 border-t border-[#263449]">
            <span className="font-label-sm text-label-sm text-outline uppercase tracking-wider">Reverse ({target} → {source})</span>
            {edge.data.reverse_edge ? <EdgeFields e={edge.data.reverse_edge} /> : <p className="text-outline mt-1">No reverse relationship.</p>}
          </div>
        </>
      )}
    </div>
  );
}
