/**
 * Shared number, currency and percentage formatting.
 *
 * Every amount from the backend is in INR. USD is offered only when an exchange
 * rate is configured with NEXT_PUBLIC_INR_PER_USD (INR per 1 USD); there is no
 * built-in rate. Amounts shown in USD are converted with that rate and labelled
 * USD; amounts typed in USD are converted back to INR before they are sent.
 */
export type Currency = 'INR' | 'USD';

function parseRate(raw: string | undefined): number | null {
  if (!raw) return null;
  const v = Number(raw);
  return Number.isFinite(v) && v > 0 ? v : null;
}

/** INR per 1 USD, or null when USD display is not configured. */
export const INR_PER_USD: number | null = parseRate(process.env.NEXT_PUBLIC_INR_PER_USD);

export function usdAvailable(rate: number | null = INR_PER_USD): boolean {
  return rate !== null;
}

const CURRENCY_LOCALE: Record<Currency, string> = { INR: 'en-IN', USD: 'en-US' };

export function currencySymbol(c: Currency): string {
  return c === 'INR' ? '₹' : '$';
}

/** Convert an INR amount into the display currency. */
export function fromInr(inr: number, c: Currency, rate: number | null = INR_PER_USD): number {
  if (c === 'INR') return inr;
  if (rate === null) throw new Error('USD display requires NEXT_PUBLIC_INR_PER_USD');
  return inr / rate;
}

/** Convert an amount typed in the display currency into INR for the API. */
export function toInr(amount: number, c: Currency, rate: number | null = INR_PER_USD): number {
  if (c === 'INR') return amount;
  if (rate === null) throw new Error('USD input requires NEXT_PUBLIC_INR_PER_USD');
  return amount * rate;
}

export function formatMoney(
  inr: number | null | undefined,
  c: Currency = 'INR',
  opts: { digits?: number; rate?: number | null } = {},
): string {
  if (inr === null || inr === undefined || !Number.isFinite(inr)) return '—';
  const rate = opts.rate === undefined ? INR_PER_USD : opts.rate;
  const effective: Currency = c === 'USD' && rate === null ? 'INR' : c;
  const value = fromInr(inr, effective, rate);
  const digits = opts.digits ?? 2;
  return new Intl.NumberFormat(CURRENCY_LOCALE[effective], {
    style: 'currency',
    currency: effective,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

/** `value` is already a percentage (e.g. 1.25 for 1.25%). */
export function formatPercent(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return `${value.toFixed(digits)}%`;
}

/** `fraction` in [0, 1] shown as a percentage. */
export function formatFraction(fraction: number | null | undefined, digits = 1): string {
  if (fraction === null || fraction === undefined || !Number.isFinite(fraction)) return '—';
  return formatPercent(fraction * 100, digits);
}

export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return new Intl.NumberFormat('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

/** Large counts: 1,234 → "1.2K", 3,400,000 → "3.4M". Values under 1,000 keep `digits` decimals. */
export function formatCompact(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  if (Math.abs(value) < 1000) return formatNumber(value, digits);
  return new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(value);
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return '—';
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
}

export function formatScore(value: number | null | undefined, digits = 4): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return value.toFixed(digits);
}

export function formatTime(d: Date | string | number): string {
  const date = d instanceof Date ? d : new Date(d);
  return date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}
