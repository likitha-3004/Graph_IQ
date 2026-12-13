'use client';

import React from 'react';
import { Expand } from 'lucide-react';
import type { CommunitySummary } from '../../lib/api';
import { categoricalColor } from './graphModel';

/**
 * Communities present in the loaded graph (Louvain partition from the backend).
 * Labels are the community ID plus its most common niche from the backend summary;
 * clicking toggles a filter that hides other communities.
 */
export function CommunityLegend({
  counts, summaries, filter, onToggle, onClear, onLoadCommunity, colorByCommunity,
}: {
  counts: { id: number; count: number }[];
  summaries: Map<number, CommunitySummary>;
  filter: Set<number>;
  onToggle: (id: number) => void;
  onClear: () => void;
  onLoadCommunity: (id: number) => void;
  colorByCommunity: boolean;
}) {
  if (counts.length === 0) return null;
  return (
    <div className="flex flex-col gap-2 text-xs" data-testid="community-legend">
      <div className="flex items-center justify-between">
        <span className="font-label-sm text-label-sm text-outline uppercase tracking-wider">Communities in view ({counts.length})</span>
        {filter.size > 0 && (
          <button type="button" onClick={onClear} className="text-primary font-mono text-[11px] underline cursor-pointer">Show all</button>
        )}
      </div>
      <ul className="flex flex-col gap-1 max-h-64 overflow-y-auto pr-1">
        {counts.map(({ id, count }) => {
          const s = summaries.get(id);
          const active = filter.size === 0 || filter.has(id);
          return (
            <li key={id} className={`flex items-center gap-2 px-2 py-1 rounded border ${filter.has(id) ? 'border-primary bg-primary/10' : 'border-[#263449] bg-surface-container-low'} ${active ? '' : 'opacity-50'}`}>
              <button type="button" onClick={() => onToggle(id)} aria-pressed={filter.has(id)}
                className="flex items-center gap-2 flex-1 text-left cursor-pointer" title="Show only selected communities">
                <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: colorByCommunity ? categoricalColor(id) : '#94A3B8' }} />
                <span className="font-mono text-[#F1F5F9]">{id}</span>
                <span className="text-outline truncate">{s?.top_niches[0]?.value ?? ''}</span>
              </button>
              <span className="font-mono text-outline" title={s ? `${s.size} members in the full network` : undefined}>
                {count}{s ? `/${s.size}` : ''}
              </span>
              <button type="button" onClick={() => onLoadCommunity(id)} aria-label={`Load all of community ${id}`} className="text-outline hover:text-primary cursor-pointer">
                <Expand className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
