'use client';

import React from 'react';
import type { TaxonomyResponse } from '../../lib/api';
import { nichesFor, type CampaignErrors, type CampaignForm } from '../../lib/campaign';
import { currencySymbol, type Currency } from '../../lib/format';
import { FieldError } from '../ui/StatePanel';

const label = 'text-xs font-medium text-muted';
const field = 'bg-bg border border-line focus-within:border-accent rounded-lg';

export function CampaignControls({
  form, onChange, errors, taxonomy, currency, showMaxSeeds = true, idPrefix = 'campaign',
}: {
  form: CampaignForm;
  onChange: (f: CampaignForm) => void;
  errors: CampaignErrors;
  taxonomy: TaxonomyResponse | null;
  currency: Currency;
  showMaxSeeds?: boolean;
  idPrefix?: string;
}) {
  const set = <K extends keyof CampaignForm>(k: K, v: CampaignForm[K]) => onChange({ ...form, [k]: v });
  const niches = nichesFor(taxonomy, form.industry);
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 items-start">
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${idPrefix}-budget`} className={label}>Campaign budget ({currency})</label>
        <div className={`flex h-9 items-center px-3 ${field} ${errors.budget ? 'border-danger' : ''}`}>
          <span className="font-mono text-sm text-[#14B8A6] mr-2 font-bold">{currencySymbol(currency)}</span>
          <input
            id={`${idPrefix}-budget`}
            inputMode="decimal"
            value={form.budget}
            onChange={(e) => set('budget', e.target.value)}
            aria-invalid={!!errors.budget}
            className="w-full bg-transparent font-mono text-sm text-[#F1F5F9] focus:outline-none"
          />
        </div>
        <FieldError message={errors.budget} />
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${idPrefix}-industry`} className={label}>B2B industry</label>
        <select
          id={`${idPrefix}-industry`}
          value={form.industry}
          onChange={(e) => onChange({ ...form, industry: e.target.value, niche: '' })}
          disabled={!taxonomy}
          className={`w-full h-9 text-sm text-fg px-3 focus:outline-none cursor-pointer ${field}`}
        >
          <option value="">{taxonomy ? 'All industries' : 'Loading…'}</option>
          {taxonomy?.industries.map((i) => <option key={i} value={i}>{i}</option>)}
        </select>
        <FieldError message={errors.industry} />
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${idPrefix}-niche`} className={label}>Niche</label>
        <select
          id={`${idPrefix}-niche`}
          value={form.niche}
          onChange={(e) => set('niche', e.target.value)}
          disabled={!taxonomy}
          className={`w-full h-9 text-sm text-fg px-3 focus:outline-none cursor-pointer ${field}`}
        >
          <option value="">{form.industry ? `All ${form.industry} niches` : 'All niches'}</option>
          {niches.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <FieldError message={errors.niche} />
      </div>

      {showMaxSeeds && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={`${idPrefix}-max`} className={label}>Max influencers</label>
          <input
            id={`${idPrefix}-max`}
            inputMode="numeric"
            placeholder="No limit"
            value={form.maxSeeds}
            onChange={(e) => set('maxSeeds', e.target.value)}
            aria-invalid={!!errors.maxSeeds}
            className={`w-full h-9 px-3 font-mono text-sm text-fg placeholder:text-faint focus:outline-none ${field}`}
          />
          <FieldError message={errors.maxSeeds} />
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <span className={label}>Eligibility</span>
        <label className="flex h-9 items-center gap-2 text-sm text-fg-2 cursor-pointer">
          <input type="checkbox" checked={form.activeOnly} onChange={(e) => set('activeOnly', e.target.checked)} className="h-4 w-4 accent-[#14B8A6]" />
          Active accounts only
        </label>
      </div>
    </div>
  );
}
