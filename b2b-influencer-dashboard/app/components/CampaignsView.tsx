'use client';

import React, { useEffect, useState } from 'react';
import {
  ALGORITHMS, LIMITS, toAlgorithmKey, campaignCompareJob, campaignRelevance, createCampaign, deleteCampaign, getCampaign, getJob,
  listCampaignRuns, listCampaigns, optimizeCampaign, selectCampaignPortfolio, simulateCampaign, updateCampaign,
  type AlgorithmKey, type CampaignDetail, type CampaignListResponse, type CampaignRunListResponse, type TaxonomyResponse,
} from '../lib/api';
import { ApiError } from '../lib/http';
import { useAction, useApi } from '../lib/useApi';
import { useWorkspace } from '../lib/workspace';
import { formatMoney, formatNumber } from '../lib/format';
import { EmptyState, ErrorState, FieldError, LoadingState } from './ui/StatePanel';
import { Dialog } from './ui/Dialog';
import { PageHeader } from './ui/kit';
import { useToast } from './ui/Toast';

/**
 * Campaigns: the signed-in user's saved plans. Settings, the selected portfolio
 * and every optimisation, simulation, comparison and relevance run are stored
 * by the backend per user (/api/v1/campaigns); nothing is kept only in the
 * browser, and another user's campaigns are never listed or reachable.
 */
const card = 'min-w-0 rounded-xl border border-line bg-card p-4 sm:p-5 flex flex-col gap-4';
const input = 'w-full h-9 bg-bg border border-line rounded-lg px-3 text-sm text-fg placeholder:text-faint focus:outline-none focus:border-accent';
const label = 'text-xs font-medium text-muted';
const btn = 'h-9 px-3 rounded-lg border border-line bg-elevated text-sm text-fg hover:border-line-strong disabled:opacity-40 cursor-pointer';
const primaryBtn = 'h-9 px-3.5 rounded-lg bg-accent text-on-accent text-sm font-semibold hover:bg-accent-hover disabled:opacity-50 cursor-pointer';

interface NewForm { name: string; description: string; budget: string; industry: string; niche: string; keywords: string; algorithm: AlgorithmKey }
const EMPTY: NewForm = { name: '', description: '', budget: '50000', industry: '', niche: '', keywords: '', algorithm: 'celf' };

export function CampaignsView() {
  const { currency, inrPerUsd, taxonomy } = useWorkspace();
  const toast = useToast();
  const [listTick, setListTick] = useState(0);
  const list = useApi<CampaignListResponse>((signal) => listCampaigns({ signal }), `campaigns-${listTick}`, (d) => d.count === 0);
  const [selected, setSelected] = useState<string | null>(null);
  const [form, setForm] = useState<NewForm>(EMPTY);
  const [formError, setFormError] = useState<string | null>(null);
  const create = useAction((_s, body: Parameters<typeof createCampaign>[0]) => createCampaign(body));

  // default to the most recently updated campaign until the user picks one
  const active = selected ?? list.data?.items[0]?.campaign_id ?? null;

  const niches = form.industry ? (taxonomy?.industry_niches?.[form.industry] ?? []) : (taxonomy?.niches ?? []);
  const submit = async () => {
    if (create.running) return;
    const budget = Number(form.budget);
    if (!form.name.trim()) return setFormError('Give the campaign a name.');
    if (form.name.trim().length > 120) return setFormError('Keep the name to 120 characters or fewer.');
    if (!Number.isFinite(budget) || budget <= 0 || budget > LIMITS.budgetMax) return setFormError('Budget must be greater than zero and at most ₹100,000,000.');
    const keywords = form.keywords.split(',').map((k) => k.trim()).filter(Boolean);
    setFormError(null);
    const out = await create.run({
      name: form.name.trim(), description: form.description.trim() || null, budget,
      industry_filter: form.industry || null, niche_filter: form.niche || null, keywords, algorithm: form.algorithm,
      active_only: true, locked_seed_ids: [],
    });
    if (out) {
      toast.success(`Campaign “${out.name}” created.`);
      setForm(EMPTY);
      setSelected(out.campaign_id);
      setListTick((t) => t + 1);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Campaigns" description="Each campaign keeps its budget, settings, selected portfolio and every run, saved to your account." />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-4 flex flex-col gap-4">
          <section className={card} aria-label="My campaigns">
            <h2 className="text-sm font-semibold text-fg">My campaigns</h2>
            {list.error && <ErrorState error={list.error} onRetry={list.reload} compact />}
            {list.status === 'loading' && <LoadingState compact />}
            {list.status === 'empty' && <EmptyState title="No campaigns yet">Create one below.</EmptyState>}
            {list.data && list.data.items.length > 0 && (
              <ul className="flex flex-col gap-2">
                {list.data.items.map((c) => (
                  <li key={c.campaign_id}>
                    <button type="button" onClick={() => setSelected(c.campaign_id)} aria-current={active === c.campaign_id}
                      className={`w-full text-left rounded-lg border px-3 py-2 cursor-pointer ${active === c.campaign_id ? 'border-accent bg-accent/10' : 'border-line hover:border-line-strong'}`}>
                      <div className="text-sm font-medium text-fg">{c.name}</div>
                      <div className="text-xs text-muted">
                        {formatMoney(c.budget, currency, { rate: inrPerUsd, digits: 0 })} · {c.portfolio_size} seeds · {c.run_count} runs
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <form className={card} aria-label="New campaign" noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
            <h2 className="text-sm font-semibold text-fg">New campaign</h2>
            <label className="flex flex-col gap-1"><span className={label}>Name</span>
              <input id="camp-name" className={input} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. UPI checkout launch" /></label>
            <label className="flex flex-col gap-1"><span className={label}>Description</span>
              <input id="camp-desc" className={input} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <label className="flex flex-col gap-1"><span className={label}>Budget (INR)</span>
              <input id="camp-budget" className={input} inputMode="decimal" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} /></label>
            <label className="flex flex-col gap-1"><span className={label}>Industry</span>
              <select id="camp-industry" className={input} value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value, niche: '' })}>
                <option value="">All industries</option>
                {(taxonomy?.industries ?? []).map((i) => <option key={i} value={i}>{i}</option>)}
              </select></label>
            <label className="flex flex-col gap-1"><span className={label}>Niche</span>
              <select id="camp-niche" className={input} value={form.niche} onChange={(e) => setForm({ ...form, niche: e.target.value })}>
                <option value="">All niches</option>
                {niches.map((n) => <option key={n} value={n}>{n}</option>)}
              </select></label>
            <label className="flex flex-col gap-1"><span className={label}>Keywords (comma-separated)</span>
              <input id="camp-keywords" className={input} value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} placeholder="e.g. payments, upi" /></label>
            <label className="flex flex-col gap-1"><span className={label}>Default algorithm</span>
              <select id="camp-algorithm" className={input} value={form.algorithm} onChange={(e) => setForm({ ...form, algorithm: toAlgorithmKey(e.target.value) ?? form.algorithm })}>
                {ALGORITHMS.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
              </select></label>
            <FieldError message={formError} />
            {create.error && <ErrorState error={create.error} compact />}
            <button type="submit" className={primaryBtn} disabled={create.running}>
              {create.running ? 'Creating…' : 'Create campaign'}
            </button>
          </form>
        </div>

        <div className="lg:col-span-8">
          {active ? (
            <CampaignPanel key={active} id={active}
              onChanged={() => setListTick((t) => t + 1)}
              onDeleted={() => { setSelected(null); setListTick((t) => t + 1); }} />
          ) : (
            <section className={card}><EmptyState title="Select or create a campaign" /></section>
          )}
        </div>
      </div>
    </div>
  );
}

const ACTION_LABEL: Record<string, string> = {
  'save the budget': 'Saving the budget', optimize: 'Optimization', simulate: 'Simulation', relevance: 'Relevance scoring',
  compare: 'Starting the comparison', select: 'Changing the portfolio',
};

function CampaignPanel({ id, onChanged, onDeleted }: { id: string; onChanged: () => void; onDeleted: () => void }) {
  const { currency, inrPerUsd, taxonomy } = useWorkspace();
  const [editOpen, setEditOpen] = useState(false);
  const toast = useToast();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [budgetError, setBudgetError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const detail = useApi<CampaignDetail>((signal) => getCampaign(id, { signal }), `camp-${id}-${tick}`);
  const runs = useApi<CampaignRunListResponse>((signal) => listCampaignRuns(id, { signal }), `runs-${id}-${tick}`);
  const [algorithm, setAlgorithm] = useState<AlgorithmKey | ''>('');
  const [budget, setBudget] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [job, setJob] = useState<{ id: string; status: string } | null>(null);
  const refresh = () => { setTick((t) => t + 1); onChanged(); };

  /** Runs one campaign action at a time; success is announced with a toast, failure inline. */
  const act = async (name: string, fn: () => Promise<unknown>, success?: string): Promise<boolean> => {
    if (busy) return false;
    setBusy(name);
    setError(null);
    try {
      await fn();
      if (success) toast.success(success);
      refresh();
      return true;
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError('server', String(e));
      setError(err);
      toast.error(`${ACTION_LABEL[name] ?? 'Action'} failed: ${err.message}`);
      return false;
    } finally {
      setBusy(null);
    }
  };

  const saveBudget = () => {
    const v = Number(budget);
    if (!budget.trim() || !Number.isFinite(v) || v <= 0 || v > LIMITS.budgetMax) {
      setBudgetError('Budget must be greater than zero and at most ₹100,000,000.');
      return;
    }
    setBudgetError(null);
    void act('save the budget', async () => { await updateCampaign(id, { budget: v }); setBudget(''); }, 'Budget updated.');
  };

  const doDelete = async () => {
    const name = detail.data?.name ?? 'Campaign';
    setBusy('delete');
    setError(null);
    try {
      await deleteCampaign(id);
      toast.success(`“${name}” deleted.`);
      setConfirmDelete(false);
      onDeleted();
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError('server', String(e));
      setError(err);
      toast.error(`Could not delete the campaign: ${err.message}`);
      setConfirmDelete(false);
    } finally {
      setBusy(null);
    }
  };

  // poll a running comparison job until it finishes, then reload the history
  useEffect(() => {
    if (!job || ['completed', 'failed', 'cancelled'].includes(job.status)) return;
    const t = setTimeout(async () => {
      try {
        const st = await getJob(job.id);
        setJob({ id: job.id, status: st.status });
        if (['completed', 'failed', 'cancelled'].includes(st.status)) {
          refresh();
          if (st.status === 'completed') toast.success('Background comparison finished. It is in the run history.');
          else toast.error(`Background comparison ${st.status}.`);
        }
      } catch (e) {
        setError(e instanceof ApiError ? e : new ApiError('server', String(e)));
        setJob(null);
      }
    }, 1000);
    return () => clearTimeout(t);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job]);

  if (detail.error) return <section className={card}><ErrorState error={detail.error} onRetry={detail.reload} /></section>;
  const d = detail.data;
  if (!d) return <section className={card}><LoadingState /></section>;
  const alg: AlgorithmKey = (algorithm || toAlgorithmKey(d.config.algorithm)) ?? 'celf';
  const algName = (k?: string | null) => ALGORITHMS.find((a) => a.key === k)?.name ?? k ?? '—';
  const money = (v?: number | null) => formatMoney(v ?? null, currency, { rate: inrPerUsd });

  return (
    <div className="flex flex-col gap-4" data-testid="campaign-panel">
      <section className={card} aria-label="Campaign settings">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-fg">{d.name}</h2>
            {d.description && <p className="text-sm text-fg-2">{d.description}</p>}
            <p className="text-xs text-faint mt-1">
              Owner {d.owner} · created {new Date(d.created_at).toLocaleString()} · updated {new Date(d.updated_at).toLocaleString()}
            </p>
          </div>
          <div className="flex shrink-0 gap-2">
            <button type="button" className={btn} disabled={!!busy} onClick={() => setEditOpen(true)}>Edit</button>
            <button type="button" className={`${btn} text-danger`} disabled={!!busy} onClick={() => setConfirmDelete(true)}>Delete</button>
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs" data-testid="campaign-config">
          <div><div className={label}>Budget</div><div className="font-mono text-fg">{money(d.budget)}</div></div>
          <div><div className={label}>Industry</div><div>{d.config.industry_filter ?? 'All'}</div></div>
          <div><div className={label}>Niche</div><div>{d.config.niche_filter ?? 'All'}</div></div>
          <div><div className={label}>Keywords</div><div>{d.config.keywords.join(', ') || '—'}</div></div>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1"><span className={label}>New budget (INR)</span>
            <input aria-label="New budget" inputMode="decimal" aria-invalid={!!budgetError} className={`${input} w-36`} value={budget} placeholder={String(d.budget)}
              onChange={(e) => { setBudget(e.target.value); setBudgetError(null); }} onKeyDown={(e) => { if (e.key === 'Enter') saveBudget(); }} /></label>
          <button type="button" className={btn} disabled={!!busy || !budget.trim()} onClick={saveBudget}>
            {busy === 'save the budget' ? 'Saving…' : 'Save budget'}</button>
          <label className="flex flex-col gap-1"><span className={label}>Algorithm</span>
            <select aria-label="Campaign algorithm" className={`${input} w-56`} value={alg} onChange={(e) => setAlgorithm(toAlgorithmKey(e.target.value) ?? '')}>
              {ALGORITHMS.map((a) => <option key={a.key} value={a.key}>{a.name}</option>)}
            </select></label>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={primaryBtn} disabled={!!busy} onClick={() => void act('optimize', () => optimizeCampaign(id, alg), `${algName(alg)} run saved; its result is now the portfolio.`)}>
            {busy === 'optimize' ? 'Optimizing…' : `Optimize (${algName(alg)})`}</button>
          <button type="button" className={btn} disabled={!!busy || d.portfolio.length === 0}
            onClick={() => void act('simulate', () => simulateCampaign(id, 500, 2026), 'Monte Carlo simulation saved to the run history.')}>{busy === 'simulate' ? 'Simulating…' : 'Simulate portfolio'}</button>
          <button type="button" className={btn} disabled={!!busy} onClick={() => void act('relevance', () => campaignRelevance(id), 'Relevance scores saved to the run history.')}>
            {busy === 'relevance' ? 'Scoring…' : 'Score relevance'}</button>
          <button type="button" className={btn} disabled={!!busy || (job !== null && !['completed', 'failed', 'cancelled'].includes(job.status))}
            onClick={() => void act('compare', async () => { const j = await campaignCompareJob(id); setJob({ id: j.job_id, status: j.status }); }, 'Comparison started in the background.')}>
            {busy === 'compare' ? 'Starting…' : 'Compare all (background)'}</button>
        </div>
        {job && <p className="text-xs font-mono text-fg-2" data-testid="campaign-job">Comparison job {job.id.slice(0, 8)}: {job.status}</p>}
        <FieldError message={budgetError} />
        {error && <ErrorState error={error} compact />}
      </section>

      {editOpen && (
        <EditCampaignDialog campaign={d} taxonomy={taxonomy} onClose={() => setEditOpen(false)}
          onSaved={(name) => { setEditOpen(false); toast.success(`“${name}” updated.`); refresh(); }} />
      )}

      <Dialog open={confirmDelete} onClose={() => setConfirmDelete(false)} busy={busy === 'delete'} title="Delete campaign?"
        description={`“${d.name}” and all of its saved runs will be removed from your account. This cannot be undone.`}
        footer={(
          <>
            <button type="button" className={btn} data-autofocus onClick={() => setConfirmDelete(false)} disabled={busy === 'delete'}>Cancel</button>
            <button type="button" className="h-9 px-3.5 rounded-lg bg-danger text-white text-sm font-semibold disabled:opacity-50 cursor-pointer"
              onClick={() => void doDelete()} disabled={busy === 'delete'}>{busy === 'delete' ? 'Deleting…' : 'Delete campaign'}</button>
          </>
        )} />

      <section className={card} aria-label="Selected portfolio" data-testid="campaign-portfolio">
        <h3 className="text-sm font-semibold text-fg">Selected portfolio</h3>
        {d.portfolio.length === 0 ? (
          <EmptyState title="No portfolio yet">Run an optimisation; its result becomes the portfolio.</EmptyState>
        ) : (
          <>
            <p className="text-xs font-mono text-fg-2">
              {d.portfolio.length} creators · {money(d.portfolio_total_cost)} of {money(d.budget)}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {d.portfolio.map((p) => (
                <span key={p.influencer_id} title={`${p.niche ?? ''} · ${money(p.cost)}`}
                  className="px-2 py-0.5 rounded border border-line text-xs font-mono text-accent">{p.influencer_id}</span>
              ))}
            </div>
          </>
        )}
      </section>

      <section className={card} aria-label="Run history">
        <h3 className="text-sm font-semibold text-fg">Run history</h3>
        {runs.error && <ErrorState error={runs.error} onRetry={runs.reload} compact />}
        {runs.data && runs.data.items.length === 0 && <EmptyState title="No runs yet" />}
        {runs.data && runs.data.items.length > 0 && (
          <div className="relative overflow-x-auto">
            <table className="w-full text-sm" data-testid="campaign-runs">
              <thead>
                <tr className="text-left text-muted text-[11px] font-semibold uppercase tracking-wide border-b border-line">
                  <th className="py-2 px-2">When</th><th className="py-2 px-2">Kind</th><th className="py-2 px-2">Algorithm</th><th className="py-2 px-2">Status</th>
                  <th className="py-2 px-2 text-right">Seeds</th><th className="py-2 px-2 text-right">Cost</th><th className="py-2 px-2 text-right">Expected spread</th><th></th>
                </tr>
              </thead>
              <tbody>
                {runs.data.items.map((r) => (
                  <tr key={r.run_id} className="border-b border-line">
                    <td className="py-2 px-2 font-mono">{new Date(r.created_at).toLocaleTimeString()}</td>
                    <td className="py-2 px-2">{r.kind}</td>
                    <td className="py-2 px-2">{r.kind === 'comparison' ? (r.leader ? `leader: ${algName(r.leader)}` : '—') : algName(r.algorithm)}</td>
                    <td className="py-2 px-2">{r.status}{r.error ? ` (${r.error})` : ''}</td>
                    <td className="py-2 px-2 text-right font-mono">{r.kind === 'relevance' ? `${r.total_matches ?? 0} matches` : (r.seed_count ?? '—')}</td>
                    <td className="py-2 px-2 text-right font-mono">{r.total_cost == null ? '—' : money(r.total_cost)}</td>
                    <td className="py-2 px-2 text-right font-mono">
                      {r.expected_spread == null ? '—' : formatNumber(r.expected_spread, 2)}
                      {r.confidence_interval ? <span className="text-muted"> [{formatNumber(r.confidence_interval[0], 1)}–{formatNumber(r.confidence_interval[1], 1)}]</span> : null}
                    </td>
                    <td className="py-2 px-2 text-right">
                      {r.kind === 'optimization' && r.status === 'completed' && (
                        d.portfolio_run_id === r.run_id ? <span className="text-accent font-mono">selected</span> : (
                          <button type="button" className="text-accent underline cursor-pointer" aria-label={`Use run ${r.run_id} as portfolio`}
                            disabled={!!busy} onClick={() => void act('select', () => selectCampaignPortfolio(id, r.run_id), 'Portfolio updated.')}>Use as portfolio</button>)
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

/** Edit a campaign's details and filters: PATCH /api/v1/campaigns/{id}. */
function EditCampaignDialog({ campaign, taxonomy, onClose, onSaved }: {
  campaign: CampaignDetail; taxonomy: TaxonomyResponse | null; onClose: () => void; onSaved: (name: string) => void;
}) {
  const [name, setName] = useState(campaign.name);
  const [description, setDescription] = useState(campaign.description ?? '');
  const [industry, setIndustry] = useState(campaign.config.industry_filter ?? '');
  const [niche, setNiche] = useState(campaign.config.niche_filter ?? '');
  const [keywords, setKeywords] = useState(campaign.config.keywords.join(', '));
  const [maxSeeds, setMaxSeeds] = useState(campaign.config.max_seeds == null ? '' : String(campaign.config.max_seeds));
  const [activeOnly, setActiveOnly] = useState(campaign.config.active_only);
  const [err, setErr] = useState<string | null>(null);
  const save = useAction((_s, body: Parameters<typeof updateCampaign>[1]) => updateCampaign(campaign.campaign_id, body));
  const niches = industry ? (taxonomy?.industry_niches?.[industry] ?? []) : (taxonomy?.niches ?? []);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (save.running) return;
    const n = name.trim();
    if (!n || n.length > 120) return setErr('Name is required and at most 120 characters.');
    const ms = maxSeeds.trim() === '' ? null : Number(maxSeeds);
    if (ms !== null && !(Number.isInteger(ms) && ms >= 1 && ms <= 5000)) return setErr('Max influencers must be a whole number from 1 to 5000, or empty.');
    const kws = keywords.split(',').map((k) => k.trim()).filter(Boolean);
    if (kws.length > LIMITS.keywordsMax) return setErr(`At most ${LIMITS.keywordsMax} keywords.`);
    setErr(null);
    const out = await save.run({ name: n, description: description.trim() || null, industry_filter: industry || null,
      niche_filter: niche && niches.includes(niche) ? niche : null, keywords: kws, max_seeds: ms, active_only: activeOnly });
    if (out) onSaved(out.name);
  };
  return (
    <Dialog open onClose={onClose} busy={save.running} title="Edit campaign"
      description="Budget and algorithm are changed on the campaign panel. Saved runs keep the settings they ran with."
      footer={
        <>
          <button type="button" className={btn} onClick={onClose} disabled={save.running}>Cancel</button>
          <button type="submit" form="edit-campaign-form" className={primaryBtn} disabled={save.running}>{save.running ? 'Saving…' : 'Save changes'}</button>
        </>
      }>
      <form id="edit-campaign-form" onSubmit={(e) => void submit(e)} className="flex flex-col gap-3" noValidate>
        <label className="flex flex-col gap-1"><span className={label}>Name</span>
          <input data-autofocus className={input} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} /></label>
        <label className="flex flex-col gap-1"><span className={label}>Description</span>
          <textarea className={`${input} h-auto min-h-[64px] py-2`} value={description} maxLength={2000} onChange={(e) => setDescription(e.target.value)} /></label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1"><span className={label}>Industry</span>
            <select className={input} value={industry} onChange={(e) => { setIndustry(e.target.value); setNiche(''); }}>
              <option value="">All industries</option>
              {(taxonomy?.industries ?? []).map((i) => <option key={i} value={i}>{i}</option>)}
            </select></label>
          <label className="flex flex-col gap-1"><span className={label}>Niche</span>
            <select className={input} value={niche} onChange={(e) => setNiche(e.target.value)}>
              <option value="">All niches</option>
              {niches.map((x) => <option key={x} value={x}>{x}</option>)}
            </select></label>
        </div>
        <label className="flex flex-col gap-1"><span className={label}>Keywords (comma-separated)</span>
          <input className={input} value={keywords} onChange={(e) => setKeywords(e.target.value)} /></label>
        <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1"><span className={label}>Max influencers</span>
            <input className={input} inputMode="numeric" placeholder="No limit" value={maxSeeds} onChange={(e) => setMaxSeeds(e.target.value)} /></label>
          <label className="flex h-9 items-center gap-2 text-sm text-fg-2 cursor-pointer">
            <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} className="h-4 w-4 accent-[#14B8A6]" />Active accounts only</label>
        </div>
        {err && <span role="alert" className="text-xs text-danger">{err}</span>}
        {save.error && <ErrorState error={save.error} compact />}
      </form>
    </Dialog>
  );
}
