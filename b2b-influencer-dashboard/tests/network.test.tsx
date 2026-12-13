import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { NetworkTopologyView } from '../app/components/NetworkTopology/NetworkTopologyView';
import { NLPScorerView } from '../app/components/NLPScorerView';
import { WorkspaceProvider } from '../app/lib/workspace';
import { fixture, mockApi } from './mockApi';
import type { EgoResponse, SampleResponse } from '../app/lib/api';

const sample = fixture<SampleResponse>('graph_sample');
const ego = fixture<EgoResponse>('ego');

function routes(extra = {}) {
  return {
    'GET /api/v1/graph/sample': { body: sample },
    'GET /api/v1/analytics/communities': { body: fixture('communities') },
    'GET /api/v1/analytics/nodes/': { body: fixture('node_details') },
    'GET /api/v1/graph/neighbors/': { body: fixture('neighbors_out') },
    'GET /api/v1/graph/edges/': { body: fixture('edge_details') },
    ...extra,
  };
}
const renderNet = (props = {}) => render(<WorkspaceProvider><NetworkTopologyView {...props} /></WorkspaceProvider>);

describe('network topology', () => {
  it('draws exactly the nodes and directed edges returned by the sample API', async () => {
    const api = mockApi(routes());
    renderNet();
    await screen.findByTestId('graph-canvas');
    const nodes = within(screen.getByRole('list', { name: 'graph nodes' })).getAllByRole('button');
    const edges = within(screen.getByRole('list', { name: 'graph edges' })).getAllByRole('button');
    expect(nodes.map((b) => b.textContent).sort()).toEqual(sample.nodes.map((n) => n.influencer_id).sort());
    expect(edges.length).toBe(sample.edges.length);
    expect(screen.getByTestId('graph-meta').textContent).toMatch(`${sample.nodes.length} nodes · ${sample.edges.length} directed edges`);
    expect(api.callsTo('GET', '/api/v1/graph/sample')[0].query.get('max_nodes')).toBe('120');
  });

  it('selects a node, loads its real details and incoming/outgoing relationships', async () => {
    const api = mockApi(routes());
    renderNet();
    const hub = sample.meta.hubs![0];
    await userEvent.click(await screen.findByTestId(`node-${hub}`));
    const panel = await screen.findByTestId('node-details');
    await waitFor(() => expect(api.callsTo('GET', `/api/v1/analytics/nodes/${hub}`).length).toBe(1));
    expect(api.callsTo('GET', `/api/v1/graph/neighbors/${hub}`)[0].query.get('direction')).toBe('out');
    const nb = fixture<{ outgoing: { items: { neighbor: { influencer_id: string } }[] } }>('neighbors_out');
    expect(await within(panel).findByText(new RegExp(nb.outgoing.items[0].neighbor.influencer_id))).toBeTruthy();
    // non-neighbours are dimmed, neighbours are not
    const { incoming, outgoing } = { incoming: sample.edges.filter((e) => e.target === hub).map((e) => e.source), outgoing: sample.edges.filter((e) => e.source === hub).map((e) => e.target) };
    const neighbour = [...incoming, ...outgoing][0];
    if (neighbour) expect(screen.getByTestId(`node-${neighbour}`).dataset.dimmed).toBe('no');
  });

  it('opens edge details for a clicked relationship', async () => {
    const api = mockApi(routes());
    renderNet();
    const e = sample.edges[0];
    await userEvent.click(await screen.findByTestId(`edge-${e.source}->${e.target}`));
    expect(await screen.findByTestId('edge-details')).toBeTruthy();
    await waitFor(() => expect(api.callsTo('GET', `/api/v1/graph/edges/${e.source}/${e.target}`).length).toBe(1));
  });

  it('expands an ego network into the current graph without duplicating edges', async () => {
    mockApi(routes({ 'GET /api/v1/graph/ego/': { body: ego } }));
    renderNet();
    const hub = sample.meta.hubs![0];
    await userEvent.click(await screen.findByTestId(`node-${hub}`));
    await userEvent.click(await screen.findByRole('button', { name: /expand ego network/i }));
    await waitFor(() => expect(screen.getByTestId('graph-meta').textContent).toMatch(/expanded from/));
    const ids = new Set([...sample.nodes, ...ego.nodes].map((n) => n.influencer_id));
    const edgeIds = new Set([...sample.edges, ...ego.edges].map((x) => `${x.source}->${x.target}`));
    expect(within(screen.getByRole('list', { name: 'graph nodes' })).getAllByRole('button').length).toBe(ids.size);
    expect(within(screen.getByRole('list', { name: 'graph edges' })).getAllByRole('button').length).toBe(edgeIds.size);
  });

  it('searches loaded nodes and reports unknown IDs instead of inventing them', async () => {
    mockApi(routes({ 'GET /api/v1/graph/ego/': { status: 404, body: fixture('err_404_node') } }));
    renderNet();
    await screen.findByTestId('graph-canvas');
    const target = sample.nodes[3].influencer_id;
    await userEvent.type(screen.getByLabelText(/search loaded graph/i), target);
    await userEvent.click(await screen.findByRole('option', { name: new RegExp(target) }));
    expect(await screen.findByTestId('node-details')).toBeTruthy();

    await userEvent.type(screen.getByLabelText(/search loaded graph/i), 'user_does_not_exist');
    await userEvent.click(await screen.findByRole('button', { name: /add “user_does_not_exist”/i }));
    expect(await screen.findByText(/No creator with ID “user_does_not_exist” exists/)).toBeTruthy();
  });

  it('filters by community from the legend', async () => {
    mockApi(routes());
    renderNet();
    const legend = await screen.findByTestId('community-legend');
    const counts = new Map<number, number>();
    for (const n of sample.nodes) counts.set(n.community_id, (counts.get(n.community_id) ?? 0) + 1);
    const [cid, count] = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    await userEvent.click(within(legend).getAllByRole('button', { name: new RegExp(`^${cid}`) })[0]);
    expect(within(screen.getByRole('list', { name: 'graph nodes' })).getAllByRole('button').length).toBe(count);
    await userEvent.click(within(legend).getByRole('button', { name: /show all/i }));
    expect(within(screen.getByRole('list', { name: 'graph nodes' })).getAllByRole('button').length).toBe(sample.nodes.length);
  });

  it('shows the API error instead of demo data when the graph is unavailable', async () => {
    mockApi(routes({ 'GET /api/v1/graph/sample': { status: 503, body: { detail: 'Graph not loaded: FileNotFoundError' } } }));
    renderNet();
    expect(await screen.findByText(/Service not ready/)).toBeTruthy();
    expect(screen.getByText(/Graph not loaded/)).toBeTruthy();
    expect(screen.queryByTestId('graph-canvas')).toBeNull();
  });
});

describe('campaign relevance threshold', () => {
  it('sends the threshold to the API and shows the filtered result set', async () => {
    const api = mockApi({
      'GET /api/v1/nlp/capabilities': { body: fixture('nlp_capabilities') },
      'POST /api/v1/nlp/score-relevance': (call) => ({
        body: (call.body as { min_score: number }).min_score >= 0.7 ? fixture('relevance_upi_07') : fixture('relevance_upi'),
      }),
    });
    render(<WorkspaceProvider><NLPScorerView /></WorkspaceProvider>);
    expect(await screen.findByText(/Sentiment: unavailable/)).toBeTruthy();
    const kw = screen.getByPlaceholderText(/kubernetes/i);
    await userEvent.type(kw, 'UPI{enter}');
    await userEvent.type(kw, 'quantum computing{enter}');
    await userEvent.click(screen.getByRole('button', { name: /score creators/i }));
    const first = fixture<{ items: { influencer_id: string }[] }>('relevance_upi').items[0].influencer_id;
    expect(await screen.findByText(first)).toBeTruthy();

    const slider = screen.getByRole('slider');
    await userEvent.click(slider);
    // set to 0.70 the way a user drag would
    const { fireEvent } = await import('@testing-library/react');
    fireEvent.change(slider, { target: { value: '0.7' } });
    await waitFor(() => expect(api.callsTo('POST', '/api/v1/nlp/score-relevance').some((c) => (c.body as { min_score: number }).min_score === 0.7)).toBe(true), { timeout: 3000 });
    expect(await screen.findByText(/none passed the filters/)).toBeTruthy();
    expect(screen.queryByText(first)).toBeNull();
  });
});
