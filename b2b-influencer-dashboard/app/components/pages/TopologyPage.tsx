'use client';

import React, { useMemo, useState } from 'react';
import { NetworkTopologyView } from '../NetworkTopology/NetworkTopologyView';
import type { Navigate } from '../../lib/router';

/** #/topology?community=3 opens a community subgraph; #/topology?node=user_42 selects (and if needed adds) a creator. */
export function TopologyPage({ params }: { params: URLSearchParams; navigate: Navigate }) {
  const community = params.get('community');
  const node = params.get('node');
  const communityId = community !== null && /^\d+$/.test(community) ? Number(community) : null;
  // a new ?node= value is a new request to select that creator
  const [stamp, setStamp] = useState({ node, n: 1 });
  if (stamp.node !== node) setStamp({ node, n: stamp.n + 1 });
  const externalSearch = useMemo(() => (node ? { query: node, at: stamp.n } : null), [node, stamp.n]);
  return <NetworkTopologyView key={`c${communityId ?? 'none'}`} initialCommunity={communityId} externalSearch={externalSearch} />;
}
