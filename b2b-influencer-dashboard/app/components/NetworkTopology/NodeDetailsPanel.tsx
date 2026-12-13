'use client';

import React, { useState } from 'react';
import { X } from 'lucide-react';
import { getNeighbors, getNodeDetails, type NeighborItem } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { formatMoney, formatNumber, formatScore, type Currency } from '../../lib/format';
import { ErrorState, LoadingState } from '../ui/StatePanel';

/**
 * Details for one creator from /analytics/nodes/{id} and its real incoming and
 * outgoing relationships from /graph/neighbors/{id}.
 * Edge u → v means v follows u, so u can influence v.
 */
export function NodeDetailsPanel({
  nodeId, inGraph, onSelect, onExpand, expanding, onClose, currency,
}: {
  nodeId: string;
  inGraph: (id: string) => boolean;
  onSelect: (id: string) => void;
  onExpand: (id: string) => void;
  expanding: boolean;
  onClose: () => void;
  currency: Currency;
}) {
  const details = useApi((signal) => getNodeDetails(nodeId, { signal }), `node-${nodeId}`);
  const [dir, setDir] = useState<'in' | 'out'>('out');
  const [page, setPage] = useState(1);
  const neighbors = useApi((signal) => getNeighbors(nodeId, dir, page, 10, { signal }), `nb-${nodeId}-${dir}-${page}`);
  const d = details.data;
  const pageData = dir === 'in' ? neighbors.data?.incoming : neighbors.data?.outgoing;
  const pages = pageData ? Math.max(1, Math.ceil(pageData.total / 10)) : 1;

  return (
    <div className="flex flex-col gap-3 text-xs" data-testid="node-details">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-col">
          <span className="font-mono text-sm font-bold text-primary">{nodeId}</span>
          {d && <span className="text-[#F1F5F9]">{d.name ?? '—'}</span>}
        </div>
        <button type="button" onClick={onClose} aria-label="Close node details" className="text-outline hover:text-[#F1F5F9] cursor-pointer">
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {details.status === 'loading' && <LoadingState compact label="Loading creator…" />}
      {details.error && <ErrorState error={details.error} compact onRetry={details.reload} />}
      {d && (
        <>
          <div className="flex flex-wrap gap-1.5">
            <Tag>{d.niche ?? '—'}</Tag>
            <Tag>{d.industry ?? '—'}</Tag>
            <Tag>{d.platform ?? '—'}</Tag>
            <Tag>community {d.community_id}</Tag>
            {d.account_active === false && <Tag warn>inactive</Tag>}
          </div>
          <dl className="grid grid-cols-2 gap-x-3 gap-y-1 font-mono">
            <KV k="Followers" v={formatNumber(d.followers)} />
            <KV k="Cost quote" v={formatMoney(d.cost_quote, currency)} />
            <KV k="Engagement" v={d.engagement_rate === null || d.engagement_rate === undefined ? '—' : `${(d.engagement_rate * 100).toFixed(2)}%`} />
            <KV k="Influence score" v={formatScore(d.influence_score.score, 4)} />
            <KV k="PageRank" v={formatScore(d.pagerank, 6)} />
            <KV k="Betweenness" v={formatScore(d.betweenness, 6)} />
            <KV k="Closeness" v={formatScore(d.closeness, 4)} />
            <KV k="Single-seed spread" v={d.expected_spread_singleton ? formatNumber(d.expected_spread_singleton.value, 2) : '—'} />
            {Object.entries(d.degree_metrics).map(([k, v]) => <KV key={k} k={k.replace(/_/g, ' ')} v={formatNumber(v, Number.isInteger(v) ? 0 : 3)} />)}
            {d.rank.influence_score !== undefined && <KV k="Rank (influence)" v={`#${d.rank.influence_score}`} />}
          </dl>
        </>
      )}

      <button type="button" onClick={() => onExpand(nodeId)} disabled={expanding}
        className="self-start px-3 py-1.5 rounded bg-surface-container-high border border-[#334155] text-primary font-mono text-xs disabled:opacity-50 cursor-pointer">
        {expanding ? 'Expanding…' : 'Expand ego network (add 1-hop neighbours)'}
      </button>

      <div className="flex flex-col gap-2 pt-2 border-t border-[#263449]">
        <div className="flex items-center bg-surface-container-low border border-[#263449] rounded p-0.5 self-start" role="tablist" aria-label="Relationship direction">
          {(['out', 'in'] as const).map((k) => (
            <button key={k} type="button" role="tab" aria-selected={dir === k} onClick={() => { setDir(k); setPage(1); }}
              className={`px-2 py-1 rounded font-mono text-[11px] cursor-pointer ${dir === k ? 'bg-surface-container-high text-primary font-bold' : 'text-outline'}`}>
              {k === 'out' ? `Influences (outgoing${neighbors.data?.outgoing ? ` ${neighbors.data.outgoing.total}` : ''})` : `Influenced by (incoming${neighbors.data?.incoming ? ` ${neighbors.data.incoming.total}` : ''})`}
            </button>
          ))}
        </div>
        {neighbors.status === 'loading' && <LoadingState compact label="Loading relationships…" />}
        {neighbors.error && <ErrorState error={neighbors.error} compact onRetry={neighbors.reload} />}
        {pageData && pageData.items.length === 0 && <span className="text-outline">No {dir === 'out' ? 'outgoing' : 'incoming'} relationships.</span>}
        {pageData && pageData.items.length > 0 && (
          <ul className="flex flex-col gap-1">
            {pageData.items.map((it: NeighborItem) => {
              const other = it.neighbor.influencer_id;
              return (
                <li key={`${it.source}-${it.target}`} className="flex items-center justify-between gap-2 px-2 py-1 rounded bg-surface-container-low border border-[#263449]">
                  <button type="button" onClick={() => onSelect(other)} className="font-mono text-primary hover:underline cursor-pointer"
                    title={inGraph(other) ? 'Select in graph' : 'Add to graph and select'}>
                    {other}{inGraph(other) ? '' : ' +'}
                  </button>
                  <span className="text-outline truncate">{it.neighbor.niche}</span>
                  <span className="font-mono text-[#F1F5F9]" title="Activation probability (Independent Cascade)">
                    p={it.activation_probability.toFixed(3)}{it.reciprocal ? ' ⇄' : ''}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
        {pageData && pages > 1 && (
          <div className="flex items-center gap-2 font-mono text-[11px] text-outline">
            <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="disabled:opacity-40 cursor-pointer">‹ prev</button>
            <span>{page} / {pages}</span>
            <button type="button" disabled={page >= pages} onClick={() => setPage((p) => p + 1)} className="disabled:opacity-40 cursor-pointer">next ›</button>
          </div>
        )}
      </div>
    </div>
  );
}

function Tag({ children, warn }: { children: React.ReactNode; warn?: boolean }) {
  return (
    <span className={`px-2 py-0.5 rounded font-mono text-[10px] border ${warn ? 'bg-red-950/60 text-red-300 border-red-900/40' : 'bg-surface-container border-[#263449] text-on-surface-variant'}`}>
      {children}
    </span>
  );
}

export function KV({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between gap-2 border-b border-[#263449]/40 py-0.5">
      <dt className="text-outline capitalize">{k}</dt>
      <dd className="text-[#F1F5F9] text-right">{v}</dd>
    </div>
  );
}
