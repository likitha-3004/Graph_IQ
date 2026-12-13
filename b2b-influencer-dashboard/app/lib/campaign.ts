/**
 * Campaign form state, validation and conversion to the backend CampaignRequest.
 * Validation mirrors the backend limits so invalid requests are caught before
 * they are sent; the backend still validates everything (422 is shown if it does).
 */
import { LIMITS, type CampaignRequest, type TaxonomyResponse } from './api';
import { toInr, type Currency } from './format';

export interface CampaignForm {
  budget: string; // as typed, in the display currency
  industry: string; // '' = all
  niche: string; // '' = all
  activeOnly: boolean;
  maxSeeds: string; // '' = no limit
}

export const DEFAULT_CAMPAIGN: CampaignForm = { budget: '50000', industry: '', niche: '', activeOnly: true, maxSeeds: '' };

export type CampaignErrors = Partial<Record<keyof CampaignForm | 'locked', string>>;

export function parseAmount(raw: string): number | null {
  const cleaned = raw.replace(/[,\s₹$]/g, '');
  if (!/^\d+(\.\d+)?$/.test(cleaned)) return null;
  const v = Number(cleaned);
  return Number.isFinite(v) ? v : null;
}

export function validateCampaign(
  f: CampaignForm,
  currency: Currency,
  rate: number | null,
  taxonomy: TaxonomyResponse | null,
  lockedCount = 0,
): CampaignErrors {
  const e: CampaignErrors = {};
  const amount = parseAmount(f.budget);
  if (amount === null) e.budget = 'Enter a number, e.g. 50000.';
  else if (amount <= 0) e.budget = 'Budget must be greater than zero.';
  else {
    const inr = currency === 'USD' && rate ? toInr(amount, currency, rate) : amount;
    if (inr > LIMITS.budgetMax) e.budget = `Budget cannot exceed ₹${LIMITS.budgetMax.toLocaleString('en-IN')}.`;
  }
  if (f.maxSeeds.trim()) {
    const m = Number(f.maxSeeds);
    if (!Number.isInteger(m) || m < 1 || m > 5000) e.maxSeeds = 'Maximum influencers must be a whole number from 1 to 5000.';
    else if (m < lockedCount) e.maxSeeds = `At least ${lockedCount} (the number of locked creators).`;
  }
  if (taxonomy) {
    if (f.industry && !taxonomy.industries.includes(f.industry)) e.industry = 'Unknown industry.';
    if (f.niche && !taxonomy.niches.includes(f.niche)) e.niche = 'Unknown niche.';
    if (f.industry && f.niche && !(taxonomy.industry_niches[f.industry] ?? []).includes(f.niche)) {
      e.niche = `${f.niche} is not a niche of ${f.industry}.`;
    }
  }
  if (lockedCount > LIMITS.lockedSeedsMax) e.locked = `At most ${LIMITS.lockedSeedsMax} locked creators.`;
  return e;
}

export function toCampaignRequest(
  f: CampaignForm,
  currency: Currency,
  rate: number | null,
  lockedSeedIds: string[] = [],
): CampaignRequest {
  const amount = parseAmount(f.budget) ?? 0;
  const budget = Math.round(toInr(amount, currency, rate) * 100) / 100;
  return {
    budget,
    niche_filter: f.niche || null,
    industry_filter: f.industry || null,
    active_only: f.activeOnly,
    max_seeds: f.maxSeeds.trim() ? Number(f.maxSeeds) : null,
    locked_seed_ids: lockedSeedIds,
  } as CampaignRequest;
}

export function nichesFor(taxonomy: TaxonomyResponse | null, industry: string): string[] {
  if (!taxonomy) return [];
  return industry ? taxonomy.industry_niches[industry] ?? [] : taxonomy.niches;
}
