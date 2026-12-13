/**
 * Phase 10 — Campaigns (graph analytics moved to tests/ui-audit.test.tsx with the page split).
 * Fixtures are real backend captures; these tests check how the UI uses them.
 */
import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ToastProvider } from '../app/components/ui/Toast';
import { CampaignsView } from '../app/components/CampaignsView';
import { WorkspaceProvider, useWorkspace } from '../app/lib/workspace';
import { fixture, mockApi } from './mockApi';
import { useEffect } from 'react';
import type { TaxonomyResponse } from '../app/lib/api';

function WithTaxonomy({ children }: { children: React.ReactNode }) {
  const { setTaxonomy } = useWorkspace();
  useEffect(() => { setTaxonomy(fixture<TaxonomyResponse>('niches')); }, [setTaxonomy]);
  return <>{children}</>;
}
const wrap = (ui: React.ReactNode) => render(<ToastProvider><WorkspaceProvider><WithTaxonomy>{ui}</WithTaxonomy></WorkspaceProvider></ToastProvider>);

describe('campaigns', () => {
  const detail = fixture<{ campaign_id: string; name: string; portfolio: { influencer_id: string }[]; portfolio_run_id: string; budget: number }>('campaign_detail');
  const runs = fixture<{ items: { run_id: string; kind: string; status: string }[] }>('campaign_runs');
  const list = fixture('campaign_list');
  const cid = detail.campaign_id;

  it('creates a campaign with the typed settings', async () => {
    const api = mockApi({
      'GET /api/v1/campaigns': ({ path }) => (path === '/api/v1/campaigns' ? { body: { count: 0, items: [] } } : { body: detail }),
      'POST /api/v1/campaigns': { status: 201, body: fixture('campaign_created') },
      [`GET /api/v1/campaigns/${cid}/runs`]: { body: { campaign_id: cid, count: 0, items: [] } },
    });
    wrap(<CampaignsView />);
    expect(await screen.findByText('No campaigns yet')).toBeTruthy();
    await userEvent.type(screen.getByPlaceholderText(/UPI checkout launch/), 'UPI checkout launch');
    await userEvent.clear(document.getElementById('camp-budget') as HTMLInputElement);
    await userEvent.type(document.getElementById('camp-budget') as HTMLInputElement, '30000');
    await userEvent.selectOptions(document.getElementById('camp-industry') as HTMLSelectElement, 'FinTech');
    await userEvent.type(screen.getByPlaceholderText(/payments, upi/), 'payments, upi');
    await userEvent.click(screen.getByRole('button', { name: /create campaign/i }));
    await waitFor(() => expect(api.callsTo('POST', '/api/v1/campaigns').length).toBe(1));
    expect(api.callsTo('POST', '/api/v1/campaigns')[0].body).toMatchObject({
      name: 'UPI checkout launch', budget: 30000, industry_filter: 'FinTech', keywords: ['payments', 'upi'], algorithm: 'celf',
    });
  });

  it('rejects an invalid budget before sending', async () => {
    const api = mockApi({ 'GET /api/v1/campaigns': { body: { count: 0, items: [] } } });
    wrap(<CampaignsView />);
    await screen.findByText('No campaigns yet');
    await userEvent.type(screen.getByPlaceholderText(/UPI checkout launch/), 'x');
    await userEvent.clear(document.getElementById('camp-budget') as HTMLInputElement);
    await userEvent.type(document.getElementById('camp-budget') as HTMLInputElement, '0');
    await userEvent.click(screen.getByRole('button', { name: /create campaign/i }));
    expect(await screen.findByText(/greater than zero/)).toBeTruthy();
    expect(api.callsTo('POST', '/api/v1/campaigns').length).toBe(0);
  });

  it('shows the saved portfolio and history, runs an optimisation and re-selects a portfolio', async () => {
    const api = mockApi({
      'GET /api/v1/campaigns': ({ path }) => (path === '/api/v1/campaigns' ? { body: list } : { body: detail }),
      [`GET /api/v1/campaigns/${cid}/runs`]: { body: runs },
      [`POST /api/v1/campaigns/${cid}/optimize`]: { body: fixture('campaign_optimize') },
      [`PUT /api/v1/campaigns/${cid}/portfolio`]: { body: detail },
    });
    wrap(<CampaignsView />);
    const panel = await screen.findByTestId('campaign-panel');
    expect(within(panel).getByText(detail.name)).toBeTruthy();
    const portfolio = screen.getByTestId('campaign-portfolio');
    expect(within(portfolio).getByText(detail.portfolio[0].influencer_id)).toBeTruthy();
    const table = await screen.findByTestId('campaign-runs');
    expect(within(table).getAllByRole('row').length - 1).toBe(runs.items.length);
    expect(within(table).getByText('selected')).toBeTruthy();
    await userEvent.selectOptions(screen.getByLabelText('Campaign algorithm'), 'celf_pp');
    await userEvent.click(screen.getByRole('button', { name: /Optimize \(CELF\+\+\)/ }));
    await waitFor(() => expect(api.callsTo('POST', `/api/v1/campaigns/${cid}/optimize`).length).toBe(1));
    expect(api.callsTo('POST', `/api/v1/campaigns/${cid}/optimize`)[0].body).toEqual({ algorithm: 'celf_pp' });
    const other = runs.items.find((r) => r.kind === 'optimization' && r.run_id !== detail.portfolio_run_id)!;
    await userEvent.click(await screen.findByRole('button', { name: `Use run ${other.run_id} as portfolio` }));
    await waitFor(() => expect(api.callsTo('PUT', `/api/v1/campaigns/${cid}/portfolio`)[0]?.body).toEqual({ run_id: other.run_id }));
  });

  it("shows a missing (or another user's) campaign as an error, never someone else's data", async () => {
    mockApi({
      'GET /api/v1/campaigns': ({ path }) => (path === '/api/v1/campaigns' ? { body: list } : { status: 404, body: { detail: `Campaign ${cid} not found.` } }),
      [`GET /api/v1/campaigns/${cid}/runs`]: { status: 404, body: { detail: 'not found' } },
    });
    wrap(<CampaignsView />);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toMatch(/not found/);
    expect(screen.queryByTestId('campaign-panel')).toBeNull();
  });
});
